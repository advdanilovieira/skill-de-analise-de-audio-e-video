#!/usr/bin/env python3
"""Importa legenda/transcrição existente (.vtt do Teams/Zoom, .srt) para o formato JSON da skill.

Uso:
  python3 scripts/importar_legenda.py reuniao.vtt --saida trabalho/transcricao/
  python3 scripts/importar_legenda.py legenda.srt --deslocamento 00:00:00

Falantes indicados na legenda (<v Nome> no VTT do Teams ou "Nome: texto") são
preservados no campo "falante" e aproveitados por atribuir_falantes.py.
"""
import argparse
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_tempo, ler_tempo, salvar_json  # noqa: E402

RE_TEMPO = re.compile(r"(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3}\s*-->\s*(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3}")


def parse(caminho):
    with open(caminho, encoding="utf-8-sig", errors="replace") as f:
        blocos = re.split(r"\n\s*\n", f.read().replace("\r", ""))
    itens = []
    for b in blocos:
        linhas = [l for l in b.split("\n") if l.strip()]
        idx = next((i for i, l in enumerate(linhas) if RE_TEMPO.search(l)), None)
        if idx is None:
            continue
        ini_txt, fim_txt = [p.strip().split(" ")[0] for p in linhas[idx].split("-->")]
        texto = " ".join(linhas[idx + 1:]).strip()
        falante = None
        m = re.match(r"<v\s+([^>]+)>(.*)", texto)
        if m:
            falante, texto = m.group(1).strip(), m.group(2)
        texto = re.sub(r"</?[^>]+>", "", texto).strip()
        if not falante:
            m = re.match(r"^([A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ .()/-]{1,40}):\s+(.+)", texto)
            if m:
                falante, texto = m.group(1).strip(), m.group(2).strip()
        if texto:
            itens.append((ler_tempo(ini_txt), ler_tempo(fim_txt), texto, falante))
    return itens


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("legenda")
    ap.add_argument("--saida", default=".")
    ap.add_argument("--deslocamento", default="0", help="soma este tempo a todos os registros")
    a = ap.parse_args()
    if not os.path.isfile(a.legenda):
        erro(f"arquivo não encontrado: {a.legenda}")
    d = ler_tempo(a.deslocamento)
    itens = parse(a.legenda)
    if not itens:
        erro("nenhum registro reconhecido na legenda")
    segs = [{"id": i, "inicio": round(s + d, 2), "fim": round(e + d, 2), "texto": t, "falante": f,
             "baixa_confianca": False, "motivos": [], "palavras": []}
            for i, (s, e, t, f) in enumerate(itens)]
    out = {"meta": {"origem": os.path.abspath(a.legenda), "modelo": "legenda importada (não verificada)",
                    "deslocamento_seg": d, "gerado_em": datetime.now().isoformat(timespec="seconds")},
           "segmentos": segs, "lacunas": [], "removidos": []}
    destino = os.path.join(a.saida, os.path.splitext(os.path.basename(a.legenda))[0] + ".json")
    salvar_json(out, destino)
    falantes = sorted({s["falante"] for s in segs if s["falante"]})
    print(f"OK: {destino} | {len(segs)} registros | até {fmt_tempo(segs[-1]['fim'])}")
    if falantes:
        print("    Falantes na legenda: " + ", ".join(falantes))
    print("    Atenção: legendas automáticas de videoconferência erram nomes e trechos; revisar com a mídia.")


if __name__ == "__main__":
    main()
