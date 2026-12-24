"""Bind the retained read-only leaf, original recovery hashing, and new owner."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from hia.platform.generation_sqlite_readback_owner_v9.binding import bind_sources as bind_v9
from hia.tools.toolchain import HIA_ROOT
HERE=Path(__file__).resolve().parent
ROOT=HIA_ROOT.parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def need(value,reason):
    if not value:
        raise ValueError(reason)
def bind_sources():
    inputs=bind_v9()
    frozen=json.loads((HERE/"frozen-inputs.json").read_bytes())
    need(frozen["schema"]=="trnm.current-readback-frozen-inputs.v11","wrong frozen schema")
    for name,pin in frozen["files"].items():
        path=ROOT/name
        need(not path.is_symlink(),"linked frozen source")
        raw=path.read_bytes()
        need({"bytes":len(raw),"sha256":sha(raw)}==pin,"changed frozen source: "+name)
        inputs[path]=raw
    manifest=json.loads((HIA_ROOT/"components.json").read_bytes())
    for name,includes in json.loads((HERE/"component-fragment.json").read_bytes()).items():
        need(manifest["includes"].get(name)==includes,"unregistered current-readback include roster")
    paths=[p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    paths += [ROOT/"hia/tests/rust_generation_sqlite_readback_current_v11_reference.rs",
              ROOT/"hia/tests/test_settlement_generation_sqlite_readback_current_v11.py",
              HIA_ROOT/"components.json",HIA_ROOT/"toolchain.lock.json"]
    paths += list((HIA_ROOT/"tools").glob("*.py"))
    for path in paths:
        need(not path.is_symlink(),"linked current-readback source")
        inputs[path]=path.read_bytes()
    return inputs
