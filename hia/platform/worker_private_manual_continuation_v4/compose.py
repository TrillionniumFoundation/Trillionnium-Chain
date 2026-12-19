"""Add manual continuations beside the frozen automatic child/custodian."""
from pathlib import Path
import json
from hia.platform.worker_private_automatic_continuation_v3 import compose as automatic_compose

HERE = Path(__file__).resolve().parent


def parent_source():
    original = automatic_compose.parent_source()
    suffix = ('\n#[path = ' + json.dumps(str(HERE / "rust_boundary.rs"), ensure_ascii=False)
              + ']\npub mod manual;\n').encode()
    return original + suffix
