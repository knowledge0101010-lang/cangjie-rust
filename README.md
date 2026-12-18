# cangjie-rust-archive

Archived. Active development: [cangjie-rust](https://github.com/knowledge0101010-lang/cangjie-rust).
Not an official Cangjie product; the SDK is not redistributed here — see [NOTICE.md](NOTICE.md).

```text
cjh                 CLI wrapper (bash -> python3 -m engine)
engine/             .cjh -> .cj translator
examples/*.cjh      translator inputs
golden/*.cj         expected outputs
scripts/verify.sh   self + golden tests
sketches/           python / rust / cangjie host sketches
smoke_proj/         cjpm smoke project
arkts-rust/         ArkTS / Rust conversion track
```

## usage

Python 3.11+, standard library only:

```bash
./cjh test
./cjh translate examples/01_안녕.cjh
bash scripts/verify.sh --light   # python only
bash scripts/verify.sh           # + cargo / cjpm when available
```

With the official Cangjie SDK 1.0.5 (`cjpm`/`cjc`):

```bash
export CANGJIE_HOME=/path/to/cangjie-official-1.0.5/cangjie
export PATH="$CANGJIE_HOME/bin:$CANGJIE_HOME/tools/bin:$PATH"

./cjh run examples/01_안녕.cjh
```

`run` overwrites `smoke_proj/src/main.cj`. `CHANGHAN_ENVSETUP` opts in to sourcing an SDK env script.
