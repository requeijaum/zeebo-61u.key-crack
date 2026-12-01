# Separação das trilhas (BadSDCard / BadZeeSIMCard)

Decisão: este repositório é sobre **o desbloqueio da 61u.key**. As outras duas trilhas
resolvem outro problema e, misturadas, herdam bloqueios que não são delas — o
`BadSDCard` (exploit de FAT/LFN) é rota de **homebrew**, não de desbloqueio, e depende do
mesmo gate EM/DIAG que trava o resto (`re/notes.md` §45i).

Os históricos foram separados e **publicados como branches** em 2026-11-30 (`origin/split/*`);
ainda não existem como repositórios próprios. Sem tocar no `master`:

```bash
git branch --list 'split/*'
#   split/badsdcard    6 commits, README.md na raiz
#   split/badzeesim    6 commits, árvore completa do design
```

Cada branch contém **apenas** a pasta correspondente, com o histórico de commits que a
mexeu. Nada foi reescrito no branch atual.

## Para publicar como repositório próprio

> Estado: os dois branches já estão no `origin`. Falta só criar o repositório novo e empurrar
> o branch como `main` dele — o procedimento abaixo, verificado em 2026-11-30.

Só com pedido explícito (regra do projeto: não criar/publicar repo sem ordem). O caminho
seguro é publicar o branch como `main` de um repositório novo:

```bash
cd /home/rafaelfrequiao/projects
git clone --branch split/badsdcard --single-branch \
    /home/rafaelfrequiao/projects/zeebo-61u.key-crack badsdcard
cd badsdcard
git remote remove origin
git branch -m split/badsdcard main
# conferir: precisa haver LICENSE (o material do Z2Shell não tem uma — ver
# external/z2shell/PROVENANCE.md) antes de tornar público qualquer coisa que o use
```

O mesmo com `split/badzeesim` para o `badzeesim`.

## Depois de publicar

1. Marcar as pastas neste repo como ponteiro (`BadSDCard/README.md` com uma linha
   "movido para <url>") ou removê-las com `git rm -r`, mantendo o branch `split/*` como
   fonte do histórico.
2. Se quiser histórico único, `git subtree add --prefix=BadSDCard <url> main` em vez de
   manter cópia — mas isso volta a acoplar os dois projetos; a recomendação é não.

## O que continua aqui

- `re/`, `tools/`, `docs/`, `data/`, `firmware/` (symlinks), `STATE.md`.
- `BadZeeSIMCard/` continua fisicamente neste repo até a publicação; o design já está
  pronto e o branch está separado, então nada bloqueia.
