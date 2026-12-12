"""Prove that the retained fenced entry is reused without changing its body."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
BODY_SHA256 = "24fb4272f6e94fb922bc57f91f2c705508340b9816b5dddeae6c6809c3667a1c"


def bind_sources():
    metadata = HERE / "binding.json"
    record = json.loads(metadata.read_bytes())
    expected = {
        "schema": "trnm.hia.held-snapshot-binding.v3",
        "source": "platform/generation_sqlite_snapshot_fenced_v2/snapshot.hepta",
        "entry": "gsf_read",
        "delegate": "platform/generation_sqlite_held_snapshot_v3/fenced_binding.hepta",
        "function": "gsh_fenced_step",
        "body_sha256": BODY_SHA256,
    }
    if record != expected:
        raise ValueError("Held snapshot entry binding inventory changed")
    source, delegate = HIA / record["source"], HIA / record["delegate"]
    if any(path.is_symlink() for path in (metadata, source, delegate)):
        raise ValueError("Linked held snapshot binding input")
    raw = source.read_bytes()
    bodies = list(re.finditer(rb"(?ms)^fn gsf_read\([^\n]*\n.*?^end(?:\n|$)", raw))
    if len(bodies) != 1:
        raise ValueError("Missing or ambiguous retained fenced entry")
    # Only the declaration name differs from the reviewed original f0.
    body = bodies[0].group().replace(b"fn gsf_read(", b"fn f0(", 1)
    if hashlib.sha256(body).hexdigest() != BODY_SHA256:
        raise ValueError("Retained fenced entry body changed")
    header = b"hia-asm.v1 hepta.hia.program.v8 trnm_generation_sqlite_held_snapshot_binding_v3\n"
    admitted = header + body.replace(b"fn f0(", b"fn gsh_fenced_step(", 1)
    if delegate.read_bytes() != admitted:
        raise ValueError("Held snapshot delegate changed more than its entry name")
    return {metadata: metadata.read_bytes(), source: raw, delegate: admitted,
            Path(__file__).resolve(): Path(__file__).read_bytes()}
