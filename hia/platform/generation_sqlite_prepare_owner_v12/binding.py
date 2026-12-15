"""Bind the real physical owner to the frozen G make core and original leaves."""
import hashlib
import json
from pathlib import Path

from hia.platform.generation_sqlite_owner_v7.binding import bind_sources as bind_previous
from hia.platform.generation_sqlite_prepare_owner_v12.authoring.generate_owner import derive

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HIA = ROOT / "hia"
EXPECTED = json.loads("{\"schema\":\"trnm.hia.generation-prepare-owner-bindings.v12\",\"source_commit\":\"02242d87035de1b0bdb971821e99dad3074e55b6\",\"pins\":{\"hia/platform/generation_sqlite_owner_v7/binding.json\":\"3e8a838e71dfd71f5f0240c7de5302d0fa1db1d101e5a233271687c5b2f032e6\",\"hia/platform/generation_sqlite_owner_v7/binding.py\":\"4ac12bb934b8f3555fc3b9cb098f7cf8daa3d5d12555f3960cd6dba395289339\",\"hia/platform/generation_sqlite_owner_v7/observer_readback.py\":\"05cfdb2ed9023b7ca5321e50ec7603aeee54359f58ef1639cc8b1f961f2794ed\",\"hia/platform/generation_sqlite_prepare_v10/README.md\":\"f76fc0513635d029b6a923a788fa3def470a51a052fa6c7100e7275fb92f67ef\",\"hia/platform/generation_sqlite_prepare_v10/authoring/core-definitions.json\":\"046756d9c5bbe07cfd849978483d9ee102e05a065663124ff683c0b93404bf28\",\"hia/platform/generation_sqlite_prepare_v10/authoring/generate_core.py\":\"d5775f198cdc380e58d947b58356ec7763787793030443ad24a1155545a150b7\",\"hia/platform/generation_sqlite_prepare_v10/component-fragment.json\":\"7e7f7b5c0bd378faefae38e0357b56d32313045953cf9adc8c5ba9e6535822a2\",\"hia/platform/generation_sqlite_prepare_v10/core.hepta\":\"d2cbd42213cc1552fcf8714b2d4f7c24951c56c1a9e05e7dd9a9366d8c8bc551\",\"hia/platform/generation_sqlite_prepare_v10/event_root_binding.hepta\":\"35b80c60c1085ce4ee38ff9279ddc8fcd1b3ff4dd6b88bd9c443f0eca90b28b0\",\"hia/platform/generation_sqlite_prepare_v10/frozen-inputs.json\":\"56ec132c762f8dd87f678c1d66c103504a9a8abc22f00f91a5c3bc42a9a14a29\",\"hia/platform/generation_sqlite_prepare_v10/qualify.py\":\"8c23642d85606b20d86ce41c17b1c55d46fbefd2e5b5cdd1729cc8d0f2c8753f\",\"hia/platform/generation_sqlite_readback_v8/component-fragment.json\":\"071bf0afccf113d75cb8ac77d9dc6c43da04709f5efee389d60a0a36d12da967\",\"hia/platform/generation_sqlite_readback_v8/core.hepta\":\"3331d2d60e601077d8d57074ab7bb9f21d6ffd54df6fadaced21d9c1af36598b\",\"hia/platform/generation_sqlite_readback_v8/row_binding.hepta\":\"5a84bf353a4b21423a7e8870faaf0f201508a768a760e49964d955f0262c8392\",\"hia/tests/rust_generation_sqlite_prepare_v10_reference.rs\":\"cfbc21a7361959d535e0a34490ab0c57b41866dbdaf6cbdff40586c4e13a09ea\",\"hia/tests/test_settlement_generation_sqlite_prepare_v10.py\":\"e46eb36201b28b1edfb8b5e8f27ab0d38fe7fe0145a580ee374269cad39b5849\",\"hia/platform/generation_sqlite_owner_v2/dispatch_binding.hepta\":\"e4929c230b7a45eb5156d1f52ed242280bf85c26ce48d42e34985fa470532e63\",\"hia/platform/generation_sqlite_owner_v2/owner.hepta\":\"e3ce5ad7ac32e3253531c17d9c88f153a062f632479d0c24541f783d1d8a4a42\",\"hia/src/codec/json_primitives.hepta\":\"63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f\",\"hia/src/control_plane/core.hepta\":\"4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8\",\"hia/src/crypto/sha256_stream.hepta\":\"a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe\",\"hia/src/service_settlement/generation_event_codec_v2.hepta\":\"8720dcc42a5146070357ee5c47d79043ae8872963994d65b29c22cd2b9bb6ce0\",\"hia/src/service_settlement/generation_event_root_v2.hepta\":\"d3737d511abfb70d980322d1641d469f2075f37662d31c445c38f78cf249cb99\",\"hia/src/service_settlement/generation_journal_row_v2.hepta\":\"b37ba88e57bc5df8eecd050f2347dd3c7ba955eda3a6490feed8c98e8c6cf6c8\",\"hia/src/service_settlement/generation_replay_dispatch_v2.hepta\":\"8dcae3871978259511e6fb823accabc5a2207f42220e1efff5f23e5a2ca2d82e\",\"hia/src/service_settlement/generation_replay_intent_v2.hepta\":\"b9294d8044b0202bfa9713da820e0b95dfc75f8b4883ec2db037d783450955cf\",\"hia/src/service_settlement/generation_replay_local_v2.hepta\":\"4518a88d88f46033d2b44289ab7a124f52e8f07f4e60aab0e69e795ecc9e1b3a\",\"hia/src/service_settlement/generation_replay_payment_v2.hepta\":\"bb1f0c7f7ee787a62634c872020f4d9ae6a5ccd2736640c7083022bddda3c44e\",\"hia/src/service_settlement/generation_replay_prepare_v2.hepta\":\"2855151e45e82186fc9cba6af6a82b26a7f37fc3c742636d1b69fe5577ccf01e\",\"hia/src/service_settlement/generation_replay_settlement_v2.hepta\":\"ddb7053bdf4b113960f801c05e967b29696e0a7f75be257ac35915a99216d97f\",\"hia/src/service_settlement/generation_replay_verified_v2.hepta\":\"4e0fd61eba845004ff8305f34a0d62d6c4f1c9fb1cd65127dc72fc3eb3830aad\",\"hia/src/state_import/export_row_validate.hepta\":\"d65780da37f9cec24676f0f458d8c44eb3bfa301c43ce6396589ddc38a9cace8\",\"hia/src/verification/closed_round.hepta\":\"59a8334c55c10bb4dfc0284b714e0a19a9ea96ea67ed1f78f08ddcbcc0d2a6f2\",\"hia/tests/native_support.py\":\"dd811b4b314d5e7420fba1e1e33a789345c4de92e28ba3c38f8e92418be3345b\",\"hia/tools/toolchain.py\":\"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63\",\"trillionnium/crates/trnm-pon-node/src/store/async_w1_generation_v2/task_owner.rs\":\"7434cc692edf2f6886e9fcd315d03000e06790672e34859334dc7f6fd0adce89\"},\"private_buffer_bytes\":4702880,\"protocol\":\"GP12-v1\",\"public_export\":\"trnm_generation_sqlite_prepare_owner_v12\",\"node_boundary\":\"actual borrowed external Rust Node owner\"}")
FILES = (
    "binding.py", "binding.json", "build.py", "link_readback.py", "emit_host.py", "emission.py",
    "carrier_linux_x64.S", "carrier_emitter.hepta", "carrier_observed_emitter.hepta",
    "authoring/generate_carrier.py", "authoring/generate_owner.py",
    "authoring/owner.dsl.py", "authoring/replay_commit.dsl.py", "authoring/ownership.hepta.inc",
    "owner.hepta", "make_binding.hepta", "replay_commit.hepta", "layout.json",
    "api.h", "exports.map", "component-fragment.json", "qualify.py", "README.md",
)
TESTS = (
    "hia/tests/rust_generation_sqlite_prepare_owner_v12_reference.rs",
    "hia/tests/test_settlement_generation_sqlite_prepare_owner_v12.py",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def bind_sources():
    inputs = bind_previous()
    for relative, digest in EXPECTED["pins"].items():
        path = ROOT / relative
        need(not path.is_symlink(), "Linked frozen physical-owner source")
        raw = path.read_bytes()
        need(sha(raw) == digest, "Frozen physical-owner source changed: " + relative)
        need(path not in inputs or inputs[path] == raw, "Conflicting frozen source")
        inputs[path] = raw
    for path in [*(HERE / name for name in FILES), *(ROOT / name for name in TESTS)]:
        need(not path.is_symlink(), "Linked v12 source")
        inputs[path] = path.read_bytes()
    need(json.loads(inputs[HERE / "binding.json"]) == EXPECTED,
         "Physical prepare owner source binding differs")
    authored, authoring_inputs = derive(ROOT)
    for name, value in authored.items():
        need(inputs[HERE / name] == value.encode(), "Authored coordinator differs: " + name)
    for name, digest in authoring_inputs.items():
        path = Path(name)
        raw = path.read_bytes()
        need(sha(raw) == digest and (path not in inputs or inputs[path] == raw),
             "Authoring source interval differs")
        inputs[path] = raw
    graph_path = HIA / "components.json"
    raw = graph_path.read_bytes()
    graph = json.loads(raw)
    fragment = json.loads(inputs[HERE / "component-fragment.json"])
    need(len(fragment) == 3 and all(graph["includes"].get(name) == rows
                                    for name, rows in fragment.items()),
         "Physical owner include wiring differs from the authored fragment")
    inputs[graph_path] = raw
    return inputs
