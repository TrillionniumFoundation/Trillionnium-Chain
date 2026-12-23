"""Exact outer inverse for the active State read-epoch source update.

Only historical source materialization may use the returned bytes. Current
binaries retain the real fix. Existing directory-sync, cleanup and initialization
inverses must still run unchanged. No native execution or qualification is granted.
"""
from pathlib import Path
import hashlib
import json

CURRENT = {"bytes": 397314, "sha256": "c92f8d986ea65f2e193213b8faeb24fd4939d17876e42b09bef2d63a6da45aa6"}
PARENT = {"bytes": 397031, "sha256": "637993f5af7b625d754c207eda5000ed230d526bb09a5f13485c5329a9ca6073"}
INVERSE = {"bytes": 4194, "sha256": "62133beed45b58f115aa0374f158b7a6af24006f205bc54b91c8e72abd6eecd9"}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def contract():
    raw = Path(__file__).with_name("active_read_epoch_inverse.json").read_bytes()
    if identity(raw) != INVERSE:
        raise ValueError("Active read epoch inverse contract identity differs")
    info = json.loads(raw)
    if (info.get("schema") != "trnm.node-active-read-epoch.store-inverse.v1"
            or info.get("current") != CURRENT or info.get("parent") != PARENT
            or len(info.get("regions", [])) != 2
            or info.get("scope") != {"source_recovery_only": True,
                "native_executed": False, "whole_node_qualified": False,
                "production_activation": False}):
        raise ValueError("Active read epoch inverse contract differs")
    return info


def recover_store(raw):
    info = contract()
    if identity(raw) != CURRENT:
        raise ValueError("Current active read epoch store identity differs")
    restored = raw
    for region in reversed(info["regions"]):
        before = bytes.fromhex(region["before_hex"])
        after = bytes.fromhex(region["after_hex"])
        if identity(before) != region["before"] or identity(after) != region["after"]:
            raise ValueError("Active read epoch inverse region identity differs")
        if restored.count(after) != 1:
            raise ValueError("Active read epoch inverse region is not unique")
        restored = restored.replace(after, before, 1)
    if identity(restored) != PARENT:
        raise ValueError("Exact directory-sync predecessor recovery differs")
    return restored


def verify_historical_sources(root):
    for name, expected in contract()["historical_sources"].items():
        if identity((Path(root) / name).read_bytes()) != expected:
            raise ValueError("Historical source identity differs: " + name)
