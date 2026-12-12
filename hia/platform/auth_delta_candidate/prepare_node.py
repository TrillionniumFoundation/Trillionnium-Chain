"""Prepare disjoint disposable original/candidate Node source trees, not deployment."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile

from .build import PARTS, ROOT, STOCKS, binding, build, git, image_name, need, read

BASE = "f7dc1ba73ad1354af5aa776a4a715b1ac343eb24"
STORE = Path("trillionnium/crates/trnm-pon-node/src/store")
BOUNDARY = Path("trillionnium/crates/trnm-sqlite-io-boundary")
CALL = b"        delta_root: delta_root_with_progress(&rows, progress)?,\n"
SELECT = b'''        #[cfg(not(feature = "auth-delta-candidate"))]
        delta_root: delta_root_with_progress(&rows, progress)?,
        #[cfg(feature = "auth-delta-candidate")]
        delta_root: auth_delta_candidate::root(&rows, progress)?,
'''
LEAF = "hia/tests/rust_sqlite_auth_borrowed_rows_boundary.rs"


def extract(out):
    # git archive omits .git and is independent of the worktree and overlay files.
    config_tree = git("rev-parse", f"{BASE}:config/pon").decode().strip()
    raw = git("archive", BASE, "trillionnium", "config/pon")
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        archive.extractall(out, filter="data")
    return config_tree


def replace(out, rel, before, after):
    blob = git("show", f"{BASE}:{rel}")
    path = out / rel
    need(path.read_bytes() == blob and blob.count(before) == 1, f"wrong frozen splice for {rel}")
    new = blob.replace(before, after, 1)
    need(new.count(after) == 1 and new.replace(after, before, 1) == blob, "wrong inverse")
    path.write_bytes(new)


def write_new(out, rel, raw):
    with (out / rel).open("xb") as f:
        f.write(raw)


def main():
    need(len(sys.argv) == 2 and sys.argv[1] in STOCKS, "choose only direct or selfhost")
    stock = sys.argv[1]
    pin = binding()
    need(pin["original_qualification"] == BASE and
         git("rev-parse", f"{BASE}:trillionnium").decode().strip() == pin["rust_tree"],
         "wrong exact original Rust anchor")
    blob = git("show", f"{BASE}:{LEAF}")
    start = blob.index(b"mod frontier {\n")
    # Reuse the reviewed boundary implementation for these two fixed roles only.
    selected = blob[:blob.index(b"const SOURCE_PIN")] + blob[start:]
    leaf = read(Path(__file__).with_name("node_publish.rs"), 16384)
    workspace = Path(tempfile.mkdtemp(prefix="trnm-auth-node-candidate-", dir="/tmp"))
    os.chmod(workspace, 0o700)
    original = workspace / "original"
    candidate = workspace / "candidate"
    original.mkdir()
    candidate.mkdir()
    pkg = workspace / "pair"
    receipt = build(pkg)
    config_tree = extract(original)
    need(extract(candidate) == config_tree, "independent PoN configuration tree differs")
    auth = STORE / "native_authenticated.rs"
    replace(candidate, auth, CALL, SELECT)
    path = candidate / auth
    with path.open("ab") as f:
        f.write(b"\n" + leaf)
    node_manifest = STORE.parents[1] / "Cargo.toml"
    replace(candidate, node_manifest, b"[features]\ndefault = []\n",
            b'[features]\ndefault = []\nauth-delta-candidate = ["trnm-sqlite-io-boundary/auth-delta-candidate"]\n')
    boundary_manifest = BOUNDARY / "Cargo.toml"
    replace(candidate, boundary_manifest, b"[dependencies]\n", b'[features]\nauth-delta-candidate = ["dep:sha2"]\n\n[dependencies]\nsha2 = { version = "=0.10.9", optional = true }\n')
    boundary_lib = BOUNDARY / "src/lib.rs"
    frozen = git("show", f"{BASE}:{boundary_lib}")
    need((candidate / boundary_lib).read_bytes() == frozen and b"#![deny(unsafe_op_in_unsafe_fn)]" in frozen,
         "wrong original boundary lint")
    with (candidate / boundary_lib).open("ab") as f:
        f.write(b'''
#[cfg(all(feature = "auth-delta-candidate", target_os = "linux", target_arch = "x86_64"))]
mod candidate_auth_delta;
#[cfg(all(feature = "auth-delta-candidate", target_os = "linux", target_arch = "x86_64"))]
pub use candidate_auth_delta::{PrivateAuthDeltaFrontierFixture, PrivateAuthDtr2Fixture};
''')
    write_new(candidate, BOUNDARY / "src/candidate_auth_delta.rs", selected)
    paths = {auth, node_manifest, boundary_manifest, boundary_lib, BOUNDARY / "src/candidate_auth_delta.rs"}
    for piece in PARTS:
        source = git("show", f"{BASE}:{pin['pieces'][piece]['source']}")
        image = read(pkg / image_name(piece, stock), pin["pieces"][piece][stock]["bytes"])
        need(hashlib.sha256(image).hexdigest() == pin["pieces"][piece][stock]["sha256"], "wrong embedded image")
        for suffix, data in (("hepta", source), ("so", image)):
            rel = STORE / f"candidate-{piece}.{suffix}"
            paths.add(rel)
            write_new(candidate, rel, data)
    print(json.dumps({"schema": "trnm.auth-node-source-candidate.v1", "original": str(original),
                      "candidate": str(candidate), "preset": stock, "package": receipt,
                      "pon_config_tree": config_tree,
                      "candidate_inputs": {str(p): hashlib.sha256((candidate / p).read_bytes()).hexdigest()
                                           for p in sorted(paths)},
                      "normal_cargo_build_completed": False, "node_executed": False,
                      "production": False}, sort_keys=True))


if __name__ == "__main__":
    main()
