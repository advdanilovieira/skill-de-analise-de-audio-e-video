#!/usr/bin/env python3
"""Separação de falantes (diarização): quem fala quando.

Métodos:
  pyannote  (padrão, preciso) — exige `pip install pyannote.audio`, variável HF_TOKEN e
            aceite dos termos do modelo no Hugging Face.
  pausas    (sem dependências pesadas, aproximado) — divide a fala em turnos pelas
            pausas e agrupa os turnos por assinatura espectral da voz. Serve como
            ponto de partida; SEMPRE revisar com o contexto e o vídeo.

Uso:
  python3 scripts/diarizar.py audio.wav --saida diarizacao.json [--num-falantes 5]
  python3 scripts/diarizar.py audio.wav --metodo pausas --num-falantes 4 --saida diarizacao.json

Saída: {"metodo", "falantes": [...], "turnos": [{"inicio","fim","falante"}]}.
Os rótulos são genéricos (FALANTE_00...). O mapeamento para papéis processuais é
feito depois, em falantes.json, usado por atribuir_falantes.py.
"""
import argparse
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_tempo, ler_json, mapa_silencios, salvar_json  # noqa: E402


def por_pyannote(audio, n, nmin, nmax):
    try:
        from pyannote.audio import Pipeline
    except ImportError:
        erro("pyannote.audio não instalado. Use --metodo pausas ou instale: pip install pyannote.audio")
    tok = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN")
    if not tok:
        erro("defina HF_TOKEN com um token do Hugging Face que tenha aceitado os termos do modelo de diarização")
    pipe, ultimo_erro = None, None
    for nome in ("pyannote/speaker-diarization-community-1", "pyannote/speaker-diarization-3.1"):
        for chave in ("token", "use_auth_token"):
            try:
                pipe = Pipeline.from_pretrained(nome, **{chave: tok})
                if pipe is not None:
                    break
            except TypeError:
                continue
            except Exception as e:  # noqa: BLE001
                ultimo_erro = e
                break
        if pipe is not None:
            break
    if pipe is None:
        erro(f"não foi possível carregar o pipeline do pyannote: {ultimo_erro}")
    try:
        import torch
        if torch.cuda.is_available():
            pipe.to(torch.device("cuda"))
    except Exception:  # noqa: BLE001
        pass
    kw = {}
    if n:
        kw["num_speakers"] = n
    else:
        if nmin:
            kw["min_speakers"] = nmin
        if nmax:
            kw["max_speakers"] = nmax
    print("Executando diarização (pode demorar em CPU)...", file=sys.stderr)
    out = pipe(audio, **kw)
    ann = getattr(out, "speaker_diarization", out)
    rotulos, turnos = {}, []
    for seg, _, lab in ann.itertracks(yield_label=True):
        rotulos.setdefault(lab, f"FALANTE_{len(rotulos):02d}")
        turnos.append({"inicio": round(seg.start, 2), "fim": round(seg.end, 2), "falante": rotulos[lab]})
    return turnos


def ler_wav(audio):
    import numpy as np
    with wave.open(audio, "rb") as w:
        if w.getsampwidth() != 2:
            erro("use o WAV gerado por preparar_audio.py (16 bits)")
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def assinatura(x, sr, np):
    """Vetor de características espectrais simples (média e desvio de log-energia em bandas)."""
    n, passo = int(0.025 * sr), int(0.010 * sr)
    if len(x) < n * 4:
        return None
    quadros = np.lib.stride_tricks.sliding_window_view(x, n)[::passo] * np.hanning(n)
    esp = np.abs(np.fft.rfft(quadros, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n, 1 / sr)
    limites = np.geomspace(80, min(7600, sr / 2 - 1), 25)
    bandas = np.stack([esp[:, (freqs >= a) & (freqs < b)].sum(axis=1) for a, b in zip(limites, limites[1:])], axis=1)
    loge = np.log(bandas + 1e-9)
    energia = loge.sum(axis=1)
    voz = loge[energia > np.percentile(energia, 30)]
    if len(voz) < 5:
        return None
    dct = np.fft.rfft(voz, axis=1).real[:, 1:13]  # aproximação de cepstro
    return np.concatenate([dct.mean(0), dct.std(0), voz.mean(0) - voz.mean()])


def agrupar(vetores, k, np):
    """Agrupamento aglomerativo (ligação média, distância cosseno)."""
    v = np.array(vetores)
    v = (v - v.mean(0)) / (v.std(0) + 1e-9)
    v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
    grupos = [[i] for i in range(len(v))]
    while len(grupos) > k:
        melhor, par = -2, None
        cent = [v[g].mean(0) for g in grupos]
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                s = float(np.dot(cent[i], cent[j]) / (np.linalg.norm(cent[i]) * np.linalg.norm(cent[j]) + 1e-9))
                if s > melhor:
                    melhor, par = s, (i, j)
        i, j = par
        grupos[i] += grupos[j]
        del grupos[j]
    rot = [0] * len(v)
    for gi, g in enumerate(sorted(grupos, key=lambda g: min(g))):
        for idx in g:
            rot[idx] = gi
    return rot


def por_pausas(audio, n, pausa_min):
    try:
        import numpy as np
    except ImportError:
        erro("numpy é necessário para o método pausas: pip install numpy")
    x, sr = ler_wav(audio)
    dur = len(x) / sr
    sil = mapa_silencios(audio, limiar_db=-35, duracao_min=pausa_min)
    regioes, cursor = [], 0.0
    for a, b in sil:
        if a - cursor > 0.4:
            regioes.append((cursor, a))
        cursor = b if b is not None else dur
    if dur - cursor > 0.4:
        regioes.append((cursor, dur))
    # janelas de no máximo 10 s para captar trocas de falante sem pausa
    janelas = []
    for a, b in regioes:
        while b - a > 12:
            janelas.append((a, a + 10))
            a += 10
        janelas.append((a, b))
    if not n:
        print("Turnos detectados por pausas, sem agrupamento (informe --num-falantes para agrupar).", file=sys.stderr)
        return [{"inicio": round(a, 2), "fim": round(b, 2), "falante": f"TURNO_{i:03d}"} for i, (a, b) in enumerate(janelas)]
    vets, validas = [], []
    for a, b in janelas:
        s = assinatura(x[int(a * sr):int(b * sr)], sr, np)
        if s is not None:
            vets.append(s)
            validas.append((a, b))
    if len(vets) < n:
        erro("fala insuficiente para agrupar no número de falantes pedido")
    print(f"Agrupando {len(vets)} trechos em {n} vozes...", file=sys.stderr)
    rot = agrupar(vets, n, np)
    turnos = []
    for (a, b), r in zip(validas, rot):
        lab = f"FALANTE_{r:02d}"
        if turnos and turnos[-1]["falante"] == lab and a - turnos[-1]["fim"] < 1.5:
            turnos[-1]["fim"] = round(b, 2)
        else:
            turnos.append({"inicio": round(a, 2), "fim": round(b, 2), "falante": lab})
    return turnos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("--saida", default="diarizacao.json")
    ap.add_argument("--metodo", choices=["pyannote", "pausas"], default="pyannote")
    ap.add_argument("--num-falantes", type=int, help="número exato de vozes, se conhecido (pela ata)")
    ap.add_argument("--min-falantes", type=int)
    ap.add_argument("--max-falantes", type=int)
    ap.add_argument("--pausa-min", type=float, default=0.6, help="(pausas) pausa mínima entre turnos, em segundos")
    a = ap.parse_args()
    if not os.path.isfile(a.audio):
        erro(f"áudio não encontrado: {a.audio}")
    if a.metodo == "pyannote":
        turnos = por_pyannote(a.audio, a.num_falantes, a.min_falantes, a.max_falantes)
    else:
        turnos = por_pausas(a.audio, a.num_falantes, a.pausa_min)

    desloc = 0.0
    lateral = os.path.splitext(a.audio)[0] + ".audio.json"
    if os.path.isfile(lateral):
        desloc = float(ler_json(lateral).get("deslocamento_seg", 0) or 0)
    for t in turnos:
        t["inicio"] = round(t["inicio"] + desloc, 2)
        t["fim"] = round(t["fim"] + desloc, 2)

    falantes = {}
    for t in turnos:
        falantes[t["falante"]] = falantes.get(t["falante"], 0) + t["fim"] - t["inicio"]
    salvar_json({"metodo": a.metodo, "aproximado": a.metodo == "pausas", "deslocamento_seg": desloc,
                 "falantes": [{"rotulo": k, "tempo_fala_seg": round(v, 1)} for k, v in
                              sorted(falantes.items(), key=lambda kv: -kv[1])],
                 "turnos": turnos}, a.saida)
    print(f"OK: {a.saida} | {len(turnos)} turnos | {len(falantes)} rótulos")
    for k, v in sorted(falantes.items(), key=lambda kv: -kv[1])[:15]:
        print(f"    {k}: {fmt_tempo(v)} de fala")
    if a.metodo == "pausas":
        print("    ! Método aproximado: confira a atribuição com o conteúdo das falas e com os quadros do vídeo.")


if __name__ == "__main__":
    main()
