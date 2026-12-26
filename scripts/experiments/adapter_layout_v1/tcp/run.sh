#!/usr/bin/env bash
# Run the isolated development fixture in a fresh copy of committed files.
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
cd "$root"
bash scripts/project-preflight.sh
rev="$(git rev-parse HEAD)"
# Control and the persistent-provider TCP_NODELAY revision only.
case "$(git rev-parse HEAD:trillionnium)" in
    08f4428f74855d7731c03c83dc07a225a091312b|a60131473c1c9e2780703eec8b4c58e192b174ce) ;;
    *) echo "Unexpected native tree" >&2; exit 1 ;;
esac
test "$(git rev-parse HEAD:config)" = e56b6f2600e0af1d4e55e785483fedebca06a251
test -z "$(git status --porcelain)"
test "$(uname -s)" = Linux
test "$(id -u)" != 0
out="$(mktemp -d)"
printf 'Observation directory %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/source"
exp=scripts/experiments/adapter_layout_v1
# Root-level archive pathspecs can prefetch unrelated evidence blobs in a
# partial clone. Archive only these three trees at the same exact revision.
for path in trillionnium config "$exp"; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/source" -xf -
done
git cat-file blob "$rev:rust-toolchain.toml" > "$out/source/rust-toolchain.toml"
cd "$out/source"
fixture=trillionnium/crates/trnm-data-availability/tests/layout_fetch_v1.rs
mkdir -p "$(dirname "$fixture")"
test ! -e "$fixture"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/$exp" TRNM_LAYOUT_EXPERIMENT="$out/inputs"
exp="$exp/tcp"
python3 -B "$exp/adapter_inputs.py" "$TRNM_LAYOUT_EXPERIMENT"
cp "$exp/layout_fetch_v1.rs" "$fixture"
test "$(sha256sum "$fixture" | cut -d' ' -f1)" = 1d2f73a07cf6667522445812c5028eaffbfd1e9d113c0329126abc2db699dfcd
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$fixture"
export RUST_TEST_THREADS=1 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR="$out/target"
args=(--release --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --test layout_fetch_v1)
cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/run1.log" 2>&1
grep -Fq 'test result: ok. 1 passed; 0 failed; 0 ignored;' "$out/run1.log"
grep -oE 'CELLTCP\{.*$' "$out/run1.log" | cut -c8- > "$TRNM_LAYOUT_EXPERIMENT/trial1.jsonl"
cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/clippy.log" 2>&1
python3 -B "$exp/summarize.py" "$TRNM_LAYOUT_EXPERIMENT" | tee "$out/accounting.json"
