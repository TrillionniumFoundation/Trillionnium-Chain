#!/usr/bin/env bash
# Local verifier only; never dispatches CI or starts the Host load campaign.
set -euo pipefail
test "$#" -eq 3 || { echo "usage: $0 ABSOLUTE_FRESH_OUT ABSOLUTE_APPROVED_BUNDLE ABSOLUTE_OFFICIAL_ZIP" >&2; exit 2; }
out="$1"; bundle="$2"; archive="$3"
for path in "$out" "$bundle" "$archive"; do [[ "$path" = /* ]]; done
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
test ! -e "$out" && test ! -L "$out"
test "$(realpath -m -- "$out")" = "$out"
[[ "$out/" != "$repo/"* ]] || { echo "output must be outside the repository" >&2; exit 2; }
test -d "$bundle" && test -f "$archive"
test -z "${RUSTFLAGS:-}${CARGO_ENCODED_RUSTFLAGS:-}"
unset PYTHONOPTIMIZE LD_PRELOAD LD_AUDIT
canonical_rust="$(realpath "$(command -v rustc)")"
"$canonical_rust" -Vv | grep -Fx 'commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860' >/dev/null
"$canonical_rust" -Vv | grep -Fx 'host: x86_64-unknown-linux-gnu' >/dev/null
mkdir -m 700 "$out"
python3 - "$here/overlay.json" "$archive" "$out" <<'PY'
from pathlib import Path
import hashlib,json,struct,sys,zipfile
m=json.loads(Path(sys.argv[1]).read_text()); arc=Path(sys.argv[2]); out=Path(sys.argv[3])
sha=lambda b: hashlib.sha256(b).hexdigest()
assert m["schema"]=="trnm.hia.w1-node-isolated-overlay.v1"
patch=("\n".join(m["patch_lines"])+"\n").encode()
assert sha(patch)==m["patch_sha256"]
assert arc.stat().st_size==9678745 and sha(arc.read_bytes())==m["historical_zip_sha256"]
with zipfile.ZipFile(arc) as z:
    wire=json.loads(z.read("from-zero-native/confirmation/report.json"))
assert wire["same_packet_sequence_in_both_runs"] is True
packets=[bytes.fromhex(s) for s in wire["signed_honest_packets"]]
assert len(packets)==7
raw=b"".join(struct.pack("<I", len(p))+p for p in packets)
assert len(raw)==346785 and sha(raw)==m["archived_packet_sha256"]
(out/"expected.patch").write_bytes(patch)
(out/"official-seven-packets.raw").write_bytes(raw)
PY
base="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["base"])' "$here/overlay.json")"
git -C "$repo" worktree add --no-checkout --detach "$out/source" "$base"
cd "$out/source"
git sparse-checkout set --no-cone '/AGENTS.md' '/trillionnium/' '/scripts/' '/config/' '/.gitattributes' '/.gitignore' '/PROJECT_BOUNDARY.json' '/PROJECT_ID' '/rust-toolchain.toml' '/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md' '/hia/src/work/' '/hia/toolchain.lock.json' '/formal/pon-nakamoto-v1/vectors/' '/hia/src/crypto/sha256_stream.hepta' '/hia/src/worker_agent/execute_payload_digest.hepta' '/hia/src/worker_agent/task_state_advance.hepta'
git reset --hard "$base"
# A unique local branch in this disposable worktree only, never a publish target.
branch="feature/chain-hia-w1-node-replay-$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
git switch -c "$branch"
bash scripts/project-preflight.sh
git diff --exit-code
git apply --check --index "$out/expected.patch"
git apply --index "$out/expected.patch"
git diff --cached --check
git diff --cached --exit-code -- trillionnium/Cargo.lock
python3 - "$here/overlay.json" <<'PY'
import json,subprocess,sys
m=json.load(open(sys.argv[1]))
git=lambda *x: subprocess.check_output(["git",*x],text=True).strip()
assert git("rev-parse","HEAD")==m["base"]
assert git("write-tree")==m["tree"]
prefix="trillionnium/crates/trnm-pon-node/"
assert git("diff","--cached","--name-only").splitlines()==[prefix+p for p,_,_ in m["files"]]
for p,before,after in m["files"]:
    assert git("rev-parse","HEAD:"+prefix+p)==before,p
    assert git("rev-parse",":"+prefix+p)==after,p
PY
export RUSTC="$canonical_rust"
export LD_LIBRARY_PATH="$("$canonical_rust" --print sysroot)/lib"
export CARGO_TARGET_DIR="$out/target" CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
export TRNM_W1_LINK_PROFILE=selfhost-linux-x64-v1
export TRNM_W1_SELFHOST_BUNDLE="$bundle"
export TRNM_W1_ARCHIVED_PACKET_INPUT="$out/official-seven-packets.raw"
test_name='store::w1_selfhost_campaign_controls::archived_signed_w1_constructor_matches_rust_and_keeps_error_classes'
cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --features w1-selfhost-transcript --lib "$test_name" -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$out/archived-constructor.log"
grep -Fx "test $test_name ... ok" "$out/archived-constructor.log"
