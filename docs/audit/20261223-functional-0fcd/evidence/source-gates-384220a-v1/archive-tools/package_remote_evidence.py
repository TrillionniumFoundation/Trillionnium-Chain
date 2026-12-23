import os, stat, json, hashlib, io, gzip, tarfile, argparse
from pathlib import Path
from datetime import datetime, timezone

parser = argparse.ArgumentParser(description="Archive completed C source gates without running any project command")
parser.add_argument("--summary-sha256", required=True)
parser.add_argument("--snapshot-sha256", required=True)
args = parser.parse_args()
assert all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in (args.summary_sha256, args.snapshot_sha256))
base = Path("/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223")
results = base / "final-source-gates-384220a-v1"
repo = Path("/home/qian-qi/chain-audit-0fcd639f67e3-20261223")
runner = base / "run_final_source_gates_cli.py"
dest = base / "final-source-gates-384220a-v1-transfer-hepta-v1.tar.gz"
expected_head = "384220a665ef27bd830a0e873829c550fefea9b0"
pins = {
    "summary.json": args.summary_sha256,
    "source-inputs.json": args.snapshot_sha256,
}
runner_sha = "7ddb0ec6ca522f49d5c10a497cf88c1e247a63083360da2181d42c747df3478b"
started = datetime.now(timezone.utc).isoformat()

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def stable_read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode), str(path)
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read()
        after = os.fstat(fd)
        attrs = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        assert all(getattr(before,a) == getattr(after,a) for a in attrs), str(path)
        assert len(raw) == after.st_size
        return raw
    finally:
        os.close(fd)

def dump(v):
    return (json.dumps(v, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()

# This program does not launch tests, compilers, Git commands or workflows.
# It writes only one new transfer archive, outside the repository and original results.
assert not dest.exists(), "transfer destination already exists"
originals = {}
omitted = {}
empty_dirs = []
for p in sorted(results.iterdir()):
    if p.is_dir() and not p.is_symlink():
        assert not list(p.iterdir()), "unexpected nonempty result subdirectory"
        empty_dirs.append(p.name)
        continue
    raw = stable_read(p)
    if p.name in pins:
        assert identity(raw)["sha256"] == pins[p.name], p.name
    if p.name == "committed-tree.raw":
        omitted[p.name] = {
            "remote_path": str(p), **identity(raw),
            "reason": "Retained unchanged on desktop; equivalent complete committed path/blob metadata is archived in original/source-inputs.json."
        }
    else:
        originals[p.name] = raw
assert all(x in originals for x in pins)
summary = json.loads(originals["summary.json"])
assert summary["expected_head"] == summary["observed_head"] == expected_head
assert summary["result"] == "PASS" and summary["exit_code"] == 0
assert summary["tests_executed"] == summary["expected_test_count"] == 102
assert not summary["failed_stages"] and not summary["nonzero_exit_stages"] and not summary["not_run_stages"]
assert summary["fixed_commit_validation_performed"] is True and summary["plan_only"] is False
snapshot = json.loads(originals["source-inputs.json"])
assert len(snapshot) == summary["committed_paths"]
assert sum(v["state"] == "materialized" for v in snapshot.values()) == summary["materialized_paths"]
assert sum(v["state"] == "absent" for v in snapshot.values()) == summary["absent_paths"]
reviewed = json.loads(originals["reviewed-inputs.json"])
assert len(reviewed) == 66
runner_raw = stable_read(runner)
assert identity(runner_raw)["sha256"] == runner_sha
payload = {"original/" + k: v for k, v in originals.items()}
payload["runner/run_final_source_gates_cli.py"] = runner_raw
payload["archive-tools/package_remote_evidence.py"] = stable_read(Path(__file__))
input_manifest = {}
for relative, expected in sorted(reviewed.items()):
    rel = Path(relative)
    assert not rel.is_absolute() and ".." not in rel.parts
    raw = stable_read(repo / relative)
    got = identity(raw)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    assert got["bytes"] == expected["bytes"] and got["sha256"] == expected["sha256"], relative
    assert blob == expected["git_blob"], relative
    assert snapshot[relative]["state"] == "materialized", relative
    payload["inputs/" + relative] = raw
    input_manifest[relative] = {**got, "git_blob": blob, "matched_original_reviewed_input": True}

# Optional local Git metadata is read only to make this archival operation's
# no-HEAD/index-write property independently inspectable. No original-run
# physical index snapshot is claimed.
git_metadata_before = {}
git_dir = repo / ".git"
if git_dir.is_dir() and not git_dir.is_symlink():
    for name in ("HEAD", "index"):
        p = git_dir / name
        if p.is_file() and not p.is_symlink():
            git_metadata_before[name] = identity(stable_read(p))

# Re-read every included source and original receipt before emitting bytes.
for relative, data in input_manifest.items():
    assert identity(stable_read(repo / relative)) == {"bytes": data["bytes"], "sha256": data["sha256"]}, relative
for name, raw in originals.items():
    assert identity(stable_read(results / name)) == identity(raw), name
for name, data in omitted.items():
    assert identity(stable_read(results / name)) == {"bytes": data["bytes"], "sha256": data["sha256"]}, name
assert identity(stable_read(runner)) == identity(runner_raw)
git_metadata_after = {}
for name in git_metadata_before:
    git_metadata_after[name] = identity(stable_read(git_dir / name))
assert git_metadata_after == git_metadata_before

manifest = {
    "schema": "source-gates-cli-C-evidence-transfer-v1",
    "archived_utc": datetime.now(timezone.utc).isoformat(),
    "started_utc": started,
    "scope": "Read/copy of completed functional/source gate evidence; no tests, Git commands, builds, workflows or cryptographic research were executed by this packager.",
    "original_job_id": "1a2a32db465-d253-136c4",
    "code_head": expected_head,
    "code_tree": summary["observed_tree"],
    "original_result_dir": str(results),
    "original_repository": str(repo),
    "original_runner": {"remote_path": str(runner), **identity(runner_raw)},
    "original_files": {name: {"remote_path": str(results / name), **identity(raw)} for name,raw in sorted(originals.items())},
    "excluded_original_files": omitted,
    "excluded_empty_directories": empty_dirs,
    "exact_input_files": input_manifest,
    "exact_input_count": len(input_manifest),
    "full_tracked_path_identity_snapshot": {
        "path": "original/source-inputs.json",
        **identity(originals["source-inputs.json"]),
        "committed_paths": summary["committed_paths"],
        "materialized_paths": summary["materialized_paths"],
        "absent_paths": summary["absent_paths"],
        "all_repository_source_bytes_archived": False,
        "description": "Full original-run tracked-path identity snapshot; actual file contents are additionally archived for the 66 reviewed inputs only."
    },
    "archive_operation_git_metadata_before": git_metadata_before,
    "archive_operation_git_metadata_after": git_metadata_after,
    "archive_operation_git_metadata_unchanged": git_metadata_before == git_metadata_after,
    "original_run_physical_git_index_snapshot_available": False,
    "original_run_source_stability": {
        "source_manifest_sha256": summary["source_manifest_sha256"],
        "after_each_stage": {s["name"]:s["source_manifest_sha256_after"] for s in summary["stages"]},
        "all_equal": all(s["source_manifest_sha256_after"] == summary["source_manifest_sha256"] for s in summary["stages"])
    },
    "payload_files": {name: identity(raw) for name, raw in sorted(payload.items())}
}
assert manifest["original_run_source_stability"]["all_equal"]
payload["remote-transfer-manifest.json"] = dump(manifest)
with dest.open("xb") as target:
    with gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|", format=tarfile.PAX_FORMAT) as archive:
            for name, raw in sorted(payload.items()):
                info = tarfile.TarInfo(name)
                info.size = len(raw)
                info.mode = 0o644
                info.mtime = 0
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                archive.addfile(info, io.BytesIO(raw))
archive_raw = stable_read(dest)
print(json.dumps({
    "result": "ARCHIVE_CREATED_NO_TESTS_RUN", "archive_path": str(dest),
    **identity(archive_raw), "archived_payload_files": len(payload),
    "original_files_included": len(originals), "exact_inputs":len(input_manifest),
    "omitted_original_files": omitted, "empty_original_dirs": empty_dirs,
    "git_metadata_unchanged": git_metadata_before == git_metadata_after,
    "source_identity_snapshot_entries": len(snapshot)
}, sort_keys=True))
