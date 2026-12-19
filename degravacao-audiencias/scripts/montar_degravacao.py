#!/usr/bin/env python3
"""Monta o documento de degravação (.docx e/ou .md) a partir das transcrições rotuladas.

Uso:
  python3 scripts/montar_degravacao.py transcricao_falantes.json --dados cabecalho.json --saida degravacao.docx
  python3 scripts/montar_degravacao.py arq1_falantes.json arq2_falantes.json --dados cabecalho.json \
      --inventario inventario.json --saida degravacao --formato ambos

Vários arquivos de entrada = várias mídias da mesma audiência (uma seção por mídia,
tempos relativos a cada arquivo). O cabeçalho segue assets/cabecalho-exemplo.json.
"""
import argparse
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_tempo, ler_json  # noqa: E402

LEGENDA = [
    ("[hh:mm:ss]", "tempo da mídia em que a fala começa"),
    ("[inaudível hh:mm:ss–hh:mm:ss]", "trecho com fala não compreensível na gravação"),
    ("[baixa confiança]", "trecho transcrito com incerteza; conferir na mídia original"),
    ("[sobreposição de vozes]", "dois ou mais participantes falando ao mesmo tempo"),
    ("[falha de conexão]", "interrupção ou degradação do áudio/vídeo por problema técnico"),
    ("[pausa]", "silêncio relevante do depoente antes ou durante a resposta"),
    ("[provavelmente] RÓTULO", "identificação do falante inferida, não confirmada"),
    ("(...)", "fala interrompida ou truncada pelo próprio falante"),
]


def eventos(tr, granularidade):
    itens = []
    fonte = tr.get("turnos") if granularidade == "turno" and tr.get("turnos") else None
    if fonte is None:
        fonte = [dict(s, falante=s.get("falante") or "NÃO IDENTIFICADO") for s in tr["segmentos"]]
    for t in fonte:
        itens.append(("fala", t["inicio"], t))
    for l in tr.get("lacunas", []):
        itens.append(("lacuna", l["inicio"], l))
    return sorted(itens, key=lambda x: x[1])


def conferencias(tr):
    out = []
    for s in tr["segmentos"]:
        if s.get("baixa_confianca"):
            out.append((s["inicio"], s.get("falante", ""), s["texto"], "; ".join(s.get("motivos", []))))
    for l in tr.get("lacunas", []):
        out.append((l["inicio"], "", f"[inaudível até {fmt_tempo(l['fim'])}]", l.get("obs", "")))
    return sorted(out)


def participantes_detectados(trs):
    vistos = []
    for tr in trs:
        for t in tr.get("turnos") or tr["segmentos"]:
            f = t.get("falante")
            if f and f not in vistos:
                vistos.append(f)
    return vistos


def gerar_md(trs, nomes, dados, gran, destino):
    L = []
    L.append(f"# {dados.get('titulo', 'TERMO DE DEGRAVAÇÃO DE AUDIÊNCIA')}\n")
    for rot, chave in [("Processo", "processo"), ("Juízo", "juizo"), ("Classe", "classe"), ("Ato", "ato"),
                       ("Data", "data"), ("Horário", "horario"), ("Modalidade", "modalidade"), ("Plataforma", "plataforma")]:
        if dados.get(chave):
            L.append(f"**{rot}:** {dados[chave]}  ")
    for parte in dados.get("partes", []):
        L.append(f"**{parte.get('polo', 'Parte')}:** {parte.get('nome', '')}  ")
    L.append("")
    parts = dados.get("participantes") or [{"papel": p, "nome": ""} for p in participantes_detectados(trs)]
    L.append("## Participantes\n\n| Papel | Nome |\n|---|---|")
    L += [f"| {p.get('papel', '')} | {p.get('nome', '')} |" for p in parts]
    L.append("\n## Mídias degravadas\n\n| Arquivo | Duração | SHA-256 |\n|---|---|---|")
    L += [f"| {m.get('arquivo', '')} | {m.get('duracao', '')} | `{m.get('sha256', '')}` |" for m in dados.get("midias", [])]
    L.append("\n## Legenda\n")
    L += [f"- `{a}` — {b}" for a, b in LEGENDA]
    for n, (tr, nome) in enumerate(zip(trs, nomes), 1):
        L.append(f"\n## {'Mídia ' + str(n) + ' — ' if len(trs) > 1 else 'Degravação — '}{nome}\n")
        for tipo, _, e in eventos(tr, gran):
            if tipo == "lacuna":
                L.append(f"*[inaudível {fmt_tempo(e['inicio'])}–{fmt_tempo(e['fim'])}]*\n")
            else:
                marca = " **[baixa confiança]**" if e.get("baixa_confianca") else ""
                L.append(f"**[{fmt_tempo(e['inicio'])}] {e['falante']}:** {e['texto']}{marca}\n")
    conf = [(nome, c) for tr, nome in zip(trs, nomes) for c in conferencias(tr)]
    L.append("\n## Trechos para conferência na mídia original\n")
    if conf:
        L.append("| Mídia | Tempo | Falante | Trecho | Motivo |\n|---|---|---|---|---|")
        L += [f"| {nm} | {fmt_tempo(t)} | {f} | {txt[:120]} | {mot} |" for nm, (t, f, txt, mot) in conf]
    else:
        L.append("Nenhum trecho sinalizado.")
    L.append("\n## Nota de metodologia\n\n" + nota_metodologia(trs, dados))
    with open(destino, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def nota_metodologia(trs, dados):
    modelos = sorted({str(tr.get("meta", {}).get("modelo", "")) for tr in trs})
    tipo = dados.get("tipo", "literal")
    txt = (f"Degravação {'literal' if tipo == 'literal' else 'em versão limpa (vícios de linguagem e repetições suprimidos, sem alteração de sentido)'}, "
           f"elaborada a partir da(s) mídia(s) identificada(s) acima pelo hash SHA-256. Transcrição inicial por "
           f"reconhecimento automático de fala ({', '.join(modelos)}), revisada pelo responsável, com identificação "
           f"dos falantes pelo contexto do ato e pelas imagens da gravação. Os tempos indicados referem-se à mídia "
           f"original e permitem a conferência de cada trecho. Trechos de baixa confiança e inaudíveis estão listados acima.")
    if dados.get("elaborado_por"):
        txt += f"\n\nElaborado por: {dados['elaborado_por']}. Data: {dados.get('data_elaboracao', date.today().strftime('%d/%m/%Y'))}."
    if dados.get("observacoes"):
        txt += f"\n\nObservações: {dados['observacoes']}"
    return txt


def gerar_docx(trs, nomes, dados, gran, destino):
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
        from docx.shared import Pt, RGBColor
    except ImportError:
        erro("python-docx não instalado (pip install python-docx). Use --formato md.")
    doc = Document()
    est = doc.styles["Normal"]
    est.font.name = dados.get("fonte", "Times New Roman")
    est.font.size = Pt(dados.get("tamanho_fonte", 12))
    est.paragraph_format.space_after = Pt(4)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(dados.get("titulo", "TERMO DE DEGRAVAÇÃO DE AUDIÊNCIA"))
    r.bold = True
    r.font.size = Pt(14)

    for rot, chave in [("Processo", "processo"), ("Juízo", "juizo"), ("Classe", "classe"), ("Ato", "ato"),
                       ("Data", "data"), ("Horário", "horario"), ("Modalidade", "modalidade"), ("Plataforma", "plataforma")]:
        if dados.get(chave):
            p = doc.add_paragraph()
            p.add_run(f"{rot}: ").bold = True
            p.add_run(str(dados[chave]))
            p.paragraph_format.space_after = Pt(0)
    for parte in dados.get("partes", []):
        p = doc.add_paragraph()
        p.add_run(f"{parte.get('polo', 'Parte')}: ").bold = True
        p.add_run(parte.get("nome", ""))
        p.paragraph_format.space_after = Pt(0)

    def tabela(titulo, cab, linhas, nova_pagina=False):
        tp = doc.add_paragraph()
        tp.paragraph_format.page_break_before = nova_pagina
        tp.add_run(titulo).bold = True
        tb = doc.add_table(rows=1, cols=len(cab))
        tb.style = "Table Grid"
        for i, c in enumerate(cab):
            tb.rows[0].cells[i].text = c
            for rr in tb.rows[0].cells[i].paragraphs[0].runs:
                rr.bold = True
        for ln in linhas:
            cells = tb.add_row().cells
            for i, v in enumerate(ln):
                cells[i].text = str(v)
                for pp in cells[i].paragraphs:
                    for rr in pp.runs:
                        rr.font.size = Pt(9 if len(cab) > 3 else 10)

    doc.add_paragraph()
    parts = dados.get("participantes") or [{"papel": p, "nome": ""} for p in participantes_detectados(trs)]
    tabela("Participantes", ["Papel", "Nome"], [(p.get("papel", ""), p.get("nome", "")) for p in parts])
    if dados.get("midias"):
        doc.add_paragraph()
        tabela("Mídias degravadas", ["Arquivo", "Duração", "SHA-256"],
               [(m.get("arquivo", ""), m.get("duracao", ""), m.get("sha256", "")) for m in dados["midias"]])
    doc.add_paragraph()
    doc.add_paragraph().add_run("Legenda").bold = True
    for a, b in LEGENDA:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(a).bold = True
        p.add_run(f" — {b}")

    for n, (tr, nome) in enumerate(zip(trs, nomes), 1):
        h = doc.add_paragraph()
        h.paragraph_format.page_break_before = True
        h.add_run(f"{'MÍDIA ' + str(n) + ' — ' if len(trs) > 1 else 'DEGRAVAÇÃO — '}{nome}").bold = True
        for tipo, _, e in eventos(tr, gran):
            p = doc.add_paragraph()
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if tipo == "lacuna":
                rr = p.add_run(f"[{fmt_tempo(e['inicio'])}] [inaudível {fmt_tempo(e['inicio'])}–{fmt_tempo(e['fim'])}]")
                rr.italic = True
                rr.font.color.rgb = RGBColor(0x80, 0x80, 0x80)
                continue
            rt = p.add_run(f"[{fmt_tempo(e['inicio'])}] ")
            rt.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            rf = p.add_run(f"{e['falante']}: ")
            rf.bold = True
            rx = p.add_run(e["texto"])
            if e.get("baixa_confianca"):
                rx.font.highlight_color = WD_COLOR_INDEX.YELLOW
                rm = p.add_run(" [baixa confiança]")
                rm.italic = True

    conf = [(nome, c) for tr, nome in zip(trs, nomes) for c in conferencias(tr)]
    if conf:
        tabela("Trechos para conferência na mídia original", ["Mídia", "Tempo", "Falante", "Trecho", "Motivo"],
               [(nm, fmt_tempo(t), f, txt[:160], mot) for nm, (t, f, txt, mot) in conf], nova_pagina=True)
    else:
        sp = doc.add_paragraph("Trechos para conferência: nenhum sinalizado.")
        sp.paragraph_format.page_break_before = True
    doc.add_paragraph()
    doc.add_paragraph().add_run("Nota de metodologia").bold = True
    for par in nota_metodologia(trs, dados).split("\n\n"):
        p = doc.add_paragraph(par)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    doc.save(destino)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcricoes", nargs="+")
    ap.add_argument("--dados", help="cabecalho.json")
    ap.add_argument("--inventario", help="inventario.json (preenche a tabela de mídias se o cabeçalho não tiver)")
    ap.add_argument("--saida", default="degravacao")
    ap.add_argument("--formato", choices=["docx", "md", "ambos"], default="docx")
    ap.add_argument("--granularidade", choices=["turno", "segmento"], default="turno")
    a = ap.parse_args()

    trs = [ler_json(t) for t in a.transcricoes]
    dados = ler_json(a.dados) if a.dados else {}
    if not dados.get("midias") and a.inventario:
        inv = ler_json(a.inventario)
        dados["midias"] = [{"arquivo": m["nome"], "duracao": m.get("duracao", ""), "sha256": m.get("sha256", "")}
                           for m in inv.get("midias", [])]
    nomes = []
    for tr, cam in zip(trs, a.transcricoes):
        origem = tr.get("meta", {}).get("origem") or cam
        nomes.append(os.path.basename(origem))

    base = a.saida[:-5] if a.saida.endswith(".docx") else (a.saida[:-3] if a.saida.endswith(".md") else a.saida)
    os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)
    feitos = []
    if a.formato in ("docx", "ambos"):
        gerar_docx(trs, nomes, dados, a.granularidade, base + ".docx")
        feitos.append(base + ".docx")
    if a.formato in ("md", "ambos"):
        gerar_md(trs, nomes, dados, a.granularidade, base + ".md")
        feitos.append(base + ".md")
    n_conf = sum(len(conferencias(tr)) for tr in trs)
    print("OK: " + " | ".join(feitos) + f"\n    {n_conf} trecho(s) listados para conferência humana.")


if __name__ == "__main__":
    main()
