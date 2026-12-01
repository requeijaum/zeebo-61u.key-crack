# attic/ — trilhas encerradas

Arquivos parados aqui não estão quebrados; eles **resolvem um problema que não existe
mais**. Ficam pelo registro e para não serem reinventados.

## `stats.py`, `bruteforce.py`, `gen_61u.py` — keygen / geração de key

Estes três assumiam que a `61u.key` é **derivada** de algo (IMEI, lote, sequência) e que
bastaria achar a função para gerá-la.

Estado em 2026-11-30: **falso**.

- A validação é um `strcmp` entre a cópia interna (`fs:/mcp/61u.key`) e a do cartão
  (`fs:/card0/61u.key`) — não há derivação em lugar nenhum do APPS (`re/notes.md` §2d-i,
  §28c).
- O handler AT que grava a chave (`+LCTUSBLOCK`) faz `memcpy` do argumento e escreve
  verbatim — sem checagem de formato, sem IMEI, sem geração (§28c).
- Em bancada, uma chave inventada foi aceita e o par interno↔cartão passou a valer
  (§46h). O valor é arbitrário.
- A fonte primária da "existência de um gerador" é um email de ex-desenvolvedor que
  **não** diz isso (§46g); o que ele diz é que a chave era um serial gravado no
  hardware — provisionamento, não geração.

Ou seja: o espaço de busca que estes scripts exploram é o problema errado. A pergunta
correta não é "como gerar a chave" e sim "como escrever ou apagar a cópia interna"
(`STATE.md` §6).

## O que ainda vale do material

- `data/spreadsheet.csv` e `data/unpaired_keys.txt` continuam válidos como **corpus**,
  para uma única pergunta em aberto: existem colisões de chave entre consoles? (A lenda
  da "chave global".) Hoje: 10 pares, 1 duplicata, provavelmente erro de transcrição.
  Se alguém conseguir `n >= 30` pares, vale rodar uma colisão — não vale gerar nada.
- `tools/validate.py` também nasceu nessa trilha. Não foi movido porque ainda checa
  consistência do corpus, mas qualquer análise dele deve ser lida como descritiva, não
  como busca de padrão gerador.

## Regra

Antes de tirar qualquer coisa daqui: leia `STATE.md` §5. Se a reabertura se apoiar em
"talvez exista um gerador", a resposta é não.
