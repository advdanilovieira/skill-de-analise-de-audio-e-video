# Padrão de degravação do escritório

## Princípio: fidelidade literal

A degravação reproduz o que foi dito, como foi dito. Ela é prova da fala, não resumo nem versão melhorada.

- Não corrigir concordância, regência, gíria, regionalismo ou palavrão.
- Manter hesitações relevantes ("é... eu acho que... não, foi ele"), autocorreções e respostas truncadas. Hesitação antes de responder a uma pergunta-chave pode ser relevante; registre `[pausa]` quando o silêncio for perceptível (cerca de 3 segundos ou mais).
- Repetições de palavras sem relevância ("e e e", "né, né") podem ser reduzidas a uma ocorrência na versão literal; nunca suprimir repetições que mudem ênfase ou sentido.
- Interjeições afirmativas e negativas ("uhum", "hum-hum", "aham") devem ser transcritas como soaram e, se o sentido for inequívoco pelo contexto, esclarecidas entre colchetes: `uhum [assentindo]`. Se forem ambíguas, registre a ambiguidade: respostas não verbalizadas são ponto frequente de discussão.
- Gestos visíveis que substituem resposta (balançar a cabeça) só entram se confirmados em quadro do vídeo: `[balança a cabeça afirmativamente — ver quadro q_00h41m12s]`.

## Versão limpa (só quando pedida)

Para citação em peça, pode-se preparar versão limpa de um trecho: retira vícios de linguagem e repetições, sem alterar palavra com conteúdo. Toda citação limpa em peça deve indicar o tempo, para que o leitor confira na mídia. A degravação integral entregue é sempre a literal.

## Marcações

| Marcação | Uso |
|---|---|
| `[hh:mm:ss]` | início da fala, no tempo da mídia original |
| `[inaudível hh:mm:ss–hh:mm:ss]` | fala existente mas incompreensível |
| `[ininteligível]` | palavra isolada incompreensível dentro de frase compreensível |
| `[baixa confiança]` | transcrição incerta; conferir |
| `[palavra?]` | palavra provável, não confirmada |
| `[sobreposição de vozes]` | falas simultâneas; transcrever o que for possível de cada uma |
| `[falha de conexão]` | áudio cortado, congelamento, eco, queda |
| `[pausa]` | silêncio relevante |
| `[risos]`, `[choro]`, `[voz embargada]` | manifestações audíveis, sem interpretação |
| `[em off]` / `[microfone fechado]` | indicação de que alguém fala sem estar com o áudio aberto, quando audível |
| `[ruído de fundo: vozes]` | vozes de terceiros no ambiente de quem depõe (relevante em audiência virtual) |
| `(...)` | fala interrompida pelo próprio falante |
| `—` | fala interrompida por outro participante |

Nunca use `[inaudível]` para esconder trecho que apenas deu trabalho ouvir. Nunca preencha lacuna com o que "provavelmente" foi dito sem a marca `[palavra?]` ou `[baixa confiança]`.

## Identificação dos falantes

- Rótulos padronizados (ver SKILL.md, Etapa 5), sempre em maiúsculas, seguidos de dois-pontos.
- Na primeira fala de cada depoente, rótulo com nome completo: `TESTEMUNHA (João da Silva Souza):`. Nas seguintes, pode-se abreviar: `TESTEMUNHA (João):`.
- Advogados identificados pelo nome e pela parte que representam quando houver mais de um réu: `DEFESA DE CARLOS (Dra. Maria):`.
- Identificação incerta: `[provavelmente] PROMOTOR(A):`.

## Estrutura do documento

1. Título: TERMO DE DEGRAVAÇÃO DE AUDIÊNCIA.
2. Identificação: processo, juízo, classe, ato, data, horário, modalidade e plataforma.
3. Quadro de participantes.
4. Quadro de mídias com duração e SHA-256.
5. Legenda das marcações.
6. Corpo: uma seção por mídia ou por depoente, em ordem cronológica.
7. Trechos para conferência.
8. Nota de metodologia (como foi feita a transcrição e a revisão).

## Divisão por depoente

Em audiência gravada em arquivo único, inserir subtítulo antes de cada oitiva: `OITIVA DA TESTEMUNHA DE ACUSAÇÃO — João da Silva Souza (início [00:14:22])`. Registrar também, quando constarem da gravação: qualificação, compromisso ou advertência, contradita e decisão, e encerramento.

## Base normativa (conferir redação vigente)

- CPP, art. 405, §§ 1º e 2º: registro audiovisual dos depoimentos e encaminhamento de cópia às partes sem necessidade de transcrição.
- CPC, art. 367, §§ 5º e 6º: gravação integral da audiência; gravação pelas partes independe de autorização judicial.
- CPC, art. 460: documentação do depoimento por gravação.
- Resolução CNJ 105/2010 (documentação de depoimentos por sistema audiovisual) e Resolução CNJ 354/2020 (audiências telepresenciais).

Como a lei dispensa a transcrição pelo juízo, a degravação feita pela parte é documento de trabalho e de apoio à peça. Quando juntada, deve permitir conferência fácil (tempos e hash), para afastar impugnação de fidelidade.
