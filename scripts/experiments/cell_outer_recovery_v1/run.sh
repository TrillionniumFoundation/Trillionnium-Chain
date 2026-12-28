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
exp=scripts/experiments/cell_outer_recovery_v1
# Root-level archive pathspecs can prefetch unrelated evidence blobs in a
# partial clone. Archive only these three trees at the same exact revision.
for path in trillionnium config "$exp"; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/source" -xf -
done
git cat-file blob "$rev:rust-toolchain.toml" > "$out/source/rust-toolchain.toml"
cd "$out/source"
fixture=trillionnium/crates/trnm-data-availability/tests/outer_local_v1.rs
mkdir -p "$(dirname "$fixture")"
test ! -e "$fixture"
cp "$exp/outer_local_v1.rs" "$fixture"
test "$(sha256sum "$fixture" | cut -d' ' -f1)" = 80e6cd93cbc4f7194401cd9e073a3777f6f0f5de2079efffde470c860a1a8055
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$fixture"
export RUST_TEST_THREADS=1 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR="$out/target"
args=(--release --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --test outer_local_v1)
cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/run1.log" 2>&1
grep -Fq 'test result: ok. 1 passed; 0 failed; 0 ignored;' "$out/run1.log"
grep -oE 'OUTER\{.*$' "$out/run1.log" | cut -c6- > "$out/observed.json"
cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/clippy.log" 2>&1
python3 -B "$exp/verify.py" "$out/observed.json" | tee "$out/accounting.json"
