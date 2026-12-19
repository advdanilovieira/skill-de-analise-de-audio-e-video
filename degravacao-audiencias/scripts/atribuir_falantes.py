#!/usr/bin/env python3
"""Funde transcrição + diarização + mapa de falantes, gerando os turnos de fala rotulados.

Uso típico em duas passadas:
  1) Ver amostras de cada rótulo para identificar quem é quem:
     python3 scripts/atribuir_falantes.py transcricao.json --diarizacao diarizacao.json --amostras
  2) Com falantes.json preenchido, gerar o arquivo final:
     python3 scripts/atribuir_falantes.py transcricao.json --diarizacao diarizacao.json \
         --mapa falantes.json --saida transcricao_falantes.json

Formato de falantes.json (todas as chaves são opcionais):
{
  "rotulos":   {"FALANTE_00": "JUIZ(A)", "FALANTE_01": "TESTEMUNHA (João da Silva)"},
  "ajustes":   [{"inicio": "00:41:10", "fim": "00:43:02", "falante": "DEFESA (Dr. Fulano)"}],
  "segmentos": {"152": "PROMOTOR(A)", "0-14": "JUIZ(A)"}   (aceita intervalos "a-b")
}
Prioridade: "segmentos" > "ajustes" > "rotulos" (diarização) > falante da legenda importada.
Sem diarização, é possível rotular só com "ajustes" e "segmentos".
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import erro, fmt_tempo, ler_json, ler_tempo, salvar_json  # noqa: E402

NI = "NÃO IDENTIFICADO"


def sobreposicao(a1, b1, a2, b2):
    return max(0.0, min(b1, b2) - max(a1, a2))


def falante_por_intervalo(i, f, turnos):
    melhor, lab = 0.0, None
    acum = {}
    for t in turnos:
        if t["fim"] < i:
            continue
        if t["inicio"] > f:
            break
        acum[t["falante"]] = acum.get(t["falante"], 0) + sobreposicao(i, f, t["inicio"], t["fim"])
    for k, v in acum.items():
        if v > melhor:
            melhor, lab = v, k
    return lab


def dividir_por_palavras(seg, turnos):
    """Divide o segmento quando a diarização indica troca de falante no meio dele."""
    pal = seg.get("palavras") or []
    if not pal or not turnos:
        return [dict(seg, rotulo=falante_por_intervalo(seg["inicio"], seg["fim"], turnos) if turnos else None)]
    rot = [falante_por_intervalo(w["i"], w["f"], turnos) for w in pal]
    # preenche palavras sem rótulo com o vizinho
    for k in range(len(rot)):
        if rot[k] is None:
            rot[k] = rot[k - 1] if k else next((r for r in rot if r), None)
    blocos, atual = [], [0]
    for k in range(1, len(pal)):
        if rot[k] != rot[atual[-1]]:
            blocos.append(atual)
            atual = [k]
        else:
            atual.append(k)
    blocos.append(atual)
    # blocos de 1-2 palavras são absorvidos pelo anterior (ruído da diarização)
    fundidos = []
    for b in blocos:
        if fundidos and len(b) <= 2:
            fundidos[-1] += b
        else:
            fundidos.append(b)
    if len(fundidos) > 1 and len(fundidos[0]) <= 2:
        fundidos[1] = fundidos[0] + fundidos[1]
        fundidos.pop(0)
    partes = []
    for n, b in enumerate(fundidos):
        ws = [pal[k] for k in b]
        partes.append(dict(seg, id=f"{seg['id']}" if len(fundidos) == 1 else f"{seg['id']}.{n}",
                           inicio=ws[0]["i"], fim=ws[-1]["f"], texto="".join(w["w"] for w in ws).strip(),
                           palavras=ws, rotulo=max(set(rot[k] for k in b), key=[rot[k] for k in b].count)))
    return partes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("transcricao")
    ap.add_argument("--diarizacao")
    ap.add_argument("--mapa", help="falantes.json")
    ap.add_argument("--saida", default="transcricao_falantes.json")
    ap.add_argument("--amostras", action="store_true", help="mostra falas de exemplo de cada rótulo e encerra")
    ap.add_argument("--n-amostras", type=int, default=4)
    a = ap.parse_args()

    tr = ler_json(a.transcricao)
    turnos = sorted(ler_json(a.diarizacao)["turnos"], key=lambda t: t["inicio"]) if a.diarizacao else []
    mapa = ler_json(a.mapa) if a.mapa else {}
    rotulos = mapa.get("rotulos", {})
    ajustes = [(ler_tempo(x["inicio"]), ler_tempo(x["fim"]), x["falante"]) for x in mapa.get("ajustes", [])]
    por_seg = {}
    for k, v in mapa.get("segmentos", {}).items():
        k = str(k).strip()
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", k)
        if m:
            for n in range(int(m.group(1)), int(m.group(2)) + 1):
                por_seg[str(n)] = v
        else:
            por_seg[k] = v

    partes = []
    for s in tr["segmentos"]:
        partes += dividir_por_palavras(s, turnos) if turnos else [dict(s, rotulo=None)]

    if a.amostras:
        grupos = {}
        for p in partes:
            chave = p.get("rotulo") or (f"[legenda] {p['falante']}" if p.get("falante") else NI)
            grupos.setdefault(chave, []).append(p)
        for k in sorted(grupos):
            ps = grupos[k]
            tempo = sum(p["fim"] - p["inicio"] for p in ps)
            print(f"\n=== {k} — {len(ps)} trechos, {fmt_tempo(tempo)} de fala ===")
            longos = sorted(ps, key=lambda p: -(p["fim"] - p["inicio"]))[:a.n_amostras]
            for p in sorted(longos, key=lambda p: p["inicio"]):
                print(f"  [{fmt_tempo(p['inicio'])}] {p['texto'][:220]}")
        print("\nPreencha falantes.json com base nestas amostras, no contexto do rito e nos quadros do vídeo.")
        return

    sem_rotulo_mapeado = set()
    for p in partes:
        f = None
        if str(p["id"]) in por_seg:
            f = por_seg[str(p["id"])]
        if not f:
            for ai, af, fal in ajustes:
                if sobreposicao(p["inicio"], p["fim"], ai, af) >= 0.5 * max(p["fim"] - p["inicio"], 0.01):
                    f = fal
        if not f and p.get("rotulo"):
            f = rotulos.get(p["rotulo"])
            if not f:
                sem_rotulo_mapeado.add(p["rotulo"])
                f = p["rotulo"]
        if not f and p.get("falante"):
            f = p["falante"]
        p["falante"] = f or NI

    turnos_fala = []
    for p in partes:
        if (turnos_fala and turnos_fala[-1]["falante"] == p["falante"]
                and p["inicio"] - turnos_fala[-1]["fim"] < 8):
            t = turnos_fala[-1]
            t["fim"] = p["fim"]
            t["texto"] += " " + p["texto"]
            t["segmentos"].append(p["id"])
            t["baixa_confianca"] |= p.get("baixa_confianca", False)
        else:
            turnos_fala.append({"inicio": p["inicio"], "fim": p["fim"], "falante": p["falante"], "texto": p["texto"],
                                "segmentos": [p["id"]], "baixa_confianca": p.get("baixa_confianca", False)})

    for p in partes:
        p.pop("rotulo", None)
    out = {"meta": dict(tr.get("meta", {}), diarizacao=a.diarizacao, mapa=a.mapa),
           "segmentos": partes, "turnos": turnos_fala, "lacunas": tr.get("lacunas", []),
           "removidos": tr.get("removidos", [])}
    salvar_json(out, a.saida)
    contagem = {}
    for t in turnos_fala:
        contagem[t["falante"]] = contagem.get(t["falante"], 0) + 1
    print(f"OK: {a.saida} | {len(turnos_fala)} turnos")
    for k, v in sorted(contagem.items(), key=lambda kv: -kv[1]):
        print(f"    {k}: {v} turnos")
    if sem_rotulo_mapeado:
        print("    ! Rótulos da diarização sem correspondência em falantes.json: " + ", ".join(sorted(sem_rotulo_mapeado)))
    if NI in contagem:
        print(f"    ! {contagem[NI]} turnos sem falante identificado.")


if __name__ == "__main__":
    main()
