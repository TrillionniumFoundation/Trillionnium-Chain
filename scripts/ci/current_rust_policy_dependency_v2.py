"""Exact current Rust policy crate graph admission for the serde157 successor."""
from __future__ import annotations
import hashlib,os,tomllib
from pathlib import Path
LOCKS={
    "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2":
        ("1.0.149","83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"),
    "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae":
        ("1.0.157","debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"),
}
SOURCE="registry+https://github.com/rust-lang/crates.io-index"

def selected_serde(root):
    p=Path(root).resolve()/"trillionnium/Cargo.lock"
    if not p.is_file() or p.is_symlink():raise ValueError("missing exact current workspace lock")
    raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
    if digest not in LOCKS:raise ValueError("unreviewed current Rust policy workspace lock")
    version,checksum=LOCKS[digest]
    rows=[r for r in tomllib.loads(raw.decode())["package"] if r["name"]=="serde_json"]
    if len(rows)!=1 or rows[0]["version"]!=version or rows[0].get("source")!=SOURCE or rows[0].get("checksum")!=checksum:
        raise ValueError("current exact serde_json lock row differs")
    cache=Path(os.environ.get("CARGO_HOME",str(Path.home()/".cargo")))/"registry/cache"
    found=list(cache.glob("*/serde_json-"+version+".crate"))
    if len(found)!=1 or not found[0].is_file() or found[0].is_symlink() or hashlib.sha256(found[0].read_bytes()).hexdigest()!=checksum:
        raise ValueError("current exact serde_json registry archive differs")
    return version

def admit_serde_artifact(root,artifacts):
    version=selected_serde(root)
    if len(artifacts)!=1 or artifacts[0]["package_id"]!=SOURCE+"#serde_json@"+version:
        raise ValueError("unexpected actual serde_json package_id")
    if set(artifacts[0]["features"])!={"default","std"} or len(artifacts[0]["features"])!=2:
        raise ValueError("unexpected actual serde_json features")
    rlibs=[Path(name) for name in artifacts[0]["filenames"] if name.endswith(".rlib")]
    if len(rlibs)!=1 or not rlibs[0].is_file() or rlibs[0].is_symlink():
        raise ValueError("one actual original serde_json rlib required")
    dep=rlibs[0].with_name(rlibs[0].name[3:-5]+".d")
    if not dep.is_file() or "/serde_json-"+version+"/" not in dep.read_text():
        raise ValueError("actual serde_json rlib dep-info version differs")
    return str(rlibs[0])

def admit_default_types(root,artifacts):
    # Current trnm-types declares default=[] (Cargo emits the default feature
    # label itself). No native selected value route is allowed in this oracle.
    selected_serde(root)
    if len(artifacts)!=1 or artifacts[0]["features"]!=["default"]:
        raise ValueError("one unchanged default-only current trnm-types dependency profile required")
    root=Path(root).resolve()
    if artifacts[0]["manifest_path"]!=str(root/"trillionnium/crates/trnm-types/Cargo.toml"):
        raise ValueError("current trnm-types manifest path differs")
    rlibs=[name for name in artifacts[0]["filenames"] if name.endswith(".rlib")]
    if len(rlibs)!=1 or not Path(rlibs[0]).is_file() or Path(rlibs[0]).is_symlink():
        raise ValueError("one actual current trnm-types rlib required")
    return rlibs[0]
