"""Exact public view of one path-redacted completed-learning fixture log.

This engineering-fixture adapter preserves the original manifest. It does not
authenticate an execution or turn the redacted log into original stdout.
"""
from __future__ import annotations

import hashlib
import json
import re

SCHEMA = "trnm-cell-learning-completion-redacted-log-view-v1"
ORIGINAL_MANIFEST_SHA256 = "20494674f908eb9b2565a561b5a5567abb5666b6fdfa450f8e89daf02dec31e7"
ORIGINAL_LOG_SHA256 = "dd87a08e99c8fd1f9d4aa3fff7032d71f8b429574cc8e590098af22245f4003e"
REDACTED_LOG_SHA256 = "f5469040f3f54e4e65b62edf3224ca7e5c7e444ce20b8aa0f824ba2ec4214bdf"
NATIVE_SOURCE = "34eacaec1c94032f4980807e4a6f7c3516a7dafc"
NATIVE_TREE = "fdfed48155d664ef3f56c84a6972f2d746e46587"
ORIGINAL_ARCHIVE_COMMIT = "ab622d2203aca8e1ac69439f82a5e1747a79c9b5"
PRIVACY_COMMIT = "fe2b5fb71522a19362b4eed729b3bf73a09a2be9"
REDACTED_LOG_BYTES = 135708
EXPORT_OFFSET_REDUCTION = 8435
PHASES = ("retained_pending", "retained_acked", "adopted_pending", "adopted_acked")
SUFFIX = {
    "READBACK_V1": ".json",
    "CHECKPOINT_V2": ".selection-export.json",
    "COMPLETION_V1": ".completed-export.json",
}
MARKER = re.compile(rb"HEPTA_LEARNING_(READBACK_V1|CHECKPOINT_V2|COMPLETION_V1) ([a-z_]+) ")


class FixtureViewRefusal(ValueError):
    """The input is not the exact reviewed redacted fixture view."""


def require(condition, code):
    if not condition:
        raise FixtureViewRefusal(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def review_redacted_completion_log(log_raw, original_manifest_raw, *, view_schema):
    """Verify the frozen public view and map its unchanged original JSON slices.

    The caller explicitly selects this new namespace. No alternate digest,
    offset search fallback, regenerated manifest, or private-path restoration is
    accepted. Original artifact pins and historical outcomes retain their scope.
    """
    require(type(view_schema) is str and view_schema == SCHEMA, "VIEW_SCHEMA")
    require(type(original_manifest_raw) is bytes and len(original_manifest_raw) == 5144,
            "VIEW_MANIFEST_BYTES")
    require(sha(original_manifest_raw) == ORIGINAL_MANIFEST_SHA256, "VIEW_MANIFEST_PIN")
    require(type(log_raw) is bytes and len(log_raw) == REDACTED_LOG_BYTES, "VIEW_LOG_BYTES")
    # Reject private path material explicitly; the exact projection digest
    # below also refuses every other substitution, including JSON changes.
    require(not any(prefix in log_raw for prefix in (b"/Users/", b"/home/", b"/root/")),
            "VIEW_PRIVATE_PATH")
    require(sha(log_raw) == REDACTED_LOG_SHA256, "VIEW_PROJECTION_PIN")
    original = json.loads(original_manifest_raw)
    require(original["source_log_sha256"] == ORIGINAL_LOG_SHA256 and
            original["native_source"] == NATIVE_SOURCE, "VIEW_ORIGINAL_IDENTITY")
    required = {(kind, phase) for phase in PHASES
                for kind in ("READBACK_V1", "CHECKPOINT_V2")}
    required.update(("COMPLETION_V1", phase) for phase in ("retained_acked", "adopted_acked"))
    observed = set()
    captures = {phase: {} for phase in PHASES}
    for match in MARKER.finditer(log_raw):
        kind, phase = (part.decode("ascii") for part in match.groups())
        pair = kind, phase
        require(pair in required and pair not in observed, "VIEW_EXPORT_ROSTER")
        observed.add(pair)
        end = log_raw.find(b"\n", match.end())
        require(end >= 0, "VIEW_INCOMPLETE_EXPORT")
        if log_raw[end - 1:end] == b"\r":
            end -= 1
        raw = log_raw[match.end():end]
        previous = original["exports"][phase]["captures"][kind]
        require(type(previous["byte_offset"]) is int and
                type(previous["byte_length"]) is int and
                match.end() == previous["byte_offset"] - EXPORT_OFFSET_REDUCTION and
                len(raw) == previous["byte_length"], "VIEW_EXPORT_SPAN")
        wanted = original["exports"][phase]["files"][phase + SUFFIX[kind]]
        require(sha(raw) == wanted, "VIEW_ORIGINAL_EXPORT_PIN")
        captures[phase][kind] = {"byte_offset": match.end(), "byte_length": len(raw)}
    require(observed == required, "VIEW_MISSING_EXPORT")
    return {
        "schema": SCHEMA,
        "scope": "path-redacted-original-engineering-fixture-json-view",
        "original_manifest_sha256": ORIGINAL_MANIFEST_SHA256,
        "original_log_sha256": ORIGINAL_LOG_SHA256,
        "projection_sha256": REDACTED_LOG_SHA256,
        "native_source": NATIVE_SOURCE,
        "native_tree": NATIVE_TREE,
        "original_archive_commit": ORIGINAL_ARCHIVE_COMMIT,
        "privacy_commit": PRIVACY_COMMIT,
        "original_json_exports_verified": len(observed),
        "captures": captures,
        "served_log_is_original_stdout": False,
        "original_log_available_to_this_reader": False,
        "native_tests_reexecuted": False,
        "native_origin_authenticated": False,
        "independent_control_accepted": False,
        "actual_model_execution_accepted": False,
        "production_activation": False,
        "qualification": "HOLD_NO_GO",
    }
