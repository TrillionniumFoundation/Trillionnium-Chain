"""Historical Cell reference inputs from the immutable original public Rust tree.

This is an archival source role, not a current runtime or current dependency
qualification. The active workspace lock is separately admitted and recorded.
"""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import tomllib
from hia.tests.original_locked_graph import project_original_lock

ROOT = Path(__file__).resolve().parents[2]
RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
PINS = {
    "Cargo.lock": "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
    "crates/trnm-pon-node/src/cell_native_v1.rs": "d807c924d7e9657d4126d9092d32585427fccba8144133066deb3ea7db54fe26",
    "crates/trnm-pon-node/src/cell_native_v1/execution.rs": "cbe589c07dfe2fef0c900676e74300946ae00e424359d43f11002989db5eb20d",
    "crates/trnm-pon-node/src/cell_native_v1/source.rs": "8c27cdadece9f1f9c26bd20869a74318bb7490aea436e6dc0140684c20cf6c3e",
    "crates/trnm-pon-node/src/lib.rs": "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d",
    "crates/trnm-pon-node/src/error.rs": "0f7952a02aca0dfc9d6da3f38e6a1883b7943ad5b9ab94cfef9b4036dd1395fc",
    "crates/trnm-protocol/src/pon_wire.rs": "ee443e739da946fc023f119e7f3b882f373b3787820295b29b182ef0ee3ef83b",
}
ACTIVE_LOCKS = frozenset((PINS["Cargo.lock"],
    "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2",
    "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"))
GIT_INPUTS = ("GIT_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY",
              "GIT_ALTERNATE_OBJECT_DIRECTORIES","GIT_REPLACE_REF_BASE")


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def active_lock(root=ROOT):
    root=Path(root).absolute()
    q=root/"trillionnium/Cargo.lock"
    if (not q.is_file() or q.stat().st_nlink != 1
            or any(x.is_symlink() for x in (q,*q.parents))):
        raise ValueError("Active Cell workspace lock missing or aliased")
    raw=q.read_bytes()
    if sha256(raw).hexdigest() not in ACTIVE_LOCKS:
        raise ValueError("Unreviewed active Cell workspace lock")
    return raw


def read_frozen_cell(path, expected, root=ROOT):
    root=Path(root).absolute()
    q=Path(path).absolute()
    if not q.is_relative_to(root/"trillionnium") or not root.is_dir() or any(
            x.is_symlink() for x in (root,*root.parents)):
        raise ValueError("Unbound original Cell source path")
    name=q.relative_to(root/"trillionnium").as_posix()
    if name not in PINS or PINS[name]!=expected or any(os.environ.get(k) for k in GIT_INPUTS):
        raise ValueError("Unreviewed original Cell source identity")
    before=active_lock(root)
    result=subprocess.run(["git","--no-replace-objects","show",RUST_TREE+":"+name],
        cwd=root,capture_output=True,timeout=30,check=False)
    if result.returncode or sha256(result.stdout).hexdigest()!=expected:
        raise ValueError("Frozen original Cell source differs: "+name)
    if active_lock(root)!=before:
        raise ValueError("Active Cell workspace lock changed")
    return result.stdout


def read_original_cell_lock(root=ROOT):
    return read_frozen_cell(Path(root)/"trillionnium/Cargo.lock",PINS["Cargo.lock"],root)


def frozen_cell_lock_dependencies(root=ROOT):
    original=read_original_cell_lock(root)
    package="trnm-cell-training-coordinate-reference"
    projected=project_original_lock(original,PINS["Cargo.lock"],package,
                                   ("serde 1.0.229","serde_json 1.0.149"))
    return {row["name"]:row for row in tomllib.loads(projected.decode())["package"]
            if row["name"]!=package}


def original_cell_binding(root=ROOT):
    return {"frozen_rust_tree":RUST_TREE,"frozen_lock":identity(read_original_cell_lock(root)),
            "active_lock":identity(active_lock(root)),"historical_source_role":True,
            "active_graph_substituted":False}
