# Dia do console — roteiro de bancada (7 testes, em ordem)

> **BLOQUEADO em 2026-12-01: não há console.** Este roteiro existe para o dia em que
> houver um (doado, emprestado, ou de alguém da comunidade). Enquanto isso, o pedido
> mínimo que não exige o console conosco é `docs/pedido_captura_rdm_map.md`.

> Substitui o `HARDWARE_TODO.md` como ferramenta de campo. O `HARDWARE_TODO` continua
> valendo como catálogo; **este** é o roteiro para executar com o console na mão.
> Contexto e estado: `STATE.md`. Evidência de cada predição: `re/notes.md` §§ indicados.

## Antes de ligar — preencha isto

| campo | valor |
|---|---|
| console (identificação) | |
| IMEI | |
| firmware (1.1.0 / 1.1.1 / 1.1.2) | |
| eNAND original? já foi trocada? | |
| já esteve desbloqueado? | |
| é descartável? (pode ficar inutilizável) | sim / **não** |
| existe backup/dump deste console? | |

**Regra de parada:** se "é descartável" = **não** e não há dump, execute só os testes 1 e 2.
Os testes 4–6 podem deixar o console permanentemente sem chave ou permanentemente aberto —
o que é o objetivo num console de estudo e é dano num console de uso.

## Gravação dos resultados (senão o resultado não é reutilizável)

Para cada teste anote, no mínimo: `lsusb` **antes** e **depois** (VID:PID completos),
`dmesg | tail -30`, se o console bootou normalmente, e o que apareceu na tela. A ausência
de um resultado de DIAG só vale se você também registrou que a porta USB enumerou.

---

## Teste 1 — linha de base, sem cartão (não destrutivo)

Ligue o console **sem SD**, espere 60 s, capture `lsusb` a cada 5 s.

**Predição [I §2d-i]:** nenhum VID:PID de DIAG aparece na inicialização.
**Se aparecer:** achado maior — a porta abre sem chave e sem cartão; pare o roteiro e
documente (IMEI, firmware, dump).

---

## Teste 2 — controle negativo, chave inválida no SD (reversível)

Cartão FAT32 com **só** `61u.key` = `AAAAAAAAAAAAAA` (ou o `61u.key.bad` do repo).

**Predição [I §48c]:** nada. O ramo de "diferente" atribui `NULL DEV` — fecha ativamente.
**Ambiguidade honesta:** se a chave interna deste console for desconhecida, "nada
aconteceu" tem duas causas (chave presente e diferente, ou ausente → fail-open que já
estava aberto). Registre isso; não conte como prova nem como contraprova.

---

## Teste 2b — inserção a quente do cartão (§48k)

**Por que:** o `check_61u_key` é chamado de dentro da inicialização do cartão
(`fn~0x108D25C2`, que loga `"Initialization CardStatus = %d"`), não de um applet. Se a
init roda também em inserção, a porta pode abrir **sem reboot**.

**Como:** console ligado e estável (Teste 1 concluído) → insira o cartão do Teste 2 →
observe `lsusb` por 30 s, sem desligar.

**Predição [I §48k]:** nada. Se algo aparecer, aparece entre 1 e 5 s da inserção, junto
com a init do cartão.

**Custo de errar:** nenhum. Se nada acontecer, o Teste 2 com reboot continua valendo.

---

## Teste 3 — achar o canal AT (decisivo, não destrutivo)

O projeto inteiro depende disto (`STATE.md` §6). Com DIAG **fechado**, procure qualquer
porta que responda AT:

1. `lsusb -v` para enumerar as interfaces expostas (procure CDC-ACM / vendor-specific).
2. Em cada `/dev/ttyUSB*` ou `/dev/ttyACM*` que aparecer: `picocom -b 115200 <dev>` e
   envie `AT` + Enter.
3. Se houver pads UART na placa, repita em 115200 8N1.
4. Registre a resposta: `OK` = achou. Silêncio = não achou naquele transporte.

**Predição [H §28f]:** nenhuma porta responde com DIAG fechado.
**Se responder `OK`:** pule para o teste 4 imediatamente — é o cenário de maior retorno.

---

## Teste 4 — `AT+LCTUSBDISABLE` (baixo risco, só se o teste 3 passou)

Envie `AT+LCTUSBDISABLE`. O handler abre `/usb.key` e **sempre** chama o hook de enable
do AUXSETTINGS `[+0x54](3, arg, 0x7000)` [I §48].

**Predição [H]:** nada muda (o hook provavelmente só relê o mapa persistido).
**Se DIAG aparecer:** desbloqueio keyless resolvido por software. Documente e pare —
não execute o teste 5 neste console.

**Reversibilidade:** o arquivo `/usb.key` é inerte nesta versão (§36g); o efeito é não
destrutivo. É por isso que este vem antes do 5.

---

## Teste 5 — `AT+LCTUSBLOCK` (destrutivo: apaga a chave interna)

Somente se 3 passou. Envie `AT+LCTUSBLOCK="AAAAAAAAAAAAAA"` (14 caracteres, entre aspas —
o parser exige as duas) e reinicie o console com um cartão contendo exatamente
`AAAAAAAAAAAAAA` em `61u.key`.

Semântica medida [I §47]: o handler **remove** `/61u.key` e depois grava o argumento.

**Predição [H §39b]:** se o alvo for o volume interno (`fs:/mcp`), DIAG aparece no boot
seguinte. Se o alvo for `card0`, nada muda e a chave interna continua lá.

**Leituras:**
- DIAG aparece → rota keyless resolvida **e** partição alvo respondida (§39b fechado).
- Nada muda → rode o teste 2 de novo: se agora também nada acontece, o comando não
  atingiu o volume interno.
- **Console não boota** → o write caiu em lugar errado. Pare tudo, documente os endereços
  e o `lsusb`.

**Irreversível.** A chave original (se existia) se perde. Se o console é de uso, pule.

---

## Teste 6 — confirmar o fail-open apagando a chave (só com DIAG já aberto)

Com a porta DIAG aberta (por qualquer meio), apague `/61u.key` no EFS via RevSkills/diag-FS
e reinicie **sem** cartão. `fs:/mcp/` é só o nome BREW da raiz — o arquivo aparece como
`61u.key` na raiz — e o RevSkills não pede SPC (§50a/§50b).

**Predição [I §30e]:** a porta continua aberta, agora permanentemente e sem cartão.
Este é o teste que fecha o §30e em bancada e o que a comunidade fez por hardware.

## Teste 7 — capturar o `RDM_DEV_MAP` (só com DIAG já aberto; não destrutivo)

§53 fechou onde o mapa persiste: arquivo `RDM_DEV_MAP` na raiz da EFS do modem, com 30
dirents em 30 páginas de 2 KB no dump 1.1.2. Falta o **formato**. Este teste tira o formato
com duas capturas.

**Antes:** DIAG aberto, RevSkills conectado, e o console estável (Teste 1 concluído).

1. No RevSkills, procure o arquivo `RDM_DEV_MAP` na árvore de EFS e salve-o como
   `dumps/rdm_dev_map_a.bin`. **Anote o volume/partição em que ele aparece** — essa
   informação não temos de lugar nenhum.
2. Em Ajustes > SIO Configuration > Port Map, troque o **Diag** de `USB SER1` para `UART1`
   (ou outro), confirme a mensagem "Port Map Changed, Please Reset the Phone" e reinicie.
3. Salve de novo como `dumps/rdm_dev_map_b.bin`.
4. Rode: `python3 tools/rdm_map_probe.py dumps/rdm_dev_map_a.bin dumps/rdm_dev_map_b.bin`
   Ele imprime os dois layouts **e o `DIFF`** (byte a byte, com o nome do device em cada
   valor); a linha `DIFF @0x...` é o resultado que interessa.

**Predição [I §53]:** um único byte (ou um slot u16/u32) muda entre as capturas e o valor
novo é o id do device escolhido — `6` para USB SER1, `1` para UART1 (tabela `RDM_DEV_MAP`,
24 nomes, §48c). O índice do slot é o número do serviço. Tamanho esperado: **384 B**
(24 × passo de 16 B, a tabela espelhada em `0x17765958`) ou, se for u8/u16 por serviço,
24/48 B. O arquivo **não** contém nomes de device (§53e).

**O que cada desfecho decide:**

- **Um slot mudou, valor = id do device** → formato identificado. Escrever o arquivo
  passa a ser a rota "de configuração"; e o Teste 5 mostra o único canal de escrita que
  conhecemos (que é no volume `mcp`, não no modem — §39b).
- **Nada mudou no arquivo** → o mapa do boot não vem daí (ou há cache em NV): reabrir §53.
- **Arquivo ilegível/ausente no RevSkills** → o volume do modem não está exposto à
  ferramenta; aí o A5b (journal do EFS2, sem console) passa a ser o único caminho.

**Custo de errar:** nenhum — ler arquivo e trocar um ajuste de porta é reversível com o
mesmo menu.

---

## Ordem obrigatória e o que cada teste decide

| # | teste | risco | decide |
|---|---|---|---|
| 1 | baseline sem cartão | nenhum | existência de rota sem chave |
| 2 | controle negativo | nenhum | que o ramo "diferente" fecha |
| 3 | achar AT | nenhum | **o projeto inteiro** |
| 4 | `+LCTUSBDISABLE` | baixo | unlock sem chave, sem tocar no arquivo |
| 5 | `+LCTUSBLOCK` | alto (apaga chave) | unlock por escrita + volume alvo |
| 6 | apagar chave com DIAG | alto (irreversível) | fail-open permanente |
| 7 | capturar `RDM_DEV_MAP` antes/depois | nenhum | formato do mapa persistido (§53) |

Se o teste 3 falhar, os testes 4–6 não existem: o projeto entrega por hardware
(kit de clone: imagem de eNAND + adaptador SD + procedimento) e diz isso publicamente.
