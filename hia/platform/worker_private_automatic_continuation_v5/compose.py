"""Compose the versioned automatic child with the same genuine custodian."""
from pathlib import Path
import json
from hia.platform.worker_private_manual_continuation_v4 import compose as manual_compose
from .derive import boundary

HERE = Path(__file__).resolve().parent


def parent_source():
    if (HERE / "rust_boundary.rs").read_bytes() != boundary():
        raise ValueError("Automatic v5 source is not the exact qualified derivation")
    original = manual_compose.parent_source()
    suffix = ('\n#[path = ' + json.dumps(str(HERE / "rust_boundary.rs"), ensure_ascii=False)
              + ']\npub mod automatic_v5;\n').encode()
    return original + suffix
