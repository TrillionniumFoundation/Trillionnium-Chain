#!/usr/bin/env bash
# Local integration experiment. Only the fresh test copy gains an extra module.
set -euo pipefail
case "$#:${1:-}" in
    0:) expected=5 ;;
    1:--online) expected=6 ;;
    *) echo "Use run.sh [--online]" >&2; exit 2 ;;
esac
cd "$(git rev-parse --show-toplevel)"
bash scripts/project-preflight.sh
test -z "$(git status --porcelain)"
test "$(uname -s)" = Linux
test "$(id -u)" != 0
rev="$(git rev-parse HEAD)"
test "$(git rev-parse "$rev:trillionnium")" = a60131473c1c9e2780703eec8b4c58e192b174ce
test "$(git rev-parse "$rev:config")" = e56b6f2600e0af1d4e55e785483fedebca06a251
test "$(git rev-parse "$rev:formal")" = 5a1e73a8fbf7cce822f1a0cc7e53293e4b0cf59e
d=scripts/experiments/native_fork_cell_v1
p=evidence/cell-capacity-release-dc0357-20261109/model
out="$(mktemp -d)"
printf 'Observation directory %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/src"
for path in trillionnium config formal "$d"; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/src" -xf -
done
for file in rust-toolchain.toml "$p/index.json" "$p/source-inputs.v2.json"; do
    mkdir -p "$out/src/$(dirname "$file")"
    git cat-file blob "$rev:$file" > "$out/src/$file"
done
cd "$out/src"
tests=trillionnium/crates/trnm-pon-node/tests
base="$tests/model_composition_v6.rs"
src="$tests/paired_read/mod.rs"
test "$(sha256sum "$base" | cut -d' ' -f1)" = c9468dde34e4b83bf1630c3b65d8bad09539b08553b53969103858f697da5dba
mkdir "$tests/paired_read"
cp "$d/paired_read.rs" "$src"
test "$(sha256sum "$src" | cut -d' ' -f1)" = 36e8d7bdd2182d2642eab8fe2680b5de9a8987e52f9fe03af6fb8e9a849c10a0
printf '\nmod paired_read;\n' >> "$base"
test "$(sha256sum "$base" | cut -d' ' -f1)" = aa0a8aefaf0745df821e201f7eccd54e25ff93065682a17821ca7e1704d1c402
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$src"
if ((expected == 6)); then
    live="$tests/paired_read/online.rs"
    cp "$d/online/online.rs" "$live"
    test "$(sha256sum "$live" | cut -d' ' -f1)" = f2b6afee173b6e126a86200bba4c65f166b1ff296e516ae4d229f03c853d7c75
    printf '\nmod online;\n' >> "$src"
    test "$(sha256sum "$src" | cut -d' ' -f1)" = 0cd4cef5f9038ed1e5686dd6b5fcd6b73c7223efc6b94e5a4f97295be18b3a9b
    rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$live"
fi
export CARGO_TARGET_DIR="$out/target" CARGO_INCREMENTAL=0 RUST_TEST_THREADS=1
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_BUILD_JOBS=2
args=(--locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test model_composition_v6)
cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/test.log" 2>&1
grep -Fq "test result: ok. $expected passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" "$out/test.log"
grep -oE 'FORKCELL\{.*$' "$out/test.log" | cut -c9- > "$out/result.json"
python3 -OB "$d/readback.py" "$out/result.json"
python3 -OB "$d/test_readback.py"
if ((expected == 6)); then
    grep -oE 'LIVECELL\{.*$' "$out/test.log" | cut -c9- > "$out/live.json"
    python3 -OB "$d/online/analyze.py" "$out/live.json"
    python3 -OB "$d/online/test_live.py"
fi
cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/clippy.log" 2>&1
tail -1 "$out/clippy.log"
