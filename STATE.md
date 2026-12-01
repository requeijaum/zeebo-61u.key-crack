# STATE — o estado atual do projeto, em uma página

> Este arquivo é **autoritativo**. Se divergir de `re/notes.md`, vale este aqui e a
> nota está errada. `re/notes.md` é o registro histórico (as seções §1–§61, com retratações
> inline); este é o retrato de hoje, 2026-12-01.
>
> Cada afirmação carrega o tipo de evidência:
> **[I]** instrução (desmontado, endereço citado) · **[S]** string/estrutura (endereço
> citado) · **[D]** dado de campo (corpus, relato de pessoa, bancada) ·
> **[H]** hipótese (sem prova; não agir como fato).

> **Restrição de campo (2026-12-01):** o projeto **não tem console Zeebo físico**. Os
> Testes 1–7 de `docs/dia_do_console.md` estão bloqueados; o único pedido de bancada que
> segue de pé é a captura dupla do `RDM_DEV_MAP` (`docs/pedido_captura_rdm_map.md`), que
> qualquer pessoa com DIAG aberto consegue fazer em 10 minutos. O trabalho do repositório
> anda por estática (`re/notes.md`) e pelo que a comunidade devolver.

## 1. O que o problema realmente é

O console compara dois arquivos de mesmo nome e conteúdo arbitrário:

- `fs:/mcp/61u.key` — cópia interna, na EFS da eNAND **[I `0x108D08A4`]**
- `fs:/card0/61u.key` — cópia no cartão SD, slot de jogo **[I `0x108D08B4`]**

Igual → `rdm_assign_port(serviço 0, device 6 = USB SER1)` → porta DIAG naquele boot.
Diferente → `rdm_assign_port(0, device 0 = NULL DEV)` → porta **fechada** **[I §48c]**.
Interno inutilizável → atribui USB SER1 e retorna (fail-open) **[I §30e]**.

Não existe keygen no firmware, não existe validação de formato, e a chave não é
derivada de IMEI **[I §28c; D relato de ex-desenvolvedor e de bancada]**.

## 2. Provado, com evidência

| afirmação | evidência |
|---|---|
| validação é `strcmp` entre as duas cópias, com `rdm_assign_port` em seguida | [I] `check_61u_key` `0x108D081C`–`0x108D087A`, §2d-i/§48c |
| fail-open quando a cópia interna não resolve | [I] ramo em `0x108D0826` → `assign(0,6)` |
| "não bateu" **desatribui** (NULL DEV), não fica inerte | [I] `0x108D0870` + tabela de devices §48c |
| device 6 = USB SER1 (e a tabela completa de 24 nomes) | [I] `RDM_DEV_MAP` AMSS `0x17567744`, §48c |
| `+LCTUSBLOCK` **apaga** `/61u.key` e depois grava o argumento | [I] `fs_remove` em `0x10AFF1C2`, identificado via `+DELETEIMSIFILE` §47a |
| `+LCTUSBDISABLE` termina no mesmo hook de enable do AUXSETTINGS `[+0x54](3,arg,0x7000)` | [I] `0x1033088C` (core_ui.c), §48 |
| qualquer valor de chave é aceito; o par é o que importa | [D] Pedro (RevSkills, 2026-11-30) + [I] ausência de validação §28c |
| o `usb.key` de 1.1.1 está morto em 1.1.2 (zero chamadores) | [I] `0x107639DA`, §36g |
| o console lê 16 caminhos de `card0`, não 3 | [S] §47d |
| `fs:/mcp` é a **raiz do EFS** (`/`), não um diretório: `fs:/mcp/61u.key` = `/61u.key` | [I] `fs:/mcp/mod`↔`:/mod` no blob de ACL §50b + [D] Pedro |
| RevSkills escreve arquivo no EFS **sem pedir SPC** | [D] Pedro (2026-11-30 22:35) §50a |
| a checagem roda na **inicialização do cartão**, não num applet | [I] `bl` em `0x108D2694` dentro de `fn~0x108D25C2` ("Initialization CardStatus") §48k |
| o serviço RDEVMAP da AMSS é `prog 0x30000010`, dispatcher `0x172e2450`, 16 procedimentos, e delega ao callback `0x31000010` servido pelo APPS | [I] `svc_register` em `fn~0x172e25dc`; literal no cliente do APPS `0x1036942a`; §52a/§52b |
| a implementação viva do rdm (`0x16e073fc`/`0x16e06fb4`) **não** chama EFS | [I] censo de callees do cluster `0x16e06000–0x16e08000`, §52c |
| o mapa persiste como arquivo **`RDM_DEV_MAP`** na raiz da EFS do modem (`EFS2` em `0x1780000`), com **30 dirents em 30 páginas de 2 KB** no dump 1.1.2 (e 0 no `EFS2APPS`) | [D] varredura direta da partição, §53a/§53e |
| o descritor `0x17567728` = `{char* "RDM_DEV_MAP" @+4, u16 handle, u32 fila, 0x18 slots @+0x14}` + tabela dos 24 nomes; quem o lê fala com uma **fila Rex**, não com a EFS | [I] lits em `0x16e06d54/0x16e06dd4/0x16e07188/0x16e078a4`; §53b |
| **não existe** `61u.key` como arquivo no dump 1.1.2 (só 3 referências de string no APPS) | [D] varredura do dump, §53d |
| o **conteúdo** do `RDM_DEV_MAP` **não foi localizado** no dump: não é inline, e o journal do EFS2 só registra diretório (a `tectoy.ttf`, inode `0x180FC`, também não tem registro) | [I] §53g |
| `0x10AF1534` = `OEMFS_Test(path)`; devolve status `0x0D` quando não resolve | [I] log `"OEMFS_Test(%s)"` §48f |
| o `diag_tcb` é uma **tarefa REX** (asserts em `diagpkt.c`/`diagbuf.c`), e existe nos **dois** processadores; `ftm_tcb` (factory test, `ftm_task.c`) só no AMSS | [D] `tools/rex_topology.py`, §54 |
| a cópia do `EMApplet_Memcpy` escreve em destinos **fixos** (`/mif`, `/mod`, `/lctsys`), com fonte fixa `fs:/card0/mod`; não há caminho livre | [I] `fn~0x1035ac54`, §55 |
| a leitura das duas chaves é **size-aware** (`malloc(tamanho+1)` + `read(tamanho)`): **não há overflow** no caminho do gate | [I] `fn~0x108d06ee`, §56 |
| o BREW tem pilha de assinatura de código (`CodeSigVerify.c`, `BREWSigVerify.c`, `CodeSigPolicy.c`) e descarrega o módulo em falha (`"Sig failed (%d), unloading %s"`) | [S] §58 |
| o gerenciador de módulos tem **override por classe** com caminho derivado do class id (`fs:/~0x0103809c/`), construído em `fn~0x107a6864` | [I] §58 |
| o tipo de assinatura que pula a verificação (`0xC000`/`0xE000` em `0x101e9700`) vem do **out-param do verificador** (o que o `.sig` declara), não de um campo lido do `.mod` | [I] §59c |
| a verificação de assinatura do loader é **obrigatória**: o próprio Z2Shell só roda `.mod` próprio com patch JTAG em `0x10d4ea1c` (`movs r5,#0; b`) | [D] `external/upstream/Z2Shell/ANALISE_Z2SHELL.md`, §60 |
| logo, a rota "EMApplet copia `.mod` para `/mod`" **não é entrada**, é saída: exige primitiva de execução antes | [I] §60 |
| o parser do `.qxm` (`FUN_00058658`, `QXModelSerialize.c`) usa contagem `ushort` do arquivo para escrever `count*4` ponteiros no blob, **sem comparar com o fim da alocação** | [I] decomp `tectoy.mod`, §61 |
| bancada do PoC: `zeebx-headless 0.6.0` + `out/qxm-poc/base.zip` + `config-poc.ini` (vídeo `none`, dump png) — passos em `docs/qxm_poc.md` | [D] `docs/qxm_poc.md` |

## 3. Inferido (não é fato)

- **[H]** o transporte do AT é alcançável com a porta DIAG fechada. É a pergunta que
  decide o projeto. Nada provado; §28f.
- **[H]** `+LCTUSBLOCK` grava no volume interno (`fs:/mcp`). A partição alvo não foi
  resolvida estaticamente; §39b.
- **[H]** o mapa de portas persiste entre boots (§31d) e o hook do `+LCTUSBDISABLE`
  pode só relê-lo, em vez de habilitar. **Resolvido o "se/onde" (§53/§53g):** persiste
  como arquivo `RDM_DEV_MAP` na raiz da EFS do modem. Na imagem 1.1.2 o dirent existe
  (30 cópias) e o **conteúdo não foi localizado** — não é inline, e o journal do EFS2
  registra só diretório, então não se pode dizer que ele esteja vazio. O serviço
  RDEVMAP da AMSS (`0x30000010`, dispatcher `0x172e2450`, 16 procedimentos) delega ao
  callback `0x31000010` servido pelo APPS, e o cluster rdm local lê o mapa por **fila
  Rex** — a EFS é de outro task. O problema deixou de ser "qual é o formato" e passou a
  ser **quem pode gravar na EFS do modem**.
- **Resolvido:** o blob de ACL de 10 linhas está completo; `mcp` é o `/` (§50b).
- **[H]** as strings de ACL em `0x102F956D` são política parseada em runtime (vs. log de
  tabela compilada); `/mcp` não aparece nelas; §48a.
- **Resolvido (era [H]):** `0x10AF1534` = **`OEMFS_Test(path)`** — resolve o caminho e faz
  nametest; retorna 0 só quando existe. É o que produz o status `0x0D` do fail-open (§48f).

## 4. Relatado por terceiros (dado de campo, não verificado por nós)

- **Tex Pine (2026-11-19):** a 61u.key era "um sistema de serial number… no nível do
  hardware". **Não** confirmou programa IMEI→key — a thread atribuiu a ele algo que o
  email não diz (§46g).
- **Pedro (2026-11-30):** gravou chave arbitrária via RevSkills; o console re-bloqueou
  e o par com o SD reabriu. Coerente com o ramo NULL DEV (§46h).
- **Rafael Melo:** desbloqueou trocando a eNAND por adaptador SD — rota de hardware (§46c).
- **Layo:** sem eNAND o console cai no BREW (§46c).
- **Lenda não testada:** "chave global" da Qualcomm. Só é testável com colisão de chave
  no corpus (hoje: 10 pares, 1 duplicata provavelmente erro de transcrição).

## 5. Morto — não reabrir sem evidência nova

- **keygen / geração por IMEI / lote**: provisionamento em fábrica. Ferramentas
  arquivadas em `attic/`.
- **`usb.key` em 1.1.2**: zero chamadores (§36g).
- **"A cópia do SD semeia ou apaga a chave"**: a cópia toca `/mod` e `/mif`; a chave mora
  em `lctsys`/`mcp` (fonte primária: fórum do O3) e nada no binário inicia a cópia (§45g/§45j).
- **Marcador `autocopysdcardinfotoenand.dat` como gatilho de boot**: sem referência
  estática ao path; o que existe é o log `fs:/mcp/lctsys/sdautocopy.log`.
- **`/mmc1` como "NAND interna"**: não resolvido; não afirmar (§36d).
- **Rota por rede (ADS / catálogo / SOAP)**: transporte morto (APN extinto), `.sig` por
  item, TLS com cadeia de CA; §41.

## 6. O gargalo, em uma frase

Falta **um** resultado empírico: existe algum canal que aceite `AT` com a porta DIAG
fechada? Se sim, `+LCTUSBDISABLE` (ou `+LCTUSBLOCK`) resolve sem chave. Se não, o
projeto entrega por hardware (kit de clone) e não por software.

Roteiro de bancada: `docs/dia_do_console.md` (6 testes, ordem, predições, o que é
irreversível).

## 7. Regras do projeto (aprendidas a sangue)

1. **Referência estática ausente não prova não-execução.** Seis ocorrências (§2b, §27,
   §29a, §30a, §36h, §40f, §48a). Antes de declarar morto: procurar o início de blobs,
   pools literais, tabelas e veneers.
2. **Consultar endereço de função nas duas paridades** (`0x…82` e `0x…81`).
3. **Ferramenta sem caso-ouro não vale negativo.** `python3 tools/tests/golden.py`
   antes de confiar em qualquer zero (7/7 verde em 2026-11-30). Quatro bugs de ferramenta
   já geraram quatro conclusões retratadas.
4. **Toda afirmação nas notas leva tipo de evidência** ([I]/[S]/[D]/[H]).
5. **Não chamar coisas diferentes pelo mesmo nome**: eNAND (chip) ≠ EFS (sistema de
   arquivos; `fs:/mcp` é o nome BREW da **raiz**, não um diretório) ≠ `card0` (cartão) ≠
   imagem (dump). §50b corrigiu a leitura antiga de "volume /mcp".
