#!/usr/bin/env python3
"""Read the exact already committed historical W1 Store bytes, not current Store."""
from __future__ import annotations
import gzip
import hashlib
import io
import json

PATH = "trillionnium/crates/trnm-pon-node/src/store.rs"
FIXTURE = "config/pon/pq128-v3-historical-event-source-fixture/store.rs.gz"
MANIFEST = "config/pon/pq128-v3-historical-event-source-fixture/manifest.json"
MANIFEST_SHA = "83070f40b953bbeeeecd7738e248d75283039d927cb8a05d1dd025cdab9941e1"
RAW = {"bytes": 403675, "sha256": "57c3c0482db08af5af51e037131ef667ed697ad7f320c5c3f99a9254e8f6b5eb",
       "git_blob": "77726fa5bcb0b260cbe67bce42c47a8459d191a8"}
COMPRESSED = {"bytes": 77594, "sha256": "8371412d27b8bfcdc66dacd5dc46139f80c7b8d459dec7bfa4cea769e4e60144",
              "git_blob": "c0b9dfb1999f4ee603c0b21a1842343835b5a31b"}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}

def read(root, read_regular):
    manifest = read_regular(root, MANIFEST, 16 * 1024)
    expected = {
        "schema": "trnm-pq128-v3-historical-event-source-fixture.v1",
        "original_git_parent": "3c6d6da586a1bad0d72612fc9495b2b8ea934548",
        "source": PATH, "content": RAW, "gzip": COMPRESSED, "historical_only": True,
    }
    if hashlib.sha256(manifest).hexdigest() != MANIFEST_SHA or json.loads(manifest) != expected:
        raise ValueError("historical Store manifest differs")
    compressed = read_regular(root, FIXTURE, COMPRESSED["bytes"])
    if identity(compressed) != COMPRESSED:
        raise ValueError("historical Store compressed fixture differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        raw = stream.read(RAW["bytes"] + 1)
    if identity(raw) != RAW:
        raise ValueError("historical Store content differs")
    return raw
