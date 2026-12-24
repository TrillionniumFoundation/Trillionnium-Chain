"""Versioned exact composition of current serde157 journal Value validator.

The base component registry and old authored source remain byte-identical.
Reuse only the exact already-admitted retained import fragments; no new
global component row or historical source-map identity is modified.
"""
from pathlib import Path
import hashlib
from hia.tools.toolchain import compose_source, pinned_toolchain

ROOT=Path(__file__).resolve().parents[3]
OLD=ROOT/"hia/src/worker_agent/journal_value_validate.hepta"
CURRENT=ROOT/"hia/src/worker_agent/journal_value_validate_current_v2.hepta"
OUTPUT=Path(__file__).resolve().with_name("composed.hepta")
BASE=ROOT/"hia/components.json"
BASE_IDENTITY={'bytes': 1100655, 'sha256': '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'}
OLD_IDENTITY={'bytes': 40368, 'sha256': '6d7f53095b3b467ce36cd2f3d4ac1fddb73b7dc706772a3b1dffd149f326c61f'}
CURRENT_IDENTITY={'bytes': 48227, 'sha256': '6ff335f5cf2a05499d550d0ebed612127500b51dfd5fbdbf505cc06a87ebacab'}
SUFFIX_IDENTITY={'bytes': 86117, 'sha256': '74038bc29a4cabf5a94eeed083c1ebb936e2c8c5ce95f8a4c11c7779895fde56'}
COMPOSED_IDENTITY={'bytes': 134344, 'sha256': 'b1d82eb7d47ef86f9cc4f18121ee9e2f8ea18e86c5e39d64ac61a1ac58a7a19a'}

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def verified_source():
    pinned_toolchain()
    if identity(BASE.read_bytes())!=BASE_IDENTITY or identity(OLD.read_bytes())!=OLD_IDENTITY or identity(CURRENT.read_bytes())!=CURRENT_IDENTITY:
        raise ValueError("Preserved base or authored journal source differs")
    old,inputs=compose_source(OLD)
    prefix=OLD.read_bytes().rstrip()+bytes((10,))
    if not old.startswith(prefix) or identity(old[len(prefix):])!=SUFFIX_IDENTITY:
        raise ValueError("Exact admitted retained import fragments differ")
    expected=CURRENT.read_bytes().rstrip()+bytes((10,))+old[len(prefix):]
    if identity(expected)!=COMPOSED_IDENTITY or OUTPUT.read_bytes()!=expected:
        raise ValueError("Actual current composed journal source differs")
    current,_=compose_source(OUTPUT)
    if current!=expected or identity(BASE.read_bytes())!=BASE_IDENTITY:
        raise ValueError("Current self-contained source or retained base changed")
    if any(path.read_bytes()!=raw for path,raw in inputs):
        raise ValueError("Retained dependency source interval changed")
    return OUTPUT
