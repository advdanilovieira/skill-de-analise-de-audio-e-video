#!/usr/bin/env python3
"""Inventário técnico e de integridade das mídias da audiência.

Para cada arquivo: formato, duração, faixas, resolução, metadados de criação,
hash SHA-256 e indícios de descontinuidade (faixas com durações diferentes,
silêncio absoluto prolongado e, com --verificar-saltos, saltos de timestamp).

Uso:
  python3 scripts/inventario_midia.py audiencia.mp4 [outro.mp4 | pasta/] --saida inventario.json
  python3 scripts/inventario_midia.py pasta/ --verificar-saltos
"""
import argparse
import hashlib
import os
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import (EXT_VIDEO, exigir, ffprobe_json, fmt_tempo, listar_midias,  # noqa: E402
                    mapa_silencios, salvar_json)


def sha256(caminho, bloco=8 * 1024 * 1024):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        while True:
            b = f.read(bloco)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def saltos_timestamp(caminho, tipo="v", limiar=2.0):
    """Procura saltos > limiar segundos entre pacotes consecutivos da faixa."""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", f"{tipo}:0", "-show_entries", "packet=pts_time",
         "-of", "csv=p=0", caminho], capture_output=True, text=True)
    tempos = []
    for linha in r.stdout.splitlines():
        linha = linha.strip().rstrip(",")
        try:
            tempos.append(float(linha))
        except ValueError:
            pass
    tempos.sort()
    return [(a, b, round(b - a, 2)) for a, b in zip(tempos, tempos[1:]) if b - a > limiar]


def analisar(caminho, verificar_saltos):
    info = {"arquivo": os.path.abspath(caminho), "nome": os.path.basename(caminho),
            "tamanho_bytes": os.path.getsize(caminho)}
    st = os.stat(caminho)
    info["modificado_em"] = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
    try:
        p = ffprobe_json(caminho)
    except Exception as e:  # noqa: BLE001
        info["erro"] = f"não foi possível ler a mídia: {e}"
        return info
    fmt = p.get("format", {})
    dur = float(fmt.get("duration", 0) or 0)
    info.update({
        "formato": fmt.get("format_long_name") or fmt.get("format_name"),
        "duracao_seg": round(dur, 3),
        "duracao": fmt_tempo(dur),
        "taxa_bits": fmt.get("bit_rate"),
        "metadados": {k: v for k, v in (fmt.get("tags") or {}).items()},
        "faixas": [],
        "alertas": [],
    })
    duracoes = []
    for s in p.get("streams", []):
        f = {"indice": s.get("index"), "tipo": s.get("codec_type"), "codec": s.get("codec_name")}
        if s.get("codec_type") == "video":
            f.update({"resolucao": f"{s.get('width')}x{s.get('height')}", "fps": s.get("avg_frame_rate")})
        if s.get("codec_type") == "audio":
            f.update({"canais": s.get("channels"), "amostragem_hz": s.get("sample_rate"),
                      "layout": s.get("channel_layout")})
        if s.get("duration"):
            f["duracao_seg"] = round(float(s["duration"]), 3)
            if s.get("codec_type") in ("audio", "video"):
                duracoes.append((s.get("codec_type"), float(s["duration"])))
        if s.get("tags", {}).get("creation_time"):
            f["criado_em"] = s["tags"]["creation_time"]
        info["faixas"].append(f)

    tipos = {f["tipo"] for f in info["faixas"]}
    info["tem_video"] = "video" in tipos
    info["tem_audio"] = "audio" in tipos
    if not info["tem_audio"]:
        info["alertas"].append("Arquivo sem faixa de áudio: não há o que transcrever.")
    if len(duracoes) >= 2:
        dmin, dmax = min(d for _, d in duracoes), max(d for _, d in duracoes)
        if dmax - dmin > 2:
            info["alertas"].append(
                f"Faixas com durações diferentes ({', '.join(f'{t}: {fmt_tempo(d)}' for t, d in duracoes)}): "
                "possível corte, pausa de gravação ou erro de exportação.")

    if info["tem_audio"]:
        sil = mapa_silencios(caminho, limiar_db=-60, duracao_min=30)
        longos = [(a, b) for a, b in sil]
        if longos:
            info["silencios_absolutos"] = [
                {"inicio": fmt_tempo(a), "fim": fmt_tempo(b if b is not None else dur),
                 "duracao_seg": round((b if b is not None else dur) - a, 1)} for a, b in longos]
            info["alertas"].append(
                f"{len(longos)} trecho(s) de silêncio absoluto >= 30 s (microfone mudo, queda de conexão "
                "ou intervalo). Conferir na mídia.")

    if verificar_saltos:
        for tipo in ("v", "a"):
            if (tipo == "v" and info["tem_video"]) or (tipo == "a" and info["tem_audio"]):
                sal = saltos_timestamp(caminho, tipo)
                if sal:
                    chave = "saltos_video" if tipo == "v" else "saltos_audio"
                    info[chave] = [{"de": fmt_tempo(a), "para": fmt_tempo(b), "lacuna_seg": g} for a, b, g in sal]
                    info["alertas"].append(
                        f"{len(sal)} salto(s) de timestamp na faixa de {'vídeo' if tipo == 'v' else 'áudio'}: "
                        "indício de corte ou perda de pacotes. Conferir.")

    print(f"  calculando SHA-256 de {info['nome']}...", file=sys.stderr)
    info["sha256"] = sha256(caminho)
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entradas", nargs="+", help="arquivos de mídia ou pastas")
    ap.add_argument("--saida", default="inventario.json")
    ap.add_argument("--verificar-saltos", action="store_true",
                    help="varre os pacotes à procura de saltos de timestamp (mais lento)")
    a = ap.parse_args()
    exigir("ffprobe")
    arquivos = listar_midias(a.entradas)
    if not arquivos:
        print("Nenhuma mídia encontrada.", file=sys.stderr)
        sys.exit(1)

    resultado = {"gerado_em": datetime.now().isoformat(timespec="seconds"), "midias": []}
    total = 0.0
    for c in arquivos:
        print(f"Analisando {c}", file=sys.stderr)
        i = analisar(c, a.verificar_saltos)
        resultado["midias"].append(i)
        total += i.get("duracao_seg", 0)
    resultado["duracao_total"] = fmt_tempo(total)
    resultado["duracao_total_seg"] = round(total, 1)
    salvar_json(resultado, a.saida)

    print(f"\n{'Arquivo':45s} {'Duração':>9s}  V A  SHA-256 (início)")
    for i in resultado["midias"]:
        if "erro" in i:
            print(f"{i['nome'][:45]:45s}  ERRO: {i['erro']}")
            continue
        print(f"{i['nome'][:45]:45s} {i['duracao']:>9s}  {'s' if i['tem_video'] else '-'} "
              f"{'s' if i['tem_audio'] else '-'}  {i['sha256'][:16]}")
        for al in i["alertas"]:
            print(f"    ! {al}")
    print(f"\nDuração total: {resultado['duracao_total']} | inventário salvo em {a.saida}")
    if any(os.path.splitext(m['nome'])[1].lower() in EXT_VIDEO for m in resultado["midias"]):
        print("Há vídeo: use scripts/extrair_quadros.py para examinar a imagem.")


if __name__ == "__main__":
    main()
