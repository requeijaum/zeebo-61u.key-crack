# Kit de clone — imagem da eNAND num cartão SD

> Documento da comunidade, compilado por nós. **Nada aqui foi executado por quem escreveu
> este repositório**: o que está marcado [D] vem de relato de terceiros, com nome e data.
> O que está marcado [I] vem da engenharia reversa do firmware (`STATE.md`).
> Serve para duas coisas: dar ao grupo um texto único em vez de relatos espalhados, e
> listar exatamente o que falta para virar receita reproduzível.

## O que é

O Zeebo guarda o sistema numa **eNAND de 1 GB** ([S]
`external/upstream/Z2Shell/research/zeebx-emu/docs/01-hardware.md`; cadeia de boot
PBL → QCSBL → OEMSBL1/2 → APPSBL → APPS/AMSS). O "kit de clone" troca esse chip por um
**adaptador de cartão SD** soldado no lugar dele, com uma imagem do sistema no cartão.
O console passa a bootar do SD.

Vantagem: o chip original sai inteiro e guardado, e o console vira descartável — dá para
errar sem perder o aparelho.

## Quem já fez

- **[D] Layo (2026-11-30):** "quando eu tiro a eNAND e coloco o cartão no lugar da eNAND,
  cai direto no brew. [...] meus Zeebos todos adaptados."
- **[D] Rafael Melo (2026-11-30):** removeu a eNAND "com soprador", soldou o adaptador SD,
  subiu uma imagem (lembra de "3.1.1 ou algo do tipo"), chamou o comando do brew para
  ativar a porta de diagnóstico e reconheceu no Windows 7 com drivers do console. Diz ter
  ficado com 37 centavos de crédito — ou seja, o EFS do console continuou íntegro.
- **[D] Pedro (2026-11-30):** confirma que é o processo normal de desbloqueio e que não
  precisa de JTAG quando se troca a eNAND. Conta também o caso de quem tentou com secador
  e quase perdeu o console.

## Por que funciona (o que a RE acrescenta)

- **[I]** Se a cópia **interna** da chave (`/61u.key`, raiz do EFS) **não existir**, o
  `check_61u_key` abre a porta de diagnóstico por conta própria (fail-open, §30e/§50b). Uma
  imagem de SD **sem** `/61u.key` cai, na prática, no mesmo resultado que a lenda do
  "desbloqueio apagando a chave".
- **[I]** A checagem roda na **inicialização do cartão** (§48k), então não adianta trocar
  arquivos com o console ligado esperando efeito imediato: vale no próximo boot.
- **[D]** Com o cartão no lugar da eNAND, o console tende a cair no **BREW** (Appmgr), o
  que dá acesso ao AUXSETTINGS → `SIO Configuration > Port Map > Diag → USB SER1` — a
  outra forma documentada de ativar a porta, sem chave nenhuma (wiki O3Labs).
- **[I]** Volumes e caminhos: `fs:/mcp` é a **raiz** do EFS do console; `/card0` é o cartão
  SD externo. O `flixfile.dat` é o que o BREW lê para saber o que pode rodar.

## Pré-requisitos

| item | observação |
|---|---|
| Imagem da eNAND | dump de 1.1.2 (ou a versão do seu console). Tamanho tem de casar com o cartão |
| Cartão SD | de qualidade conhecida; o adaptador soldado é o "novo chip" |
| Adaptador eNAND→SD | **é o item sem especificação pública** — ver "o que falta" |
| Estação de solda com ar quente | soprador. **Secador de cabelo não** — há relato de console quase perdido |
| Backup | o chip original sai inteiro e **não pode ser descartado** |

## Passo a passo conceitual

1. **Faça o dump** da eNAND original antes de tudo (JTAG, EDL ou leitura direta do chip).
   Sem dump, não há volta.
2. Remova a eNAND com ar quente.
3. Solde o adaptador de SD nos pads da eNAND.
4. Grave a imagem no cartão. Para desbloquear, a imagem **não deve** conter `/61u.key` (ou
   deve conter a mesma chave do cartão externo, se você quiser o caminho da chave).
5. Ligue. Se cair no BREW, ative o Port Map do DIAG pelo AUXSETTINGS, ou deixe o
   fail-open agir.

## O que falta para virar receita reproduzível

1. **Diagrama de ligação do adaptador** (pino do SD ↔ pino da eNAND). É o item que separa
   "relato" de "procedimento"; sem ele, quem tenta está adivinhando.
2. **Part number / foto do adaptador** que o Layo e o Rafael Melo usaram.
3. **Versão de firmware exata** da imagem que funciona (Rafael Melo fala "3.1.1"; o dump
   do O3Labs é 1.1.2 — são numerações diferentes e isso precisa ser esclarecido).
4. **Confirmar o fail-open na prática**: imagem sem `/61u.key` → DIAG abre no boot?
   É a predição [I] mais forte deste documento e ninguém a testou.

## Riscos

- **Térmico**: ar quente mal usado levanta pad e mata a placa.
- **Irreversível por passo**: se a imagem estiver errada, o console não boota — mas o chip
  original, guardado, ainda permite voltar.
- **Não resolve tudo**: o kit dá acesso ao console; não dá jogo rodando sem assinatura. Isso
  é o `zloader`/bootloader, outro problema (`docs/split.md`, trilha do Z2Shell).
