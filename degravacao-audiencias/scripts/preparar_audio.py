#!/usr/bin/env python3
"""Extrai e prepara o áudio para transcrição (WAV 16 kHz mono, volume normalizado).

Uso:
  python3 scripts/preparar_audio.py audiencia.mp4 --saida trabalho/audio/
  python3 scripts/preparar_audio.py audiencia.mp4 --saida trabalho/audio/ --reduzir-ruido
  python3 scripts/preparar_audio.py audiencia.mp4 --saida trabalho/audio/ --inicio 1:10:00 --fim 1:25:00
  python3 scripts/preparar_audio.py audiencia.mp4 --saida trabalho/audio/ --canal esquerdo

Gera <nome>.wav e <nome>.audio.json (parâmetros usados, deslocamento de tempo e mapa de silêncios).
O deslocamento (--inicio) é gravado para que a transcrição mantenha os tempos do arquivo original.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import duracao, erro, exigir, fmt_tempo, ler_tempo, mapa_silencios, salvar_json  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivo")
    ap.add_argument("--saida", default=".")
    ap.add_argument("--reduzir-ruido", action="store_true", help="aplica filtro de redução de ruído (afftdn) e passa-faixa de voz")
    ap.add_argument("--sem-normalizar", action="store_true", help="não aplica normalização EBU R128")
    ap.add_argument("--canal", choices=["mix", "esquerdo", "direito"], default="mix",
                    help="em gravações com cada participante num canal, isola um deles")
    ap.add_argument("--faixa", type=int, default=0, help="índice da faixa de áudio (quando há mais de uma)")
    ap.add_argument("--inicio", help="recorte: início (hh:mm:ss)")
    ap.add_argument("--fim", help="recorte: fim (hh:mm:ss)")
    a = ap.parse_args()

    exigir("ffmpeg")
    if not os.path.isfile(a.arquivo):
        erro(f"arquivo não encontrado: {a.arquivo}")
    os.makedirs(a.saida, exist_ok=True)
    base = os.path.splitext(os.path.basename(a.arquivo))[0]
    sufixo = ""
    ini = ler_tempo(a.inicio) if a.inicio else None
    fim = ler_tempo(a.fim) if a.fim else None
    if ini is not None or fim is not None:
        sufixo = f"_{fmt_tempo(ini or 0).replace(':', '')}-{fmt_tempo(fim).replace(':', '') if fim else 'fim'}"
    wav = os.path.join(a.saida, f"{base}{sufixo}.wav")

    filtros = []
    if a.canal == "esquerdo":
        filtros.append("pan=mono|c0=c0")
    elif a.canal == "direito":
        filtros.append("pan=mono|c0=c1")
    if a.reduzir_ruido:
        filtros += ["highpass=f=80", "lowpass=f=8000", "afftdn=nf=-25"]
    if not a.sem_normalizar:
        filtros.append("loudnorm=I=-16:TP=-1.5:LRA=11")

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if ini is not None:
        cmd += ["-ss", str(ini)]
    if fim is not None:
        cmd += ["-to", str(fim)]
    cmd += ["-i", a.arquivo, "-map", f"0:a:{a.faixa}", "-vn"]
    if filtros:
        cmd += ["-af", ",".join(filtros)]
    cmd += ["-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav]
    print("Extraindo áudio...", file=sys.stderr)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        erro(f"ffmpeg falhou: {r.stderr.strip()}")

    dur = duracao(wav)
    sil = mapa_silencios(wav, limiar_db=-35, duracao_min=1.5)
    fala = dur - sum(((b if b is not None else dur) - s) for s, b in sil)
    meta = {
        "origem": os.path.abspath(a.arquivo),
        "wav": os.path.abspath(wav),
        "deslocamento_seg": ini or 0.0,
        "recorte": {"inicio": a.inicio, "fim": a.fim},
        "canal": a.canal,
        "faixa": a.faixa,
        "reducao_ruido": a.reduzir_ruido,
        "normalizado": not a.sem_normalizar,
        "duracao_seg": round(dur, 2),
        "fala_estimada_seg": round(max(fala, 0), 1),
        "silencios": [{"inicio": round(s + (ini or 0), 2), "fim": round((b if b is not None else dur) + (ini or 0), 2)}
                      for s, b in sil],
    }
    salvar_json(meta, os.path.splitext(wav)[0] + ".audio.json")
    print(f"OK: {wav}\n    duração {fmt_tempo(dur)} | fala estimada {fmt_tempo(meta['fala_estimada_seg'])} "
          f"| {len(sil)} pausas >= 1,5 s")
    if dur > 0 and fala / dur < 0.2:
        print("    ! Pouca fala detectada. Verifique se a faixa/canal correto foi escolhido (--faixa, --canal).")


if __name__ == "__main__":
    main()
