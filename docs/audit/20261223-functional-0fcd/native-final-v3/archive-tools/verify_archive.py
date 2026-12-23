#!/usr/bin/env python3
"""Read-only archive verification; executes no compiler or repository tests."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import stat
import tarfile

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "native-v3-final.tar.gz"
EXPECTED_BYTES = 4425903
EXPECTED_SHA256 = "172e335bac18a189a7c66a31c2db954738e622acac20589a7ca724a2143f2b0a"
EXPECTED_HEAD = "a5c88c2d22a23b5a613ad8369684fb3bd09b8362"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

archive_bytes = ARCHIVE.read_bytes()
assert len(archive_bytes) == EXPECTED_BYTES
assert digest(archive_bytes) == EXPECTED_SHA256
with tarfile.open(ARCHIVE, "r:gz") as archive:
    members = archive.getmembers()
    names = [member.name for member in members]
    assert len(names) == len(set(names)) == 283
    for member in members:
        path = PurePosixPath(member.name)
        assert member.isfile() and not path.is_absolute() and ".." not in path.parts
    def read(name):
        return archive.extractfile(name).read()
    manifest_bytes = read("transfer-manifest.json")
    manifest = json.loads(manifest_bytes)
    assert (ROOT / "raw/transfer-manifest.json").read_bytes() == manifest_bytes
    included = manifest["included_files"]
    excluded = manifest["excluded_files"]
    assert len(included) == manifest["included_count"] == 282
    assert len(excluded) == manifest["excluded_count"] == 20
    assert set(names) == set(included) | {"transfer-manifest.json"}
    assert not set(names) & set(excluded)
    assert sum(row["bytes"] for row in included.values()) == manifest["included_bytes"] == 25423870
    assert sum(row["bytes"] for row in excluded.values()) == manifest["excluded_bytes"] == 459405863
    for member in members:
        if member.name == "transfer-manifest.json":
            continue
        raw = read(member.name)
        row = included[member.name]
        assert len(raw) == row["bytes"]
        assert digest(raw) == row["sha256"]
        assert stat.S_IMODE(member.mode) == row["mode"]
    summary_raw = read("qualification/summary.json")
    assert len(summary_raw) == 67470
    assert digest(summary_raw) == "f17d6fa90fe2cf5c62b002aaa53801a82c4637c2fcbd9a41803b732064f56277"
    summary = json.loads(summary_raw)
    assert summary["code_head"] == EXPECTED_HEAD
    assert summary["status"] == "PASS" and summary["complete"] and summary["all_passed"]
    assert len(summary["stages"]) == summary["planned_stages"] == 18
    assert summary["source_count"] == 2254 and summary["manifest_files"] == 23
    assert summary["additional_native_methods_per_profile"] == 21
    assert summary["additional_native_profile_executions"] == 42
    assert not summary["whole_chain_qualified"] and not summary["production_activation"]
    assert summary["research_targets_executed"] == 0
    for stage in summary["stages"]:
        assert stage["passed"] and stage["command"]["returncode"] == 0 and not stage["errors"]
        for side in ("before", "after"):
            assert all(stage[side][field] for field in ("source_unchanged", "git_unchanged", "external_inputs_unchanged"))
    before = json.loads(read("qualification/sources.before.json"))
    after = json.loads(read("qualification/sources.after.json"))
    assert before["files"] == after["sources"] and len(before["files"]) == 2254
    assert all(before[field] == after[field] for field in ("git", "tools", "external_inputs"))
    indexes = [row for name, row in excluded.items() if name.endswith(("/git.before.index.raw", "/git.after.index.raw"))]
    assert len(indexes) == 2
    assert indexes[0]["bytes"] == indexes[1]["bytes"] and indexes[0]["sha256"] == indexes[1]["sha256"]
    exit_raw = read("runtime-job/exit.json")
    exit_record = json.loads(exit_raw)
    witness = json.loads(read("runtime-job/exit.witness.json"))
    assert exit_record["job_id"] == "1a2a2df55b6-d253-12f1b"
    assert exit_record["exit_code"] == 0 and not exit_record["cancelled"] and not exit_record["timed_out"]
    assert exit_record["output_complete"] and exit_record["output_durable"]
    assert witness["exit_sha256"] == digest(exit_raw)
    assert witness["job_id"] == exit_record["job_id"] and witness["launch_nonce"] == exit_record["launch_nonce"]
    for stream in ("stdout", "stderr"):
        raw = read("runtime-job/" + stream + ".log")
        assert len(raw) == exit_record["log_bytes"][stream]["seen"] == exit_record["log_bytes"][stream]["stored"]
        assert exit_record["log_synced"][stream] and not exit_record["log_truncated"][stream]
    standalone = json.loads(read("qualification/standalone/report.json"))
    assert standalone["status"] == "PASS" and standalone["rust_tests_passed"] == 8
    assert standalone["current_source_controls"]["tests_passed"] == 14
    assert standalone["historical_source_tests"]["tests_passed"] == 2
    node = json.loads(read("qualification/node-initialization/result.json"))
    assert node["status"] == "PASS" and node["directory_sync_qualified"] and node["node_initialization_qualified"]
    assert node["source_interval_unchanged"] and node["native_interval_unchanged"]
    assert node["actual_cargo_artifacts"] == 6 and node["actual_cli_invocations"] == 8 and node["original_tests_per_profile"] == 5
    assert not node["whole_node_qualified"] and not node["production_activation"] and node["research_targets_executed"] == 0
    observed = json.loads(read("verification/observed-outcome.json"))
    pairs = observed["six_original_and_copied_elf_identities"]
    assert len(pairs) == 6
    for mode in ("default", "selected"):
        assert node["modes"][mode]["strict_clippy"] == "PASS"
        for role, row in node["modes"][mode]["artifacts"].items():
            pair = pairs[mode + "/" + role]
            for label in ("path", "cargo_path"):
                assert pair[label]["original_path"] == row[label]
                assert pair[label]["bytes"] == row["bytes"] and pair[label]["sha256"] == row["sha256"]
            match = [value for value in excluded.values() if value["original_path"] == row["path"]]
            assert len(match) == 1 and match[0]["bytes"] == row["bytes"] and match[0]["sha256"] == row["sha256"]

delivery = json.loads((ROOT / "delivery-receipt.json").read_text())
for relative, row in delivery["copied_files"].items():
    raw = (ROOT / relative).read_bytes()
    assert len(raw) == row["bytes"] and digest(raw) == row["sha256"], relative
print(json.dumps({
    "status": "ARCHIVE_AND_PRIOR_RESULTS_VERIFIED",
    "archive_bytes": EXPECTED_BYTES,
    "archive_sha256": EXPECTED_SHA256,
    "archive_members": 283,
    "included_files": 282,
    "excluded_file_identities": 20,
    "original_stages_passed": 18,
    "original_source_count": 2254,
    "copied_files_verified": len(delivery["copied_files"]),
    "native_or_repository_tests_executed_during_verification": 0,
    "whole_node_qualified": False,
    "whole_chain_qualified": False,
    "production_activation": False
}, indent=2))

