# Zeebo 61u.key — engenharia reversa do desbloqueio

Engenharia reversa da chave de desbloqueio do Zeebo (`61u.key`): como o console valida,
onde ela mora, e quais rotas abrem a porta de diagnóstico **sem** chave.

> **Leia `STATE.md` primeiro.** Ele é autoritativo e cabe em uma página: o que está
> provado com classe de evidência, o que é inferência, o que é relato de terceiro, o que
> está morto. Este README descreve o repositório. `re/notes.md` (§1–§59c) é o registro
> cronológico, inclusive das retratações.
>
> **Sem console físico (desde 01/12/2026).** Todo teste de bancada está bloqueado; o único
> pedido em aberto é `docs/pedido_captura_rdm_map.md` (duas capturas, 10 minutos, para
> quem tiver a porta DIAG aberta).

## O essencial, em três linhas

1. O console **não gera** chave. Faz `strcmp` entre `/61u.key` (raiz do EFS interno) e
   `/card0/61u.key` (cartão): iguais → mapeia DIAG em USB SER1; diferentes → fecha a porta.
2. Se a cópia **interna não existe**, a porta abre do mesmo jeito (**fail-open**), o que
   valida a lenda do "desbloqueio apagando o arquivo".
3. Qualquer valor serve como chave: não há validação de formato nem leitura de IMEI — o
   que vale é as duas cópias serem iguais. Não existe keygen, e a trilha de gerar chave
   está encerrada.

## Estrutura

```
zeebo-61u.key-crack/
├── STATE.md              ★ estado atual, uma página, autoritativo (comece aqui)
├── README.md             este arquivo
├── PLAN.md               fases + log de veredictos (fase de criptoanálise: encerrada)
├── HARDWARE_TODO.md      catálogo do que está bloqueado em console/porta/pessoa
├── ELI5.md               check_61u_key explicado sem jargão (+ mapa NAND/RAM)
├── HANDOFF.md            ponteiro de sessão (o que ler, em que ordem)
├── attic/                trilhas encerradas: keygen/stats/bruteforce + o porquê
├── docs/
│   ├── nota_publica.md   ★ texto pronto para o grupo (provado vs lenda + 3 pedidos)
│   ├── pedido_captura_rdm_map.md ★ pedido de bancada (2 capturas) para quem tem DIAG aberto
│   ├── kit_de_clone.md   ★ eNAND → adaptador SD: o que se sabe e o que falta
│   ├── dia_do_console.md roteiro de bancada, com predição pré-registrada por teste
│   ├── BACKLOG.md        o que fazer; a seção "com hardware" está bloqueada (sem console)
│   ├── split.md          branches split/* e como virar repositório próprio
│   ├── tripleoxygen_wiki_*.md   espelhos do wiki (fonte de campo)
│   ├── ex_dev_emails_*.md, moon_gbatemp_summary_*.md, testes_hardware.md
│   ├── edl_probe.md      sonda EDL/JTAG
│   └── z2shell_crosscheck.md    auditoria do material importado do Z2Shell
├── re/
│   ├── notes.md          registro mestre (§1–§53)
│   ├── decomp_61u_cluster.c     cluster descompilado
│   ├── ghidra_scripts/          scripts headless
│   └── strings_61u_*.txt        strings filtradas
├── tools/
│   ├── tests/golden.py   ★ suíte de regressão (11 casos rápidos + 1 lento)
│   ├── refs.py           chamadores de uma função (prova alcançabilidade)
│   ├── find_str_refs.py  referências a string/endereço (ADR, lit, movw/movt, PLT)
│   ├── audit_refs.py     varredura exaustiva (fecha negativo; ~2 min por alvo)
│   ├── dis.py            desmonta em paddr (--arm para ARM)
│   ├── disx.py           idem, resolvendo ADR/literal para valor e string
│   ├── rdm_svc_map.py    dispatcher RDEVMAP da AMSS: 16 procedimentos + delegações (§52)
│   ├── efs2_tree.py      árvore de diretórios de uma partição EFS2 do dump (§53)
│   ├── rdm_map_probe.py  decodifica a captura do arquivo RDM_DEV_MAP (Teste 7)
│   ├── rex_topology.py   tarefas REX: dono (arquivo-fonte) de cada TCB (§54)
│   ├── validate.py       checagem de formato (não é keygen — a trilha morreu)
│   ├── diag_fuzz.py      quadros QCDM/DIAG (⚠ nunca rodou em console)
│   ├── hunt_refs.py, prove_overflow.py, make_evil_sd.py, bad_sd.py
├── firmware/             symlinks para as imagens 1.1.2 (APPS + AMSS) e strings
├── data/                 10 pares IMEI↔chave, chaves/IMEIs soltos e imagens de SD do
│                         trilho BadSDCard (evil*.zip)
├── 61u.key.bad           controle negativo (14×A) para bancada
├── BadSDCard/            trilho do cartão (LFN/FAT32) — **homebrew, não desbloqueio**
├── BadZeeSIMCard/        projeto irmão: design de sistema (USIM emulado) — EN
├── out/                  artefatos gerados (imagens de SD .raw.zst + metadados .json)
├── external/z2shell/     material importado (licença em PROVENANCE.md)
└── external/upstream/    submódulo SterTheStar/Z2Shell
```

## Começar

```bash
# ★ a suíte é o que impede um negativo falso de virar conclusão
python3 tools/tests/golden.py            # 11 casos rápidos, ~5 min
python3 tools/tests/golden.py --slow     # + censo do fs_remove, ~7 min

# quem chama uma função? (0 hits = inalcançável, ex.: o usb.key de 1.1.2)
python3 tools/refs.py firmware/1.1.2_APPS.bin 0x108d081c

# onde uma string é usada? (é o que acha os literais da chave)
python3 tools/find_str_refs.py firmware/1.1.2_APPS.bin --str "fs:/card0/61u.key"

# desmontar
python3 tools/dis.py 0x108d081c 40
```

Dependências: Python 3, `capstone`, `unicorn` (só para `prove_overflow.py`). As imagens
ficam em `~/projects/zeebo-lle/nand/`, e `firmware/` guarda **symlinks absolutos** para
elas — num clone limpo os links não resolvem até você criar esse caminho (ou apontar os
links para o seu dump).

## O núcleo: `check_61u_key` (`0x108D081C`)

```
0x108D081E  OEMFS_Test("fs:/mcp/61u.key")      ; resolve + stat da cópia interna
            != 0  →  assign(0, 6) e retorna    ; FAIL-OPEN: arquivo ausente libera
0x108D0834  OEMFS_Test("fs:/card0/61u.key")    ; cópia do cartão
            != 0  →  assign(0, 0)              ; NULL DEV: fecha a porta
0x108D083E  lê a interna  →  buffer A
0x108D0848  lê a do cartão →  buffer B
0x108D085E  strcmp(A, B)
            igual    →  assign(0, 6)           ; 6 = "USB SER1" na RDM_DEV_MAP
            diferente→  assign(0, 0)           ; NULL DEV
```

- `0x10AF1534` = **`OEMFS_Test`** (nome vem do próprio log, `"OEMFS_Test(%s)"`): devolve
  `0x0D` quando o caminho não resolve — é o código que produz o fail-open.
- A checagem roda na **inicialização do cartão** (`fn~0x108D25C2`, loga
  `"Initialization CardStatus = %d"`), não num applet.
- `rdm_assign_port` tem **30 call sites** no APPS (dois veneers de 23 e 5, mais 2 diretos),
  e os argumentos vêm de configuração em runtime — o mapa de portas é configuração, não
  constante.

## Vocabulário (usar sempre assim)

| termo | o que é |
|---|---|
| **eNAND** | o chip de 1 GB que guarda o sistema |
| **EFS** | o sistema de arquivos do console (servido pelo AMSS) |
| **`fs:/mcp`** | nome BREW da **raiz** do EFS — `fs:/mcp/61u.key` é `/61u.key` |
| **`/card0`** | o cartão SD externo |
| **imagem** | dump da eNAND gravado num cartão (kit de clone) |

## Rotas, e onde cada uma parou

| rota | estado |
|---|---|
| Gerar a chave a partir do IMEI | **morta** — `strcmp` sem keygen; valor é arbitrário |
| Chave no cartão igual à interna | [I] funciona; depende de saber a interna |
| Apagar a interna (fail-open) | [I] provado no binário; falta bancada (é o Teste 6) |
| `AT+LCTUSBLOCK` grava a chave | [I] grava verbatim, apaga antes; **partição alvo não resolvida** (§39b) |
| `AT+LCTUSBDISABLE` | [I] chama o hook de enable do AUXSETTINGS **sem** tocar na chave; depende de haver canal AT |
| Port Map via AUXSETTINGS | [D] documentado no wiki; exige BREW/JTAG |
| Persistência do Port Map | [H] o `rdevmap` da AMSS abre/cria arquivo EFS; achar o caminho exige Ghidra (A5) |
| `usb.key` vazio (receita do wiki) | **morta em 1.1.2** — zero chamadores; era de 1.1.1 |
| Canal AT antes do DIAG | **não é determinável estaticamente** — é o teste de bancada que decide |

## O que mudou de valor nos últimos dias

- O mapa de portas tem nome e lugar: arquivo `RDM_DEV_MAP` na **raiz da EFS do modem**,
  reescrito 14 vezes no dump 1.1.2 — e quem o lê no cluster rdm fala com uma fila Rex, não
  com a EFS (§53). O formato do conteúdo ainda não saiu (journal do EFS2).
- O serviço RDEVMAP foi localizado sem Ghidra: `prog 0x30000010`, dispatcher `0x172e2450`,
  16 procedimentos — e ele **delega** ao callback `0x31000010` servido pelo APPS. A
  implementação viva do rdm (`0x16e06xxx`) não chama EFS, então a persistência do mapa
  mora no APPS (AUXSETTINGS) ou na segunda cópia do `rdevmap.c` (§52).
- `mcp` não é pasta: é a raiz. Reconcilia o que o Pedro vê no RevSkills com o que o
  firmware lê (§50b).
- RevSkills **não pede SPC** para ler nem gravar arquivo interno (§50a) [D] — o gate que
  aparecia em fóruns de BREW não se aplica a este console.
- O log é uma péssima âncora: três mensagens do Port Map e a do registro de comandos AT
  apontam para registros que nada carrega. Quando a string só tem ponteiro `dat`, o
  caminho é por comportamento, não por xref.

O plano completo, com e sem hardware, está em `docs/BACKLOG.md`. Os dois trilhos separados
(BadSDCard, BadZeeSIMCard) têm branches prontos em `origin/split/*` — ver `docs/split.md`.

## Dados

10 pares IMEI↔chave (`data/spreadsheet.csv`), 3 chaves sem IMEI, 2 IMEIs sem chave. Uma
chave duplicada (`3ulp223EpFKhDT`) para dois IMEIs. O alfabeto tem viés de maiúsculas; não
há estrutura de timestamp nem CRC. `61s.dat` é PIN de SIM, não tem relação.

## Para a comunidade

- `docs/nota_publica.md` — o que está provado, o que é lenda, e dois pedidos (pares de
  chave e um console descartável para bancada). É o texto para postar no grupo.
- `docs/kit_de_clone.md` — o que se sabe sobre trocar a eNAND por um adaptador de SD, e
  as quatro lacunas que só quem já fez pode fechar (diagrama de ligação, part number,
  versão de firmware, teste do fail-open).

## Recursos

- TripleOxygen Wiki: https://www.tripleoxygen.net/wiki/console/zeebo/61u.key
- Dumps do console: https://www.tripleoxygen.net/files/devices/zeebo/dump/
- Planilha de pares: https://docs.google.com/spreadsheets/d/1Rd9UGbUBCqipReINDDyM0gFQITxU_hE3l5IxNtlvLV8
- Thread do GBAtemp (descoberta do strcmp): https://gbatemp.net/threads/im-trying-to-figure-out-a-more-practical-and-easy-way-to-unlock-jailbreak-zeebo-consoles.653809/
- Z2Shell: https://github.com/SterTheStar/Z2Shell (material em `external/z2shell/`,
  licença em `PROVENANCE.md`)

## Licença

Pesquisa e preservação de hardware abandonado. O Zeebo é um console descontinuado. As
imagens do firmware **não** estão no repositório: `firmware/` guarda symlinks para o seu
dump local, e o que está versionado são extratos de strings derivados delas, para
análise. O material importado do Z2Shell mantém a licença de origem — confira antes de
reaproveitar.
