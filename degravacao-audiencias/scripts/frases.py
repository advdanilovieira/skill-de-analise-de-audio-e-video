#!/usr/bin/env python3
"""Divide a transcrição em frases curtas e numeradas, para rotular falantes por contexto.

O Whisper às vezes junta num único segmento a pergunta de um participante e a
resposta de outro. Este script quebra os segmentos em frases usando a pontuação
e as pausas entre palavras (tempo de cada palavra), preservando tempos e marcas
de confiança. A saída tem o mesmo formato da transcrição, com um segmento por
frase, e pode ser rotulada em falantes.json pela chave "segmentos" com intervalos:
    "segmentos": {"0-3": "JUIZ(A)", "4-9": "TESTEMUNHA (Fulano)", "10": "DEFESA"}

Uso:
  python3 scripts/frases.py transcricao/arquivo.json --saida frases/arquivo.json [--listar]
  --listar imprime "id [hh:mm:ss] texto" para leitura e rotulagem.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import fmt_tempo, ler_json, salvar_json  # noqa: E402

FIM_FRASE = re.compile(r"[.?!…]$")


def quebrar(seg, pausa, max_palavras):
    pal = seg.get("palavras") or []
    if not pal:
        return [dict(seg)]
    blocos, atual = [], []
    for k, w in enumerate(pal):
        atual.append(w)
        prox = pal[k + 1] if k + 1 < len(pal) else None
        fim = FIM_FRASE.search(w["w"].strip()) is not None
        lacuna = prox is not None and prox["i"] - w["f"] >= pausa
        if prox is None or fim or lacuna or len(atual) >= max_palavras:
            blocos.append(atual)
            atual = []
    out = []
    for b in blocos:
        texto = "".join(w["w"] for w in b).strip()
        if not texto:
            continue
        duvidosas = [w["w"].strip() for w in b if w.get("p", 1) < 0.45]
        baixa = seg.get("baixa_confianca", False) and (len(blocos) == 1 or len(duvidosas) / len(b) > 0.3)
        out.append({"inicio": b[0]["i"], "fim": b[-1]["f"], "texto": texto, "palavras": b,
                    "baixa_confianca": baixa, "motivos": seg.get("motivos", []) if baixa else [],
                    "segmento_original": seg.get("id")})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcricao")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--pausa", type=float, default=0.9, help="pausa entre palavras que encerra a frase (s)")
    ap.add_argument("--max-palavras", type=int, default=60)
    ap.add_argument("--listar", action="store_true")
    a = ap.parse_args()
    tr = ler_json(a.transcricao)
    frases = []
    for s in tr["segmentos"]:
        frases += quebrar(s, a.pausa, a.max_palavras)
    for i, f in enumerate(frases):
        f["id"] = i
    out = dict(tr, segmentos=frases)
    out["meta"] = dict(tr.get("meta", {}), frases_de=os.path.abspath(a.transcricao))
    salvar_json(out, a.saida)
    if a.listar:
        for f in frases:
            print(f"{f['id']} [{fmt_tempo(f['inicio'])}] {f['texto']}" + (" [baixa confiança]" if f["baixa_confianca"] else ""))
    else:
        print(f"OK: {a.saida} | {len(tr['segmentos'])} segmentos -> {len(frases)} frases")


if __name__ == "__main__":
    main()
