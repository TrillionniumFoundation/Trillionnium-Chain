"""Bind unchanged native subowners and this additive private composition."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from hia.platform.generation_sqlite_readback_current_v11.binding import bind_sources as bind_v11
from hia.platform.generation_witness_current_v13.binding import bind_sources as bind_v13
from hia.tools.toolchain import HIA_ROOT

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def bind_sources():
    inputs = bind_v11()
    for path, raw in bind_v13().items():
        need(path not in inputs or inputs[path] == raw, "Nested source interval differs")
        inputs[path] = raw
    frozen = json.loads((HERE / "frozen-inputs.json").read_bytes())
    need(frozen["schema"] == "trnm.generation-native-current-frozen-inputs.v14",
         "Wrong composed owner frozen-input schema")
    for name, pin in frozen["files"].items():
        path = ROOT / name
        raw = path.read_bytes()
        need(not path.is_symlink() and git_blob(raw) == pin["git_blob"],
             "Changed original subowner or oracle source: " + name)
        inputs[path] = raw
    manifest = json.loads((HIA_ROOT / "components.json").read_bytes())
    for name, include in json.loads((HERE / "component-fragment.json").read_bytes()).items():
        need(manifest["includes"].get(name) == include, "Unregistered v14 HIA callback closure")
    paths = [p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    paths += [ROOT / "hia/tests/rust_generation_sqlite_readback_native_current_v14_reference.rs",
              ROOT / "hia/tests/test_settlement_generation_sqlite_readback_native_current_v14.py"]
    for path in paths:
        need(not path.is_symlink(), "Linked composed-owner source")
        inputs[path] = path.read_bytes()
    return inputs
