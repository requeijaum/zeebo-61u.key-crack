# PoC do parser `.qxm` — bancada em zeebx 0.6.0

Documento de retomada: tudo o que é necessário para reproduzir o teste do bug do §61 sem
reabrir a investigação. Se algo aqui envelhecer, o `re/notes.md` §61 é a fonte.

## O que se quer provar

`FUN_00058658` (`QXModelSerialize.c`, dentro de `tectoy.mod`) usa a contagem de materiais
lida do arquivo (`ushort` em `blob+4`) para escrever `count` ponteiros de 4 bytes a partir de
`blob+0x34`, **sem comparar com o fim da alocação**. O blob é alocado com o tamanho
declarado do arquivo (`FUN_0005c1ec`). Então um `.qxm` curto com `count` grande escreve além
do heap.

O teste no emulador responde a três perguntas, nesta ordem:

1. o shell boota e carrega o `.qxm` alterado? (se nem carrega, o caminho não é esse)
2. há corrupção observável (crash, laço, tela branca)?
3. o que fica adjacente ao blob — dá para ver no log/dump a região tocada?

## Layout do arquivo (medido)

O carregador lê `0x0C` bytes, confere o magic, lê mais `0x0C` (onde `hdr[0]` diz o tamanho do
sub-cabeçalho), e o **blob começa em `0x0C + hdr[0]`** — no `stage_top_model.qxm` de fábrica,
`hdr[0] = 0x6C`, então o blob começa em **`0x78`** (`size 0x2B68`, blob = 10992 B).

Consequência prática: **offset no arquivo = offset no blob + `0x0C + hdr[0]`**.

| campo | arquivo (fábrica) | blob | valor de fábrica | onde é usado |
|---|---|---|---|---|
| magic | `0x00` | — | `QX\0\0` | `FUN_000549d4` |
| `hdr[0]` | `0x0C` (int) | — | `0x6C` | recorte da primeira alocação |
| contagem de materiais | `0x7C` (ushort) | `+0x04` | **4** | laço de escrita |
| contagem de hierarquia | `0x80` (int) | `+0x08` | **4** | `FUN_0004b750` (`count*0x9c`) |
| primeiro campo | `0x78` (int) | `+0x00` | `0x1011` | versão/tipo |

## Bancada

    zeebx-headless 0.6.0   out/zeebx060/bin/zeebx-headless
    pacote base            out/qxm-poc/base.zip   (Z-Wheel Brazil Es,Pt + os arquivos de mif)
    config                 out/zeebx060/bin/config-poc.ini  (video none, dump png, destination …/frames)
    frames                 out/qxm-poc/frames/

Comandos:

    cd out/zeebx060/bin
    rm -rf ../../qxm-poc/frames && mkdir -p ../../qxm-poc/frames
    timeout 45 ./zeebx-headless --config=config-poc.ini ../../qxm-poc/base.zip

O `zeebx-headless` não tem `--seconds`: o relógio é o `timeout`. `--version` deve dizer
`zeebx-headless 0.6.0` (o `zeebx` do `~/.local/bin` é 0.3.3 e **não** serve para este teste).

## Preparação da amostra

    cp -r base pocA
    python3 - <<'PY'
    import struct, pathlib
    p = pathlib.Path('pocA/mod/274755/stage_top_model.qxm')
    d = bytearray(p.read_bytes())
    struct.pack_into('<H', d, 0x1C, 0x2000)   # count = 8192 -> 32 KB de escritas
    p.write_bytes(d)
    PY
    (cd pocA && zip -qr ../pocA.zip .)

Escalonar o `count` (256 → 1024 → 8192 → 0xFFFF) para separar "carrega" de "corrompe".

## O que registra o resultado

- log do `zeebx-headless` (exceções, asserts do próprio shell, `Sig failed`, etc.);
- `out/qxm-poc/frames/*.png` — a última imagem antes de qualquer travamento é o dado bruto;
- código de saída do processo (timeout = 124; crash = sinal).

## Limites conhecidos do teste

- O emulador é HLE no nível BREW/AEE: o heap pode ter layout diferente do console, então
  "não crashou" aqui **não** é prova de que no console não crashe (e vice-versa). O que o
  teste decide é se o caminho de parse é atingido e se a escrita sai do blob.
- O `count` controla o **tamanho** do estouro; os **bytes** escritos são `blob+offset`. Para
  virar execução é preciso um objeto adjacente cujo campo seja usado como ponteiro.

## Resultado da primeira rodada (zeebx-headless 0.6.0, 40–45 s cada)

Quadros distintos por hash exaustivo de todos os quadros; "estabiliza" = primeiro quadro a
partir do qual nada mais muda.

| variante | alteração | quadros | distintos | estabiliza | fim |
|---|---|---|---|---|---|
| base | nenhuma | 1674 | 145 | 1673 (não estabiliza) | carrossel 3D animado, "Doom RPG (patched)" |
| pocA | `count` = 0x2000 | 2486 | 4 | 470 | tela branca estática (barra 3G + Z-Credits, sem conteúdo) |
| pocB | `count` = 0xFFFF | 1929 | 3 | 469 | idem |
| pocC | magic `XXXX` | 1923 | 3 | 461 | idem |

Retificação: a primeira versão desta tabela trazia 15 e 3, obtidos por **amostragem**
(`fs[::n//60]`) e escritos como se fossem exatos. A contagem correta é a acima.

Leitura honesta: **o campo é consumido** (mudar só ele muda o comportamento; a base anima e
as três variantes param), mas **o emulador não distingue o estouro do erro limpo** — pocA,
pocB e o controle de magic inválido terminam no mesmo quadro. O heap do HLE é grande e
contíguo, então as escritas além do blob caem em arena livre em vez de derrubar.

Consequência: "tela branca" **não** é prova do overflow (o mesmo acontece com arquivo
inválido). Para provar a escrita fora do blob é preciso instrumentar: build próprio do zeebx
com vigilância de escrita no heap (ou o console com o `.qxm` no lugar).

Nada disso derruba a leitura estática do §61: ela diz que o limite não é checado, e isso o
decomp mostra. O que falta é a medida de quanto isso importa no alvo real.
