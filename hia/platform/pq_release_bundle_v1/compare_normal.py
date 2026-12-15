"""Compare retained normal native observations with the complete original API.

This command consumes two independently executed observations. It does not run a
verifier, predict an authorization result, or turn a normal corpus into full crate
qualification. Ordinary native return projections were not captured by the
initial native runner; only their actual public states are compared here.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath

ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
CORPUS = "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3"
TREES = {"trillionnium": "590c080d68b458b7cfc574ed368bb7bfc271a63c",
         "config/pon": "00f3fa4911d2e27aa759361dc87c4533efd0963e"}
OPERATIONS = {"accept": 2, "bundle_accept": 5, "rotate": 1, "recover": 1}
STATE_FIELDS = {"checkpoint", "current", "generation", "root_digest", "versions"}
PHASE_SOURCES = {
    "guard": "pq_bundle_guard_v1.hepta",
    "identity": "pq_role_identity.hepta",
    "locator": "pq_signature_set.hepta",
    "message": "pq_signing_message.hepta",
    "quorum": "pq_bundle_callback_quorum.hepta",
    "state": "pq_bundle_owned_state_v1.hepta",
    "unsigned": "release_unsigned_full_v1.hepta",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same_identity(actual, expected, label):
    require(actual == {key: expected[key] for key in ("bytes", "sha256")},
            "File identity differs: " + label)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def state(value):
    require(isinstance(value, dict) and set(value) == STATE_FIELDS,
            "Public owner state fields differ")
    require(len(value["current"]) == 4 and len(value["versions"]) == 4,
            "Public owner role state extent differs")
    return value


def compare(args):
    captured = {}
    originals = {}

    def read(path, label, expected=None, document=True):
        path = Path(path)
        require(path.is_file() and not path.is_symlink(), "Regular evidence file required: " + label)
        raw = path.read_bytes()
        item = identity(raw)
        if expected is not None:
            same_identity(item, expected, label)
        captured[label] = item
        originals[label] = (path, item)
        return json.loads(raw) if document else raw

    original = read(args.original / "result.json", "original/observation-receipt")
    require(original["status"] == "PASS" and original["original_public_api_executed"] is True
            and original["normal_public_calls_accepted"] is True,
            "The complete original public API did not accept the normal input corpus")
    require(original["candidate_results_read"] is False
            and original["signature_acceptance_stub_used"] is False,
            "The original observation must be independent of candidate results")
    require(original["actual_original_method"] == "PqReleaseAuthorityV1::accept_bundle",
            "The original method differs")
    require(original["input_rows"] == 9 and original["request_rows"] == 10
            and original["operations"] == OPERATIONS, "Original observation coverage differs")
    before, after = original["source_before"], original["source_after"]
    require(before == after and before["status"] == "PASS"
            and before["source_unchanged"] is True and before["source_files"] == 1830,
            "Original execution source/dependency/tool/runtime interval differs")
    require(read(args.original / "interval-before.json", "original/interval-before") == before
            and read(args.original / "interval-after.json", "original/interval-after") == after,
            "Original interval files differ from the execution receipt")

    build = read(args.original_build / "result.json", "original/build-receipt",
                 original["build_receipt"])
    require(build["status"] == "PASS" and build["complete_original_crate_built"] is True
            and build["public_api_observer_linked"] is True,
            "Complete original feature build did not pass")
    require(build["original_anchor"] == ORIGINAL and build["genuine_commit"] == ORIGINAL
            and build["source_trees"] == TREES and build["source_files"] == 1830,
            "Original source identity differs")
    require(build["crate_features"] == ["pq-root-v3"] and build["default_features"] is False,
            "Original feature selection differs")
    require(build["original_crate_function_extraction_used"] is False
            and build["signature_acceptance_stub_used"] is False
            and build["source_unchanged"] is True, "Original source admission differs")
    require(build["adapter_sources"] == before["observer_sources"]
            and build["tools"] == before["tools"]
            and build["runtime_libraries"] == before["runtime_libraries"],
            "Original build and execution identities differ")
    for name, field in (("source-inventory.json", "source_inventory"),
                        ("cargo-artifact-graph.json", "artifact_graph"),
                        ("cargo-library-bindings.json", "library_bindings"),
                        ("original-reference", "binary")):
        read(args.original_build / name, "original/build/" + name, build[field], False)
    for name in ("registry-before.json", "registry-after.json"):
        read(args.original / name, "original/" + name, before["registry"], False)
    for name, expected in build["adapter_sources"].items():
        read(args.producer / "hia/platform/pq_release_bundle_v1" / name,
             "source/original-observer/" + name, expected, False)
    for name, expected in build["original_guard_sources"].items():
        read(args.producer / name, "source/original-guard/" + name, expected, False)

    corpus = read(args.original / "corpus.json", "input/corpus", original["corpus"])
    require(original["corpus"]["sha256"] == CORPUS
            and corpus["schema"] == "trnm.pq-release-bundle-normal-inputs.v1",
            "Use the admitted input-only normal corpus")
    binding = read(args.original / "input-binding.json", "input/binding", original["input_binding"])
    requests_raw = read(args.original / "requests.jsonl", "input/requests",
                        binding["requests"], False)
    requests = [json.loads(line) for line in requests_raw.splitlines()]
    require(binding["candidate_results_read"] is False and binding["business_result_computed"] is False
            and binding["signatures_changed"] is False and binding["corpus"] == original["corpus"],
            "Original input transport admission differs")
    observations = read(args.original / "observations.json", "original/observations",
                        original["observations"])
    expected_ids = ["__initial_root__"] + [row["id"] for row in corpus["rows"]]
    require([row["id"] for row in requests] == expected_ids
            and [row["id"] for row in observations] == expected_ids
            and len(set(expected_ids)) == 10, "Original request/output row identity differs")

    native = read(args.native / "observations/result.json", "native/observations")
    require(native["schema"] == "trnm.pq-release-bundle-normal-native.v1"
            and native["status"] == "PASS" and native["normal_inputs_only"] is True,
            "Native normal execution did not pass")
    require(native["corpus"] == original["corpus"]
            and native["actual_signed_fixture"] is True
            and native["same_live_owner_updated"] is True
            and native["live_native_handles_remaining"] == 0,
            "Native actual execution admission differs")
    native_build = read(args.native / "native/selfhost/build.json", "native/build",
                        native["library"]["build"])
    require(native_build["status"] == "LINKED_NOT_EXECUTED"
            and native_build["backend"] == "selfhost" and native_build["linked_owner_built"] is True
            and native_build["source_unchanged"] is True
            and native_build["runtime_image_mutation"] is False,
            "Native build identity or source interval differs")
    image = read(args.native / "native/selfhost/pq-release-bundle-v1.so", "native/image",
                 native["library"]["image"], False)
    same_identity(identity(image), native_build["image"], "native/build image")
    require(set(native["library"]["phase_sources"]) == set(PHASE_SOURCES),
            "Native phase source set differs")
    for phase in PHASE_SOURCES:
        expected = native["library"]["phase_sources"][phase]
        require(native_build["phases"][phase]["source"] == expected
                and native_build["phases"][phase]["fallback_used"] is False,
                "Native compiled phase binding differs: " + phase)
        read(args.native / "native/selfhost" / phase / "source.hepta",
             "source/native-composed/" + phase, expected, False)
    # Four phases use includes. Bind their complete compiled units above, then
    # every recorded producer input, including native C/assembly, headers,
    # generators and build files. Archived input copies must resolve to the
    # same unique relative source, with matching identities for all aliases.
    producer_inputs = {}
    producer_mapping = []
    external_pins = {}
    anchors = {"hia", "trillionnium", "config", "scripts"}
    for path, expected in sorted(native_build["inputs"].items()):
        old = PurePosixPath(path)
        require(old.is_absolute() and ".." not in old.parts,
                "Native captured input path is not canonical")
        positions = [index for index, part in enumerate(old.parts) if part in anchors]
        if positions:
            require(len(positions) == 1, "Native input has ambiguous producer mapping: " + path)
            relative = PurePosixPath(*old.parts[positions[0]:]).as_posix()
        elif old.name in {"PROJECT_ID", "PROJECT_BOUNDARY.json"}:
            relative = old.name
        else:
            # These are identities captured by the actual build, not a claim
            # that the historical compiler/tool/artifact path still exists.
            external_pins[path] = expected
            continue
        source_path = args.producer / relative
        require(source_path.resolve().is_relative_to(args.producer),
                "Native producer mapping escaped its root: " + path)
        if relative in producer_inputs:
            require(producer_inputs[relative] == expected,
                    "Native input aliases have conflicting identities: " + relative)
        producer_inputs[relative] = expected
        producer_mapping.append({"recorded_path": path, "producer_relative_path": relative,
                                 "identity": expected})
    required_sources = {"hia/src/release_bundle/" + name for name in PHASE_SOURCES.values()}
    required_sources |= {"hia/components.json", "hia/platform/pq_release_bundle_v1/owner_bridge.c",
                         "hia/platform/pq_release_bundle_v1/build.py",
                         "hia/platform/pq_release_bundle_v1/layout-pins.json",
                         "hia/platform/pq_release_bundle_v1/pq_release_bundle_v1.h",
                         "hia/platform/pq_release_bundle_v1/guard-source-binding.json",
                         "hia/platform/pq_release_bundle_v1/state-source-binding.json"}
    require(required_sources <= set(producer_inputs), "Native producer input closure is incomplete")
    for relative, expected in sorted(producer_inputs.items()):
        read(args.producer / relative, "source/native-input/" + relative, expected, False)
    for key, value in corpus["initial"].items():
        require(native["initial"][key] == value, "Native initial input differs: " + key)
    require([row["id"] for row in native["rows"]] == expected_ids[1:],
            "Native result row identity differs")
    require(state(observations[0]["state"]) == state(native["initial"]["state"]),
            "Initial public owner state differs")

    rows = []
    counts = Counter()
    for source, rust, hia in zip(corpus["rows"], observations[1:], native["rows"]):
        name = source["id"]
        for key, value in source.items():
            require(hia[key] == value, "Native input differs: " + name + "/" + key)
        require(hia["status"] == "PASS" and "error" not in rust,
                "Normal API call did not pass: " + name)
        require(state(rust["state"]) == state(hia["state"]), "Public state differs: " + name)
        row = {"id": name, "kind": source["kind"], "public_state_equal": True,
               "state": identity(canonical(rust["state"]))}
        if source["kind"] == "release":
            row["mode"] = source["mode"]
            if source["mode"] == "bundle":
                actual = bytes.fromhex(hia["actual_projection_hex"])
                reference = bytes.fromhex(rust["result"]["projection"])
                require(len(actual) == 248 and reference == actual,
                        "Actual 248-byte bundle return projection differs: " + name)
                require(hia["native_status"] == 0
                        and hia["guards_unchanged"] is True and hia["input_unchanged"] is True
                        and hia["output_tail_unchanged"] is True,
                        "Native normal-call buffer observations differ: " + name)
                row.update(actual_bundle_projection_equal=True, projection=identity(actual),
                           unchanged_input_guards_and_tail=True)
                counts["actual_bundle_projections"] += 1
            else:
                row["native_return_projection_captured"] = False
                row["comparison_scope"] = "actual public owner state only"
                counts["ordinary_public_states"] += 1
        elif source["kind"] == "rotate":
            require(rust["result"]["checkpoint"] == hia["state"]["checkpoint"],
                    "Original rotation return checkpoint differs: " + name)
            counts["root_rotations"] += 1
        elif source["kind"] == "recover":
            require(state(rust["result"]["state"]) == state(hia["state"]),
                    "Recovered public state differs: " + name)
            require(rust["state"] == observations[-2]["state"],
                    "The original observation must leave the live owner unchanged on non-installing recovery")
            row["events_recovered"] = len(source["event_ids"])
            require(row["events_recovered"] == 8, "Normal history extent differs")
            counts["recoveries"] += 1
        else:
            raise ValueError("Unrecognized normal corpus operation")
        rows.append(row)
    require(dict(counts) == {"actual_bundle_projections": 5, "ordinary_public_states": 2,
                             "root_rotations": 1, "recoveries": 1},
            "Normal comparison coverage differs")
    require(state(native["final_state"]) == state(observations[-1]["state"]),
            "Final public owner state differs")
    for label, (path, expected) in originals.items():
        require(identity(path.read_bytes()) == expected, "Evidence changed during comparison: " + label)
    return {"schema": "trnm.pq-release-bundle-original-normal-comparison.v1", "status": "PASS",
            "original_anchor": ORIGINAL, "corpus": original["corpus"], "inputs": captured,
            "input_files_unchanged": True, "actual_signed_normal_corpus_differential_passed": True,
            "initial_public_state_equal": True, "public_states_compared": 10,
            "final_public_state_equal": True, "counts": dict(counts), "rows": rows,
            "reference_executed_here": False, "native_executed_here": False,
            "comparison_uses_retained_actual_observations": True,
            "current_native_producer_inputs_verified": len(producer_inputs),
            "current_native_hia_inputs_verified": sum(name.startswith("hia/") for name in producer_inputs),
            "native_producer_input_mapping": producer_mapping,
            "external_native_build_input_pins": external_pins,
            "external_native_build_paths_rechecked": False,
            "ordinary_native_return_projections_compared": False,
            "signature_call_count_instrumented": False, "prepared_verifier_work_equivalent": False,
            "native_lifetime_bridge_language": native_build["native_lifetime_bridge_language"],
            "pure_hia_owner": False, "complete_original_gate": False,
            "whole_original_crate_test_suite_passed": False, "node_integration_complete": False,
            "retirement_accepted": False, "production_activation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("producer", "original", "original-build", "native", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.producer = args.producer.resolve()
    args.output = args.output.resolve()
    require(not args.output.exists() and not args.output.is_relative_to(args.producer),
            "Use fresh comparison output outside the producer checkout")
    args.output.mkdir(parents=True)
    try:
        result = compare(args)
    except Exception as error:
        failure = {"schema": "trnm.pq-release-bundle-original-normal-comparison.v1",
                   "status": "FAIL", "error_type": type(error).__name__, "error": str(error)}
        (args.output / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
        raise
    result["comparator"] = identity(Path(__file__).read_bytes())
    (args.output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "counts", "public_states_compared")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
