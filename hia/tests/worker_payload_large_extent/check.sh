#!/usr/bin/env bash
# Boundary-only qualification. Does not start the assigned adapter or submit work.
set -euo pipefail
BASE=4922b9cc847bf82704a73d5dac3ebf57e7940023
TREE=2e1c3a0d7be8c1f3c84f82d7d0549195a1abff50
test "$#" -eq 2 || { echo "usage: bash check.sh CHAIN_CHECKOUT FRESH_OUTPUT" >&2; exit 2; }
SRC=$(realpath -e -- "$1")
OUT=$(realpath -m -- "$2")
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P)
case "$OUT" in "$SRC"|"$SRC"/*|"$HERE"|"$HERE"/*) echo "Output must be outside the source" >&2; exit 2;; esac
test "$(git -C "$SRC" rev-parse "$BASE:trillionnium")" = "$TREE"
test -z "${RUSTFLAGS:-}${CARGO_ENCODED_RUSTFLAGS:-}"
RUSTC=$(realpath -e -- "$(command -v rustc)")
CARGO=$(realpath -e -- "$(command -v cargo)")
export RUSTC
"$RUSTC" -Vv | grep -Fx 'host: x86_64-unknown-linux-gnu' >/dev/null
"$RUSTC" -Vv | grep -Fx 'commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860' >/dev/null
"$CARGO" --version | grep -E '^cargo 1\.95\.0 ' >/dev/null
umask 077
mkdir -- "$OUT"
mkdir -- "$OUT/source"
git -C "$SRC" archive "$BASE" trillionnium hia/src/crypto/sha256_stream.hepta \
  hia/src/worker_agent/execute_payload_digest.hepta hia/toolchain.lock.json |
  tar -x -C "$OUT/source"
WS=$OUT/source/trillionnium
for path in "$WS/Cargo.lock" "$WS/crates/trnm-worker-task-state-boundary/native/payload_selfhost.hex"; do
  test -f "$path" && test ! -L "$path"
done
test "$(sha256sum "$WS/Cargo.lock" | cut -d' ' -f1)" = e7d0f5721da3ff62e70d7a329af24abfa6ef5051a741e85d7199ea6e55da0bf6
bridge=$WS/crates/trnm-worker-task-state-boundary
test "$(sha256sum "$bridge/native/payload_selfhost.hex" | cut -d' ' -f1)" = 4bce1211a39b96b8c8e4a61b4f9d4c0654a5cdc67594505feb59606202e5c76f
mkdir -p "$bridge/tests"
test ! -e "$bridge/tests/payload_large_extent.rs"
cp "$HERE/payload_large_extent.rs" "$bridge/tests/payload_large_extent.rs"
unset TRNM_WORKER_TASK_STATE_PROFILE TRNM_WORKER_PAYLOAD_DIGEST_PROFILE LD_PRELOAD LD_AUDIT
export CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
ROOT=$("$RUSTC" --print sysroot)
export LD_LIBRARY_PATH="$ROOT/lib"
cd "$WS"
run() {
    local mode="$1"
    TRNM_TEST_PAYLOAD_EXTENT_MODE="$mode" "$CARGO" test --offline --locked --manifest-path "$WS/Cargo.toml" \
      --target-dir "$OUT/target" -p trnm-worker-task-state-boundary --test payload_large_extent \
      frozen_payload_extent_only -- --exact --nocapture --test-threads=1 \
      >"$OUT/$mode.stdout" 2>"$OUT/$mode.stderr"
    grep -E '^test result: ok\. 1 passed; 0 failed; 0 ignored;' "$OUT/$mode.stdout" >/dev/null
    test "$(grep -c "payload_extent mode=$mode bytes=" "$OUT/$mode.stdout")" = 4
}
run default
export TRNM_WORKER_PAYLOAD_DIGEST_PROFILE=selfhost
run selected
echo PASS_WORKER_STATIC_PAYLOAD_EXTENT_ONLY
