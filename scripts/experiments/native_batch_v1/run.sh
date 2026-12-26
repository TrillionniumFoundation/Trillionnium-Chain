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
dir=scripts/experiments/native_batch_v1
python3 -OB "$dir/test_analyze.py"
out="$(mktemp -d)"
out="$(cd "$out" && pwd -P)"
printf 'Batch evidence in %s\n' "$out"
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
base=trillionnium/crates/trnm-pon-node/tests/local_mempool.rs
dest="$(dirname "$base")/width"
test "$(sha256sum "$base" | cut -d' ' -f1)" = 39e49bacf11a9540eefe075460a7fabaf1cd32e99a85f3293c4f9442c0f98b37
mkdir "$dest"
args=(--locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test local_mempool --release)
cp "$base" "$out/original.rs"
run_one() {
    local file="$1" pin="$2" prefix="$3" rows="$4"
    cp "$out/original.rs" "$base"
    cp "$dir/$file.rs" "$dest/$file.rs"
    printf '\n#[path = "width/%s.rs"]\nmod widths;\n' "$file" >> "$base"
    test "$(sha256sum "$base"|cut -d' ' -f1)" = "$pin"
    rustfmt +1.95.0 --edition 2021 --check "$dest/$file.rs"
    cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/$file.log" 2>&1
    grep -F 'test result: ok. 15 passed; 0 failed; 1 ignored;' "$out/$file.log"
    grep -oE "${prefix}OBS\{.*$" "$out/$file.log" | cut -c9- > "$out/$rows.jsonl"
    cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/$file-lint.log" 2>&1
}
run_one observed 33af39ed1666b2349090f7faa7ec4a1eb5efa8f22f23073dd945a94f2fe628cd BATCH widths
run_one groups ed8486ba5cb44d93065da57d5f6fc1ce1e41668d2fb4d7c3fdf5de501b6024f9 GROUP groups
python3 -OB "$dir/analyze.py" "$out/widths.jsonl" "$out/groups.jsonl" | tee "$out/analysis.json"
