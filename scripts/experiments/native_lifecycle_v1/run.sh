#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
bash scripts/project-preflight.sh
test -z "$(git status --porcelain)"
test "$(uname -s)" = Linux
test "$(id -u)" != 0
rev="$(git rev-parse HEAD)"
test "$(git rev-parse "$rev:trillionnium")" = a60131473c1c9e2780703eec8b4c58e192b174ce
test "$(git rev-parse "$rev:config")" = e56b6f2600e0af1d4e55e785483fedebca06a251
test "$(git rev-parse "$rev:formal")" = 5a1e73a8fbf7cce822f1a0cc7e53293e4b0cf59e
test "$(git rev-parse "$rev:tests/fixtures")" = fe53b7594ff4345f8923fe5f299acbade4c55a6b
dir=scripts/experiments/native_lifecycle_v1
python3 -OB "$dir/test_analyze.py"
out="$(mktemp -d)"
out="$(cd "$out" && pwd -P)"
printf 'Lifecycle evidence in %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/src"
p=evidence/cell-capacity-release-dc0357-20261109/model
for path in trillionnium config formal tests/fixtures "$dir"; do
    git archive --prefix="$path/" "$rev:$path" | tar -C "$out/src" -xf -
done
for file in rust-toolchain.toml "$p/index.json" "$p/source-inputs.v2.json"; do
    mkdir -p "$out/src/$(dirname "$file")"
    git cat-file blob "$rev:$file" > "$out/src/$file"
done
cd "$out/src"
export CARGO_TARGET_DIR="$out/target" CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=1 CARGO_INCREMENTAL=0
cargo +1.95.0 test --release --locked --manifest-path trillionnium/Cargo.toml \
    -p trnm-pon-node --test local_mempool --test task_lifecycle_v4 \
    --test evaluation_round_observation --no-run --message-format=json > "$out/build.jsonl"
python3 -OB "$dir/launch.py" "$out"
python3 -OB "$dir/analyze.py" "$out/pool" "$out/renew" "$out/eval" | tee "$out/summary.json"
