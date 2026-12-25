"""Bind the exact TaskLock actual-slice object to its original bounded Core.

The original compiler and bounded direct API are unchanged. Complete receipts,
Core bytes, source inputs, function partitions and relocations are retained.
Only each receipt's external output pathname is location dependent.
"""
from pathlib import Path
import hashlib
import json

from . import borrowed_extents as entry

ROOT = Path(__file__).resolve().parents[3]
SOURCE = "hia/src/worker_agent/task_lock_path.hepta"
SOURCE_IDENTITY = {"bytes": 27965, "sha256": "c0d62ef31b52830dd8a8921a2e285e0f962a11e70a4689ab499e0294b927ce60"}
ENTRY_IDENTITY = {"bytes": 20093, "sha256": "b832ab843455b4efcf208c60874866eb1f2a3a53b8e6b9098f71ef02088a5e43", "mode": 0o644}
OBJECT = {"bytes": 33856, "sha256": "591c5b039a3968f7b79d72d33cdfb1aeccdbabb5487a23b4a599f15cad47d346"}
REFERENCE = {"bytes": 33832, "sha256": "0e65b3f3c2c3003af16f08efdc4b1d55b26a843eb92adc74ff96a3f1217d0298"}
CORE = {"bytes": 234386, "sha256": "d1a20888eebaa5e4187701d6cb83c1b9b881e6bba16b3cf346c964c6cef49d26"}
CORE_SHA256 = "47d23758ab3daa772dd07fbf65b7870f80a4b8caabe868b0b45139aae234eccb"
REFERENCE_RECEIPT_BODY_SHA256 = "f96097bb36e599a41f858932b3c9ded78e618533bcb95465e5a56d634825137f"
COMPILER_SOURCE_MAP_SHA256 = "383be6e6b3f01c4ee87a41c9f12412883af66cb8644ee586dd33ef2f21d41e29"
COMPILER_REVISION = "62649f3b05e84ef1309837de52958ca6df8fb923"
COMPILER_TREE = "189b18b3532ac745743e4deed2d560ec10250f27"
INVENTORY = {"defined": ["f0", "wtl_decimal_size"], "undefined": ["abort", "memcpy"]}
need, identity, jb = entry.need, entry.identity, entry.jb


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def document(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, "Duplicate receipt key")
            value[key] = item
        return value
    value = json.loads(raw, object_pairs_hook=unique)
    need(jb(value) == raw, "Complete canonical receipt or Core bytes required")
    return value


def source_names():
    return tuple(sorted(set(entry.support.API_SOURCE_PINS) | {
        "hia/components.json", "hia/platform/worker_clock_aarch64_v1/static_build.py",
        "hia/platform/worker_process_aarch64_v1/elf_binding.py", SOURCE, entry.SELF,
    }))


def qualified_sources():
    values = {name: entry.read(ROOT / name)[1] for name in source_names()}
    need(values[entry.SELF] == ENTRY_IDENTITY, "Exact independent actual-slice entry")
    need({key: values[SOURCE][key] for key in ("bytes", "sha256")} == SOURCE_IDENTITY,
         "Original complete TaskLock business source")
    for name, sha in entry.support.API_SOURCE_PINS.items():
        need(values[name]["sha256"] == sha, "Unchanged shared direct API input: " + name)
    return values


def verify(raw, receipt_raw, core_raw, reference_raw, reference_receipt_raw):
    before = qualified_sources()
    need(identity(raw) == OBJECT and identity(reference_raw) == REFERENCE
         and identity(core_raw) == CORE, "Complete current/reference/Core identities")
    receipt, reference, core = map(document, (receipt_raw, reference_receipt_raw, core_raw))
    for value in (receipt, reference):
        path = value["output"]
        need(isinstance(path, str) and path.startswith("/") and
             not any(char in path for char in ("\0", "\n", "\r")) and
             all(part not in (".", "..") for part in Path(path).parts),
             "Canonical reported external object pathname")
        need(value["ok"] is True and value["status"] == "native_emitted_not_executed"
             and value["kind"] == "object" and value["target"] == entry.TARGET
             and value["binary_inventory"] == INVENTORY and value["flags"] == [],
             "Original emission status, target and complete symbols")
    normalized_reference = dict(reference)
    normalized_reference["output"] = "<external-output>"
    need(identity(canonical(normalized_reference))["sha256"] == REFERENCE_RECEIPT_BODY_SHA256,
         "Every original bounded receipt field other than output location")
    need(reference["schema"] == "hepta.hia.program.direct-native.v1"
         and reference["profile"] == entry.REFERENCE_PROFILE
         and reference["foreign_buffer_exports"] == [["f0", 1 << 20]]
         and identity(canonical(reference["source_identity"]))["sha256"] == COMPILER_SOURCE_MAP_SHA256,
         "Original bounded API and complete compiler closure")
    need(identity(canonical(core))["sha256"] == CORE_SHA256
         == reference["core_sha256"] == reference["input_sha256"],
         "Complete original verified Core identity")
    source_inputs = [
        {"path": "src/worker_agent/task_lock_path.hepta", "sha256": SOURCE_IDENTITY["sha256"]},
        {"path": "components.json", "sha256": before["hia/components.json"]["sha256"]},
    ]
    migration = reference["chain_migration"]
    need(migration["inputs"] == source_inputs
         and migration["source_sha256"] == SOURCE_IDENTITY["sha256"]
         and migration["toolchain_revision"] == COMPILER_REVISION
         and migration["toolchain_tree"] == COMPILER_TREE
         and migration["external_execution_attempts"] == [],
         "Complete original composition inputs and fixed compiler")
    proof = entry.preserve_core_and_helpers(reference_raw, raw)
    _ep, text, _functions, _relocations = entry.object_functions(raw)
    sources = {
        "compiler": reference["source_identity"],
        "entry": {entry.SELF: ENTRY_IDENTITY},
        "entry_contract": entry.entry_contract(),
        "scope": "exact declared source files in a trusted fresh Python process; not loaded-memory attestation",
    }
    bounded = {"object": REFERENCE, "receipt": identity(reference_receipt_raw),
               "profile": entry.REFERENCE_PROFILE, "core_sha256": CORE_SHA256,
               "input_sha256": CORE_SHA256}
    expected = dict(reference)
    expected.update(
        schema="trnm.worker-task-lock.actual-slice-direct-native.v1", profile=entry.PROFILE,
        output=receipt["output"], artifact_bytes=OBJECT["bytes"], artifact_sha256=OBJECT["sha256"],
        object_sha256=OBJECT["sha256"], machine_text_sha256=identity(text)["sha256"],
        machine_text_bytes=len(text), implementation_sha256=identity(jb(sources))["sha256"],
        source_identity_scope="unchanged fixed compiler plus explicit Chain actual-slice entry",
        exports=INVENTORY["defined"], function_frames=reference["function_frames"],
        foreign_buffer_exports=[["f0", "actual Rust slice extents"]],
        binary_inventory=INVENTORY, entry_source_identity=sources,
        entry_contract=entry.entry_contract(),
        external_abi="AAPCS64 six pointer/length words; actual Rust slice extents; u32 Core result or nonzero u32 guard status",
        bounded_reference=bounded, entry_preservation=proof)
    expected["runtime_assumptions"] = list(reference["runtime_assumptions"]) + [
        "the explicit Chain entry consumes each actual Rust slice extent and returns u32",
        "isize::MAX is the Rust byte-slice representation boundary, not a workload size policy",
    ]
    expected["claims"] = dict(reference["claims"], original_core_and_other_wrappers_preserved=True,
                              independent_actual_slice_object_reemitted=True,
                              shared_bounded_api_modified=False)
    expected["chain_migration"] = dict(
        migration, backend="aarch64-direct-rust-slice-extent", entry_profile=entry.PROFILE,
        entry_source=ENTRY_IDENTITY, bounded_reference_profile=entry.REFERENCE_PROFILE,
        bounded_reference_api_unchanged=True, external_execution_attempts=[],
        object_symbols=INVENTORY)
    need(receipt == expected, "Complete actual-slice receipt differs from its exact original derivation")
    need(qualified_sources() == before, "Complete input source interval changed")
    return {
        "schema": "trnm.worker-task-lock.actual-slice-static-input.v1",
        "profile": entry.PROFILE, "entry_contract": entry.entry_contract(),
        "current_object": OBJECT, "current_receipt": identity(receipt_raw),
        "bounded_object": REFERENCE, "bounded_receipt": identity(reference_receipt_raw),
        "core_file": CORE, "core_sha256": CORE_SHA256, "preservation": proof,
        "complete_receipts_checked": True, "receipt_output_path_is_only_location_projection": True,
        "source_inputs": before, "shared_bounded_api_unchanged": True,
        "native_execution_qualified": False,
    }
