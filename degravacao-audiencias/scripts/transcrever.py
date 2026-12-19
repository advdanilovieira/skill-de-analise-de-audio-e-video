#!/usr/bin/env python3
"""Transcrição da audiência com faster-whisper (local), com marcação de confiança.

Uso:
  python3 scripts/transcrever.py audio.wav --glossario glossario.txt --saida trabalho/transcricao/
  python3 scripts/transcrever.py audio.wav --modelo medium --dispositivo cpu
  python3 scripts/transcrever.py audio.wav --modelo /caminho/modelo-local-ct2

Saídas (mesmo nome do áudio):
  .json  segmentos e palavras com tempo e confiança + lacunas sem transcrição
  .srt   legenda
  .txt   texto corrido com [hh:mm:ss] no início de cada segmento

Se existir <audio>.audio.json (gerado por preparar_audio.py), o deslocamento de
recorte é aplicado para que os tempos correspondam ao arquivo original.
"""
import argparse
import os
import re
import sys
import time
import unicodedata
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_srt, fmt_tempo, ler_json, salvar_json  # noqa: E402

LIMIAR_LOGPROB = -1.0       # abaixo disso o segmento é de baixa confiança
LIMIAR_COMPRESSAO = 2.4     # acima disso há forte indício de repetição/alucinação
LIMIAR_NO_SPEECH = 0.6
LIMIAR_PALAVRA = 0.45       # palavra com probabilidade abaixo disso é listada como duvidosa
ALUCINACOES_CONHECIDAS = [  # frases que o Whisper costuma "inventar" em silêncio/ruído
    "legendas pela comunidade amara.org", "obrigado por assistir", "inscreva-se no canal",
    "legenda adriana zanotto", "e aí", "tchau, tchau",
]


def normalizar(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w ]", "", t).strip()


def ler_wav_16k(caminho):
    """Lê o WAV 16 kHz/16 bits gerado por preparar_audio.py como array float32.

    Evita a decodificação via PyAV dentro do faster-whisper, que quebra quando as
    versões das duas bibliotecas não são compatíveis. Retorna None se o WAV não
    estiver no formato esperado (aí o faster-whisper decodifica sozinho).
    """
    import wave
    try:
        import numpy as np
        with wave.open(caminho, "rb") as w:
            if w.getframerate() != 16000 or w.getsampwidth() != 2:
                return None
            ch = w.getnchannels()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float32") / 32768
        return x.reshape(-1, ch).mean(axis=1) if ch > 1 else x
    except Exception:  # noqa: BLE001
        return None


def ler_glossario(caminho, limite=900):
    if not caminho:
        return None, None
    with open(caminho, encoding="utf-8") as f:
        linhas = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
    termos = ", ".join(linhas)
    prompt = ("Audiência judicial gravada. Participantes e termos: " + termos)[:limite]
    return prompt, termos[:limite]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("--saida", default=".")
    ap.add_argument("--modelo", default="large-v3", help="tiny|base|small|medium|large-v3|turbo ou pasta local")
    ap.add_argument("--dispositivo", default="auto", choices=["auto", "cpu", "cuda"])
    ap.add_argument("--precisao", default="auto", help="compute_type: auto|int8|float16|int8_float16|float32")
    ap.add_argument("--idioma", default="pt")
    ap.add_argument("--glossario", help="arquivo .txt com nomes e termos do caso (um por linha)")
    ap.add_argument("--feixe", type=int, default=5, help="beam size (maior = mais preciso e mais lento)")
    ap.add_argument("--sem-vad", action="store_true", help="desativa o filtro de detecção de voz")
    ap.add_argument("--threads", type=int, default=0, help="threads de CPU (0 = automático)")
    a = ap.parse_args()

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        erro("faster-whisper não instalado: pip install faster-whisper")
    if not os.path.isfile(a.audio):
        erro(f"áudio não encontrado: {a.audio}")

    base = os.path.splitext(os.path.basename(a.audio))[0]
    os.makedirs(a.saida, exist_ok=True)
    meta_audio = {}
    lateral = os.path.splitext(a.audio)[0] + ".audio.json"
    if os.path.isfile(lateral):
        meta_audio = ler_json(lateral)
    desloc = float(meta_audio.get("deslocamento_seg", 0) or 0)

    prompt, hotwords = ler_glossario(a.glossario)
    # palavras do glossário (sem conectivos curtos), para detectar quando o modelo apenas "recita" o glossário
    vocab_glossario = {t for t in normalizar(hotwords or "").split() if len(t) > 3}
    print(f"Carregando modelo '{a.modelo}' ({a.dispositivo})...", file=sys.stderr)
    try:
        modelo = WhisperModel(a.modelo, device=a.dispositivo, compute_type=a.precisao, cpu_threads=a.threads)
    except Exception as e:  # noqa: BLE001
        erro(f"não foi possível carregar o modelo '{a.modelo}': {e}\n"
             "Se não há acesso a huggingface.co, baixe o modelo em outra máquina e passe a pasta em --modelo.")

    kwargs = dict(language=a.idioma, beam_size=a.feixe, word_timestamps=True,
                  vad_filter=not a.sem_vad, vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=300),
                  condition_on_previous_text=False, initial_prompt=prompt)
    if hotwords:
        kwargs["hotwords"] = hotwords
    t0 = time.time()
    entrada = ler_wav_16k(a.audio) if a.audio.lower().endswith(".wav") else a.audio
    if entrada is None:
        entrada = a.audio
    try:
        segs, info = modelo.transcribe(entrada, **kwargs)
    except TypeError as e:
        if "hotwords" not in str(e):
            raise
        kwargs.pop("hotwords", None)
        segs, info = modelo.transcribe(entrada, **kwargs)

    dur = info.duration
    print(f"Duração do áudio: {fmt_tempo(dur)} | idioma detectado: {info.language} ({info.language_probability:.2f})",
          file=sys.stderr)

    segmentos, removidos = [], []
    ultimo_txt, repeticoes, avisou_vel = None, 0, False
    for s in segs:
        txt = s.text.strip()
        if not txt:
            continue
        norm = normalizar(txt)
        # repetição em laço: mesmo texto do segmento anterior, sobreposto no tempo ou longo demais
        # para ser repetição natural ("Não. Não." é preservado). Fica a cópia de maior confiança.
        if norm and norm == ultimo_txt and segmentos:
            ant = segmentos[-1]
            sobrepoe = s.start + desloc < ant["fim"] - 0.1
            if sobrepoe or len(norm) >= 20:
                repeticoes += 1
                removidos.append({"inicio": fmt_tempo(s.start + desloc), "texto": txt, "motivo": "repetição em laço"})
                if s.avg_logprob > ant["avg_logprob"]:
                    segmentos.pop()  # substitui pela cópia mais confiável, processada abaixo
                else:
                    continue
        else:
            repeticoes = 0
        ultimo_txt = norm
        motivos = []
        if s.avg_logprob < LIMIAR_LOGPROB:
            motivos.append(f"probabilidade média baixa ({s.avg_logprob:.2f})")
        if s.compression_ratio > LIMIAR_COMPRESSAO:
            motivos.append(f"taxa de compressão alta ({s.compression_ratio:.2f}): possível alucinação")
        if s.no_speech_prob > LIMIAR_NO_SPEECH and s.avg_logprob < -0.7:
            motivos.append("provável ausência de fala")
        if any(h in norm for h in map(normalizar, ALUCINACOES_CONHECIDAS)) and len(norm) < 60:
            motivos.append("frase típica de alucinação do modelo")
        if vocab_glossario and norm:
            toks = norm.split()
            no_glos = sum(1 for t in toks if t in vocab_glossario)
            if len(toks) >= 6 and no_glos / len(toks) >= 0.7:
                motivos.append("texto formado quase só por termos do glossário: provável alucinação do modelo")
        palavras = [{"i": round(w.start + desloc, 2), "f": round(w.end + desloc, 2), "w": w.word,
                     "p": round(w.probability, 3)} for w in (s.words or [])]
        duvidosas = [w["w"].strip() for w in palavras if w["p"] < LIMIAR_PALAVRA]
        prob_media = round(sum(w["p"] for w in palavras) / len(palavras), 3) if palavras else None
        if palavras and len(duvidosas) / len(palavras) > 0.4:
            motivos.append(f"{len(duvidosas)} de {len(palavras)} palavras duvidosas")
        segmentos.append({
            "id": (segmentos[-1]["id"] + 1) if segmentos else 0, "inicio": round(s.start + desloc, 2), "fim": round(s.end + desloc, 2),
            "texto": txt, "avg_logprob": round(s.avg_logprob, 3), "compressao": round(s.compression_ratio, 2),
            "no_speech": round(s.no_speech_prob, 3), "prob_media_palavras": prob_media,
            "baixa_confianca": bool(motivos), "motivos": motivos, "palavras_duvidosas": duvidosas,
            "palavras": palavras,
        })
        if not avisou_vel and s.end > 60:
            dec = time.time() - t0
            vel = s.end / dec if dec else 0
            restante = (dur - s.end) / vel if vel else 0
            print(f"Velocidade: {vel:.1f}x tempo real | estimativa para terminar: {fmt_tempo(restante)}", file=sys.stderr)
            avisou_vel = True
        if len(segmentos) % 50 == 0:
            print(f"  ... {fmt_tempo(s.end)} / {fmt_tempo(dur)}", file=sys.stderr)

    # lacunas: intervalos longos sem texto que não são silêncio
    silencios = [(x["inicio"], x["fim"]) for x in meta_audio.get("silencios", [])]

    def coberto_por_silencio(i, f):
        sil = sum(max(0, min(f, b) - max(i, a)) for a, b in silencios)
        return sil >= 0.7 * (f - i)

    lacunas = []
    marcos = [(desloc, desloc)] + [(s["inicio"], s["fim"]) for s in segmentos] + [(desloc + dur, desloc + dur)]
    for (_, f1), (i2, _) in zip(marcos, marcos[1:]):
        if i2 - f1 >= 4 and (not silencios or not coberto_por_silencio(f1, i2)):
            lacunas.append({"inicio": round(f1, 2), "fim": round(i2, 2),
                            "obs": "intervalo sem transcrição com possível fala (inaudível ou não reconhecida)"})

    resultado = {
        "meta": {
            "audio": os.path.abspath(a.audio), "origem": meta_audio.get("origem"), "modelo": a.modelo,
            "idioma": info.language, "duracao_seg": round(dur, 2), "deslocamento_seg": desloc,
            "glossario": bool(prompt), "vad": not a.sem_vad, "feixe": a.feixe,
            "gerado_em": datetime.now().isoformat(timespec="seconds"),
            "tempo_processamento_seg": round(time.time() - t0, 1),
        },
        "segmentos": segmentos, "lacunas": lacunas, "removidos": removidos,
    }
    destino = os.path.join(a.saida, base)
    salvar_json(resultado, destino + ".json")
    with open(destino + ".srt", "w", encoding="utf-8") as f:
        for n, s in enumerate(segmentos, 1):
            marca = " [baixa confiança]" if s["baixa_confianca"] else ""
            f.write(f"{n}\n{fmt_srt(s['inicio'])} --> {fmt_srt(s['fim'])}\n{s['texto']}{marca}\n\n")
    with open(destino + ".txt", "w", encoding="utf-8") as f:
        eventos = [(s["inicio"], f"[{fmt_tempo(s['inicio'])}] {s['texto']}" + (" [baixa confiança]" if s["baixa_confianca"] else ""))
                   for s in segmentos]
        eventos += [(l["inicio"], f"[{fmt_tempo(l['inicio'])}] [inaudível {fmt_tempo(l['inicio'])}–{fmt_tempo(l['fim'])}]")
                    for l in lacunas]
        for _, linha in sorted(eventos):
            f.write(linha + "\n")

    n_baixa = sum(s["baixa_confianca"] for s in segmentos)
    print(f"\nOK: {destino}.json/.srt/.txt")
    print(f"    {len(segmentos)} segmentos | {n_baixa} de baixa confiança | {len(lacunas)} lacunas "
          f"| {len(removidos)} repetições removidas | {fmt_tempo(time.time() - t0)} de processamento")
    if segmentos and n_baixa / len(segmentos) > 0.25:
        print("    ! Mais de 25% dos segmentos com baixa confiança. Tente --reduzir-ruido em preparar_audio.py, "
              "um modelo maior ou outro canal/faixa de áudio.")


if __name__ == "__main__":
    main()
