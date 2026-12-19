"""Bind the frozen existing-journal owner and its original normal references."""
import hashlib
import json
from pathlib import Path

from hia.platform.generation_sqlite_owner_v4.build import bind_sources as bind_previous

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
EXPECTED = {'schema': 'trnm.hia.generation-carrier-bindings.v7', 'source_commit': '19e2d770576b0cd4fe9d9060b4a6493c88f92667', 'pins': {'platform/generation_sqlite_owner_v4/carrier.c': '7d22bf687608677dc2d6e2b7a393c3ccffbe8ade1d574587a749b138b65fb844', 'platform/generation_sqlite_owner_v4/build.py': '691f0b3d61f5c16ceb8ee97a0d47ddfb861c75463d8fa16aaa0d80800a018976', 'platform/generation_sqlite_owner_v4/binding.py': '8b6b53423a4bbbaa7a6f358c734920ba868d500a24761b710e75fd8ea2a9348f', 'platform/generation_sqlite_owner_v4/binding.json': '24990dc1fbdebf751735499c2f2166f81ea4f6b0bda9ef093e06a6494291d890', 'platform/generation_sqlite_owner_v4/held_binding.hepta': 'c5832be5802d2e7be3017a93c249938439969eee3ee7e8d53579f27e13390b90', 'platform/generation_sqlite_owner_v4/snapshot.hepta': 'ad222bd33ae120b1521f7dae6c43ed9547b1aec396772c9460fc3b0cfdccf89b', 'platform/generation_sqlite_owner_v4/fixture_host.py': '56d905a3d6ce763430d3222a4b3e50aee8275abef4444b06560c97a870732c25', 'platform/generation_sqlite_owner_v3/owner.hepta': '54a4fddb5911b86603ab145dc7be15bd2c60295f1a11e9570e598c751aee49aa', 'platform/generation_sqlite_owner_v3/append.hepta': 'f24144567db4ae5691369519de4ee60d3e3d99c790340ef3c357100364552b6c', 'platform/generation_sqlite_owner_v3/observer.c': '7998e44f1f8944a6fdcbf7ef9f003e35bc0295540e0ee536cfaa4ee26cccb944', 'platform/model_state_owner/authoring/structured_ssa.py': '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e', 'tests/test_settlement_generation_sqlite_owner_v4.py': '137b7c46df1b14ed9f6e13eb163559c1aed5887fe3678ee0a77e03c9ad0a1152', 'tests/rust_generation_sqlite_owner_v4_reference.rs': '06134e7b7d4169eb63c2f5127a1001af25d3fee89d66ba417e9bbfad9efbcfe2', 'tests/test_settlement_generation_sqlite_owner_v2.py': '9a6327a7e0488b77670cf5b7ab7510e863cdb05fa369b9d7a014111245bead8f', 'tests/rust_generation_sqlite_owner_v2_reference.rs': 'ee7d4305761a2023c3aeebfdef7a88ba006b00dd94f93efb38a7f3af3bb92916', 'tests/test_settlement_generation_event_root_v2.py': '6daaf64235d71ee48e850a4ba2bd882693890fa2166ac19a02e9e7a59aee66a4', 'tests/rust_generation_event_root_v2_reference.rs': 'ad33c68acad85923e95ad622c032adc6b5c53778af712d2f76d423a9fdb9007b', 'tests/test_settlement_generation_replay_dispatch_v2.py': 'bf98647f71d9c2d8a06cc7b2ab046242ef1dc6e66ef5f900495686c84489fee6', 'tests/rust_generation_replay_dispatch_v2_reference.rs': '609acb11d2ee596b872127301653899f3b79700338cd639d7e44682f9ef03aa1', 'tests/test_settlement_generation_replay_local_v2.py': 'fd84a29fb732dbd4b072323077e278049a07f50231c833d2e2ac59d35b35bfcc', 'tests/locked_cargo_target.py': '0600e92ae6729fe1b5ece5357fbf1b8e585ce768c20ad4b9bed5ba08341dd092'}, 'private_buffer_bytes': 2280116, 'protocol': 'unchanged-GPO3', 'public_export': 'trnm_generation_sqlite_owner_v7'}
FILES = (
    "binding.py", "binding.json", "build.py", "link_readback.py", "emit_host.py", "emission.py",
    "carrier_linux_x64.S", "carrier_emitter.hepta", "carrier_observed_emitter.hepta",
    "authoring/generate_carrier.py", "api.h", "exports.map", "component-fragment.json",
    "qualify.py", "fixture_host.py", "observer_readback.py", "README.md",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def bind_sources():
    inputs = bind_previous()
    for relative, digest in EXPECTED["pins"].items():
        path = HIA / relative
        need(not path.is_symlink(), "Linked frozen v4 source")
        raw = path.read_bytes()
        need(sha(raw) == digest, "Frozen v4 source or original fixture changed: " + relative)
        need(path not in inputs or inputs[path] == raw, "Conflicting frozen source")
        inputs[path] = raw
    for name in FILES:
        path = HERE / name
        need(not path.is_symlink(), "Linked v7 source")
        inputs[path] = path.read_bytes()
    need(json.loads(inputs[HERE / "binding.json"]) == EXPECTED,
         "Existing-journal native carrier binding inventory differs")
    need(json.loads(inputs[HERE / "component-fragment.json"]) == {
        "schema": "trnm.hia.component-includes-fragment.v1",
        "includes": {}, "requires_components_change": False,
    }, "Standalone carrier emitters need no central include registration")
    return inputs
