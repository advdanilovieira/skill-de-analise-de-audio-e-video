# Análise das imagens da gravação

## O que o vídeo acrescenta à transcrição

1. **Quem está falando** quando o áudio não basta (janela em destaque, nome sob a janela, movimento labial).
2. **Condições do depoimento** em ambiente virtual: presença de terceiros, local, leitura de escritos, uso de celular.
3. **Atos não verbais com valor processual**: reconhecimento de pessoas, exibição de documentos ou objetos à câmera, gestos que substituem respostas.
4. **Falhas técnicas**: congelamento, câmera desligada, áudio de quem não aparece.
5. **Conferência da ata**: se o que a ata registra aconteceu como registrado.

## Regra de ouro: só o observável

Registre apenas fatos visíveis em quadros concretos, com tempo e nome do arquivo. Formato:

> **[00:41:12] (q_00h41m12_000s.jpg)** — A testemunha desvia o olhar para a esquerda, fora da tela, por cerca de 4 segundos antes de responder sobre a cor da motocicleta. No quadro de [00:41:14], uma segunda pessoa aparece parcialmente no canto esquerdo da imagem.

São **proibidas** conclusões como "a testemunha estava mentindo", "demonstrou nervosismo", "parecia insegura" ou "linguagem corporal de quem esconde algo". Essas inferências não têm base científica confiável, desacreditam a peça e podem ser usadas contra a defesa. O que se pode fazer é descrever o fato e deixar a conclusão jurídica para a argumentação: "a testemunha consultava algo fora do campo da câmera enquanto respondia, o que afasta a espontaneidade exigida pelo art. 204 do CPP".

Quando o quadro não permite afirmar algo com segurança (imagem pequena, baixa resolução, compressão), diga isso: "não é possível afirmar, pela resolução da imagem, se havia outra pessoa no ambiente".

## Roteiro de varredura

1. **Varredura geral**: `extrair_quadros.py --modo intervalo --intervalo 60 --mosaico`. Examine os mosaicos para mapear o layout (galeria, orador em destaque, compartilhamento de tela) e identificar os participantes visíveis e seus nomes.
2. **Trocas de cena**: `--modo cenas` para localizar entradas e saídas de participantes e trocas de janela em destaque.
3. **Instantes críticos**: `--modo tempos --tempos <lista> --janela 2` nos momentos que a transcrição aponta como relevantes:
   - início de cada oitiva (qualificação, compromisso, quem está na sala);
   - perguntas-chave e respostas decisivas;
   - reconhecimento de pessoas;
   - pausas longas ou hesitações antes de respostas;
   - trechos `[inaudível]` ou `[falha de conexão]`;
   - momentos em que alguém pede para "repetir a pergunta".
4. **OCR** (`--ocr`): nomes de exibição dos participantes, que ajudam a identificar falantes e às vezes revelam quem estava conectado (ex.: testemunha conectada pelo celular de outra pessoa, nome "Delegacia X" na janela).

## Pontos específicos de audiência virtual

| Observação | Por que importa |
|---|---|
| Depoente conectado em delegacia, quartel ou batalhão | ambiente controlado; possível presença de colegas ou superiores |
| Duas pessoas no mesmo enquadramento ou vozes fora do quadro | incomunicabilidade (CPP, art. 210; CPC, art. 456) |
| Olhar fixo em ponto fora da câmera com cadência de leitura | depoimento lido (CPP, art. 204; CPC, art. 387) |
| Testemunha já aparece na galeria antes de ser chamada | pode ter ouvido depoimentos anteriores |
| Réu sozinho na tela no reconhecimento, com uniforme ou algemas | reconhecimento sem as cautelas do art. 226 do CPP |
| Câmera do depoente desligada durante parte da oitiva | impossibilidade de verificar condições do depoimento |
| Juiz ou promotor compartilhando a tela com o termo policial durante a oitiva | indução; ratificação em vez de narrativa |
| Advogado sem vídeo/áudio ou "aguardando na sala de espera" durante ato | prejuízo à defesa técnica |

## Como citar o vídeo na peça

- Sempre com tempo: "(mídia de ID 12345678, aos 00:41:12)".
- Se juntar quadros como imagem na peça, use poucos, legíveis, com o tempo carimbado (o script já carimba) e legenda objetiva.
- Indique que o quadro foi extraído da mídia oficial identificada pelo hash do inventário.
