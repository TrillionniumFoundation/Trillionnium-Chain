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
test "${TRNM_PQ_OPENSSL_VERSION:-}" = 3.5.9
test "$(sha256sum "$TRNM_PQ_OPENSSL" | cut -d' ' -f1)" = "$TRNM_PQ_OPENSSL_SHA256"
test "$OPENSSL_STATIC" = 1
test "$TRNM_PQ_OPENSSL" = "$OPENSSL_DIR/bin/openssl"
out="$(mktemp -d)"
printf 'Observation directory %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/source"
exp=scripts/experiments/submit_representation_v1
# Root-level archive pathspecs can prefetch unrelated evidence blobs in a
# partial clone. Archive only these three trees at the same exact revision.
for path in trillionnium config "$exp"; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/source" -xf -
done
git cat-file blob "$rev:rust-toolchain.toml" > "$out/source/rust-toolchain.toml"
cd "$out/source"
fixture=trillionnium/crates/trnm-pon-node/tests/submit_observation_v1.rs
test ! -e "$fixture"
cp "$exp/submit_observation_v1.rs" "$fixture"
test "$(sha256sum "$fixture" | cut -d' ' -f1)" = c1ec1964bced32270108417e10f0a5a33b937502031360af6a24f21a2c1ae831
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$fixture"
export RUST_TEST_THREADS=1 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=3 CARGO_TARGET_DIR="$out/target"
for n in 1 2 3; do
    cargo +1.95.0 test --release --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
        --features pq-native-openssl --test submit_observation_v1 -- --nocapture > "$out/run$n.log" 2>&1
    grep -Fq 'test result: ok. 1 passed; 0 failed; 0 ignored;' "$out/run$n.log"
    grep -oE 'OBS\{.*$' "$out/run$n.log" | cut -c4- > "$out/measure$n.jsonl"
    test "$(wc -l < "$out/measure$n.jsonl")" = 6
done
python3 -B "$exp/summarize.py" --fresh "$out" | tee "$out/summary.json"
