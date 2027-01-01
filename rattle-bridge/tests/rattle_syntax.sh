#!/bin/bash
# rattle_syntax.sh RATTLE FILE.rt...: parses files with the reference front end of Rattle, which AnTT runs.
#
# RATTLE is a checkout of github.com/anthropics/rattle whose AnTT is built (cd antt && cargo build --release).
# This checks the syntax alone. It doesn't resolve names, check types or prove anything.
set -euo pipefail
export LC_ALL=C ANTT=${ANTT:-$1/antt/target/release/antt}
rattle=$(realpath "$1/rattle")
shift
files=() && for f; do files+=("$(realpath "$f")"); done
here=$rattle/reference/stage0
"$rattle/reference/mounts/generate.sh" --check
"$rattle/bootstrap/mounts/generate.sh"
work=$(mktemp -d) && trap 'rm -r "$work"' EXIT
mkdir "$work/src" && cd "$work"
# The project file is made as stage0.sh makes it.
sed "s|: \"\\([.m]\\)|: \"$here/../\\1|; s|\"RattleReference\"|\"Build\"|
  s|\"mounts\": {|& \"RattleReference\": \"$here/..\", \"RattleStage0\": \"$here\",\
 \"RattleMini\": \"$here/../../bootstrap/backend\", \"RattleMiniProof\": \"$here/../../bootstrap/proof\",\
 $(for it in link linux object; do printf '"Rattle.%s": "%s",' $it "$here/../../build/mounts/$it"; done)|" \
  "$here/../antt-project.json" > antt-project.json
touch src/Lib.antt
# `unread` is `bodies` of compiler/syntax/specs/Programs.antt, which can't be imported from here.
# It keeps the text of each body that doesn't parse.
{ cat "$here/imports"
  cat <<'END'
use Rattle.syntax.specs.Grammar as Grammar
use Rattle.syntax.specs.Input as Input

abbrev unread : {s : A.Sort} → A.Ast s → List (List ℕ)
unread (A.function_item _ _ _ _ _ _ _ (some input)) =
    elim (Grammar.body input) [ some _ ↦ [] | none ↦ [ Input.joined input ] ]
unread (A.trait_item _ _ _ _ members) = unread members
unread (A.impl_item _ _ _ _ _ _ members) = unread members
unread (A.module_item _ (A.some items)) = unread items
unread (A.declared _ _ _ what) = unread what
unread (A.cons first rest) = unread first ++ unread rest
unread _ = []

END
} > imports
export imports=$work/imports
source "$rattle/bootstrap/modules.sh"
bytes() { echo "joined [ $(od -An -v -tu1 -w64 | sed -E 's/ +/, /g; s/^,(.*)/[\1 ],/') ]"; }

# The grammar leaves the bodies of functions unread, so each is parsed too. What a macro is passed stays unread.
check() {
  local n=$1 file=$2 out
  echo "elim (Grammar.file ($(bytes < "$file"))) [ none ↦ [ text \"the items\" ] | some items ↦ unread items ]" |
    evaluate "Syntax$n" 'List (List ℕ)' > /dev/null 2>&1 || { echo "ERROR: $file"; head -c 2000 "Syntax$n.log"; return 1; }
  out=$(tr -d '\n' < "Syntax$n")
  [ "$out" != '[]' ] || { echo "parses: $file"; return 0; }
  echo "REFUSED: $file: $(tr -c '0-9\n' ' ' <<< "$out" |
    awk '{ for (i = 1; i <= NF && i < 200; i++) printf "%c", $i + 0 }')"
  return 1
}
export -f check bytes

# Two files that must be refused show that the check works: one is wrong in its items, one in a body.
echo 'fn main( { }' > control1.rt
echo 'impl S { fn f() { let x = ; } }' > control2.rt
files=(control1.rt control2.rt "${files[@]}")
for i in "${!files[@]}"; do echo "$i ${files[i]}"; done |
  xargs -P "$(nproc)" -L 1 bash -c 'check "$0" "$1" > "result$0" || echo "$1" >> refused' || true
if [ "$(cat result0 result1 | grep -c '^REFUSED: control')" != 2 ]; then echo "the check accepts a wrong file" >&2; cat result0 result1; exit 2; fi
for ((i = 2; i < ${#files[@]}; i++)); do cat "result$i"; done
[ "$(wc -l < refused)" = 2 ]
