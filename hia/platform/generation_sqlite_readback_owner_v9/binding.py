"""Bind the frozen readonly source, sealed v8 core and this additive transport."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

from hia.platform.generation_sqlite_readback_v8.qualify import source_snapshot as bind_v8
from hia.tools.toolchain import HIA_ROOT

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
BINDING_SHA256 = "efc7d0832957caf7b29aa9f7fba5a892c3d07c63129a7a27385b0b87c105b3d6"
FILES = (
    "api.h", "wire.py", "owner.hepta", "carrier_linux_x64.S",
    "carrier_emitter.hepta", "carrier_observed_emitter.hepta",
    "authoring/generate_owner.py", "authoring/generate_carrier.py",
    "component-fragment.json", "layout.json", "exports.map",
    "binding.json", "binding.py", "build.py", "emission.py", "emit_host.py",
    "link_readback.py", "fixture_host.py", "qualify.py", "README.md",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def bind_sources():
    raw_binding = (HERE / "binding.json").read_bytes()
    need(sha(raw_binding) == BINDING_SHA256, "Readonly owner source inventory changed")
    binding = json.loads(raw_binding)
    need(binding["schema"] == "trnm.physical-historical-readback-bindings.v9",
         "Readonly owner binding schema differs")
    inputs = {}
    for group in ("frozen_originals", "sealed_v8_sources", "sealed_v7_observer_reader"):
        for name, pin in binding[group].items():
            path = ROOT / name
            need(not path.is_symlink(), "Linked bound readonly source")
            raw = path.read_bytes()
            need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                 "Bound physical-readback source changed: " + name)
            inputs[path] = raw
    for name, pin in bind_v8().items():
        path = ROOT / name
        raw = path.read_bytes()
        need({"bytes": len(raw), "sha256": sha(raw)} == pin,
             "Sealed v8 source changed while reading: " + name)
        inputs[path] = raw
    manifest = json.loads((HIA_ROOT / "components.json").read_bytes())
    for name, includes in binding["frozen_readonly_includes"].items():
        need(manifest["includes"].get(name) == includes,
             "Original readonly snapshot includes changed")
    fragment = json.loads((HERE / "component-fragment.json").read_bytes())
    need(fragment == binding["owner_includes"], "New physical owner includes changed")
    for name, includes in fragment.items():
        need(manifest["includes"].get(name) == includes, "Physical owner include roster is not registered")
    for name in FILES:
        path = HERE / name
        need(not path.is_symlink(), "Linked new physical-readback source")
        inputs[path] = path.read_bytes()
    test = ROOT / "hia/tests/test_settlement_generation_sqlite_readback_owner_v9.py"
    need(not test.is_symlink(), "Linked new physical-readback normal entry")
    inputs[test] = test.read_bytes()
    return inputs
