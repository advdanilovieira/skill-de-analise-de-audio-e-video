"""Funções utilitárias compartilhadas pelos scripts da skill degravacao-audiencias."""
import json
import os
import re
import shutil
import subprocess
import sys

EXT_VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".wmv", ".flv", ".m4v", ".3gp", ".ts", ".mpg", ".mpeg"}
EXT_AUDIO = {".mp3", ".m4a", ".wav", ".ogg", ".opus", ".flac", ".aac", ".wma", ".amr"}
EXT_MIDIA = EXT_VIDEO | EXT_AUDIO


def erro(msg, codigo=1):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(codigo)


def exigir(binario):
    if not shutil.which(binario):
        erro(f"'{binario}' não encontrado. Rode scripts/verificar_ambiente.py para instruções de instalação.")


def fmt_tempo(seg, ms=False):
    """Segundos -> 'hh:mm:ss' (ou 'hh:mm:ss.mmm')."""
    if seg is None:
        return "--:--:--"
    seg = max(0.0, float(seg))
    h = int(seg // 3600)
    m = int((seg % 3600) // 60)
    s = seg % 60
    if ms:
        return f"{h:02d}:{m:02d}:{s:06.3f}"
    return f"{h:02d}:{m:02d}:{int(s):02d}"


def fmt_srt(seg):
    seg = max(0.0, float(seg))
    h = int(seg // 3600)
    m = int((seg % 3600) // 60)
    s = int(seg % 60)
    mili = int(round((seg - int(seg)) * 1000))
    if mili == 1000:
        s, mili = s + 1, 0
    return f"{h:02d}:{m:02d}:{s:02d},{mili:03d}"


def ler_tempo(txt):
    """'1:02:03', '62:03', '3723', '00:01:02,500' ou '1h02m03s' -> segundos."""
    txt = str(txt).strip().replace(",", ".")
    m = re.fullmatch(r"(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+(?:\.\d+)?)s)?", txt)
    if m and any(m.groups()) and not re.fullmatch(r"\d+(\.\d+)?", txt):
        h, mi, s = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)
    partes = txt.split(":")
    try:
        partes = [float(p) for p in partes]
    except ValueError:
        erro(f"tempo inválido: {txt!r}")
    total = 0.0
    for p in partes:
        total = total * 60 + p
    return total


def ffprobe_json(caminho):
    exigir("ffprobe")
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(caminho)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "ffprobe falhou")
    return json.loads(r.stdout)


def duracao(caminho):
    try:
        return float(ffprobe_json(caminho)["format"].get("duration", 0) or 0)
    except Exception:
        return 0.0


def listar_midias(entradas):
    arquivos = []
    for e in entradas:
        if os.path.isdir(e):
            for raiz, _, nomes in os.walk(e):
                for n in nomes:
                    if os.path.splitext(n)[1].lower() in EXT_MIDIA:
                        arquivos.append(os.path.join(raiz, n))
        elif os.path.isfile(e):
            arquivos.append(e)
        else:
            print(f"AVISO: não encontrado: {e}", file=sys.stderr)
    return sorted(arquivos, key=lambda p: natural_key(os.path.basename(p)))


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def salvar_json(obj, caminho):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def mapa_silencios(caminho, limiar_db=-40, duracao_min=2.0, inicio=None, fim=None):
    """Retorna lista de (inicio, fim) de silêncios via ffmpeg silencedetect."""
    exigir("ffmpeg")
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    if inicio is not None:
        cmd += ["-ss", str(inicio)]
    if fim is not None:
        cmd += ["-to", str(fim)]
    cmd += ["-i", str(caminho), "-vn", "-af", f"silencedetect=noise={limiar_db}dB:d={duracao_min}", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    silencios, ini = [], None
    for linha in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", linha)
        if m:
            ini = float(m.group(1))
        m = re.search(r"silence_end: ([\d.]+)", linha)
        if m and ini is not None:
            silencios.append((max(0.0, ini), float(m.group(1))))
            ini = None
    if ini is not None:
        silencios.append((ini, None))
    return silencios
