# BACKLOG — o que fazer, com e sem hardware

Estado de referência: `STATE.md`. Cada item tem esforço estimado e o que ele **destrava**.
Ordem dentro de cada bloco é a de execução, não a de importância.

---

# A. SEM hardware real (estático, documento, código)

## A. Quick wins (≤ 1 dia cada)

| item | esforço | destrava |
|---|---|---|
| A1 | **Commitar o que está no working tree** em blocos legíveis (testes / docs / arquivamento / correções) | 10 min | nada técnico, mas hoje são 9 arquivos e 6 novos sem histórico — risco de perda |
| A2 | Fechar o censo do **segundo veneer `0x11130230`** (o `audit_refs` estourou timeout) | 30 min | completa a tabela de (serviço, dispositivo) do §48b; pode revelar site fora de `0x108D` |
| A3 | Nomear **`0x10AF1534`** (chamado 2× no `check_61u_key` com o caminho, testado contra zero) | 1 h | fecha a única peça sem nome do núcleo; diz se é "existe?" ou "pode abrir?" |
| A4 | Achar a **tabela de nomes de serviço** (`r0` = 0, 1, 4, 5) na AMSS, análoga à `RDM_DEV_MAP` | 1–2 h | interpreta os `rdm_assign_port` de `0x108D5AEE`/`0x108DA22E`; hoje só sabemos o que `6` faz |
| A5 | **Arquivo EFS que persiste o mapa de portas** — o módulo `rdevmap.c` tem as strings `can't create efs file, %d` (`0x143bd88`) e `can't update mapping, %d` (`0x143bda2`) | 2–4 h | **alto valor**: se o mapa é um arquivo, controlá-lo dispensa a chave. Liga ao §31d, que está como hipótese |
| A6 | Mapear os **16 caminhos de `card0`** para a função que usa cada um (§47d) | 2 h | responde de vez "o que o console faz com o cartão", e o que é teste de fábrica |
| A7 | Dois casos-ouro novos na suíte: (a) `0x10B97176` é veneer, não chamador; (b) contiguidade do blob de ACL | 30 min | codifica duas armadilhas que já custaram retratação |

## A. To-dos (dias)

| item | esforço | destrava |
|---|---|---|
| A8 | **Transporte do ATCOP** (§28f): quem alimenta o parser de AT — procurar o dispatch, o port config e o init do DS | 2–4 dias | **é o item que decide o projeto**. Se resolver, o teste de bancada vira confirmação; se não, o projeto vira entrega por hardware |
| A9 | **Trigger do `check_61u_key`** (§37a): quem carrega a base da região `0x108D4E00` e a indexa | 1–2 dias | diz se o check roda no boot por vtable ou se é código pendurado |
| A10 | **FSACL** (§48a): resolver se o blob é política parseada em runtime e se `/mcp` está fora dela | 1 dia | explica o "app com privilégio não lê" do Pedro e diz se existe caminho por aplicação |
| A11 | **Persistência do mapa** (se A5 confirmar): formato, onde grava, se o boot relê | 2 dias | fecha §31d e pode virar a rota keyless "de configuração" |
| A12 | **Kit de clone** documentado: eNAND→adaptador SD, volumes, `flixfile.dat`, fail-open, com o que já está provado | 1–2 dias | entrega de valor imediato à comunidade, sem depender de nada novo |
| A13 | **Corpus**: pedir os 30 pares ao Zeebo Hospital e escrever o teste de colisão de chave | contínuo | única pergunta de dados ainda aberta (lenda da chave global) |

---

# B. COM hardware real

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
| B8 | Apagar `/mcp/61u.key` com DIAG já aberto (RevSkills) e reiniciar sem cartão | **irreversível** | fail-open permanente confirmado em bancada (§30e) |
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
