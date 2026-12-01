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

O carregador lê `0x0C` bytes, confere o magic, lê mais `0x0C`, e o **blob começa em
`0x18`** do arquivo (o resto é lido para um buffer do tamanho `size − hdr[0] − 0x0C`).

Consequência prática: **offset no arquivo = offset no blob + 0x18**.

| campo | arquivo | blob | onde é usado |
|---|---|---|---|
| magic | `0x00` | — | `FUN_000549d4` |
| tamanho declarado | `0x0C` (int) | — | recorte da alocação |
| contagem de materiais | `0x1C` (ushort) | `+0x04` | laço de escrita |
| contagem de hierarquia | `0x20` (int) | `+0x08` | `FUN_0004b750` (`count*0x9c`) |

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
