"""Deterministic standalone M09 admission without a global include-registry edit.

The historical thin entry and exact eleven original SHA-256 functions are the
only inputs. The active standalone source is exactly the historical composed
program, not another hash implementation. Original SHA source and global
components manifest are immutable in this profile.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
ENTRY = Path(__file__).with_name("fixtures") / "cell_tensor_stream_readback_v1_entry.hepta.txt"
ORIGINAL = ROOT / "hia/src/crypto/sha256_stream.hepta"
SOURCE = ROOT / "hia/src/data_availability/cell_tensor_stream_readback.hepta"
MANIFEST = ROOT / "hia/components.json"
LOCK = ROOT / "trillionnium/Cargo.lock"
ENTRY_SHA = "e937bbd75e942d98ae8144693d1b9da42659f8d1b800d1ef312b0fecdee1f79d"
ORIGINAL_SHA = "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe"
MANIFEST_SHA = "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"
LOCK_SHA = "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
COMPOSED_SHA = "1558b14c8078b9deaa9504902fee195bc27e0c31b9df2abd8acba4b69e8e04a6"
# Exact original historical manifest include order; not a new global entry.
FUNCTIONS = (
    ("tr_get", "0dde4363f5a2c9c18a75021823b29475b087d31391be04929b0a0d2dc3fe137d"),
    ("tr_put", "6159c558f2598af72a55d51dcdef5ad4d541c4ed35176dbe0adabea7e72d6dc6"),
    ("tr_read", "60304e6933ce07e85f6bba361db21f148d52d0597518f07c33a34c8f406d3382"),
    ("tr_sha_compress", "38cbf4f5ea3b4e32515c7164b9a4046a4bc90737bb4ae5369564891f184c20dd"),
    ("tr_sha_feed_limit", "916499d0d88737b1ca75f1b924a58e47512a40ca4d853d935fb86ad6d9372e58"),
    ("tr_sha_final_full", "047d0ba58afdd449f12fa2d2e5c4f2777d0be604b52992cc1286cc2dd9218c7a"),
    ("tr_sha_final_limit", "625d702065d54cc83a107e15af5694a7bc9a87089270cf2acd0ff9f66fb0f300"),
    ("tr_sha_init", "3dfabd58488fabdb36caf42d0102783578a268f69df5e005cb806e08852ee266"),
    ("tr_sha_rotr", "71ab8597ce27c8b2ab9ca1cbb2a546f68bae06cb59547ba5305a4b122cc8b5c8"),
    ("tr_sha_update_full", "c115d7271067cb61ba4a6e54cf40ea3cf67924071e35acb543d5bd82a04bdb62"),
    ("tr_sha_update_limit", "bcb0c1e80fd3b848b95fbbad62b70d72429728b2e205270fbb2cc2a896e8ae70"),
)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bound(path, expected):
    if not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError("linked or missing standalone composition source")
    raw = path.read_bytes()
    if identity(raw)["sha256"] != expected:
        raise ValueError("standalone composition source changed: " + str(path.relative_to(ROOT)))
    return raw


def derive():
    entry = bound(ENTRY, ENTRY_SHA)
    original = bound(ORIGINAL, ORIGINAL_SHA)
    manifest = json.loads(bound(MANIFEST, MANIFEST_SHA))
    rel = SOURCE.relative_to(ROOT/"hia").as_posix()
    if rel in manifest["includes"]:
        raise ValueError("standalone source must not edit global include registry")
    bounds = re.findall(rb"(?m)^fn ([A-Za-z_][A-Za-z_0-9]*)\(", original)
    matches = list(re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\(.*?^end(?:\n|$)", original))
    bodies = {m.group(1).decode(): m.group(0) for m in matches}
    if len(bounds) != 18 or len(set(bounds)) != 18 or len(matches) != 18 or set(bounds) != {x.encode() for x in bodies}:
        raise ValueError("ambiguous original SHA-256 function boundaries")
    parts = []
    for name, pin in FUNCTIONS:
        body = bodies[name]
        if identity(body)["sha256"] != pin:
            raise ValueError("standalone original SHA function changed: " + name)
        parts.append(body.rstrip()+b"\n")
    raw = entry.rstrip()+b"\n"+b"".join(parts)
    if identity(raw)["sha256"] != COMPOSED_SHA:
        raise ValueError("standalone historically composed program changed")
    return raw


def verify_composed():
    bound(LOCK, LOCK_SHA)
    expected = derive()
    if bound(SOURCE,COMPOSED_SHA) != expected:
        raise ValueError("standalone generated source is not exact composition")
    # Preserve the original independent dependency admission in addition to
    # the actual build's own final Core validation.
    from hia.tools.toolchain import checked_source
    original_checked, original_raw, _, _, _ = checked_source(ORIGINAL)
    actual_checked, actual_raw, _, _, inputs = checked_source(SOURCE)
    if actual_raw != expected or identity(original_raw)["sha256"] != ORIGINAL_SHA:
        raise ValueError("standalone compiled program differs from exact source")
    if [path for path,_ in inputs] != [SOURCE,MANIFEST]:
        raise ValueError("standalone gained a global include dependency")
    return {"schema":"trnm.m09.tensor-stream-selfcontained-composition.v2",
            "entry":identity(ENTRY.read_bytes()),"original_sha256_source":identity(ORIGINAL.read_bytes()),
            "global_manifest":identity(MANIFEST.read_bytes()),"current_lock":identity(LOCK.read_bytes()),
            "composed":identity(actual_raw),"original_independent_core_sha256":original_checked.sha256,
            "composed_core_sha256":actual_checked.sha256,"original_function_order":[name for name,_ in FUNCTIONS],
            "global_registry_changed":False,"shared_sha_batch_activated":False,"production_activation":False}
