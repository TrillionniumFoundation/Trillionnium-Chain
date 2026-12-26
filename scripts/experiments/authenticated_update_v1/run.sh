#!/usr/bin/env bash
set -euo pipefail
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
d=scripts/experiments/authenticated_update_v1
p=evidence/cell-capacity-release-dc0357-20261109/model
out="$(mktemp -d /var/tmp/trnm-authenticated.XXXXXXXX)"
printf 'Observation directory %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/src"
for path in trillionnium config formal tests/fixtures "$d" scripts/experiments/repack_release_v1; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/src" -xf -
done
for file in rust-toolchain.toml "$p/index.json" "$p/source-inputs.v2.json"; do
    mkdir -p "$out/src/$(dirname "$file")"
    git cat-file blob "$rev:$file" > "$out/src/$file"
done
cd "$out/src"
base=trillionnium/crates/trnm-data-availability/src/cell/discovery/pq/auth_tests.rs
src="$(dirname "$base")/shard.rs"
test "$(sha256sum "$base"|cut -d' ' -f1)" = 5350337ae4f65eec9296bd29b29921b27219862279c47f1fa08a6a7a7b39f5a6
test ! -e "$src"
cp "$d/shard.rs" "$src"
test "$(sha256sum "$src"|cut -d' ' -f1)" = 4cc9b4c64ff7d75c22825b92a015949cb4f6678fe2644d692714917cbd6b0b00
printf '\n#[path = "shard.rs"]\nmod shard;\n' >> "$base"
test "$(sha256sum "$base"|cut -d' ' -f1)" = 42ead5748b553b4ec77990e695a4e63c374decfdd18822af1765efab16163e52
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$src"
export CARGO_TARGET_DIR="$out/target" CARGO_INCREMENTAL=0 RUST_TEST_THREADS=1 CARGO_BUILD_JOBS=2
args=(--locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --release)
cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/test.log" 2>&1
grep -F 'test result: ok. 943 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' "$out/test.log"
grep -oE 'SHARDS\{.*$' "$out/test.log" | cut -c7- > "$out/result.jsonl"
python3 -OB "$d/test_analyze.py"
python3 -OB "$d/analyze.py" "$out/result.jsonl"
cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/clippy.log" 2>&1
tail -1 "$out/clippy.log"
