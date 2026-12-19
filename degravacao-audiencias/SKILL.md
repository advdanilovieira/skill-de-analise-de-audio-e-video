---
name: degravacao-audiencias
description: Degravação integral e análise jurídica de audiências gravadas em vídeo ou áudio (audiências virtuais, telepresenciais ou presenciais registradas no PJe Mídias, Teams, Zoom, Webex, gravações em MP4/MKV/WEBM/MP3/M4A/WAV/OGG/OPUS), com identificação de falantes, marcação de tempo, extração de quadros do vídeo, verificação de irregularidades procedimentais e confronto do que foi dito em audiência com o que consta nos autos (inquérito, depoimentos anteriores, laudos, petições). Use esta skill SEMPRE que o usuário enviar ou mencionar arquivo de vídeo ou áudio de audiência, depoimento, interrogatório, oitiva, sessão de julgamento, plenário do júri, audiência de custódia ou de instrução, ou pedir para "degravar", "transcrever a audiência", "ver o que a testemunha disse", "achar contradições entre a audiência e o inquérito", "conferir a mídia", "assistir a gravação" ou "usar o vídeo nas alegações finais/apelação/memoriais".
---

# Degravação e análise de audiências

Esta skill transforma a gravação de uma audiência em três produtos, nesta ordem:

1. **Degravação integral**, fiel, com marcação de tempo e identificação de cada falante;
2. **Relatório de análise da audiência**, com irregularidades procedimentais e os trechos úteis e prejudiciais à tese do cliente;
3. **Matriz de confronto com os autos**, que cruza o que foi dito em juízo com o que consta no processo (depoimentos na polícia, termos anteriores, laudos, documentos).

Os três produtos servem de base para a peça seguinte (alegações finais, memoriais, apelação, habeas corpus, embargos), que é redigida pelas skills de peça do escritório.

## Limite técnico que precisa ficar claro

Claude não ouve o áudio diretamente. A escuta é feita por um modelo de reconhecimento de fala (Whisper, executado localmente pelos scripts desta skill). Claude lê o resultado, avalia a confiança de cada trecho e examina **quadros extraídos do vídeo** como imagens. Daí decorrem três regras:

- Toda transcrição automática é um **rascunho técnico** até ser revisada nos trechos sinalizados. Trechos de baixa confiança vão marcados no texto e listados no relatório para conferência humana na mídia original.
- Nada que esteja no relatório pode ser atribuído a um depoente sem a **marcação de tempo** correspondente, para que o advogado confira em segundos.
- Observações sobre o vídeo limitam-se ao que é **objetivamente visível** em quadros concretos (ver `references/analise-video.md`). Não se fazem inferências sobre mentira, nervosismo ou credibilidade a partir de expressão facial.

## Integração com as demais skills do escritório

| Situação | Skill a acionar em conjunto |
|---|---|
| Há autos anexados (PDF do processo, inquérito) | `analise-estrategica-de-autos` (leitura e mapeamento de fragilidades; dupla blindagem de depoimentos policiais) |
| O resultado vai virar peça | `escrita-juridica-avancada` + `pecas-criminais-visuallaw` (criminal) ou `modelos-peticao-timbrados` (qualquer .docx protocolável) |
| A peça cita julgados | `verificacao-jurisprudencial` (obrigatória; esta skill não fornece jurisprudência) |

Esta skill **não cita jurisprudência**. Os dispositivos legais indicados em `references/checklist-irregularidades.md` são de texto legal conhecido, mas a redação vigente deve ser conferida antes do protocolo.

## Fluxo de trabalho

Siga as etapas em ordem. Os scripts ficam em `scripts/` (caminho relativo a esta skill). Crie uma pasta de trabalho por audiência, por exemplo `trabalho/<numero-do-processo>/`, e grave ali todos os intermediários.

### Etapa 0 — Dependências

Rode `python3 scripts/verificar_ambiente.py`. Ele informa o que está instalado e o que falta, com o comando de instalação. O mínimo é `ffmpeg` + `faster-whisper`. Opcionais: `pyannote.audio` (separação automática de falantes, exige token do Hugging Face), `tesseract` (leitura dos nomes nas janelas da videoconferência), `python-docx` (saída em Word). Detalhes em `references/instalacao.md`.

Se o modelo de fala não puder ser baixado (rede bloqueada), diga isso ao usuário com clareza e ofereça as alternativas da seção "Sem transcrição automática" ao final. Nunca simule ou invente uma transcrição.

### Etapa 1 — Inventário e integridade da mídia

```bash
python3 scripts/inventario_midia.py <arquivos ou pasta> --saida trabalho/X/inventario.json
```

Registra, para cada arquivo: formato, duração, faixas de áudio e vídeo, resolução, data de criação embutida e **hash SHA-256**. O hash documenta que a análise foi feita sobre o arquivo exato fornecido pelo juízo (útil se houver questionamento de integridade da mídia ou de cortes). O script também aponta **descontinuidades** (saltos de timestamp, faixas de duração diferente, trechos de silêncio absoluto longos), que podem indicar cortes, quedas de conexão ou gravação pausada.

Quando a audiência vier fragmentada em vários arquivos (comum no PJe Mídias: um arquivo por depoente), o inventário ordena os arquivos e a degravação mantém a separação por arquivo, com tempo relativo a cada um.

### Etapa 2 — Preparação do áudio

```bash
python3 scripts/preparar_audio.py <arquivo> --saida trabalho/X/audio/ [--reduzir-ruido] [--canal esquerdo|direito|mix]
```

Extrai o áudio em WAV 16 kHz mono, normaliza o volume (EBU R128) e, opcionalmente, reduz ruído. Gera também o mapa de silêncios. Use `--reduzir-ruido` apenas quando a primeira transcrição sair ruim: a filtragem pode piorar vozes já limpas.

### Etapa 3 — Glossário do caso (antes de transcrever)

Monte um arquivo de texto curto com os **nomes próprios e termos do caso**, extraídos da denúncia, da petição inicial ou da ata: nomes de réus, vítimas, testemunhas, policiais, magistrado, promotor, advogados, ruas, bairros, apelidos, nomes de drogas, marcas de veículo, termos técnicos. O Whisper usa esse texto como contexto e erra muito menos nomes. Exemplo em `assets/glossario-exemplo.txt`.

### Etapa 4 — Transcrição

```bash
python3 scripts/transcrever.py trabalho/X/audio/<arquivo>.wav --glossario trabalho/X/glossario.txt --saida trabalho/X/transcricao/ [--modelo large-v3] [--dispositivo auto]
```

Gera `.json` (segmentos e palavras com tempo e confiança), `.srt` e `.txt`. Modelo padrão: `large-v3` (melhor para português jurídico). Em máquina sem GPU, `medium` é o equilíbrio razoável; `small` só para triagem rápida. O script marca automaticamente:

- `[baixa confiança]` — segmento com probabilidade média baixa ou alta taxa de compressão (sinal de alucinação do modelo);
- `[baixa confiança]` também quando o texto é formado quase só por termos do glossário: em trechos de silêncio, sobretudo no início do arquivo, o modelo tende a "recitar" a lista de nomes. Apague esses trechos e substitua por lacuna;
- `[inaudível hh:mm:ss]` — trecho com voz detectada e sem texto reconhecível;
- repetições anômalas (o Whisper às vezes repete a mesma frase em loop no silêncio): são removidas e registradas no log.

### Etapa 5 — Identificação dos falantes

Três caminhos, do mais ao menos automatizado:

**a) Diarização automática** (se `pyannote.audio` e `HF_TOKEN` disponíveis):
```bash
python3 scripts/diarizar.py trabalho/X/audio/<arquivo>.wav --saida trabalho/X/diarizacao.json [--num-falantes N]
```

**b) Segmentação por pausas** (sem pyannote): o mesmo script, com `--metodo pausas`, divide os turnos pelas pausas e mudanças de energia. É menos preciso; exige revisão.

**c) Atribuição por contexto e vídeo** (sempre, para conferir a e b): leia a transcrição e use as marcas do próprio rito ("Doutor, pode perguntar", "Pela defesa", "A senhora confirma...", "Excelência") e os **quadros do vídeo** (Etapa 6) para saber quem fala. Em videoconferência, a janela em destaque e o nome sob ela costumam indicar o falante.

Depois, crie o arquivo `falantes.json` (modelo em `assets/falantes-exemplo.json`) mapeando os rótulos genéricos (`FALANTE_00`, `FALANTE_01`...) para papéis processuais e nomes, e funda tudo:

```bash
python3 scripts/atribuir_falantes.py trabalho/X/transcricao/<arquivo>.json --diarizacao trabalho/X/diarizacao.json --mapa trabalho/X/falantes.json --saida trabalho/X/transcricao_falantes.json
```

**d) Rotulagem por frases** (sem diarização confiável, que é o caso mais comum em CPU): o Whisper costuma juntar pergunta e resposta no mesmo segmento. Divida antes a transcrição em frases, usando os tempos de cada palavra, e rotule por faixas de id:

```bash
python3 scripts/frases.py trabalho/X/transcricao/<arquivo>.json --saida trabalho/X/frases/<arquivo>.json --listar [--max-palavras 80] [--pausa 0.9]
```

A listagem imprime `id [hh:mm:ss] texto`. Leia, identifique quem fala pelo conteúdo e grave o mapa com faixas (`"0-4": "JUIZ(A)", "5-9": "TESTEMUNHA (Fulano)"`). O `atribuir_falantes.py` aceita faixas `a-b` no campo `segmentos` do mapa e funde frases seguidas do mesmo falante num só turno.

Cuidado com a janela em destaque das videoconferências: no Teams, o realce do nome pode permanecer em quem tem o microfone mais sensível ou em quem compartilha a sala, e não em quem fala. Use o realce só como indício, confirmado pelo conteúdo da fala.

Rótulos padronizados (use sempre estes): `JUIZ(A)`, `PROMOTOR(A)`, `ASSISTENTE DE ACUSAÇÃO`, `DEFESA (Dr./Dra. Fulano)`, `DEFENSOR(A) PÚBLICO(A)`, `RÉU/RÉ (Nome)`, `AUTOR(A)`, `RÉ(U) — parte cível`, `PREPOSTO(A)`, `VÍTIMA (Nome)`, `TESTEMUNHA (Nome)`, `INFORMANTE (Nome)`, `PERITO(A)`, `INTÉRPRETE`, `SERVIDOR(A)`, `NÃO IDENTIFICADO`. Quando a identificação for incerta, escreva `[provavelmente]` antes do rótulo. Nunca atribua uma fala a alguém sem base.

### Etapa 6 — Quadros do vídeo

```bash
python3 scripts/extrair_quadros.py <video> --saida trabalho/X/quadros/ --modo cenas|intervalo|tempos [--intervalo 30] [--tempos 00:12:31,00:45:02] [--mosaico] [--ocr]
```

- `cenas`: um quadro a cada mudança relevante de imagem (troca de janela em destaque, entrada de participante);
- `intervalo`: um quadro a cada N segundos, para varredura geral;
- `tempos`: quadros exatamente nos instantes que interessam (o trecho em que a testemunha hesita, o momento do reconhecimento, a fala sobre a qual se quer saber se havia alguém ao lado);
- `--mosaico`: junta vários quadros numa única imagem com o tempo carimbado, para Claude examinar muitos instantes de uma vez;
- `--ocr`: lê os nomes exibidos nas janelas da videoconferência (requer tesseract).

Examine os quadros com a ferramenta de leitura de imagens. Registre cada observação com tempo e nome do arquivo do quadro, conforme `references/analise-video.md`.

### Etapa 7 — Revisão da transcrição

Antes de montar o documento final:

1. Releia a transcrição inteira com os autos ao lado e corrija nomes próprios conforme o glossário.
2. Trate cada `[baixa confiança]`: se o contexto torna a leitura segura, mantenha o texto e retire a marca; se não, mantenha a marca e inclua o trecho na lista de conferência humana.
3. **Não corrija a fala** do depoente: concordância errada, gíria, hesitação e frases truncadas ficam como foram ditas. A degravação é literal (ver `references/padrao-degravacao.md`). A única exceção é a versão "limpa", quando pedida expressamente, e ela deve ser identificada como tal.
4. Sinalize sobreposição de vozes, interrupções, falhas de conexão e trechos em que o áudio corta.

### Etapa 8 — Documento de degravação

```bash
python3 scripts/montar_degravacao.py trabalho/X/transcricao_falantes.json --dados trabalho/X/cabecalho.json --saida trabalho/X/degravacao.docx [--formato docx|md|ambos] [--granularidade turno|segmento]
```

`cabecalho.json` (modelo em `assets/cabecalho-exemplo.json`) traz processo, juízo, data, natureza do ato, participantes e arquivo de mídia com hash. O documento sai com: cabeçalho de identificação, quadro de participantes, legenda das marcações, corpo da degravação por turno com tempo `[hh:mm:ss]`, lista de trechos para conferência e nota de metodologia. Se for anexado a peça protocolada, aplique o timbre via `modelos-peticao-timbrados`.

### Etapa 9 — Análise da audiência

Leia a degravação revisada com `references/checklist-irregularidades.md` aberto e preencha o relatório no modelo `assets/modelo-relatorio-analise.md`. O relatório tem:

1. **Síntese por depoente**: em até dez linhas cada, o que disse de relevante, com tempos.
2. **Irregularidades procedimentais**: cada uma com o fato (tempo e transcrição literal), o dispositivo legal, se houve protesto/consignação em ata e a consequência possível (nulidade relativa ou absoluta, necessidade de demonstrar prejuízo, preclusão). Se não houve protesto em audiência, diga isso: muda a viabilidade da tese.
3. **Trechos favoráveis** à tese do cliente, em ordem de força.
4. **Trechos desfavoráveis** e como neutralizá-los (contexto, contradição com outra prova, pergunta indutiva que gerou a resposta).
5. **Pontos para conferência humana** na mídia original.

Seja direto. O relatório é instrumento de trabalho do advogado; não precisa de introdução nem conclusão retórica.

### Etapa 10 — Confronto com os autos

Quando houver autos anexados, siga `references/confronto-autos.md`:

1. Extraia o texto dos autos com localização (`scripts/buscar_trechos.py` indexa PDFs por página e a transcrição por tempo, e busca termos nos dois ao mesmo tempo).
2. Para cada depoente ouvido em juízo, localize suas declarações anteriores (boletim de ocorrência, termo na delegacia, auto de prisão em flagrante, depoimento em processo conexo, declaração escrita).
3. Monte a **matriz de confronto**: fato | versão anterior (fl./ID e citação literal) | versão em juízo (tempo e citação literal) | classificação | relevância para a tese.
4. Classifique cada divergência: contradição sobre fato essencial, contradição periférica, omissão em juízo, acréscimo em juízo, ratificação genérica (o depoente apenas "confirma o que disse na delegacia" sem narrar o fato) e convergência suspeita (textos idênticos entre depoentes diferentes).
5. Inverta a pergunta também: **o que está nos autos e não foi confirmado em juízo** sob contraditório. Esse é muitas vezes o ponto mais forte da defesa (CPP, art. 155).
6. Ao fim, aponte os documentos dos autos que o vídeo **complementa** (ex.: a ata diz que a testemunha reconheceu o réu, mas a gravação mostra que o reconhecimento foi feito com o réu sozinho na tela).

### Etapa 11 — Entrega

Entregue, nesta ordem, na pasta de saída do usuário:

- `degravacao.docx` (e `.md`, se pedido);
- `relatorio-analise.md` ou `.docx`;
- `matriz-confronto.xlsx` ou tabela no relatório (se houver autos);
- `quadros/` com os quadros citados no relatório;
- `inventario.json` com os hashes.

Na mensagem final, informe em poucas linhas: duração analisada, número de depoentes, quantos trechos ficaram para conferência humana, as três irregularidades ou contradições mais relevantes e o modelo de transcrição utilizado. Se algum arquivo não pôde ser processado, diga qual e por quê.

## Audiências longas

Para gravações acima de 2 horas ou várias mídias:

- Transcreva arquivo por arquivo e grave os resultados antes de seguir; não mantenha tudo em memória.
- Na análise, trabalhe por depoente: leia o depoimento inteiro, produza a síntese e as observações, grave no relatório e passe ao próximo.
- Use `buscar_trechos.py` para localizar temas em vez de reler toda a transcrição.
- Se o processamento for demorado (CPU, modelo grande), rode a transcrição em segundo plano e avise o usuário do tempo estimado (o script informa a velocidade após o primeiro minuto de áudio).

## Pedidos parciais

Nem sempre o usuário quer tudo. Ajuste:

- "Só degrava o depoimento da testemunha X": inventário, transcrição do arquivo correspondente, degravação; sem relatório.
- "O que a vítima disse sobre a arma?": transcrição e busca do tema; responda com os trechos e tempos.
- "Tem nulidade nessa audiência?": transcrição + checklist; relatório focado só em irregularidades.
- "Compara a audiência com o inquérito": transcrição + Etapa 10.
- "Só quero o trecho entre 1h10 e 1h25": use `--inicio` e `--fim` em `preparar_audio.py`; os tempos da degravação continuam referidos ao arquivo original.

## Sem transcrição automática

Se não for possível instalar ou baixar o modelo de fala:

1. Verifique se o juízo ou o sistema de videoconferência já gerou legenda ou transcrição (Teams e Zoom exportam `.vtt`/`.docx`; PJe Mídias às vezes traz legenda). `scripts/importar_legenda.py` converte `.vtt`/`.srt` no mesmo formato JSON usado pelas etapas seguintes.
2. Se o usuário tiver transcrição feita por terceiro, importe-a e siga das Etapas 5 em diante.
3. Os quadros do vídeo (Etapa 6) e o inventário (Etapa 1) funcionam apenas com ffmpeg.

Em nenhuma hipótese apresente texto de depoimento que não tenha vindo de uma transcrição real.
