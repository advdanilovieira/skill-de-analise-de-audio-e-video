# skill-de-analise-de-audio-e-video

Skill **degravacao-audiencias** para Claude: degravação integral e análise jurídica de audiências gravadas em vídeo ou áudio (PJe Mídias, Teams, Zoom, Webex), com identificação de falantes, marcação de tempo, extração de quadros do vídeo, checklist de irregularidades procedimentais e confronto do que foi dito em audiência com os autos.

## Conteúdo

- `degravacao-audiencias/SKILL.md` — fluxo de trabalho completo (etapas 0 a 11)
- `degravacao-audiencias/scripts/` — inventário e hash da mídia, preparação do áudio, transcrição local (faster-whisper), diarização, atribuição de falantes, quadros do vídeo, montagem da degravação (.docx/.md), busca cruzada transcrição × autos, importação de legendas (.vtt/.srt)
- `degravacao-audiencias/references/` — padrão de degravação, checklist de irregularidades (penal, júri, cível, trabalhista), análise de vídeo, confronto com os autos, instalação
- `degravacao-audiencias/assets/` — modelos de glossário, cabeçalho, mapa de falantes e relatório

## Instalação

Gere o pacote e instale-o como skill:

```bash
zip -r degravacao-audiencias.skill degravacao-audiencias
```

Dependências: `ffmpeg` e `pip install faster-whisper python-docx pillow numpy pypdf`. Rode `python3 degravacao-audiencias/scripts/verificar_ambiente.py` para conferir.

A transcrição é feita localmente; o áudio não é enviado a serviços externos.
