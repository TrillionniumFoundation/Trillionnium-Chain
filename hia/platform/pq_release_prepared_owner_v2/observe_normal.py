"""Execute fixed normal signed inputs through the actual prepared native owner.

The original Rust observation is read only after all native calls complete.
This is a new normal-domain comparison to retained original API evidence, not
a fresh complete original-crate test gate or an all-error equivalence claim.
"""
from __future__ import annotations

import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("TRNM_PQ_V2_SOURCE_ROOT") or HERE.parents[2]).resolve()
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_bundle_v1.corpus import adapt, NORMAL_CORPUS_SHA256
from hia.platform.pq_release_bundle_v1.observe_normal import API, Event, Signature, Result, View, buf

ORIGINAL_OBSERVATIONS = "448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82"
ORIGINAL_RECEIPT = "f01c94e015a2fd570def2e19561ec4afcf14dab5562b055f6de372b0aff8e158"
ANCHOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    return identity(Path(path).read_bytes())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def runtime_sources():
    captured = {str(Path(__file__).resolve()): file_identity(__file__)}
    for name in ("pq_release_bundle_v1/corpus.py", "pq_release_bundle_v1/observe_normal.py",
                 "release_unsigned_full_v1/fixtures.py", "release_unsigned_full_v1/observe.py"):
        relative = "hia/platform/" + name
        source = ROOT / relative
        original = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":" + relative],
                                  capture_output=True, check=True, timeout=30).stdout
        require(source.read_bytes() == original, "Retained typed API harness differs: " + relative)
        captured[str(source)] = identity(original)
    return captured


def admitted_image(path):
    path = Path(path).resolve(strict=True)
    report = json.loads(path.with_name("build.json").read_bytes())
    require(report["schema"] == "trnm.pq-prepared-owner-build.v2"
            and report["status"] == "LINKED_NOT_EXECUTED"
            and report["native_compiled"] and report["source_unchanged"]
            and report["image"] == file_identity(path)
            and report["owner_sidecar_integrated"]
            and report["c_runtime_bridges_linked"] is False
            and report["authored_isa_emitted_by_hia"]
            and set(report["native_bridge_objects"]) == {"lifetime", "bundle_bridge"}
            and report["runtime_image_mutation"] is False,
            "An actual independently built prepared owner is required")
    require(all(file_identity(name) == expected for name, expected in report["inputs"].items()),
            "Actual compiled source interval changed")
    require(all(file_identity(path.parent / name) == expected for name, expected in report["artifacts"].items()),
            "Actual compiled artifacts changed")
    return {"path": str(path), "image": file_identity(path),
            "build": file_identity(path.with_name("build.json")), "backend": report["backend"]}


def signatures(rows):
    storage = [buf(bytes.fromhex(row["signature"])) for row in rows]
    array = (Signature * len(rows))()
    for index, (row, block) in enumerate(zip(rows, storage, strict=True)):
        array[index].key_id[:] = bytes.fromhex(row["key_id"])
        array[index].signature = C.addressof(block)
        array[index].size = len(bytes.fromhex(row["signature"]))
    return array, storage


def snapshot(api, authority):
    output = C.create_string_buffer(24 + 80 * (32 + 36992))
    require(api.lib.trnm_pq_prepared_map_snapshot_v1(authority, output, len(output)) == 0,
            "Actual map public-data snapshot failed")
    raw = output.raw
    version, generation, count = (int.from_bytes(raw[at:at + 8], "little") for at in (0, 8, 16))
    require(version == 1 and generation in (1, 2) and count == 6, "Normal actual map layout differs")
    rows = []
    for slot in range(count):
        at = 24 + slot * (32 + 36992)
        key, cache = raw[at:at + 32], raw[at + 32:at + 32 + 36992]
        require(cache[:8] == b"P65CACHE" and cache[16:48] == key
                and int.from_bytes(cache[48:56], "little") == 36992,
                "Actual prepared cache binding differs")
        rows.append({"key_id": key.hex(), "cache": identity(cache)})
    used = raw[:24 + count * (32 + 36992)]
    return used, {"snapshot": identity(used), "generation": generation, "keys": rows}


def observe(library, corpus_path, original_directory, output):
    binding = admitted_image(library)
    sources_before = runtime_sources()
    corpus_path = Path(corpus_path).resolve(strict=True)
    adapt(corpus_path, NORMAL_CORPUS_SHA256)
    corpus = json.loads(corpus_path.read_bytes())
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    api = API(library)
    api.bind("trnm_pq_prepared_map_snapshot_v1", [C.c_void_p, C.c_void_p, C.c_uint64], C.c_uint64)
    api.bind("trnm_pq_prepared_material_references_v2", [C.c_void_p], C.c_uint64)
    api.bind("trnm_pq_rotation_bytes", [C.c_void_p], View)
    for name, args in (
        ("trnm_pq_release_initial_prepare_pinned", [C.c_void_p, C.c_void_p, C.c_uint64]),
        ("trnm_pq_release_bootstrap_pinned_with_material", [C.c_void_p, C.c_void_p, C.c_uint64, C.c_void_p]),
    ):
        api.bind(name, args, Result)
    api.bind("trnm_pq_release_authority_root_generation", [C.c_void_p], C.c_uint64)
    started = time.monotonic()
    result = {"schema": "trnm.pq-prepared-owner-normal.v2", "status": "FAIL",
        "library": binding, "corpus": file_identity(corpus_path), "normal_inputs_only": True,
        "fresh_original_rust_execution": False, "complete_original_gate": False,
        "whole_owner_gate": False, "constant_time_qualified": False,
        "all_error_equivalence_qualified": False, "production_activation": False,
        "retirement_accepted": False, "rows": [], "cache_snapshots": []}
    result["source_before"] = sources_before
    retained, events, event_ids = [], [], []
    try:
        initial = corpus["initial"]
        wire, pin = bytes.fromhex(initial["root_wire_hex"]), buf(bytes.fromhex(initial["pin_hex"]))
        root = api.take(api.lib.trnm_pq_release_root_from_rlr1(buf(wire), len(wire)), "trnm_pq_release", 1)
        initialized = initial["initialized_at"]
        owner = api.take(api.lib.trnm_pq_rotation_bootstrap_pinned(root, pin, initialized), "trnm_pq_rotation", 1)
        cache_before, summary = snapshot(api, owner)
        result["cache_snapshots"].append({"id": "__initial_root__", **summary})
        result["rows"].append({"id": "__initial_root__", "state": api.state(owner)})

        # Normal multiple-owner use of genuine initial prepared material. Each
        # handle is dropped exactly once, while the other map owners stay live.
        material = api.take(api.lib.trnm_pq_release_initial_prepare_pinned(root, pin, initialized),
                            "trnm_pq_release", 2)
        shared = [api.take(api.lib.trnm_pq_release_bootstrap_pinned_with_material(
            root, pin, initialized, material), "trnm_pq_release", 3) for _ in range(2)]
        refs = api.lib.trnm_pq_prepared_material_references_v2
        require([refs(value) for value in (material, *shared)] == [3, 3, 3],
                "Actual shared map references/cache bindings differ")
        result["shared_material_reference_observations"] = [3]
        for remaining, retired in zip((2, 1), (material, shared[0]), strict=True):
            require(api.lib.trnm_pq_release_drop(retired) == 0, "Shared initial owner drop failed")
            api.owned.remove(("trnm_pq_release", retired))
            require(api.lib.trnm_pq_release_authority_root_generation(shared[1]) == 1,
                    "Remaining actual shared map owner changed")
            require(refs(shared[1]) == remaining,
                    "Live shared cache bindings/refcount changed after normal release")
            result["shared_material_reference_observations"].append(remaining)
        require(api.lib.trnm_pq_release_drop(shared[1]) == 0, "Last shared initial owner drop failed")
        api.owned.remove(("trnm_pq_release", shared[1]))
        result["normal_shared_initial_handle_drop_observation"] = True
        result["normal_shared_map_refcount_and_cache_binding_observation"] = True
        result["complete_last_owner_leak_qualification"] = False
        result["shared_material_cache_reuse_executed"] = False

        for row in corpus["rows"]:
            observed = {"id": row["id"]}
            if row["kind"] == "release":
                metadata = bytes.fromhex(row["metadata_wire_hex"])
                meta = api.take(api.lib.trnm_pq_transition_metadata_from_rlm1(buf(metadata), len(metadata)),
                                "trnm_pq_transition", 2)
                message = api.take(api.lib.trnm_pq_transition_metadata_signing_message(meta),
                                   "trnm_pq_transition", 4)
                observed["message"] = api.view("trnm_pq_transition_bytes", message).hex()
                signed, storage = signatures(row["signatures"])
                retained.append((signed, storage))
                if row["mode"] == "bundle":
                    bundle = bytes.fromhex(row["bundle_wire_hex"])
                    incoming, outgoing = buf(bundle), C.create_string_buffer(bytes([0xCC]) * 265, 265)
                    code = api.lib.trnm_pq_bundle_accept_v1(owner, meta, signed, len(signed), row["now"],
                        incoming, len(bundle), outgoing, len(outgoing))
                    require(code == 0, "Actual prepared bundle acceptance refused: " + row["id"] + ": " + str(code))
                    require(incoming.raw == bundle and outgoing.raw[248:] == bytes([0xCC]) * 17,
                            "Normal input or result tail changed")
                    observed["projection"] = outgoing.raw[:248].hex()
                else:
                    accepted = api.take(api.lib.trnm_pq_rotation_accept(owner, meta, signed, len(signed), row["now"]),
                                        "trnm_pq_transition", 3)
                    projection = (int(api.lib.trnm_pq_transition_verified_role(accepted)).to_bytes(8, "little")
                        + int(api.lib.trnm_pq_transition_verified_version(accepted)).to_bytes(8, "little")
                        + api.view("trnm_pq_transition_verified_content", accepted)
                        + api.view("trnm_pq_transition_verified_checkpoint", accepted))
                    observed["projection"] = projection.hex()
                events.append(Event(2, row["now"], meta, C.addressof(signed), len(signed), None, 0))
                event_ids.append(row["id"])
                after, summary = snapshot(api, owner)
                require(after == cache_before, "Accept modified immutable actual map/cache bytes")
                result["cache_snapshots"].append({"id": row["id"], **summary, "unchanged_through_accept": True})
            elif row["kind"] == "rotate":
                wire = bytes.fromhex(row["root_wire_hex"])
                candidate = api.take(api.lib.trnm_pq_release_root_from_rlr1(buf(wire), len(wire)), "trnm_pq_release", 1)
                old, old_storage = signatures(row["old_signatures"])
                new, new_storage = signatures(row["new_signatures"])
                retained.extend(((old, old_storage), (new, new_storage)))
                accepted = api.take(api.lib.trnm_pq_rotation_rotate_root(owner, candidate, old, len(old),
                    new, len(new), row["now"]), "trnm_pq_rotation", 2)
                observed["checkpoint"] = api.view("trnm_pq_rotation_bytes", accepted).hex()
                events.append(Event(1, row["now"], candidate, C.addressof(old), len(old), C.addressof(new), len(new)))
                event_ids.append(row["id"])
                after, summary = snapshot(api, owner)
                require(summary["generation"] == 2 and after != cache_before,
                        "Rotation did not publish the new generation's real cache map")
                cache_before = after
                result["cache_snapshots"].append({"id": row["id"], **summary})
            else:
                require(row["kind"] == "recover" and row["event_ids"] == event_ids,
                        "Normal recovery event transport differs")
                event_array = (Event * len(events))(*events)
                recovered = api.take(api.lib.trnm_pq_rotation_recover_pinned(root, pin, initialized,
                    event_array, len(events), buf(bytes.fromhex(row["expected_checkpoint_hex"]))),
                    "trnm_pq_rotation", 1)
                require(api.state(recovered) == api.state(owner), "Normal prepared recovery state differs")
                after, summary = snapshot(api, recovered)
                require(after == cache_before, "Recovered independent map has different derived public cache bytes")
                result["cache_snapshots"].append({"id": row["id"], **summary, "independent_recovery_cache_equal": True})
            observed["state"] = api.state(owner)
            result["rows"].append(observed)
            save(output / "result.json", result)
            print(json.dumps({"id": row["id"], "status": "ACCEPTED"}), flush=True)

        # Read independently retained original outputs only after execution.
        original_directory = Path(original_directory)
        reference_raw = (original_directory / "observations.json").read_bytes()
        receipt_raw = (original_directory / "receipt.json").read_bytes()
        require(identity(reference_raw)["sha256"] == ORIGINAL_OBSERVATIONS
                and identity(receipt_raw)["sha256"] == ORIGINAL_RECEIPT,
                "Retained exact original public API observations differ")
        receipt, reference = json.loads(receipt_raw), json.loads(reference_raw)
        require(receipt["status"] == "PASS" and receipt["original_public_api_executed"]
                and receipt["candidate_results_read"] is False
                and receipt["signature_acceptance_stub_used"] is False
                and receipt["corpus"] == result["corpus"]
                and receipt["source_before"] == receipt["source_after"],
                "Retained original observation interval was not qualified")
        require(len(reference) == len(result["rows"]) == 10, "Normal comparison row count differs")
        for native, original in zip(result["rows"], reference, strict=True):
            require(native["id"] == original["id"] and native["state"] == original["state"],
                    "Actual state differs from complete original public API: " + native["id"])
            if "message" in native:
                require(native["message"] == original["message"], "Exact signed message differs")
                require(native["projection"] == original["result"]["projection"], "Actual public return projection differs")
            if "checkpoint" in native:
                require(native["checkpoint"] == original["result"]["checkpoint"], "Actual root return differs")
        require(admitted_image(library) == binding, "Compiled source/image changed during normal observations")
        require(file_identity(corpus_path) == result["corpus"], "Signed input corpus changed")
        result["source_after"] = runtime_sources()
        require(result["source_after"] == sources_before, "Normal observer source interval changed")
        result.update(status="NORMAL_DOMAIN_PENDING_RETIREMENT", same_call_accepted=5, ordinary_accepted=2,
            root_rotations=1, original_native_recoveries=1, signature_execution=True,
            cache_immutable_through_accepts=True, generation_bound_cache_rotation=True,
            independent_cache_recovery_equal=True, public_states_compared=10,
            public_return_projections_compared=7, root_return_projections_compared=1,
            retained_original_public_api_comparison=True,
            original_observations=identity(reference_raw), original_receipt=identity(receipt_raw))
    except BaseException:
        result.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        try:
            api.close()
            result["live_public_handles_remaining"] = 0
            if result["status"] == "NORMAL_DOMAIN_PENDING_RETIREMENT":
                result["status"] = "NORMAL_DOMAIN_PASS"
        except BaseException:
            result.update(status="FAIL", cleanup_traceback=traceback.format_exc())
            raise
        finally:
            result["seconds"] = time.monotonic() - started
            result["runner"] = file_identity(__file__)
            save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--original-observations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = observe(args.library, args.corpus, args.original_observations, args.output)
    print(json.dumps({key: report[key] for key in ("status", "seconds", "same_call_accepted")}, sort_keys=True))


if __name__ == "__main__":
    main()
