"""Exact current source/lock admission for two ordinary native reference roles."""
from hashlib import sha256
import json
from pathlib import Path
import stat
import tomllib

AUTHORITY = "config/pon/node-history-binding-current-scope-v2.json"
CURRENT_LOCK = {"bytes": 42774, "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"}
CURRENT_SERDE = {"name": "serde_json", "version": "1.0.157", "source": "registry+https://github.com/rust-lang/crates.io-index", "checksum": "debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc", "dependencies": ["itoa","memchr","serde","serde_core","zmij"]}

def identity(data):
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}

def regular(root, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid current reference source path")
    path = root / relative
    if not stat.S_ISREG(path.lstat().st_mode) or path.is_symlink() or not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise ValueError("Nonregular current reference source")
    return path

def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate current reference authority")
        out[key] = value
    return out

def admit(root, role):
    authority = json.loads(regular(root, AUTHORITY).read_bytes(), object_pairs_hook=unique)
    if authority["schema"] != "trnm.node-history-binding-current-reference-scope.v2" or set(authority["roles"]) != {"history", "binding"} or role not in authority["roles"]:
        raise ValueError("Unknown exact current reference role")
    raw = regular(root, "trillionnium/Cargo.lock").read_bytes()
    if identity(raw) != CURRENT_LOCK or authority["current_lock"] != CURRENT_LOCK or [row for row in tomllib.loads(raw.decode())["package"] if row["name"] == "serde_json"] != [CURRENT_SERDE]:
        raise ValueError("Exact current dependency lock differs")
    pins = authority["roles"][role]
    if set(pins) != ROLE_PATHS[role]:
        raise ValueError("Current reference source roster differs")
    for name, expected in pins.items():
        if identity(regular(root, name).read_bytes()) != expected:
            raise ValueError("Exact current reference source differs: " + name)
    return pins

def serde_artifact(row):
    if (row.get("target", {}).get("name") != "serde_json" or
            not row.get("package_id", "").endswith("#serde_json@1.0.157") or
            "std" not in row.get("features", ())):
        raise ValueError("Exact current linked JSON artifact differs")
    return row

ROLE_PATHS = {'history': {'rust-toolchain.toml', 'trillionnium/crates/trnm-pon-node/src/lib.rs', 'hia/tests/test_cell_model_artifact.py', 'trillionnium/crates/trnm-pon-node/src/store.rs', 'hia/tests/test_node_history_native_delta_row_current_v2.py', 'hia/tests/node_history_binding_current_scope_v2.py', 'hia/src/node/native_delta_row.hepta', 'trillionnium/crates/trnm-pon-node/src/error.rs', 'hia/tests/native_support.py', 'hia/tests/test_node_history_native_delta_row.py', 'hia/tests/rust_native_delta_row_reference.rs', 'trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs'}, 'binding': {'rust-toolchain.toml', 'trillionnium/crates/trnm-pon-node/src/release_owner/frontier.rs', 'hia/tests/test_settlement_schema_read.py', 'hia/tests/test_m15_protected_owner_binding_current_v2.py', 'trillionnium/crates/trnm-pon-node/src/release_owner/trust_client.rs', 'hia/tests/test_m15_protected_owner_binding.py', 'hia/src/release_bundle/m15_protected_owner_binding.hepta', 'hia/tests/rust_m15_protected_owner_binding.rs', 'hia/tests/node_history_binding_current_scope_v2.py', 'trillionnium/crates/trnm-pon-node/src/release_owner/trust_wire.rs', 'hia/tests/native_support.py', 'trillionnium/crates/trnm-pon-node/src/release_owner/clock_contract.rs'}}
