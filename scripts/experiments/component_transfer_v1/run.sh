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
prior=scripts/experiments/repack_release_v1
d=scripts/experiments/component_transfer_v1
p=evidence/cell-capacity-release-dc0357-20261109/model
out="$(mktemp -d)"
printf 'Observation directory %s\n' "$out"
printf '%s\n' "$rev" > "$out/revision"
mkdir "$out/src"
for path in trillionnium config formal tests/fixtures "$d" "$prior"; do
    git archive --format=tar --prefix="$path/" "$rev:$path" | tar -C "$out/src" -xf -
done
for file in rust-toolchain.toml "$p/index.json" "$p/source-inputs.v2.json"; do
    mkdir -p "$out/src/$(dirname "$file")"
    git cat-file blob "$rev:$file" > "$out/src/$file"
done
cd "$out/src"
base=trillionnium/crates/trnm-data-availability/src/cell/tests.rs
src="$(dirname "$base")/repack.rs"
test "$(sha256sum "$base"|cut -d' ' -f1)" = a770e02a20a005a499ec244973825906358b2e40928708ff3eb09cb38c8705ff
test ! -e "$src"
cp "$prior/repack.rs" "$src"
test "$(sha256sum "$src"|cut -d' ' -f1)" = 462f2385d68d72028060566ba6ba31d61ae590833d967b37b5c1717307dcf834
part="$(dirname "$base")/component.rs"
test ! -e "$part"
cp "$d/component.rs" "$part"
test "$(sha256sum "$part"|cut -d' ' -f1)" = 0cbcf29c924e2d3234d02ab3bbee4ee02f589ee041b49a3343d4be266672a4e0
printf '\n#[path = "component.rs"]\nmod component;\n' >> "$src"
test "$(sha256sum "$src"|cut -d' ' -f1)" = 4c9df8106edc210df2a3c1861420267d730081ed0e537b2e431bb05264e3a8ed
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$part"
printf '\n#[path = "repack.rs"]\nmod repack;\n' >> "$base"
test "$(sha256sum "$base"|cut -d' ' -f1)" = b6ad84ded2936284c1dbcef8a5e07532669eae4af31e519108e8711089af6e28
rustfmt +1.95.0 --edition 2021 --config skip_children=true --check "$src"
export CARGO_TARGET_DIR="$out/target" CARGO_INCREMENTAL=0 RUST_TEST_THREADS=1 CARGO_BUILD_JOBS=2
args=(--locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --release)
cargo +1.95.0 test "${args[@]}" -- --nocapture > "$out/test.log" 2>&1
grep -F 'test result: ok. 944 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' "$out/test.log"
grep -oE 'PIECES\{.*$' "$out/test.log" | cut -c7- > "$out/result.jsonl"
python3 -OB "$d/test_transfer.py"
python3 -OB "$d/transfer.py" "$out/result.jsonl"
cargo +1.95.0 clippy "${args[@]}" -- -D warnings > "$out/clippy.log" 2>&1
tail -1 "$out/clippy.log"
