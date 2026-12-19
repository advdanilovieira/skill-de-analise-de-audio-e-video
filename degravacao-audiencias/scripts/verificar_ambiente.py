#!/usr/bin/env python3
"""Verifica as dependências da skill e indica como instalar o que falta.

Uso: python3 scripts/verificar_ambiente.py [--testar-modelo small]
"""
import argparse
import importlib.util
import os
import platform
import shutil
import subprocess

SO = platform.system()

INSTRUCOES = {
    "ffmpeg": {
        "Linux": "sudo apt install ffmpeg",
        "Darwin": "brew install ffmpeg",
        "Windows": "winget install Gyan.FFmpeg  (ou baixe em ffmpeg.org e inclua no PATH)",
    },
    "tesseract": {
        "Linux": "sudo apt install tesseract-ocr tesseract-ocr-por",
        "Darwin": "brew install tesseract tesseract-lang",
        "Windows": "winget install UB-Mannheim.TesseractOCR",
    },
    "pdftotext": {
        "Linux": "sudo apt install poppler-utils",
        "Darwin": "brew install poppler",
        "Windows": "pip install pypdf  (alternativa usada automaticamente)",
    },
}

MODULOS = [
    ("faster_whisper", "pip install faster-whisper", True, "transcrição (essencial)"),
    ("docx", "pip install python-docx", False, "saída da degravação em .docx"),
    ("pyannote.audio", "pip install pyannote.audio  (+ token HF_TOKEN e aceite dos termos do modelo)", False, "diarização automática de falantes"),
    ("pypdf", "pip install pypdf", False, "busca em autos PDF sem pdftotext"),
    ("openpyxl", "pip install openpyxl", False, "matriz de confronto em .xlsx"),
    ("PIL", "pip install pillow", False, "mosaicos de quadros com legenda"),
]


def tem_modulo(nome):
    try:
        return importlib.util.find_spec(nome) is not None
    except (ModuleNotFoundError, ValueError):
        return False


def gpu():
    if shutil.which("nvidia-smi"):
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--testar-modelo", metavar="NOME", help="tenta carregar o modelo Whisper (baixa se necessário)")
    a = ap.parse_args()

    print(f"Sistema: {SO} {platform.release()} | Python {platform.python_version()}")
    g = gpu()
    print(f"GPU NVIDIA: {g or 'não detectada (transcrição em CPU: use modelo medium ou small se ficar lento)'}")
    print()
    falta_essencial = False
    for b in ("ffmpeg", "ffprobe", "tesseract", "pdftotext"):
        ok = shutil.which(b)
        essencial = b in ("ffmpeg", "ffprobe")
        marca = "OK " if ok else ("FALTA" if essencial else "opc.")
        dica = "" if ok else "  -> " + INSTRUCOES.get(b if b != "ffprobe" else "ffmpeg", {}).get(SO, "")
        print(f"[{marca}] {b}{dica}")
        falta_essencial |= essencial and not ok
    for mod, cmd, essencial, uso in MODULOS:
        ok = tem_modulo(mod)
        marca = "OK " if ok else ("FALTA" if essencial else "opc.")
        print(f"[{marca}] {mod:16s} {uso}" + ("" if ok else f"  -> {cmd}"))
        falta_essencial |= essencial and not ok
    print()
    print(f"HF_TOKEN definido: {'sim' if os.environ.get('HF_TOKEN') else 'não (necessário só para pyannote)'}")

    if a.testar_modelo:
        print(f"\nCarregando modelo Whisper '{a.testar_modelo}'...")
        try:
            from faster_whisper import WhisperModel
            WhisperModel(a.testar_modelo, device="auto", compute_type="auto")
            print("Modelo carregado com sucesso.")
        except Exception as e:  # noqa: BLE001
            print(f"Falha ao carregar o modelo: {e}")
            print("Se a rede bloqueia huggingface.co, baixe o modelo em outra máquina e use --modelo <pasta_local>.")
            falta_essencial = True

    print("\nResultado:", "ambiente pronto para a degravação." if not falta_essencial
          else "instale os itens marcados FALTA antes de prosseguir.")


if __name__ == "__main__":
    main()
