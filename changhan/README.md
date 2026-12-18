# changhan

Hangul surface for the Cangjie programming language: a translate layer that emits
official `.cj` source. Not a compiler; not an official Cangjie product. The SDK is
not redistributed here — see [NOTICE.md](NOTICE.md).

```text
.cjh (Hangul)  ->  cjh translate  ->  .cj  ->  cjpm build / run
```

```text
cjh                 CLI wrapper (bash -> python3 -m engine)
engine/             .cjh -> .cj translator, Java target, DSL verifier
examples/*.cjh      translator inputs
golden/*.cj         expected outputs
scripts/verify.sh   self + golden tests
sketches/           python / rust / cangjie host sketches
smoke_proj/         cjpm smoke project
spec/               keyword map, Cangjie vs Rust
```

## usage

```bash
# official Cangjie SDK 1.0.5 (cjpm / cjc)
export CANGJIE_HOME=/path/to/cangjie-official-1.0.5/cangjie
export PATH="$CANGJIE_HOME/bin:$CANGJIE_HOME/tools/bin:$PATH"

./cjh test
./cjh run examples/01_안녕.cjh
bash scripts/verify.sh
```
