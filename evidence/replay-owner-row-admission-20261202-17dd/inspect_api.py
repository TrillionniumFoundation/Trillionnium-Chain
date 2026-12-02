#!/usr/bin/env python3
"""Read-only exact-source inspection, not a Rust or production admission test."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-repo", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    stage = Path(__file__).resolve().parent
    manifest_path = stage / "SOURCE_MAP.json"
    manifest = json.loads(manifest_path.read_bytes())
    commit = manifest["source_commit"]
    checked = []
    for entry in manifest["files"]:
        data = git(args.hepta_repo, "show", f"{commit}:{entry['path']}")
        actual = hashlib.sha256(data).hexdigest()
        if actual != entry["sha256"] or len(data) != entry["bytes"]:
            raise ValueError(f"source mismatch: {entry['path']}")
        checked.append(entry["path"])

    # Search the exact Git tree, not sparse worktree contents. This records
    # direct occurrences of this method name, not a complete Rust call graph.
    direct = git(
        args.hepta_repo,
        "grep",
        "-n",
        "-F",
        "grant_shared_experience(",
        commit,
        "--",
        "*.rs",
    ).decode("utf-8")
    (stage / "GRANT_CALLSITES.txt").write_text(direct, encoding="utf-8")
    production = []
    fixture = []
    for line in direct.splitlines():
        _, path, number, code = line.split(":", 3)
        occurrence = {"path": path, "line": int(number), "source": code.strip()}
        name = Path(path).name
        if "/tests/" in path or "test" in name:
            fixture.append(occurrence)
        else:
            production.append(occurrence)
    expected_definition = {
        "path": "codex-rs/hepta-memory/src/shared_experience.rs",
        "line": 160,
        "source": "pub async fn grant_shared_experience(",
    }
    if production != [expected_definition]:
        raise ValueError("grant direct call sites changed; inspect rather than infer issuance")

    result = {
        "schema": "hepta-replay-owner-api-inspection-result-v1",
        "result": "SOURCE_INSPECTION_PASS",
        "source_commit": commit,
        "source_map_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "checked_source_count": len(checked),
        "non_test_direct_occurrences": production,
        "test_direct_occurrence_count": len(fixture),
        "search_limitation": "exact method-name occurrences; not a compiled call graph or external application inventory",
        "runtime_ns": time.perf_counter_ns() - started,
        "qualifications": {
            "native_rust_compiled": False,
            "native_tests_executed": False,
            "production_grants_created": 0,
            "evidence_signed": 0,
            "models_called": 0,
            "new_admission_implemented": False,
            "cross_user_product_qualified": False,
            "global_replay_protection_qualified": False,
            "authority": "DENY_ALL",
        },
    }
    (stage / "INSPECTION.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
