# BACKLOG — o que fazer, com e sem hardware

Estado de referência: `STATE.md`. Cada item tem esforço estimado e o que ele **destrava**.
Ordem dentro de cada bloco é a de execução, não a de importância.

---

# A. SEM hardware real (estático, documento, código)

## A. Quick wins (≤ 1 dia cada)

| item | esforço | destrava |
|---|---|---|
| A1 | ~~Commitar o working tree~~ — **FEITO** em 3 commits (`beaabcf`, `0374794`, `e73b75a`) | 10 min | histórico limpo |
| A2 | ~~Censo do segundo veneer~~ — **FEITO** (§48g): 5 sites, total 30; um deles atribui UART1 | 30 min | mapa configurável em runtime confirmado |
| A3 | ~~Nomear `0x10AF1534`~~ — **FEITO** (§48f): é **`OEMFS_Test`**; st[4]=status, st[5]=existe | 1 h | fail-open explicado com nome e código de erro (`0x0D`) |
| A4 | ~~Tabela de nomes de serviço~~ — **NÃO EXISTE**: só os dispositivos têm tabela (`RDM_DEV_MAP`); os serviços aparecem apenas como `%d` em assertion. Nomeá-los exigiria o header da Qualcomm | 1 h (gasto) | resta inferir pelo contexto do chamador |
| A5 | **Arquivo que persiste o mapa** — **fechado §53/§53g**: `RDM_DEV_MAP`, raiz da EFS do modem, **vazio** na imagem 1.1.2 (sem registro `n` nem inode 0x4D). Não há "mapa de fábrica" a copiar; a pergunta virou **quem pode gravar ~384 B na EFS do modem** | 1 dia (captura no console onde o Port Map já foi mexido) | se o formato for simples, escrever o mapa direto dispensa a chave |
| A5b | **EFS2: montar payload de arquivo grande a partir do dump** — continua bloqueado (o registro de inode com lista de páginas não aparece neste volume; caso-ouro é a `tectoy.ttf` no `EFS2APPS`, cuja lista é conhecida). Deixou de ser caminho para o mapa (que está vazio), mas serve a qualquer artefato de EFS | 3–5 dias | lê arquivos de EFS do dump sem console |
| A6 | Mapear os **16 caminhos de `card0`** para a função que usa cada um (§47d) | 2 h | responde de vez "o que o console faz com o cartão", e o que é teste de fábrica |
| A7 | ~~Casos-ouro novos~~ — **FEITO** (parcial): contiguidade do blob de ACL virou caso `data/acl-blob-contiguous`; falta o caso do veneer | 30 min | armadilha do blob codificada |

## A. To-dos (dias)

| item | esforço | destrava |
|---|---|---|
| A8 | **Transporte do ATCOP** — **NÃO É ESTÁTICO** (§48h): tabela sem referência direta, log de registro morto, mapa configurável em runtime. Reclassificado como teste de bancada (B3) | — | deixou de ser item de análise |
| A9 | **Trigger do `check_61u_key`** — **RESOLVIDO** (§48k): é a init do cartão, `fn~0x108D25C2`. Resta saber se a init roda em inserção a quente (virou Teste 2b) | feito | check roda no caminho de cartão, não em applet |
| A10 | **FSACL** (§48a): resolver se o blob é política parseada em runtime e se `/mcp` está fora dela | 1 dia | explica o "app com privilégio não lê" do Pedro e diz se existe caminho por aplicação |
| A11 | **Persistência do mapa** (se A5 confirmar): formato, onde grava, se o boot relê | 2 dias | fecha §31d e pode virar a rota keyless "de configuração" |
| A12 | ~~Kit de clone~~ — **FEITO**: `docs/kit_de_clone.md`. Falta o que só a comunidade tem: diagrama de ligação do adaptador, part number e a versão de firmware exata | 1 dia | entrega imediata; lista de lacunas explícita |
| A13 | **Corpus**: pedir os 30 pares ao Zeebo Hospital e escrever o teste de colisão de chave | contínuo | única pergunta de dados ainda aberta (lenda da chave global) |

---

# B. COM hardware real — **BLOQUEADO: o projeto não tem console** (2026-12-01)

Nada nesta seção pode ser executado por quem mantém o repositório. Duas saídas:
(a) alguém da comunidade roda `docs/valor_ausente.md`… não: roda `docs/pedido_captura_rdm_map.md`
(2 capturas, reversível) e devolve os arquivos; (b) um console doado/emprestado.
Até lá, o trabalho anda por análise estática (ver seção A) e emulação.

Pré-requisito: `docs/dia_do_console.md` preenchido, com o campo "é descartável?" respondido.

## B. Quick wins (uma sessão, risco ~zero)

| item | esforço | destrava |
|---|---|---|
| B1 | **Baseline sem cartão**: `lsusb` a cada 5 s por 60 s | 10 min | existe rota sem chave? |
| B2 | **Controle negativo**: SD com `61u.key.bad` (`AAAAAAAAAAAAAA`) | 10 min | confirma que "diferente" fecha ativamente (`NULL DEV`) |
| B3 | **Varredura de portas AT** com DIAG fechado: enumerar USB, tentar `AT` em cada tty, e nos pads UART | 1–2 h | **o teste mais importante do projeto** |
| B4 | Registrar firmware, IMEI e se a chave interna existe (se algum acesso abrir) | 20 min | dá contexto a todo resultado; sem isso um nulo é ambíguo |
| B5 | Conferir bancada: fonte estável, TV-out funcionando, cartão FAT32 conhecido-bom | 30 min | evita confundir falha de bancada com resultado negativo |

## B. To-dos (dependem de B3)

| item | risco | destrava |
|---|---|---|
| B6 | `AT+LCTUSBDISABLE` — chama o hook de enable do AUXSETTINGS sem tocar na chave (§48) | baixo (`/usb.key` é inerte em 1.1.2) | unlock sem chave |
| B7 | `AT+LCTUSBLOCK="AAAAAAAAAAAAAA"` + cartão com a mesma string | **alto** (apaga a chave interna antes de gravar, §47) | unlock por escrita + responde a partição alvo (§39b) |
| B8 | Apagar `/61u.key` na raiz do EFS com DIAG já aberto (RevSkills, **sem SPC** — §50a) e reiniciar sem cartão | **irreversível** | fail-open permanente confirmado em bancada (§30e) |
| B9 | Autocópia: num console já aberto, plantar o marcador e ler `fs:/mcp/lctsys/sdautocopy.log` | baixo | fecha §45g/§45i (EM/DIAG ou boot) |
| B10 | Validar o **kit de clone** (imagem de eNAND + adaptador SD) num console descartável | médio (solda) | entrega de valor real à comunidade |
| B11 | Sonda **EDL/JTAG** (`docs/edl_probe.md`) | médio | se B3 falhar, é a última rota de software-ish |

---

# Ordem recomendada

1. **A1** (commit) — 10 min, protege o trabalho de hoje.
2. **A8** (transporte do AT) — 2–4 dias. É o único item estático que muda o desenho do dia
   de bancada; fazer antes de B3 evita chegar na bancada sem saber o que procurar.
3. **A5** (arquivo do mapa de portas) — barato, alto valor, e pode abrir uma rota nova.
4. **B1–B3** assim que houver console — independentemente de A8 terminar.
5. **A12** (kit de clone) em paralelo: é entrega, não pesquisa.

# O que NÃO fazer

- Não reabrir keygen (A1 do `STATE.md` §5).
- Não rodar B7/B8 em console que não seja descartável: os dois são irreversíveis por desenho.
- Não publicar nada que use `external/z2shell/` sem `LICENSE` (ver `PROVENANCE.md`).
- Não tratar "nada aconteceu" como resultado sem ter registrado `lsusb` e versão de firmware.
