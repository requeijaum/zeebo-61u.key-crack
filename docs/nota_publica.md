# Nota para a comunidade — o que está provado e o que é lenda

> Rascunho para postar no grupo (Zeebo eterno / OpenZeebo). Objetivo: parar de gerar
> trabalho perdido em terceiros e recrutar as duas coisas que travam o avanço — pares de
> chave e um console para bancada. Fonte de cada afirmação: `STATE.md`.

---

Pessoal, resumo do que a engenharia reversa já fechou sobre a 61u.key, para não ficarmos
repetindo lenda de 2011.

**O que está provado (nível de instrução, não é opinião):**

1. O console **não gera** a chave. Ele só compara byte a byte o arquivo interno
   (`fs:/mcp/61u.key`, dentro da eNAND) com o do cartão SD (`fs:/card0/61u.key`). Se os
   dois existem e são idênticos, ele mapeia a porta USB SER1 como diagnóstico naquele
   boot.
2. **Não existe validação de formato.** Qualquer string serve — o Pedro provou isso na
   bancada: escreveu uma chave inventada e o console passou a aceitar o par novo.
3. Se a cópia **interna** não existe, o console abre a porta do mesmo jeito (fail-open).
   É por isso que existe a lenda do "desbloqueio apagando o arquivo" — ela é verdadeira.
4. Se as duas existem e são **diferentes**, o console fecha a porta ativamente. Não fica
   "esperando": ele desmapeia o diagnóstico.
5. A `usb.key` vazia, que a comunidade relata que funcionava em 1.1.1, não funciona em
   1.1.2 — medimos só o lado 1.1.2: o código que lia esse arquivo não é mais chamado
   nesta versão.

**O que é lenda (ou não tem prova):**

- "Existe um programa que transforma o IMEI na chave." A fonte citada é um email de
  ex-desenvolvedor que **não** diz isso. O que ele diz é que a chave era um serial
  gravado no hardware — provisionamento de fábrica, não geração.
- "Existe uma chave global que abre qualquer Zeebo." Nenhuma amostra apareceu. Só daria
  para testar com muitas chaves — hoje temos 10 pares e uma duplicata (provavelmente
  erro de digitação).
- "O console lê só 3 arquivos do SD." A imagem referencia 16 caminhos no cartão.
- "A cópia automática do cartão instala ou apaga a chave." Ela só mexe em `/mod` e `/mif`;
  a chave fica fora do alcance dela.

**O que ainda falta — e é o que decide o projeto:**

Falta **um** teste de bancada: existe alguma porta do Zeebo que aceite comandos `AT` com a
porta de diagnóstico **fechada**? Se existir, dois comandos de fábrica (`+LCTUSBDISABLE` e
`+LCTUSBLOCK`) resolvem o desbloqueio sem chave nenhuma. Se não existir, a rota é hardware
— e aí o caminho honesto é documentar bem o kit de clone (imagem + adaptador de SD no lugar
da eNAND), que a comunidade já faz na prática.

**Dois pedidos que ajudam de verdade:**

1. **Pares de chave.** Se você tem um Zeebo Hospital com console passando, mande
   IMEI + chave. Com 30 pares dá para testar a lenda da chave global e ver se há colisões.
   (Não é para gerar chave — é para saber se existem chaves repetidas.)
2. **Um console descartável para bancada**, com a eNAND original, para rodar os 6 testes do
   roteiro. Os três primeiros são sem risco; os últimos podem deixar o console
   permanentemente aberto (que num console de estudo é exatamente o objetivo).

O registro técnico completo está no repositório; o resumo de uma página é o `STATE.md`.
