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
    if manifest["schema"] != "hepta-replay-owner-api-source-inspection-v2":
        raise ValueError("unexpected source-inspection schema")
    original = manifest["original_local_commit"]
    commit = manifest["published_equivalent_commit"]
    identity_path = stage / manifest["source_identity"]
    identity = json.loads(identity_path.read_bytes())
    original_bytes = identity["original_raw_commit_utf8"].encode("utf-8")
    original_object = (
        b"commit " + str(len(original_bytes)).encode("ascii") + b"\0" + original_bytes
    )
    if hashlib.sha1(original_object).hexdigest() != original:
        raise ValueError("original raw commit identity mismatch")
    original_tree = original_bytes.splitlines()[0].decode("ascii").removeprefix("tree ")
    published_tree = git(args.hepta_repo, "rev-parse", f"{commit}^{{tree}}").decode().strip()
    if (
        original_tree != published_tree
        or published_tree != manifest["complete_source_tree"]
        or identity["original_local_commit"] != original
        or identity["published_equivalent_commit"] != commit
        or identity["complete_tree"] != published_tree
    ):
        raise ValueError("original/published complete source trees differ")

    # A fresh checkout needs only published objects. The preserved original
    # raw commit authenticates its Git identity without importing a new object.
    publication_commit, publication_path = identity["publication_identity_url"].split(
        "/blob/", 1
    )[1].split("/", 1)
    publication_bytes = git(
        args.hepta_repo, "show", f"{publication_commit}:{publication_path}"
    )
    if hashlib.sha256(publication_bytes).hexdigest() != identity[
        "publication_identity_file_sha256"
    ]:
        raise ValueError("publication identity file hash mismatch")
    mapping = next(
        entry
        for entry in json.loads(publication_bytes)["stages"]
        if entry["original_sha"] == original
    )
    if (
        mapping["published_sha"] != commit
        or mapping["tree"] != published_tree
        or mapping["original_raw_commit_utf8"] != identity["original_raw_commit_utf8"]
    ):
        raise ValueError("publication mapping mismatch")
    subprocess.run(
        ["git", "-C", str(args.hepta_repo), "merge-base", "--is-ancestor", commit, publication_commit],
        check=True,
    )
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
        "schema": "hepta-replay-owner-api-inspection-result-v2",
        "result": "SOURCE_INSPECTION_PASS",
        "original_local_source_commit": original,
        "read_published_source_commit": commit,
        "complete_source_tree": published_tree,
        "original_raw_commit_and_published_tree": "PASS",
        "source_identity_sha256": hashlib.sha256(identity_path.read_bytes()).hexdigest(),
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
