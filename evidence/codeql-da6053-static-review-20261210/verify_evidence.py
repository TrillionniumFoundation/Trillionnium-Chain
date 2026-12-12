#!/usr/bin/env python3
"""Verify retained static triage against original SARIF and fixed Git objects.

Only Python's standard library and local read-only Git object access are used.
No project module, retained analysis program, target test or network is executed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tomllib
import zipfile

HERE = Path(__file__).resolve().parent
COMMIT = "da605300b1c8c6810b27805236e3aedb00a3c519"
TREE = "5553b8d4917c587bb56f66e5d5cb96c27bdab2f7"
EVENT = "1ec954b2a9dc763ff9884db6ab11cac75cdf866b"
TRIAGE_SHA256 = "3ea28c4fa4a6a8784bc80081c0fb4b51517cf8e9b4d829817fcbe6bb1b99058e"
TRIAGE_BYTES = 6_878_489
RUN_ID = 48_513_754_553
ARTIFACT_IDS = {"rust": 16_396_439_693, "python": 16_394_074_108}
MAX_FILE = 16 * 1024 * 1024
MAX_ARCHIVE = 32 * 1024 * 1024
KNOWN_TEST_GATES = {
    "#[test]",
    "#[cfg(test)]",
    '#[cfg(all(test, target_os = "linux"))]',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs)


def relative(name):
    path = PurePosixPath(name)
    require(
        isinstance(name, str)
        and not path.is_absolute()
        and bool(path.parts)
        and all(part not in ("", ".", "..") for part in path.parts)
        and "\\" not in name
        and "\n" not in name
        and "\r" not in name,
        "invalid relative artifact/source path",
    )
    return path


def read_package(name, maximum=MAX_FILE):
    path = HERE / relative(name)
    require(path.is_file() and not path.is_symlink(), "artifact is not a regular file")
    require(path.stat().st_size <= maximum, "artifact file bound")
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, "artifact read bound")
    return raw


def check_bytes(raw, record, label):
    require(len(raw) == record["bytes"] and sha(raw) == record["sha256"], label)


def verify_file_list():
    inventory = parse(read_package("FILES.json", 1024 * 1024))
    require(inventory["schema"] == "trnm-codeql-static-review-package-files-v1", "file-list schema")
    records = inventory["files"]
    names = {record["path"] for record in records}
    require(len(names) == len(records) and "FILES.json" not in names, "unique package file list")
    require({path.name for path in HERE.iterdir()} == names | {"FILES.json"}, "complete package file list")
    for record in records:
        check_bytes(read_package(record["path"]), record, "package file identity: " + record["path"])


def archive_members(raw):
    members = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.infolist()) <= 64, "archive member count")
        for info in archive.infolist():
            relative(info.filename)
            require(not info.is_dir() and not info.flag_bits & 1, "archive member type")
            require(info.filename not in members, "duplicate archive member")
            total += info.file_size
            require(info.file_size <= MAX_FILE and total <= MAX_ARCHIVE, "archive size bound")
            with archive.open(info) as stream:
                body = stream.read(MAX_FILE + 1)
            require(len(body) == info.file_size and len(body) <= MAX_FILE, "archive read size")
            members[info.filename] = body
    return members


class GitSource:
    def __init__(self, repository):
        self.repository = repository
        self.git_env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
        prefix = ["git", "--no-replace-objects", "-C", str(repository)]
        tree = subprocess.check_output(
            prefix + ["rev-parse", COMMIT + "^{tree}"], text=True, env=self.git_env
        ).strip()
        require(tree == TREE, "fixed source tree missing or different")
        self.process = subprocess.Popen(
            prefix + ["cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=self.git_env,
        )
        self.cache = {}

    def close(self):
        self.process.stdin.close()
        self.process.stdout.close()
        require(self.process.wait(timeout=10) == 0, "git object reader exit")

    def read(self, path):
        relative(path)
        if path in self.cache:
            return self.cache[path]
        self.process.stdin.write((COMMIT + ":" + path + "\n").encode())
        self.process.stdin.flush()
        head = self.process.stdout.readline().decode().split()
        require(len(head) == 3 and head[1] == "blob", "fixed source blob missing: " + path)
        length = int(head[2])
        require(0 <= length <= MAX_FILE, "fixed source blob size bound")
        body = self.process.stdout.read(length)
        require(len(body) == length and self.process.stdout.read(1) == b"\n", "Git batch framing")
        actual_blob = hashlib.sha1(b"blob " + str(length).encode() + b"\0" + body).hexdigest()
        require(actual_blob == head[0], "Git blob identity mismatch")
        self.cache[path] = body, head[0]
        return self.cache[path]

    def identity(self, path, record):
        body, blob = self.read(path)
        require(record["readable"] and record["commit"] == COMMIT, "source commit identity")
        require(record["git_blob"] == blob, "source Git blob identity")
        check_bytes(body, record, "source byte identity")
        return body.decode().splitlines()

    def attribute(self, path, attribute):
        lines = self.read(path)[0].decode().splitlines()
        observed = "\n".join(lines[attribute["start_line"] - 1 : attribute["end_line"]]).strip()
        require(observed == attribute["text"].strip(), "test attribute source correspondence")
        return observed


def verify_sources(triage, originals, repository):
    source = GitSource(repository)
    try:
        for path, record in triage["source_metadata"].items():
            source.identity(path, record)
        for record in triage["evidence_catalog"].values():
            lines = source.identity(record["path"], record)
            require(
                record["text"] == "\n".join(lines[record["start_line"] - 1 : record["end_line"]]),
                "evidence snippet source correspondence",
            )
        seen, scope_count = set(), 0
        for result in triage["results"]:
            key = result["language"], result["run_index"], result["result_index"]
            require(key not in seen and key in originals, "unique original result coverage")
            seen.add(key)
            original = originals[key]
            require(result["original_result_json_sha256"] == sha(canonical(original)), "result identity")
            require(result["rule"] == original["ruleId"], "original rule identity")
            require(result["all_original_primary_locations"] == original["locations"], "original locations")
            primary = original["locations"][0]["physicalLocation"]
            require(result["path"] == primary["artifactLocation"]["uri"], "original source path")
            require(result["region"] == primary["region"], "original source region")
            require(result["partial_fingerprints"] == original.get("partialFingerprints", {}), "fingerprints")
            lines = source.identity(result["path"], result["source_identity"])
            start = result["region"]["startLine"]
            end = result["region"].get("endLine", start)
            require(1 <= start <= end <= len(lines), "source region bounds")
            excerpt = result["source_excerpt"]
            require(excerpt["text"] == "\n".join(lines[excerpt["start_line"] - 1 : excerpt["end_line"]]), "primary source excerpt")
            require(all(ref in triage["evidence_catalog"] for ref in result["evidence_refs"]), "evidence references")
            require(
                not result["github_alert_state_changed"]
                and not result["vulnerability_reproduced"]
                and not result["dismissal_authorized_by_this_review"],
                "static review scope changed",
            )
            if result["category"] != "TEST_SCOPE_CONFIRMED":
                continue
            require(result["language"] == "rust" and result["path"].startswith("trillionnium/"), "test category")
            scope_count += 1
            scope = result["inline_test_scope"]
            if scope:
                require(scope["line"] <= start <= end <= scope["end_line"], "inline test scope bounds")
                require(
                    any(source.attribute(result["path"], attr) in KNOWN_TEST_GATES for attr in scope["attributes"]),
                    "actual inline test gate",
                )
                continue
            require(result["test_only_context_count"] > 0 and result["non_test_context_count"] == 0, "test ownership")
            owner = result["sample_owner"]
            require(owner["requires_test"], "test owner gate")
            root = owner["root"]
            manifest = tomllib.loads(source.read(root["manifest"])[0].decode())
            require(manifest["package"]["name"] == root["package"], "Cargo package identity")
            gated = root["kind"] == "test"
            if gated:
                require(root["auto_enabled"] or root["explicit"], "enabled Cargo test target")
                if not root["explicit"]:
                    prefix = root["manifest"].removesuffix("Cargo.toml") + "tests/"
                    require(root["path"].startswith(prefix), "Cargo auto-test root")
                    tail = root["path"][len(prefix) :]
                    require("/" not in tail or (tail.count("/") == 1 and tail.endswith("/main.rs")), "Cargo target layout")
                    require(manifest["package"].get("autotests", True), "Cargo auto-test enabled")
            previous = root["path"]
            for edge in owner["module_chain"]:
                require(edge["parent_path"] == previous, "parent module source chain")
                gates = list(edge["declaration"]["attributes"])
                for ancestor in edge["inline_ancestors"]:
                    gates.extend(ancestor["attributes"])
                for attr in gates:
                    gated = source.attribute(previous, attr) in KNOWN_TEST_GATES or gated
                candidates = [path for path in edge["target_candidates"] if path in triage["source_metadata"]]
                require(len(candidates) == 1, "unique actual module target")
                previous = candidates[0]
            require(previous == result["path"] and gated, "source path reached through test gate")
        require(seen == set(originals) and len(seen) == 1054, "complete original result inventory")
        require(scope_count == 1014, "original test-context count")
        require(dict(Counter(r["category"] for r in triage["results"])) == triage["counts"]["by_category"], "category counts")
        require(not triage["method"]["unresolved_current_workspace_module_edges"], "unresolved static module edges")
        workspace = tomllib.loads(source.read("trillionnium/Cargo.toml")[0].decode())
        require(workspace["workspace"]["package"]["edition"] == "2021", "inherited Cargo edition")
        inventory = [dict(path=path, **record) for path, record in sorted(triage["source_metadata"].items())]
        return {
            "results_covered_exactly_once": len(seen),
            "git_source_blobs_checked": len(source.cache),
            "source_snippets_checked": len(triage["evidence_catalog"]),
            "test_context_evidence_checked": scope_count,
            "source_inventory_canonical_sha256": sha(canonical(inventory)),
        }
    finally:
        source.close()


def verify(repository):
    verify_file_list()
    manifest = parse(read_package("MANIFEST.json", 1024 * 1024))
    require(manifest["source_commit"] == COMMIT and manifest["source_tree"] == TREE, "package source identity")
    require(manifest["event_commit"] == EVENT, "CI event identity")
    require(not any(manifest["scope"].values()), "package scope flags")
    payloads = {}
    for record in manifest["payload_files"]:
        name = record["path"]
        require(name not in payloads, "duplicate payload path")
        raw = read_package(name)
        check_bytes(raw, record, "payload identity: " + name)
        payloads[name] = raw
    with gzip.GzipFile(fileobj=io.BytesIO(payloads["TRIAGE.json.gz"])) as stream:
        triage_raw = stream.read(TRIAGE_BYTES + 1)
    require(len(triage_raw) == TRIAGE_BYTES and sha(triage_raw) == TRIAGE_SHA256, "original TRIAGE bytes")
    require(manifest["triage"]["uncompressed_bytes"] == TRIAGE_BYTES, "manifest TRIAGE byte count")
    require(manifest["triage"]["uncompressed_sha256"] == TRIAGE_SHA256, "manifest TRIAGE identity")
    triage = parse(triage_raw)
    require(triage["source_commit"] == COMMIT and triage["source_tree"] == TREE, "TRIAGE source identity")
    require(triage["counts"] == manifest["expected_counts"], "unchanged original classification counts")

    support = archive_members(payloads[manifest["original_review_support"]["path"]])
    require(sorted(support) == manifest["original_review_support"]["expected_members"], "original support members")
    retained = dict(support, **{"TRIAGE.json": triage_raw})
    original_files = parse(support["FILES.json"])["files"]
    require({item["path"] for item in original_files} == set(retained) - {"FILES.json"}, "original review file inventory")
    for record in original_files:
        check_bytes(retained[record["path"]], record, "unchanged original review file")
    original_receipt = parse(support["VALIDATION.json"])
    require(original_receipt["status"] == "PASS" and original_receipt["triage_sha256"] == TRIAGE_SHA256, "original review receipt")
    require(original_receipt["security_qualification"] is False, "original qualification boundary")

    api = parse(payloads[manifest["api_response"]["path"]])
    require(not api["isError"], "original API response status")
    rows = api["structuredContent"]["artifacts"]
    selected = [row for row in rows if row["id"] in ARTIFACT_IDS.values()]
    require(len(selected) == 2 and {row["id"] for row in selected} == set(ARTIFACT_IDS.values()), "selected head artifact identities")
    require(manifest["api_response"]["fetched_at"] is None, "unavailable fetch timestamp must remain absent")
    originals, members_checked, rules = {}, 0, {}
    for language, artifact_id in ARTIFACT_IDS.items():
        descriptor = manifest["inputs"][language]
        require(descriptor["artifact_id"] == artifact_id, "artifact selection")
        raw = payloads[descriptor["path"]]
        api_row = next(row for row in selected if row["id"] == artifact_id)
        require(api_row["digest"] == "sha256:" + sha(raw), "original API artifact digest")
        require(api_row["size_in_bytes"] == len(raw), "original API artifact size")
        require(api_row["name"] == descriptor["artifact_name"], "original API artifact name")
        require(api_row["workflow_run"]["id"] == RUN_ID and api_row["workflow_run"]["head_sha"] == COMMIT, "original API workflow/source identity")
        members = archive_members(raw)
        require(set(members) == {row["path"] for row in descriptor["members"]}, "complete original CodeQL archive members")
        for row in descriptor["members"]:
            check_bytes(members[row["path"]], row, "original CodeQL member identity")
            members_checked += 1
        prefix = "codeql-identity/" + language + "/head/"
        before = parse(members[prefix + "source-before.json"])
        after = parse(members[prefix + "source-after.json"])
        require(before == after, "original before/after source identity")
        require(before["tested_commit"] == COMMIT and before["tested_tree"] == TREE, "original tested source identity")
        require(before["kind"] == "head" and before["tests_executed_by_identity_check"] is False, "original source-check scope")
        outcomes = parse(members[prefix + "step-outcomes.json"])
        require(outcomes["expected_source_commit"] == COMMIT and outcomes["event_commit"] == EVENT, "CI source/event distinction")
        require(outcomes["source_kind"] == "head" and outcomes["code_scanning_upload"] == "never", "original scan upload boundary")
        require(all(value == "success" for value in outcomes["outcomes"].values()), "original scan step outcomes")
        old_inputs = triage["inputs"][language]
        check_bytes(raw, old_inputs["archive"], "original TRIAGE archive identity")
        check_bytes(members[descriptor["sarif_path"]], old_inputs["sarif"], "original TRIAGE SARIF identity")
        for label in ("source-before", "source-after", "step-outcomes"):
            check_bytes(members[prefix + label + ".json"], old_inputs["identity"][label], "original identity receipt bytes")
        sarif = parse(members[descriptor["sarif_path"]])
        for run_index, run in enumerate(sarif["runs"]):
            reported_rules = {result["ruleId"] for result in run["results"]}
            for component in [run["tool"]["driver"]] + run["tool"].get("extensions", []):
                for rule in component.get("rules", []):
                    if rule["id"] in reported_rules:
                        rules[rule["id"]] = rule
            for number, result in enumerate(run["results"]):
                originals[language, run_index, number] = result
    require(rules == triage["rule_metadata"], "original rule metadata")
    checked = verify_sources(triage, originals, repository)
    return {
        "schema": "trnm-codeql-portable-source-correspondence-v1",
        "status": "PASS",
        "scope": "static original-artifact and fixed-source correspondence only",
        "source_commit": COMMIT,
        "source_tree": TREE,
        "event_commit": EVENT,
        "workflow_run_id": RUN_ID,
        "selected_artifact_ids": ARTIFACT_IDS,
        "original_triage_bytes": TRIAGE_BYTES,
        "original_triage_sha256": TRIAGE_SHA256,
        "original_review_files_preserved": len(retained),
        "original_codeql_archive_members_checked": members_checked,
        "original_api_response_sha256": sha(payloads[manifest["api_response"]["path"]]),
        "original_api_fetch_timestamp_available": False,
        "other_source_kinds_included_in_classification": False,
        "original_rule_location_region_fingerprints_preserved": True,
        "qualification": False,
        "github_alert_mutations": 0,
        "queries_changed": False,
        "target_code_executed": False,
        **checked,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repository", type=Path, default=HERE.parents[1],
        help="local Git checkout containing the fixed da6053 objects; defaults to this repository",
    )
    args = parser.parse_args()
    try:
        result = verify(args.repository.resolve())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as failure:
        print(json.dumps({"status": "FAIL", "reason": str(failure)}, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
