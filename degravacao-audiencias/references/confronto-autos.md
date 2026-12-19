# Confronto entre a audiência e os autos

Objetivo: usar a gravação para completar, confirmar ou contradizer o que está escrito no processo, e vice-versa. É a etapa que mais rende para a peça.

## 1. Preparação

1. Extraia o texto dos autos: `buscar_trechos.py --autos processo.pdf --extrair-texto autos_texto.txt`. Se as páginas forem imagem, faça OCR antes (skill `pdf`).
2. Se os autos forem volumosos, aplique antes a skill `analise-estrategica-de-autos` para o mapa do processo (quem depôs, onde, quando).
3. Monte o **índice de declarações anteriores** de cada depoente:

| Depoente | Peça | Data | Local nos autos (fl./ID) | Fase |
|---|---|---|---|---|
| João (PM condutor) | Termo de depoimento — APF | 10/02/2025 | ID 1111, pág. 3 | policial |
| João | Boletim de ocorrência (narrativa) | 10/02/2025 | ID 1110, pág. 1 | policial |

## 2. Matriz de confronto

Para cada depoente, percorra os **fatos relevantes** da imputação ou da causa de pedir (autoria, dinâmica, local, horário, objeto apreendido, arma, quantidade, distância, iluminação, quem estava presente, como chegou ao réu, abordagem, busca pessoal ou domiciliar, consentimento, reconhecimento) e preencha:

| # | Fato | Versão anterior (local + citação literal) | Versão em juízo (tempo + citação literal) | Classificação | Relevância |
|---|---|---|---|---|---|
| 1 | Onde a droga foi encontrada | ID 1111, p. 3: "encontrou no bolso da bermuda" | [00:22:41] "tava numa sacola no chão, perto dele" | Contradição essencial | Alta: afasta a posse direta |

Use citação literal nos dois lados. Paráfrase enfraquece a contradição e abre espaço para a outra parte dizer que houve distorção.

## 3. Classificação

| Classe | Definição | Uso típico |
|---|---|---|
| **Contradição essencial** | versões incompatíveis sobre fato que integra a imputação ou a causa de pedir | descrédito do depoimento; dúvida razoável |
| **Contradição periférica** | divergência em detalhe não central (cor de roupa, horário aproximado) | só tem força somada a outras; a outra parte dirá que é natural |
| **Omissão em juízo** | fato afirmado antes e não repetido em juízo | fato sem confirmação sob contraditório (CPP, art. 155) |
| **Acréscimo em juízo** | fato novo, não mencionado antes | questionar por que surgiu só agora; possível contaminação |
| **Ratificação genérica** | depoente apenas confirma o termo anterior, sem narrar | o depoimento judicial não acrescenta prova própria |
| **Não recordação** | "não lembro", "faz muito tempo" sobre fato essencial | o fato fica apoiado só no elemento informativo |
| **Convergência suspeita** | termos anteriores de depoentes diferentes com redação idêntica | indício de termo padronizado; explorar com o que disseram em juízo |
| **Confirmação** | versões coincidentes e espontâneas | anotar também: a análise precisa mostrar o que pesa contra o cliente |

## 4. A pergunta inversa

Depois da matriz, liste **o que a acusação ou a parte contrária precisa provar e que só existe nos autos, sem confirmação em juízo**. Exemplos: reconhecimento feito só na delegacia; confissão informal atribuída ao réu pelos policiais e não repetida; laudo cujas premissas ninguém confirmou em audiência; consentimento para entrada no domicílio afirmado no APF e negado ou não abordado em juízo.

## 5. O que o vídeo complementa nos autos

Registre separadamente as situações em que a gravação **corrige ou completa** documento escrito:

- a ata registra fato que a gravação não mostra, ou o contrário;
- o termo de audiência resume a fala de modo diferente do que foi dito;
- requerimentos ou protestos orais não consignados em ata;
- a sentença ou a decisão cita trecho de depoimento que, na gravação, tem outro conteúdo ou contexto (muito útil em apelação: confronte a frase citada na sentença com o tempo da mídia);
- condições do depoimento visíveis no vídeo que nenhum documento registra.

## 6. Dupla blindagem (depoimentos policiais)

Quando o caso depende de depoimentos de policiais, aplique a metodologia de "dupla blindagem probatória" da skill `analise-estrategica-de-autos`: confronte cada policial consigo mesmo (fase policial × juízo) e os policiais entre si (versões cruzadas em juízo), verificando também se as versões em juízo foram construídas a partir da leitura do termo anterior.

## 7. Saída

- A matriz entra no relatório (tabela) ou em `matriz-confronto.xlsx` (skill `xlsx`) quando passar de 20 linhas.
- Ordene por relevância, não pela ordem dos autos.
- Termine com um quadro-síntese de no máximo dez linhas: as contradições e omissões que sustentam a tese principal, com os tempos e os IDs, prontas para virar parágrafo da peça.
