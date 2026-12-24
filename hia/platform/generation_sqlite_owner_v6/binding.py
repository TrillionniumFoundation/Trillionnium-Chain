"""Bind the exact v5 source and retained ordinary observations without editing them."""
import hashlib
import json
from pathlib import Path

from hia.platform.generation_sqlite_owner_v5.build import bind_sources as bind_previous

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
EXPECTED = {'schema': 'trnm.hia.generation-carrier-bindings.v6', 'source_commit': '19e2d770576b0cd4fe9d9060b4a6493c88f92667', 'pins': {'platform/generation_sqlite_owner_v5/carrier.c': '4b2344fd94b8e6e7c81cba9a4345074baa3c1bca2c8d41365b43ba3968970076', 'platform/generation_sqlite_owner_v5/build.py': '2848bdfdf1f0bfa05a13a4446fc9d145957692de4db79e7a2342d75cc50274ee', 'platform/generation_sqlite_owner_v5/owner.hepta': '6f592de45dfc45d6c7ea964066082764aa67ff1230bbd2300892998e80e83c1a', 'platform/generation_sqlite_owner_v5/initialize.hepta': 'c745043ca1a1817eb6fd99d2c6c755cf4ed83cd01d4d9148dfddd5d2f41b0a09', 'platform/generation_sqlite_owner_v3/owner.hepta': '54a4fddb5911b86603ab145dc7be15bd2c60295f1a11e9570e598c751aee49aa', 'platform/generation_sqlite_owner_v5/snapshot.hepta': 'a38015479560d632f4947c33277a1e925fb2f1e2287a97559a0e8e0e05bc3105', 'platform/generation_sqlite_owner_v3/append.hepta': 'f24144567db4ae5691369519de4ee60d3e3d99c790340ef3c357100364552b6c', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/normal.json': '941fd9781ed24cb84db38eb7b3c8a30805ec4626ea8d67f199018072d373a08f', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/direct-plain-build.json': '1672db5a4fa2995476b0b0f5f1b09c32df7d554208bdbbfee1a51f718eb59d50', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/direct-observed-build.json': '455e6d66c62bec4947679837f545ec887fddcb85baec7edaecc74403f1ca5c8a', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/selfhost-plain-build.json': '52192ac36152d9187f720c718570a02a292894a8144bfbf555b11a936a2535e7', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/selfhost-observed-build.json': '9f1ed9b9b28d206a793299fac58425aa6b3d0ae85741be7dd1e9bc4415e0d60d', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/direct-observed-trace.bin': '41df22b5ee05a8cbee96c7832976d64ca01832f26d1de15039273f2c892ff588', 'platform/generation_sqlite_owner_v5/observations/normal-fresh01/selfhost-observed-trace.bin': '41df22b5ee05a8cbee96c7832976d64ca01832f26d1de15039273f2c892ff588'}, 'private_buffer_bytes': 2380372, 'protocol': 'unchanged-GPO5', 'public_export': 'trnm_generation_sqlite_owner_v6'}
BASE = "platform/generation_sqlite_owner_v5/observations/normal-fresh01/"
FILES = (
    "binding.py", "binding.json", "build.py", "link_readback.py", "emit_host.py", "emission.py",
    "carrier_linux_x64.S", "carrier_emitter.hepta", "carrier_observed_emitter.hepta",
    "authoring/generate_carrier.py", "api.h", "exports.map", "component-fragment.json",
    "qualify.py", "fixture_host.py", "README.md",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def pinned(relative):
    path = HIA / relative
    need(not path.is_symlink(), "Linked v5 baseline")
    raw = path.read_bytes()
    need(relative in EXPECTED["pins"] and sha(raw) == EXPECTED["pins"][relative],
         "Frozen v5 source or actual baseline changed: " + relative)
    return raw


def bind_sources():
    inputs = bind_previous()
    for relative in EXPECTED["pins"]:
        raw = pinned(relative)
        path = HIA / relative
        need(path not in inputs or inputs[path] == raw, "Conflicting v5 baseline")
        inputs[path] = raw
    for name in FILES:
        path = HERE / name
        need(not path.is_symlink(), "Linked v6 source")
        inputs[path] = path.read_bytes()
    helper = HIA / "platform/model_state_owner/authoring/structured_ssa.py"
    inputs[helper] = helper.read_bytes()
    need(json.loads(inputs[HERE / "binding.json"]) == EXPECTED,
         "Native carrier binding inventory differs")
    fragment = json.loads(inputs[HERE / "component-fragment.json"])
    need(fragment == {"schema": "trnm.hia.component-includes-fragment.v1", "includes": {
        "platform/generation_sqlite_owner_v6/carrier_emitter.hepta": [],
        "platform/generation_sqlite_owner_v6/carrier_observed_emitter.hepta": [],
    }}, "Carrier emitters must be complete standalone Core units")
    return inputs


def normal_build(backend, observed):
    profile = backend + ("-observed" if observed else "-plain")
    value = json.loads(pinned(BASE + profile + "-build.json"))
    need(value["schema"] == "trnm.hia.generation-owner-linked.v5"
         and value["status"] == "PASS" and value["backend"] == backend
         and value["observed"] is observed, "Frozen v5 normal build profile differs")
    return value


def normal_trace(backend):
    value = json.loads(pinned(BASE + "normal.json"))
    need(value["schema"] == "trnm.hia.generation-owner-normal.v5"
         and value["status"] == "PASS" and len(value["cases"]) == 4,
         "Frozen v5 ordinary acceptance differs")
    raw = pinned(BASE + backend + "-observed-trace.bin")
    case = next(row for row in value["cases"] if row["backend"] == backend and row["observed"])
    import struct
    need([list(row) for row in struct.iter_unpack("<5Q", raw)] == case["actual_provider_trace"],
         "Frozen v5 actual provider trace differs from its receipt")
    return raw
