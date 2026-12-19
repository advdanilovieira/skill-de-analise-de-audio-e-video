#!/usr/bin/env python3
"""Extrai quadros (imagens) do vídeo da audiência para exame visual.

Modos:
  cenas      um quadro a cada mudança relevante de imagem (troca de janela em destaque etc.)
  intervalo  um quadro a cada N segundos (varredura geral)
  tempos     quadros exatamente nos instantes informados

Uso:
  python3 scripts/extrair_quadros.py video.mp4 --saida quadros/ --modo intervalo --intervalo 60 --mosaico
  python3 scripts/extrair_quadros.py video.mp4 --saida quadros/ --modo cenas --limiar 0.3 --max 120
  python3 scripts/extrair_quadros.py video.mp4 --saida quadros/ --modo tempos --tempos 00:12:31,00:45:02 --janela 2
  python3 scripts/extrair_quadros.py video.mp4 --saida quadros/ --modo intervalo --intervalo 120 --ocr

Cada quadro recebe o tempo no nome (q_01h02m03s.jpg) e carimbado na imagem.
--janela N extrai também quadros N segundos antes e depois de cada tempo pedido.
--mosaico junta os quadros em folhas 3x3 (ou --grade CxL) para exame em lote.
--ocr lê o texto visível (nomes das janelas da videoconferência) com tesseract.
Gera quadros.json com a lista de quadros, tempos e texto de OCR.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _comum import duracao, erro, exigir, fmt_tempo, ler_tempo, salvar_json  # noqa: E402

FONTES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
          "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]


def nome_quadro(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"q_{h:02d}h{m:02d}m{s:06.3f}s".replace(".", "_") + ".jpg"


def extrair_em(video, t, destino, largura):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", video,
           "-frames:v", "1", "-vf", f"scale='min({largura},iw)':-2", "-q:v", "3", destino]
    return subprocess.run(cmd, capture_output=True).returncode == 0 and os.path.isfile(destino)


def tempos_de_cena(video, limiar, maximo):
    cmd = ["ffmpeg", "-hide_banner", "-i", video, "-vf", f"select='gt(scene,{limiar})',showinfo",
           "-vsync", "vfr", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    ts = [float(m.group(1)) for m in re.finditer(r"pts_time:([\d.]+)", r.stderr)]
    ts = [0.0] + ts
    filtrados = []
    for t in ts:
        if not filtrados or t - filtrados[-1] >= 2:
            filtrados.append(t)
    if len(filtrados) > maximo:
        passo = len(filtrados) / maximo
        filtrados = [filtrados[int(i * passo)] for i in range(maximo)]
    return filtrados


def fonte(tam):
    from PIL import ImageFont
    for f in FONTES:
        if os.path.isfile(f):
            return ImageFont.truetype(f, tam)
    return ImageFont.load_default()


def carimbar(caminho, t):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    im = Image.open(caminho).convert("RGB")
    d = ImageDraw.Draw(im)
    tam = max(14, im.width // 40)
    txt = fmt_tempo(t)
    f = fonte(tam)
    x0, y0, x1, y1 = d.textbbox((0, 0), txt, font=f)
    d.rectangle([0, 0, x1 - x0 + 16, y1 - y0 + 12], fill=(0, 0, 0))
    d.text((8, 4), txt, fill=(255, 255, 0), font=f)
    im.save(caminho, quality=88)


def mosaicos(quadros, saida, grade):
    try:
        from PIL import Image
    except ImportError:
        print("AVISO: Pillow não instalado; mosaico não gerado (pip install pillow).", file=sys.stderr)
        return []
    c, l = grade
    porfolha = c * l
    folhas = []
    for n in range(0, len(quadros), porfolha):
        grupo = quadros[n:n + porfolha]
        ims = [Image.open(q["arquivo"]).convert("RGB") for q in grupo]
        w = 640
        hs = [int(im.height * w / im.width) for im in ims]
        h = max(hs)
        folha = Image.new("RGB", (c * w, l * h), (40, 40, 40))
        for k, im in enumerate(ims):
            folha.paste(im.resize((w, int(im.height * w / im.width))), ((k % c) * w, (k // c) * h))
        destino = os.path.join(saida, f"mosaico_{n // porfolha + 1:03d}_{fmt_tempo(grupo[0]['tempo']).replace(':', '')}"
                                      f"-{fmt_tempo(grupo[-1]['tempo']).replace(':', '')}.jpg")
        folha.save(destino, quality=85)
        folhas.append(destino)
    return folhas


def ocr(caminho):
    r = subprocess.run(["tesseract", caminho, "-", "-l", "por+eng", "--psm", "11"], capture_output=True, text=True)
    if r.returncode != 0:
        r = subprocess.run(["tesseract", caminho, "-", "--psm", "11"], capture_output=True, text=True)
    linhas = [l.strip() for l in r.stdout.splitlines() if len(l.strip()) >= 3]
    return linhas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--saida", default="quadros")
    ap.add_argument("--modo", choices=["cenas", "intervalo", "tempos"], default="intervalo")
    ap.add_argument("--intervalo", type=float, default=30)
    ap.add_argument("--tempos", help="lista separada por vírgula (hh:mm:ss)")
    ap.add_argument("--janela", type=float, default=0, help="(tempos) segundos antes/depois a incluir")
    ap.add_argument("--limiar", type=float, default=0.3, help="(cenas) sensibilidade 0-1; menor = mais quadros")
    ap.add_argument("--inicio", help="limita a varredura a partir deste tempo")
    ap.add_argument("--fim", help="limita a varredura até este tempo")
    ap.add_argument("--max", type=int, default=200, help="máximo de quadros")
    ap.add_argument("--largura", type=int, default=1280)
    ap.add_argument("--mosaico", action="store_true")
    ap.add_argument("--grade", default="3x3")
    ap.add_argument("--ocr", action="store_true")
    ap.add_argument("--sem-carimbo", action="store_true")
    a = ap.parse_args()

    exigir("ffmpeg")
    if not os.path.isfile(a.video):
        erro(f"vídeo não encontrado: {a.video}")
    os.makedirs(a.saida, exist_ok=True)
    dur = duracao(a.video)
    ini = ler_tempo(a.inicio) if a.inicio else 0.0
    fim = min(ler_tempo(a.fim), dur) if a.fim else dur

    if a.modo == "intervalo":
        tempos, t = [], ini
        while t < fim and len(tempos) < a.max:
            tempos.append(t)
            t += a.intervalo
    elif a.modo == "tempos":
        if not a.tempos:
            erro("informe --tempos")
        tempos = []
        for x in a.tempos.split(","):
            t = ler_tempo(x)
            if a.janela:
                tempos += [max(0, t - a.janela), t, min(dur - 0.1, t + a.janela)]
            else:
                tempos.append(t)
        tempos = sorted(set(round(t, 3) for t in tempos))
    else:
        print("Detectando mudanças de cena...", file=sys.stderr)
        tempos = [t for t in tempos_de_cena(a.video, a.limiar, a.max * 3) if ini <= t <= fim][:a.max]

    if a.ocr and not shutil.which("tesseract"):
        print("AVISO: tesseract não instalado; OCR ignorado.", file=sys.stderr)
        a.ocr = False

    quadros = []
    for t in tempos:
        if t >= dur:
            continue
        destino = os.path.join(a.saida, nome_quadro(t))
        if not extrair_em(a.video, t, destino, a.largura):
            print(f"AVISO: falha ao extrair quadro em {fmt_tempo(t)}", file=sys.stderr)
            continue
        if not a.sem_carimbo:
            carimbar(destino, t)
        q = {"tempo": round(t, 3), "hhmmss": fmt_tempo(t), "arquivo": os.path.abspath(destino)}
        if a.ocr:
            q["ocr"] = ocr(destino)
        quadros.append(q)
    folhas = []
    if a.mosaico and quadros:
        c, l = (int(v) for v in a.grade.lower().split("x"))
        folhas = mosaicos(quadros, a.saida, (c, l))
    salvar_json({"video": os.path.abspath(a.video), "modo": a.modo, "quadros": quadros, "mosaicos": folhas},
                os.path.join(a.saida, "quadros.json"))
    print(f"OK: {len(quadros)} quadros em {a.saida}" + (f" | {len(folhas)} mosaicos" if folhas else ""))
    if a.ocr:
        nomes = sorted({l for q in quadros for l in q.get("ocr", [])})
        if nomes:
            print("    Texto visível (OCR, amostra): " + " | ".join(nomes[:25]))


if __name__ == "__main__":
    main()
