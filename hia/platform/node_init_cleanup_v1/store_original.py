"""Strict whole-source inverse for the isolated cleanup consumer."""
from pathlib import Path
import hashlib
import json

SELECTED = {"bytes": 397038, "sha256": "e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0"}
PARENT = {"bytes": 396773, "sha256": "1b267993f47cb86496d3d222d0f486c67208f760784a347913821ba1b8b7cd9d"}
INVERSE = {"bytes": 3708, "sha256": "acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425"}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def contract():
    raw = Path(__file__).with_name("store_inverse.json").read_bytes()
    if identity(raw) != INVERSE:
        raise ValueError("Cleanup inverse contract identity differs")
    info = json.loads(raw)
    if info.get("schema") != "trnm.node-init-cleanup.store-inverse.v2":
        raise ValueError("Cleanup inverse schema differs")
    return info

def recover_store(raw):
    info = contract()
    if identity(raw) != SELECTED or info["selected"] != SELECTED or info["parent"] != PARENT:
        raise ValueError("Current cleanup store identity differs")
    new = bytes.fromhex(info["selected_region_hex"])
    old = bytes.fromhex(info["original_region_hex"])
    if identity(new) != info["selected_region"] or identity(old) != info["original_region"]:
        raise ValueError("Cleanup region identity differs")
    if raw.count(new) != 1:
        raise ValueError("Cleanup selected region is not unique")
    at = raw.index(new)
    if identity(raw[:at]) != info["prefix"] or identity(raw[at+len(new):]) != info["suffix"]:
        raise ValueError("Cleanup outer source differs")
    parent = raw[:at] + old + raw[at+len(new):]
    if identity(parent) != PARENT:
        raise ValueError("Cleanup exact parent recovery differs")
    for body, key in [(raw, "selected_tests_offset"), (parent, "original_tests_offset")]:
        offset = info[key]
        if identity(body[offset:offset+info["original_tests"]["bytes"]]) != info["original_tests"]:
            raise ValueError("Original initialization tests differ")
    return parent

def read_original_store(root):
    return recover_store((Path(root)/"trillionnium/crates/trnm-pon-node/src/store.rs").read_bytes())

def recover_library(raw):
    info = contract()["library"]
    if identity(raw) != info["selected"]:
        raise ValueError("Current cleanup boundary library identity differs")
    before, after = bytes.fromhex(info["before_hex"]), bytes.fromhex(info["after_hex"])
    if identity(before) != info["before"] or identity(after) != info["after"] or raw.count(after) != 1:
        raise ValueError("Cleanup boundary library region differs")
    at = raw.index(after)
    if identity(raw[:at]) != info["prefix"] or identity(raw[at+len(after):]) != info["suffix"]:
        raise ValueError("Cleanup boundary library outer source differs")
    parent = raw[:at] + before + raw[at+len(after):]
    if identity(parent) != info["parent"]:
        raise ValueError("Cleanup boundary library parent differs")
    return parent

def read_original_library(root):
    return recover_library((Path(root)/contract()["library"]["path"]).read_bytes())
