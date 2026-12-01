# Pedido: duas capturas do `RDM_DEV_MAP` num Zeebo com DIAG aberto / Request: two captures

> Este documento existe porque o projeto **não tem console físico**. Todo o resto do
> trabalho é estático (binário + dump de NAND). Este é o único pedido de bancada que
> continua valendo, e ele é curto, reversível e não destrutivo.
>
> Status em `STATE.md` §2/§3 e `re/notes.md` §53. Contexto em três linhas: o mapa de
> portas (quem vai para qual saída: `Diag → USB SER1`, `Diag → UART1`…) persiste num
> arquivo chamado `RDM_DEV_MAP`, na raiz da EFS do modem; na imagem 1.1.2 o dirent existe
> (30 cópias) mas o conteúdo **não foi localizado** no dump — não se sabe se está vazio;
> o formato do conteúdo é a última peça que falta para saber se dá para escrevê-lo.

---

## O que precisamos (qualquer pessoa com Zeebo + RevSkills)

**Pré-requisito:** acesso ao EFS pela porta DIAG já aberta (o mesmo acesso que o
RevSkills usa para listar e gravar arquivos internos — não pede SPC).

1. **Captura A — estado atual**
   - No RevSkills, abra a árvore de arquivos internos e procure **`RDM_DEV_MAP`**
     (maiúsculas, sem barra; ele fica na **raiz** da EFS do modem).
   - **Anote o volume/partição** em que ele aparece na ferramenta — isso nós não sabemos.
   - Salve o arquivo como `rdm_dev_map_a.bin` e anote o tamanho em bytes.

2. **Captura B — depois de mudar o mapa**
   - No console: **Ajustes → SIO Configuration → Port Map → Diag**. Troque de `USB SER1`
     para **`UART1`** (ou outro que exista na lista). O console mostra
     "Port Map Changed, Please Reset the Phone".
   - Reinicie o console.
   - Salve o mesmo arquivo como `rdm_dev_map_b.bin` e anote o tamanho.

3. **(Opcional, 1 minuto) lista da raiz**
   - Salve a listagem da raiz da EFS (nomes + tamanhos) como texto.

4. **(Opcional, se você quiser desfazer)** volte o Port Map para `USB SER1` e reinicie.
   Nada é apagado; a troca é reversível pelo mesmo menu.

**Se o arquivo não existir ou vier com 0 byte nas duas capturas**, isso também é
resultado: significa que o mapa só é criado quando o ajuste é mexido — e aí precisamos
que a captura B seja feita *depois* de reiniciar com o ajuste novo.

## O que NÃO pedimos

- Nada de apagar `61u.key`, nada de `AT+LCTUSBLOCK`, nada de abrir o aparelho.
- Nada de IMEI, serial ou dado pessoal. O arquivo do mapa não contém identificador —
  o que ele guarda são ids de dispositivo (0 a 23), e nós já temos a tabela de nomes.

## O que devolvemos

- O formato do arquivo decodificado, com a tabela de 24 nomes (`NULL DEV`, `UART1`,
  `USB SER1`, …) e o que cada byte significa.
- O script `tools/rdm_map_probe.py` já está pronto para ler a captura.
- Crédito no `README.md` do projeto, se você quiser.

---

# English (short version)

We need two files from a Zeebo whose DIAG port is already open (the usual RevSkills EFS
access; no SPC):

1. `RDM_DEV_MAP` from the **root of the modem EFS** → save as `rdm_dev_map_a.bin`,
   and tell us **which volume/partition** the tool shows it under.
2. Change **Settings → SIO Configuration → Port Map → Diag** from `USB SER1` to `UART1`,
   reboot, save the same file as `rdm_dev_map_b.bin`.

If it is missing or 0 bytes both times, please still send that: it means the map is only
created after a change, and the second capture (after the reboot) is what we need.

Nothing is deleted; switching the Port Map back is all it takes to undo. No IMEI, no
serial, no personal data — the file only stores device ids (0–23).

In return: the decoded format, the probe script (`tools/rdm_map_probe.py`), and credit in
the README if you want it.
