#!/usr/bin/env bash
# Usage: bash observe.sh <V10b> <complete pinned external source> <new private output> <dev|release>
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$1" && pwd)
upstream=$(cd "$2" && pwd)
mode=$4
case "$mode" in
    dev) flags=(); profile=debug ;;
    release) flags=(--release); profile=release ;;
    *) exit 2 ;;
esac
rev=7f00287d4b0a1a6af9bc55d33b002afc1de5556c
test "$(git -C "$root" rev-parse HEAD)" = "$rev"
test -z "$(git -C "$root" status --porcelain)"
test "$(rustc -V | cut -d' ' -f2)" = '1.95.0'
test "$(cargo -V | cut -d' ' -f2)" = '1.95.0'
mkdir "$3"
out=$(cd "$3" && pwd)
cd "$root"
bash scripts/project-preflight.sh --audit
export PYTHONDONTWRITEBYTECODE=1 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
export CARGO_TARGET_DIR="$out/target"
record(){
    local name=$1
    shift
    python3 -B scripts/ci/record_pq_native_command.py --kind head --candidate "$rev" \
        --tested "$rev" --label "$name" --output "$out" -- "$@"
}
crypto=trillionnium/crates/trnm-crypto-primitives
args=(--locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives)
if [ "$mode" = dev ]; then
    record initial cargo build "${args[@]}" --example pq_message_oracle
fi
record metadata cargo metadata --locked --manifest-path trillionnium/Cargo.toml --format-version 1
record artifacts cargo build "${flags[@]}" "${args[@]}" --message-format json --example pq_message_oracle
exe="$CARGO_TARGET_DIR/$profile/examples/pq_message_oracle"
sha256sum "$exe" > "$out/binary.sha256"
record differential python3 "$crypto/tests/independent_backend/mldsa_native_differential.py" \
    --source "$upstream" --chain-oracle "$exe" \
    --wycheproof "$crypto/tests/fixtures/wycheproof/mldsa_65_verify_test.json" \
    --build-dir "$out/c-build" --report "$out/result.json"
sha256sum -c "$out/binary.sha256"
python3 -B "$scripts/bind.py" "$root" "$out" > "$out/observed.json"
