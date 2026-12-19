"""An exact, reversible Rust source candidate; no native dispatch is selected."""
from pathlib import Path

from hia.platform.worker_private_consumer_source_v2 import contract as original
from hia.platform.worker_private_consumer_source_v2 import snapshot

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-private-main-split-candidate.v2"
MAIN = original.MAIN
ENTRY = "trillionnium/crates/trnm-worker-agent/src/private_submission_entry.rs"
TEMPLATE = "hia/platform/worker_private_main_split_v2/private_submission_entry.rs"
BEGIN, END = 7968, 8781
INCLUDE = b'include!("private_submission_entry.rs");\n'
ENTRY_IDENTITY = {"bytes": 813,
                  "sha256": "29ed41ed7d2095f4204432471d2e030ef84615335e7b38a33214935accbb5689"}
CANDIDATE_MAIN = {"bytes": 70047,
                  "sha256": "436ef24b676d7655b3b3604245c4f0243adc75f6ed096ac2f4d87ffb6774d103"}
require, identity, save = original.require, original.identity, original.save
read_source, source_map = original.read_source, original.source_map


def forward(raw, entry):
    require(identity(raw) == original.MAIN_IDENTITY, "Split requires the exact original main")
    require(identity(entry) == ENTRY_IDENTITY and raw[BEGIN:END] == entry,
            "Split entry does not contain the exact original complete function")
    require(INCLUDE not in raw, "Split include already exists in the original")
    candidate = raw[:BEGIN] + INCLUDE + raw[END:]
    require(identity(candidate) == CANDIDATE_MAIN and candidate.count(INCLUDE) == 1,
            "The reviewed forward source transformation differs")
    return candidate


def inverse(candidate, entry, reference):
    require(identity(candidate) == CANDIDATE_MAIN and candidate.count(INCLUDE) == 1,
            "Candidate main is not the exact reviewed include splice")
    require(identity(entry) == ENTRY_IDENTITY, "Candidate extracted function changed")
    require(candidate[BEGIN:BEGIN + len(INCLUDE)] == INCLUDE, "Candidate include offset changed")
    restored = candidate[:BEGIN] + entry + candidate[BEGIN + len(INCLUDE):]
    require(identity(reference) == original.MAIN_IDENTITY and restored == reference,
            "Inverse does not reconstruct the actual original reference bytes")
    require(candidate == forward(reference, entry), "Forward/inverse source identity differs")
    return {"schema": "trnm.worker-private-main-extraction-inverse.v2", "kind": "single-exact-include",
            "path": MAIN, "entry_path": ENTRY, "offset": BEGIN, "reference_removed_bytes": END - BEGIN,
            "include_hex": INCLUDE.hex(), "candidate_raw": identity(candidate),
            "entry_raw": identity(entry), "reference_raw": identity(reference),
            "reconstructed_raw": identity(restored), "complete_function_bytes_unchanged": True,
            "projected_bytes_claimed_as_current": False, "native_dispatch_selected": False,
            "debug_source_locations_equivalent": False}


def capture(root, role):
    """Bind the actual complete active tree of this explicitly named domain.

The stage-1 fixed cd269 reference policy remains unchanged in its own module.
Here the reference is the actual clean producer commit and the candidate is its
real two-file child commit. Neither is relabeled as the 906 Rust original.
"""
    root = Path(root).resolve(strict=True)
    context = snapshot.context(root, role)
    entries = snapshot.tree_entries(root)
    sources, blobs, omitted = {}, {}, []
    for name, row in entries.items():
        if snapshot.archived(name):
            omitted.append(name)
            continue
        raw = read_source(root, name)
        require(original.git_blob(raw) == row["blob"], "Actual domain differs from its genuine blob: " + name)
        require(bool((root / name).stat().st_mode & 0o111) == (row["mode"] == "100755"),
                "Actual domain source mode differs: " + name)
        sources[name], blobs[name] = identity(raw), row
    require(context == snapshot.context(root, role), "Git domain changed during capture")
    return {"context": context, "sources": dict(sorted(sources.items())),
            "git_bindings": dict(sorted(blobs.items())), "materialization_policy": snapshot.POLICY,
            "active_sources": len(sources), "genuine_tree_entries": len(entries),
            "omitted_archive_paths": len(omitted),
            "omitted_archive_roster": identity(("\n".join(sorted(omitted)) + "\n").encode()),
            "all_active_sources_match_genuine_git_blobs": True,
            "complete_archive_payload_checkout_claimed": False}


def bind_domains(reference, candidate, reference_root, candidate_root):
    require(reference["context"]["role"] == "reference" and candidate["context"]["role"] == "candidate",
            "Source domain roles differ")
    require(reference["context"]["head"] != candidate["context"]["head"], "Candidate must be a real new commit")
    parent = snapshot.git(candidate_root, "show", "-s", "--format=%P", "HEAD").decode().strip()
    require(parent == reference["context"]["head"], "Candidate is not the actual reference's single child")
    before, after = reference["sources"], candidate["sources"]
    require(set(after) == set(before) | {ENTRY} and ENTRY not in before,
            "Candidate source addition/removal roster differs")
    require({name for name in before if before[name] != after[name]} == {MAIN},
            "Candidate changed a source outside the reviewed main splice")
    require(all(reference["git_bindings"][name]["mode"] == candidate["git_bindings"][name]["mode"]
                for name in before) and candidate["git_bindings"][ENTRY]["mode"] == "100644",
            "Candidate changed a source mode")
    full_before, full_after = snapshot.tree_entries(reference_root), snapshot.tree_entries(candidate_root)
    require(set(full_after) == set(full_before) | {ENTRY}
            and all(full_before[name] == full_after[name] for name in full_before if name != MAIN),
            "Candidate changed an archived or otherwise unreviewed Git tree entry")
    history = original.historical(reference_root)
    expected = {**history["sources"], **history["raw_bindings"], **history["legacy_raw_gates"]}
    for name, wanted in expected.items():
        require(before.get(name) == wanted, "Reference historical input differs: " + name)
        require(after.get(name) == (CANDIDATE_MAIN if name == MAIN else wanted),
                "Actual candidate historical input differs: " + name)
    reconstructed = inverse(read_source(candidate_root, MAIN), read_source(candidate_root, ENTRY),
                            read_source(reference_root, MAIN))
    snapshot.require_origin_payload(reference_root, read_source(reference_root, original.RETAINED))
    return {"schema": SCHEMA, "reference": reference, "candidate": candidate,
            "historical_raw_bindings": history, "inverse": reconstructed,
            "candidate_actual_historical_inputs": {name: after[name] for name in sorted(history["sources"])},
            "scope": {"candidate_main_actually_changed": True, "two_real_git_commits": True,
                      "legacy_raw_gate_bodies_changed": False, "reference_root_override": False,
                      "legacy_gate_accepts_inverse_as_current": False, "worker_native_selection": False,
                      "production_activation": False, "runtime_error_poisoning_equivalence": False}}
