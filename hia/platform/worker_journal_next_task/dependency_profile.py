"""One exact current Rust graph; historical qualification profiles remain separate."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tomllib


SCHEMA = "trnm.hia-current-rust-dependency-profile.v1"
PRIMARY_SCHEMA = "trnm.worker-journal-state-parser-primary-inputs.v2"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
LOCKS = {
    "trillionnium/Cargo.lock": {
        "bytes": 42397,
        "sha256": "3de92e6457a227f016af38f6141873c8da314477a74df9c99945e40a5cebc949",
    },
    "tests/fuzz/Cargo.lock": {
        "bytes": 35547,
        "sha256": "520f0f472b2dfde6f4f2797ec093985609ac42edc18e8d0c1ab4df68e96a5ec1",
    },
}
CRATES = {
    "serde": {
        "version": "1.0.230",
        "checksum": "8437a8b4601ee770ce0c773480d21c760ee62f8fd64acfa662c4ab70a984f7a9",
    },
    "serde_core": {
        "version": "1.0.230",
        "checksum": "10d1b8f4d9b0d838d1d99669695e4f1624eee663c864b8082bf19e9ee97d9d28",
    },
    "serde_derive": {
        "version": "1.0.230",
        "checksum": "b0ae7ca74a3d1f19b1f0505dd53c9be96d8f4b54175516764124da7422cfb85e",
    },
    "serde_json": {
        "version": "1.0.157",
        "checksum": "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc",
    },
}


def profile():
    return {
        "schema": SCHEMA,
        "id": "serde-1.0.230-serde_json-1.0.157",
        "registry": REGISTRY,
        "locks": deepcopy(LOCKS),
        "crates": deepcopy(CRATES),
        "serde_json_features": ["default", "std"],
    }


def require_current_locks(root):
    """Bind both current lockfiles and all four exact registry package identities."""
    root = Path(root)
    for name, expected in LOCKS.items():
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing/linked current dependency lock: " + name)
        raw = path.read_bytes()
        if {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} != expected:
            raise ValueError("Exact current dependency lock differs: " + name)
        packages = tomllib.loads(raw.decode())["package"]
        for package, identity in CRATES.items():
            selected = [row for row in packages if row["name"] == package]
            if len(selected) != 1 or any(
                selected[0].get(key) != value
                for key, value in {**identity, "source": REGISTRY}.items()
            ):
                raise ValueError("Exact current registry package differs: " + package)
    return profile()


def require_primary(primary):
    """A fresh primary-input record must identify the admitted graph explicitly."""
    if primary.get("schema") != PRIMARY_SCHEMA \
            or primary.get("dependency_profile") != profile() \
            or primary.get("crates") != {name: row["version"] for name, row in CRATES.items()}:
        raise ValueError("Current parser primary-input profile differs")
    return primary


def serde_json_artifact(events):
    """Select the one actual default/std artifact of this exact current graph."""
    selected = [row for row in events if row.get("reason") == "compiler-artifact"
                and row.get("target", {}).get("name") == "serde_json"]
    expected = REGISTRY + "#serde_json@" + CRATES["serde_json"]["version"]
    if len(selected) != 1 or selected[0].get("package_id") != expected:
        raise ValueError("One exact current serde_json artifact required")
    if sorted(selected[0].get("features", [])) != ["default", "std"]:
        raise ValueError("Current serde_json default/std features differ")
    return selected[0]
