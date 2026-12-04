#!/usr/bin/env python3
"""Exercise the actual strict loader chain without impersonating GitHub CI."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
PARENT = "74f36e5b7cfbce13dd73e98f25dd37bef06d7a94"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts/ci"))


def load_bytes(raw, relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw, str(ROOT / relative), "exec", dont_inherit=True), module.__dict__)
    return module


def normalized_ast(raw, ignored_assignments):
    tree = ast.parse(raw)
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in ignored_assignments:
                node.value = ast.Constant("EXACT_REVIEWED_PIN")
    return ast.dump(tree, include_attributes=False)


def main():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    child_cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    transition = json.loads((HERE / "SOURCE_TRANSITION.json").read_text())
    wrapper_path = "scripts/ci/run_pq_fixture_tmpfs_v1.py"
    runner_path = "scripts/ci/run_pq_corpus_partitioned_controls_v3.py"
    current_path = "scripts/ci/pq_corpus_current_v2.py"
    ast_checks = {}
    for path, assignments in (
        (wrapper_path, {"RUNNER_SHA256"}),
        (runner_path, {"PROCESS_OWNER_BLOB"}),
        (current_path, {"EXPECTED_MAP_SHA256", "EXPECTED_CURRENT_BLOBS_SHA256", "EXPECTED_ADDED_PATHS"}),
    ):
        old = subprocess.check_output(["git", "show", f"{PARENT}:{path}"], cwd=ROOT)
        new = (ROOT / path).read_bytes()
        assert normalized_ast(old, assignments) == normalized_ast(new, assignments), path
        ast_checks[path] = {"only_reviewed_pin_assignments_change": sorted(assignments)}

    wrapper = load_bytes((ROOT / wrapper_path).read_bytes(), wrapper_path, "_pin_review_wrapper")
    verified_runner = wrapper.read_runner_source()
    assert hashlib.sha256(verified_runner).hexdigest() == transition["new_partition_runner_sha256"]
    runner = load_bytes(verified_runner, runner_path, "_pin_review_partition")
    assert (runner.WORKERS, runner.COUNTS, runner.PARTITION_COUNTS) == (2, (18, 113), (66, 65))
    assert (runner.JOB_SECONDS, runner.OPERATION_SECONDS) == (600, 540)
    assert runner.PROCESS_OWNER_BLOB == transition["new_process_owner_git_blob"]
    owner = runner.pinned_module(runner.PROCESS_OWNER, "_pin_review_current_owner", blob=runner.PROCESS_OWNER_BLOB)
    stale_pin_refused = False
    try:
        runner.pinned_module(runner.PROCESS_OWNER, "_pin_review_old_owner", blob=transition["old_process_owner_git_blob"])
    except runner.current.CurrentCorpusError as error:
        assert str(error) == "original source owner changed: " + runner.PROCESS_OWNER
        stale_pin_refused = True
    assert stale_pin_refused
    legacy, roster = runner.original_roster()
    assert roster["expected_tests"] == 131
    assert sum(len(row["tests"]) for row in roster["suites"]) == 131
    frozen_checks = {}
    for path, expected in runner.current.FROZEN_INPUTS_SHA256.items():
        new = (ROOT / path).read_bytes()
        old = subprocess.check_output(["git", "show", f"{PARENT}:{path}"], cwd=ROOT)
        assert new == old and hashlib.sha256(new).hexdigest() == expected
        frozen_checks[path] = expected
    for path in (runner.ORIGINAL, legacy.ROSTER):
        assert (ROOT / path).read_bytes() == subprocess.check_output(["git", "show", f"{PARENT}:{path}"], cwd=ROOT)

    child_start = time.perf_counter()
    result = owner.run_bounded(
        [sys.executable, "-I", "-c", "import sys; sys.stdout.buffer.write(b'owned-child-ok\\n')"],
        b"", timeout=2.0, stdout_limit=64, stderr_limit=64,
    )
    assert result.returncode == 0 and result.stdout == b"owned-child-ok\n" and result.stderr == b""
    child_wall = time.perf_counter() - child_start
    inspection_start = time.perf_counter()
    inspection = runner.current.inspect(ROOT)
    inspection_wall = time.perf_counter() - inspection_start
    assert inspection["status"] == "HOLD" and inspection["current_declared_path_count"] == 2652
    child_cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {
        "status": "PASS_SCOPED_LOADER_AND_SOURCE_CORRESPONDENCE",
        "parent": PARENT,
        "wrapper_exact_runner_sha256": hashlib.sha256(verified_runner).hexdigest(),
        "actual_owner_git_blob": runner.PROCESS_OWNER_BLOB,
        "old_owner_pin_refused": stale_pin_refused,
        "ast_checks": ast_checks,
        "frozen_input_sha256": frozen_checks,
        "original_named_runner_sha256": runner.ORIGINAL_SHA256,
        "original_roster_sha256": legacy.ROSTER_SHA256,
        "unchanged_registered_controls": 131,
        "partition_counts": list(runner.PARTITION_COUNTS),
        "original_job_seconds": runner.JOB_SECONDS,
        "original_operation_seconds": runner.OPERATION_SECONDS,
        "actual_owned_child": {"returncode": result.returncode, "stdout": result.stdout.decode(), "stderr": "", "wall_seconds": child_wall},
        "source_inspection": inspection,
        "inspection_wall_seconds": inspection_wall,
        "total_wall_seconds": time.perf_counter() - start_wall,
        "parent_cpu_seconds": time.process_time() - start_cpu,
        "child_cpu_seconds": (child_cpu_after.ru_utime + child_cpu_after.ru_stime) - (child_cpu_before.ru_utime + child_cpu_before.ru_stime),
        "not_executed": ["GitHub-only tmpfs workflow main", "131 named controls", "native macOS CI", "training", "model inference"],
    }
    (HERE / "VALIDATION.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ("status", "unchanged_registered_controls", "inspection_wall_seconds", "total_wall_seconds", "parent_cpu_seconds", "child_cpu_seconds")}))


if __name__ == "__main__":
    main()
