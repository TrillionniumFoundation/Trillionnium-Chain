#!/usr/bin/env bash
# Opt-in, daemon-free normal-verifier reproduction. Never run against production.
set -euo pipefail
if [ "$#" -lt 4 ] || [ "$#" -gt 5 ] || { [ "$#" -eq 5 ] && [ "$5" != --prepare-only ]; }; then
    echo "usage: bash replay.sh FROZEN_CHECKOUT OFFICIAL_PACKET_ZIP APPROVED_SELFHOST_ARCHIVE FRESH_OUTPUT [--prepare-only]" >&2
    exit 2
fi
BASE=da2e4fc59b42ac976a5050ce7b26a021877f869e
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P)
S=$(realpath -e -- "$1")
ZIP=$(realpath -e -- "$2")
ARCHIVE=$(realpath -e -- "$3")
D=$(realpath -m -- "$4")
W=$D/disposable
OUT=$D/evidence
case "$D" in "$S"|"$S"/*|"$HERE"|"$HERE"/*) echo "Fresh output cannot be inside source." >&2; exit 2;; esac
test "$(git -C "$S" rev-parse HEAD)" = "$BASE"
test -z "$(git -C "$S" status --porcelain --untracked-files=no)"
test "$(sha256sum "$ARCHIVE" | cut -d' ' -f1)" = e573f6221de8d2a5f2ad0859e55093e64d307f08d5caa52e802cd1891fb1a5aa
test "$(sha256sum "$ZIP" | cut -d' ' -f1)" = 087384c54b2b72caae75cad17ac85451eaaa82076b705e763d898d7c512c2f24
rustc --version | grep -E '^rustc 1\.95\.0 ' >/dev/null
umask 077
mkdir -- "$D"
mkdir -- "$W" "$OUT"
export CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
unset TRNM_W1_SELFHOST_ARCHIVE || true
python3 -B - "$S" "$W" "$BASE" <<'PY'
import hashlib
from pathlib import Path
import subprocess
import sys
s, w = Path(sys.argv[1]), Path(sys.argv[2])
base = sys.argv[3]
roster = subprocess.check_output(["git", "-C", s, "ls-tree", "-rz", base, "--",
    "trillionnium", "config", "rust-toolchain.toml", "hia/src/work/transcript_tile.hepta",
    "hia/toolchain.lock.json"], timeout=30)
if not roster:
    raise ValueError("Empty frozen source roster")
for entry in roster.rstrip(b"\0").split(b"\0"):
    meta, path = entry.split(b"\t", 1)
    mode, kind, identity = meta.split()
    relative = Path(path.decode("utf-8"))
    if (relative.is_absolute() or ".." in relative.parts or
            kind != b"blob" or mode not in {b"100644", b"100755"}):
        raise ValueError("Unexpected frozen source entry")
    original = s / relative
    if any(piece.is_symlink() for piece in (original, *original.parents)):
        raise ValueError("Linked frozen source entry")
    data = original.read_bytes()
    git_bytes = f"blob {len(data)}\0".encode() + data
    if hashlib.sha1(git_bytes, usedforsecurity=False).hexdigest().encode() != identity:
        raise ValueError(f"Frozen source bytes differ: {relative}")
    target = w / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    target.chmod(int(mode, 8) & 0o777)
PY
python3 -B - "$HERE/candidate.patch.json" "$OUT/candidate.patch" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys
value = json.loads(Path(sys.argv[1]).read_text())
if set(value) != {"format", "lines"} or value["format"] != "unified-diff-lines-v1":
    raise ValueError("W1 candidate patch format differs")
patch = "\n".join(value["lines"]).encode()
if sha256(patch).hexdigest() != "09a6fe02170c8c18f88d9898de88f74836b6f2d699ad1687599fb240eb66bc46":
    raise ValueError("W1 candidate patch identity differs")
Path(sys.argv[2]).write_bytes(patch)
PY
GIT_CEILING_DIRECTORIES="$D" git -C "$W" apply --check --whitespace=error-all "$OUT/candidate.patch"
GIT_CEILING_DIRECTORIES="$D" git -C "$W" apply "$OUT/candidate.patch"
cp "$HERE/fixture.rs" "$W/trillionnium/crates/trnm-pon-node/examples/w1_normal_selected_fixture.rs"
cp "$ARCHIVE" "$D/libw1_selfhost.a"
cp "$ZIP" "$D/historical.zip"
if [ "$#" -eq 5 ]; then
    echo PREPARED_ONLY_NO_VERIFIER_RUN
    exit 0
fi
cp "$W/trillionnium/Cargo.lock" "$OUT/original.Cargo.lock"
cd "$W"
MAN="$W/trillionnium/Cargo.toml"
cargo metadata --offline --manifest-path "$MAN" --format-version 1 >"$OUT/workspace.json" 2>"$OUT/metadata.stderr"
python3 -B - "$D" <<'PY'
import sys, json, hashlib, zipfile, struct
from pathlib import Path
d=Path(sys.argv[1]); o=d/'evidence'; w=d/'disposable'
base=(o/'original.Cargo.lock').read_text(); lock=(w/'trillionnium/Cargo.lock').read_text()
package='[[package]]\nname = "trnm-w1-tile-bridge"\nversion = "0.1.0"\ndependencies = [\n "sha2 0.10.9",\n]\n\n'
assert lock.count(package)==1 and lock.count(' "trnm-w1-tile-bridge",\n')==1
assert lock.replace(package,'',1).replace(' "trnm-w1-tile-bridge",\n','',1)==base
m=json.loads((o/'workspace.json').read_text())
assert not any('trnm-w1-tile-bridge' in p for p in m['workspace_members'])
p=d/'historical.zip'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='087384c54b2b72caae75cad17ac85451eaaa82076b705e763d898d7c512c2f24'
with zipfile.ZipFile(p) as f:
    rows=[bytes.fromhex(row) for row in json.loads(f.read('from-zero-native/confirmation/report.json'))['signed_honest_packets']]
assert len(rows)==7 and len(set(rows))==7
(o/'packets.raw').write_bytes(b''.join(struct.pack('<I',len(row))+row for row in rows))
assert (w/'trillionnium/crates/trnm-crypto-primitives/src/lib.rs').read_text().startswith('#![forbid(unsafe_code)]')
PY
sha256sum "$OUT/original.Cargo.lock" "$W/trillionnium/Cargo.lock"
build() {
    cargo rustc --offline --locked --manifest-path "$MAN" --target-dir "$D/target" \
        -p trnm-pon-node --example w1_normal_selected_fixture "$@"
}
EXE="$D/target/debug/examples/w1_normal_selected_fixture"
build >"$OUT/default.build.stdout" 2>"$OUT/default.build.stderr"
cp "$EXE" "$OUT/default.bin"
"$OUT/default.bin" rust <"$OUT/packets.raw" >"$OUT/default.stdout" 2>"$OUT/default.stderr"
nm -g "$OUT/default.bin" >"$OUT/default.nm"
test "$(grep -Fc 'trnm_w1_tile_selfhost_v1' "$OUT/default.nm" || true)" = 0
export TRNM_W1_SELFHOST_ARCHIVE="$D/libw1_selfhost.a"
build --features trnm-crypto-primitives/w1-selfhost-transcript -- --cfg trnm_fixture_selected >"$OUT/selected.build.stdout" 2>"$OUT/selected.build.stderr"
cp "$EXE" "$OUT/selected.bin"
nm -g --defined-only "$OUT/selected.bin" >"$OUT/selected.nm"
test "$(grep -c ' T trnm_w1_tile_selfhost_v1$' "$OUT/selected.nm")" = 1
test "$(grep -Ec 'trnm_w1_tile_direct_v1| T f0$|__wrap_trnm_w1_tile_selfhost_v1' "$OUT/selected.nm" || true)" = 0
readelf -dW "$OUT/selected.bin" >"$OUT/selected.dynamic"
test "$(grep -iEc 'NEEDED.*(w1_|tile).*\.so' "$OUT/selected.dynamic" || true)" = 0
"$OUT/selected.bin" rust <"$OUT/packets.raw" >"$OUT/selected-unused.stdout" 2>"$OUT/selected-unused.stderr"
"$OUT/selected.bin" selfhost <"$OUT/packets.raw" >"$OUT/selected.stdout" 2>"$OUT/selected.stderr"
build --features trnm-crypto-primitives/w1-selfhost-transcript -- --cfg trnm_fixture_selected --cfg trnm_fixture_count -C link-arg=-Wl,--wrap=trnm_w1_tile_selfhost_v1 >"$OUT/observer.build.stdout" 2>"$OUT/observer.build.stderr"
cp "$EXE" "$OUT/observer.bin"
"$OUT/observer.bin" rust <"$OUT/packets.raw" >"$OUT/observer-unused.stdout" 2>"$OUT/observer-unused.stderr"
"$OUT/observer.bin" selfhost <"$OUT/packets.raw" >"$OUT/observer-selected.stdout" 2>"$OUT/observer-selected.stderr"
for name in default selected-unused selected observer-unused observer-selected; do
    test ! -s "$OUT/$name.stdout"
    test "$(sha256sum "$OUT/$name.stderr" | cut -d' ' -f1)" = 4e26af2a88cbecea8f33e892273522e4683ee1559d7f6a759bb91ac2d2a93789
done
bad() {
    if cargo build --offline --locked --manifest-path "$MAN" --target-dir "$D/target" \
        -p trnm-crypto-primitives --features w1-selfhost-transcript \
        >"$OUT/$1-negative.stdout" 2>"$OUT/$1-negative.stderr"; then
        echo "identity negative unexpectedly compiled: $1"; exit 1
    fi
    grep -F "$2" "$OUT/$1-negative.stderr"
}
unset TRNM_W1_SELFHOST_ARCHIVE
bad missing W1_SELFHOST_ARCHIVE_REQUIRED
cp "$D/libw1_selfhost.a" "$OUT/tampered.a"
printf '\000' | dd of="$OUT/tampered.a" bs=1 seek=1 conv=notrunc status=none
export TRNM_W1_SELFHOST_ARCHIVE="$OUT/tampered.a"
bad archive W1_SELFHOST_ARCHIVE_IDENTITY
export TRNM_W1_SELFHOST_ARCHIVE="$D/libw1_selfhost.a"
TS="$W/hia/src/work/transcript_tile.hepta"
LK="$W/hia/toolchain.lock.json"
printf '\n' >>"$TS"; bad source W1_SELFHOST_SOURCE_IDENTITY
cp "$S/hia/src/work/transcript_tile.hepta" "$TS"
printf '\n' >>"$LK"; bad compiler W1_SELFHOST_COMPILER_PROFILE_IDENTITY
cp "$S/hia/toolchain.lock.json" "$LK"
# Rebuild the valid configuration after the guarded failure sequence.
build --features trnm-crypto-primitives/w1-selfhost-transcript -- --cfg trnm_fixture_selected >"$OUT/restored.build.stdout" 2>"$OUT/restored.build.stderr"
cmp "$EXE" "$OUT/selected.bin"
git -C "$S" diff --exit-code
echo PASS_DISPOSABLE_W1_SELFHOST_NORMAL_ENTRY
