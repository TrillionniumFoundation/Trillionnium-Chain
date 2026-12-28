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
fixture=trillionnium/crates/trnm-data-availability/tests/resident_warm_v1.rs
mkdir -p "$(dirname "$fixture")"
test ! -e "$fixture"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/$exp" TRNM_LAYOUT_EXPERIMENT="$out/inputs"
exp="$exp/resident"
python3 -B "$exp/../tcp/adapter_inputs.py" "$TRNM_LAYOUT_EXPERIMENT"
python3 -B "$exp/resident_inputs.py" "$TRNM_LAYOUT_EXPERIMENT"

export RUST_TEST_THREADS=1 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR="$out/target"
python3 -B "$exp/crossover.py" "$out/comparison"
python3 -B "$exp/socket_results.py" "$out/comparison/paired.jsonl" | tee "$out/comparison/summary.json"
