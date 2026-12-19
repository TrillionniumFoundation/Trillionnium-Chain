"""Source-bound assembly of the new child with the unchanged Rust custodian."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
CUSTODY_SHA256 = "6e496908b049623aa542688f26289a5dda5f53858c7b685b55ca1e0c49dce6ab"


def parent_source():
    original = (HERE.parent / "worker_private_resource_custody_v3/rust_boundary.rs").read_bytes()
    if sha256(original).hexdigest() != CUSTODY_SHA256:
        raise ValueError("Frozen Rust custodian source changed")
    suffix = ('\n#[path = ' + json.dumps(str(HERE / "rust_boundary.rs"), ensure_ascii=False)
              + ']\npub mod automatic;\n').encode()
    return original + suffix
