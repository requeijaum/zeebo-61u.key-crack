# Nota para a comunidade — o que está provado e o que é lenda

> Texto pronto para colar no grupo (Zeebo eterno / OpenZeebo). Objetivo: parar de gerar
> trabalho perdido em terceiros e recrutar as duas coisas que travam o avanço — pares de
> chave e um console para bancada. Fonte de cada afirmação: `STATE.md`.

---

Pessoal, resumo do que a engenharia reversa já fechou sobre a 61u.key, para não ficarmos
repetindo lenda de 2011.

**O que está provado (nível de instrução, não é opinião):**

1. O console **não gera** a chave. Ele só compara byte a byte o arquivo interno com o do
   cartão SD (`/card0/61u.key`). Se os dois existem e são idênticos, ele mapeia a porta
   USB como diagnóstico naquele boot.
2. A chave interna fica na **raiz do sistema de arquivos do console**. O BREW chama esse
   caminho de `fs:/mcp/`, mas `mcp` é só o nome que ele dá para a raiz — no RevSkills o
   arquivo aparece como `61u.key` na raiz, e não dentro de uma pasta `mcp`. Por isso
   "a chave fica na raiz da NAND" está certo.
3. **Não existe validação de formato.** O Pedro gravou uma chave inventada no console e
   ele tratou como se fosse a original. O que importa é o **par**: interna e cartão
   precisam ser iguais.
4. Se a cópia **interna** não existe, o console abre a porta do mesmo jeito (fail-open).
   É por isso que a lenda do "desbloqueio apagando o arquivo" é verdadeira.
5. Se as duas existem e são **diferentes**, o console fecha a porta ativamente. Não fica
   "esperando": ele desmapeia o diagnóstico.
6. A checagem roda na **inicialização do cartão**, não num applet separado.
7. O RevSkills **não pede SPC** para ler nem para gravar arquivo interno neste console —
   confirmado na prática por quem usa. O aviso de "digite o SP Code" que se vê em fóruns
   de BREW é de outros aparelhos.
8. A `usb.key` vazia, que a comunidade relata que funcionava em 1.1.1, não funciona em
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

**O que falta — e é o que decide o projeto:**

Um teste de bancada: existe alguma porta do Zeebo que aceite comandos `AT` com a porta de
diagnóstico **fechada**? Se existir, dois comandos de fábrica (`+LCTUSBDISABLE` e
`+LCTUSBLOCK`) resolvem o desbloqueio sem chave nenhuma. Não existe forma de responder
isso lendo o firmware — a tabela de comandos não é referenciada por lugar nenhum e o mapa
de portas é configuração, não constante. Só com console.

O segundo teste, mais barato que qualquer um: **inserir o cartão com a chave num console
já ligado**. Como a checagem roda na inicialização do cartão, talvez a porta abra sem
precisar reiniciar. Se funcionar, o procedimento de desbloqueio fica mais simples do que o
documentado em 2011.

E o atalho que ninguém precisa de chave para usar: **com a porta já aberta, apagar
`61u.key` da raiz e reiniciar sem cartão** deixa a porta aberta para sempre (item 4). Quem
tem console destravado pode confirmar isso em dois minutos.

**Três pedidos que ajudam de verdade:**

1. **Duas capturas de arquivo (10 minutos, risco zero).** Se o seu console tem a porta
   aberta (RevSkills), salve o `RDM_DEV_MAP` da raiz da EFS do modem, mude o Port Map
   (Diag: `USB SER1` → `UART1`), reinicie e salve de novo. Passo a passo em
   `docs/pedido_captura_rdm_map.md`. É o que falta para saber se o mapa pode ser escrito
   sem chave.
2. **Pares de chave.** Se você tem um Zeebo Hospital com console passando, mande
   IMEI + chave. Com 30 pares dá para testar a lenda da chave global e ver se há colisões.
   (Não é para gerar chave — é para saber se existem chaves repetidas.)
3. **Um console descartável para bancada**, com a eNAND original, para rodar os testes do
   roteiro. Os primeiros são sem risco; os últimos podem deixar o console
   permanentemente aberto (que num console de estudo é exatamente o objetivo).

O registro técnico completo está no repositório; o resumo de uma página é o `STATE.md`.
