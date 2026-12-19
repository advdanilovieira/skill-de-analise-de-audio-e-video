# Instalação e solução de problemas

## Dependências

| Item | Função | Instalação |
|---|---|---|
| ffmpeg / ffprobe | leitura de mídia, extração de áudio e quadros | Linux `sudo apt install ffmpeg` · macOS `brew install ffmpeg` · Windows `winget install Gyan.FFmpeg` |
| faster-whisper | transcrição local | `pip install faster-whisper` |
| python-docx | degravação em .docx | `pip install python-docx` |
| pillow, numpy | carimbo/mosaico de quadros; diarização por pausas | `pip install pillow numpy` |
| pyannote.audio (opcional) | diarização automática precisa | `pip install pyannote.audio` + token do Hugging Face |
| tesseract (opcional) | OCR dos nomes nas janelas | `sudo apt install tesseract-ocr tesseract-ocr-por` · `brew install tesseract tesseract-lang` |
| poppler / pypdf | texto dos autos em PDF | `sudo apt install poppler-utils` ou `pip install pypdf` |

Comando único (Python): `pip install faster-whisper python-docx pillow numpy pypdf openpyxl`

## Modelos Whisper

| Modelo | Uso | Velocidade em CPU comum (aprox.) |
|---|---|---|
| `small` | triagem rápida | ~1x a 3x tempo real |
| `medium` | equilíbrio em máquinas sem GPU | ~0,5x a 1x |
| `large-v3` | padrão para degravação a ser juntada | lento em CPU; rápido em GPU |
| `turbo` (large-v3-turbo) | quase a qualidade do large, bem mais rápido | boa opção em CPU forte |

O modelo é baixado do Hugging Face na primeira execução e fica em cache. Em rede que bloqueia `huggingface.co`, baixe o modelo convertido (CTranslate2) em outra máquina e passe a pasta em `--modelo /caminho/para/modelo`.

Como as audiências envolvem dados sigilosos, a transcrição é feita **localmente**: o áudio não é enviado a serviço externo. Não troque por API de transcrição em nuvem sem autorização expressa do usuário.

## Diarização com pyannote

1. Crie conta em huggingface.co e gere um token de leitura.
2. Aceite os termos de uso do modelo de diarização do pyannote na página do modelo.
3. Defina `HF_TOKEN` no ambiente antes de rodar `diarizar.py`.

## Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| Frase repetida dezenas de vezes | alucinação do Whisper em silêncio | o script remove; se persistir, mantenha o VAD ativo e use `--reduzir-ruido` |
| "Obrigado por assistir", "legendas por..." | alucinação típica | o script marca como baixa confiança; apague na revisão |
| Nomes próprios errados | sem glossário | preencha o glossário (Etapa 3) e transcreva de novo |
| Quase nada transcrito | faixa ou canal errado | veja as faixas no `inventario.json`; use `--faixa` ou `--canal` |
| Voz do juiz alta e da testemunha baixa | ganhos diferentes por participante | normalização já ajuda; experimente `--reduzir-ruido` e `large-v3` |
| Muito lento | CPU, modelo grande | `--modelo medium` ou `turbo`; processe por depoente com `--inicio/--fim` |
| Erro de memória na GPU | modelo grande demais | `--precisao int8_float16` ou `--dispositivo cpu` |
| Arquivo do PJe Mídias não abre | contêiner incomum | `ffmpeg -i entrada -c copy saida.mp4` para reempacotar; se falhar, reencode |
