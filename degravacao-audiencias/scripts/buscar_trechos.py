#!/usr/bin/env python3
"""Busca termos ao mesmo tempo na transcrição da audiência (por tempo) e nos autos (por página/ID).

Uso:
  python3 scripts/buscar_trechos.py --transcricao t.json --autos processo.pdf --termos "faca" "arma branca"
  python3 scripts/buscar_trechos.py --transcricao t1.json t2.json --autos autos/ --termos "placa" --todos "moto"
  python3 scripts/buscar_trechos.py --autos processo.pdf --extrair-texto autos_texto.txt
  python3 scripts/buscar_trechos.py --transcricao t.json --termos "delegacia" --regex "confirm\\w+ o que" --saida achados.md

- Busca sem diferenciar acentos e maiúsculas.
- --todos exige que TODOS esses termos estejam no mesmo trecho (além de um dos --termos).
- Nos autos do PJe, identifica no rodapé "Num. <ID> - Pág. <n>" para citação por ID.
- --extrair-texto grava o texto integral dos autos com marcadores [p. N | ID x pág. y].
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_tempo, ler_json  # noqa: E402

RE_PJE = re.compile(r"Num\.\s*(\d{5,})\s*-\s*P[áa]g\.\s*(\d+)", re.I)


def sem_acento(t):
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def paginas_pdf(caminho):
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", caminho, "-"], capture_output=True, text=True, errors="replace")
        if r.returncode == 0:
            pags = r.stdout.split("\f")
            if pags and not pags[-1].strip():
                pags = pags[:-1]
            return pags
    try:
        from pypdf import PdfReader
    except ImportError:
        erro("instale poppler-utils (pdftotext) ou pypdf para ler PDFs")
    return [p.extract_text() or "" for p in PdfReader(caminho).pages]


def carregar_autos(entradas):
    docs = []
    for e in entradas or []:
        arquivos = []
        if os.path.isdir(e):
            for raiz, _, nomes in os.walk(e):
                arquivos += [os.path.join(raiz, n) for n in sorted(nomes) if n.lower().endswith((".pdf", ".txt"))]
        else:
            arquivos.append(e)
        for arq in arquivos:
            if arq.lower().endswith(".pdf"):
                pags = paginas_pdf(arq)
            else:
                with open(arq, encoding="utf-8", errors="replace") as f:
                    pags = f.read().split("\f")
            vazias = sum(1 for p in pags if len(p.strip()) < 30)
            if pags and vazias / len(pags) > 0.5:
                print(f"AVISO: {os.path.basename(arq)} tem {vazias}/{len(pags)} páginas sem texto "
                      "(provavelmente digitalizadas). Faça OCR antes (skill pdf / ocrmypdf).", file=sys.stderr)
            for n, txt in enumerate(pags, 1):
                m = RE_PJE.search(txt)
                local = f"{os.path.basename(arq)}, p. {n}" + (f" (ID {m.group(1)}, pág. {m.group(2)})" if m else "")
                docs.append({"fonte": "autos", "local": local, "texto": txt, "ordem": n})
    return docs


def carregar_transcricoes(entradas):
    docs = []
    for t in entradas or []:
        tr = ler_json(t)
        nome = os.path.basename(tr.get("meta", {}).get("origem") or t)
        unidades = tr.get("turnos") or tr["segmentos"]
        for u in unidades:
            fal = u.get("falante") or ""
            docs.append({"fonte": "audiência", "local": f"{nome} [{fmt_tempo(u['inicio'])}]" + (f" {fal}" if fal else ""),
                         "texto": u["texto"], "ordem": u["inicio"]})
    return docs


def trechos(doc, padroes, todos, contexto):
    txt = doc["texto"]
    base = sem_acento(txt)
    achados = []
    for p in padroes:
        for m in p.finditer(base):
            a, b = max(0, m.start() - contexto), min(len(txt), m.end() + contexto)
            janela = base[a:b]
            if todos and not all(sem_acento(t) in janela for t in todos):
                continue
            achados.append((m.start(), " ".join(txt[a:b].split())))
    vistos, out = [], []
    for pos, t in sorted(achados):
        if not vistos or pos - vistos[-1] > contexto:
            out.append(t)
            vistos.append(pos)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcricao", nargs="*")
    ap.add_argument("--autos", nargs="*", help="PDFs, TXTs ou pastas")
    ap.add_argument("--termos", nargs="*", default=[])
    ap.add_argument("--regex", nargs="*", default=[], help="expressões regulares (aplicadas ao texto sem acentos)")
    ap.add_argument("--todos", nargs="*", default=[])
    ap.add_argument("--contexto", type=int, default=220, help="caracteres de contexto")
    ap.add_argument("--saida", help="grava os achados em .md")
    ap.add_argument("--extrair-texto", help="grava o texto integral dos autos neste arquivo e encerra")
    a = ap.parse_args()

    autos = carregar_autos(a.autos)
    if a.extrair_texto:
        with open(a.extrair_texto, "w", encoding="utf-8") as f:
            for d in autos:
                f.write(f"\n\n===== [{d['local']}] =====\n{d['texto']}")
        print(f"OK: texto de {len(autos)} páginas em {a.extrair_texto}")
        return
    if not (a.termos or a.regex):
        erro("informe --termos e/ou --regex")
    padroes = [re.compile(re.escape(sem_acento(t))) for t in a.termos] + [re.compile(r) for r in a.regex]
    docs = carregar_transcricoes(a.transcricao) + autos

    linhas = []
    por_fonte = {}
    for d in docs:
        for t in trechos(d, padroes, a.todos, a.contexto):
            por_fonte.setdefault(d["fonte"], []).append((d["local"], t))
    termos_txt = ", ".join(a.termos + a.regex) + (f" (com: {', '.join(a.todos)})" if a.todos else "")
    linhas.append(f"# Busca: {termos_txt}\n")
    for fonte in ("audiência", "autos"):
        itens = por_fonte.get(fonte, [])
        linhas.append(f"## {fonte.capitalize()} — {len(itens)} ocorrência(s)\n")
        for local, t in itens:
            linhas.append(f"- **{local}**: “…{t}…”")
        linhas.append("")
    saida = "\n".join(linhas)
    print(saida)
    if a.saida:
        with open(a.saida, "w", encoding="utf-8") as f:
            f.write(saida)
        print(f"(gravado em {a.saida})")


if __name__ == "__main__":
    main()
