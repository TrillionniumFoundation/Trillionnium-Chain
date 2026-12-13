"""Retained mutation controls on owned copies, never on either real checkout."""
from copy import deepcopy
from pathlib import Path
import shutil

from . import contract as c

NAMES = frozenset((
    "manifest-byte", "typed-binding-byte", "encoded-archive-byte", "linker-script-byte",
    "legacy-raw-gate-byte", "historical-union-source-byte", "candidate-raw-source-byte",
    "reference-raw-source-byte", "nonidentity-main", "retained-payload-byte", "unsupported-inverse",
    "candidate-interval-drift", "reference-interval-drift", "candidate-map-omission",
    "reference-map-omission", "union-path-omission", "candidate-projected-as-current",
    "union-overlap-conflict", "reference-mislabeled-original-commit", "reproduced-archive-byte",
))


def reject(where, label, action, expected, detail=None):
    where = Path(where) / label
    where.mkdir(parents=True, exist_ok=False)
    try:
        action()
    except ValueError as error:
        text = str(error)
        c.require(expected in text, "Control failed for an unrelated reason: " + label + ": " + text)
        row = {"status": "REJECTED", "control": label, "actual_error": text,
               "expected_error_fragment": expected, "detail": detail}
        c.save(where / "result.json", row)
        return row
    raise ValueError("Negative source control was admitted: " + label)


def run(output, candidate, reference, history, inverse, capsule, archive):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    copied = output / "copied-historical-inputs"
    copied.mkdir()
    names = set(history["sources"]) | set(history["raw_bindings"]) | set(history["legacy_raw_gates"])
    for name in sorted(names):
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(reference) / name, target)
    c.require(c.historical(copied) == history, "Control copy does not contain the real frozen inputs")
    proof = {}

    def mutation(label, source, validate, message):
        path = copied / source
        before = path.read_bytes()
        after = bytes([before[0] ^ 1]) + before[1:]
        path.write_bytes(after)
        try:
            row = reject(output, label, validate, message,
                         {"copied_path": source, "before": c.identity(before), "mutated": c.identity(after),
                          "actual_candidate_and_reference_modified": False})
            (output / label / "before.raw").write_bytes(before)
            (output / label / "mutated.raw").write_bytes(after)
            proof[label] = row
        finally:
            path.write_bytes(before)

    for label, name in (
        ("manifest-byte", "task_lock_source.json"),
        ("typed-binding-byte", "ack_append_binding.rs"),
        ("encoded-archive-byte", "log_append_selfhost.hex"),
        ("linker-script-byte", "ack_append_sections.ld"),
    ):
        mutation(label, c.BOUNDARY + name, lambda: c.historical(copied), "Raw historical binding changed")

    mutation("historical-union-source-byte", c.MAIN, lambda: c.historical(copied), "Historical source drift")
    mutation("legacy-raw-gate-byte", "hia/tests/test_worker_execute_payload_digest.py",
             lambda: c.historical(copied), "Original raw source gate changed")
    for role, root, name in (
        ("candidate", candidate, "hia/platform/worker_private_consumer_source_v2/contract.py"),
        ("reference", reference, "hia/platform/worker_private_automatic_submission_v2/static_owner.py"),
    ):
        path = copied / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(root) / name, path)
        expected = {name: c.identity(path.read_bytes())}
        mutation(role + "-raw-source-byte", name,
                 lambda expected=expected, role=role: c.require_map(copied, expected, role), role + " source drift")

    retained = c.read_source(candidate, c.RETAINED)
    original = c.read_source(reference, c.MAIN)
    altered = original[:-1] + bytes([original[-1] ^ 1])
    proof["nonidentity-main"] = reject(output, "nonidentity-main",
        lambda: c.identity_inverse(altered, original, retained), "Only the identity main inverse is admitted",
        {"candidate_mutation": c.identity(altered)})
    proof["retained-payload-byte"] = reject(output, "retained-payload-byte",
        lambda: c.identity_inverse(original, original, altered), "Retained original main payload differs",
        {"retained_mutation": c.identity(altered)})
    invalid_inverse = deepcopy(inverse)
    invalid_inverse["edits"] = [{"offset": 0, "remove": 1, "insert_hex": "00"}]
    proof["unsupported-inverse"] = reject(output, "unsupported-inverse",
        lambda: c.validate_inverse(invalid_inverse), "Unsupported or stale main inverse", invalid_inverse)

    before = {c.MAIN: c.MAIN_IDENTITY}
    changed = {c.MAIN: c.identity(altered)}
    for role in ("candidate", "reference"):
        proof[role + "-interval-drift"] = reject(output, role + "-interval-drift",
            lambda role=role: c.require_interval(before, changed, role), role + " source interval changed")

    def capsule_control(label, change, message):
        value = deepcopy(capsule)
        change(value)
        proof[label] = reject(output, label,
            lambda: c.validate_capsule(value, capsule["candidate"], capsule["reference"], history, inverse), message)

    capsule_control("candidate-map-omission", lambda value: value["candidate"]["sources"].pop(c.MAIN),
                    "Candidate/reference source domain differs")
    capsule_control("reference-map-omission", lambda value: value["reference"]["sources"].pop(c.MAIN),
                    "Candidate/reference source domain differs")
    capsule_control("union-path-omission", lambda value: value["historical"]["sources"].pop(c.MAIN),
                    "Historical binding or union omitted")
    capsule_control("candidate-projected-as-current", lambda value:
                    value["candidate"]["sources"].update({c.MAIN: changed[c.MAIN]}),
                    "Candidate/reference source domain differs")
    conflicting = {kind: c.unique_json(c.read_source(reference, c.BOUNDARY + kind + "_source.json"))
                   for kind in c.COUNTS}
    conflicting["ack_append"]["sources"][c.MAIN] = c.identity(altered)
    proof["union-overlap-conflict"] = reject(output, "union-overlap-conflict",
        lambda: c.join_manifests(conflicting), "Historical source union conflict", {"path": c.MAIN})
    wrong_reference = deepcopy(capsule["reference"]["context"])
    wrong_reference["head"] = c.ORIGINAL_COMMIT
    proof["reference-mislabeled-original-commit"] = reject(output, "reference-mislabeled-original-commit",
        lambda: c.require_reference_context(wrong_reference), "actual frozen static-owner source checkout",
        wrong_reference)
    raw_archive = Path(archive).read_bytes()
    bad_archive = raw_archive[:-1] + bytes([raw_archive[-1] ^ 1])
    proof["reproduced-archive-byte"] = reject(output, "reproduced-archive-byte",
        lambda: c.require(c.identity(bad_archive) == c.STATIC_ARCHIVE, "Reproduced static archive differs"),
        "Reproduced static archive differs", {"original": c.identity(raw_archive), "changed": c.identity(bad_archive)})
    (output / "reproduced-archive-byte" / "mutated.a").write_bytes(bad_archive)
    c.require(c.historical(copied) == history, "Historical control copy was not restored exactly")
    c.require(set(proof) == NAMES, "Incomplete retained source control roster")
    c.save(output / "controls.json", proof)
    return proof
