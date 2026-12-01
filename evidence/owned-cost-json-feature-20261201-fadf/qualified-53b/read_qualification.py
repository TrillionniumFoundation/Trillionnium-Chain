#!/usr/bin/env python3
"""Read the two retained COST unit archives; run no native target or model."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile


HEAD = "53b82cb0bf1b56b433e751fcfc8f180acd68f925"
TREE = "c9a6b8df1b1f5a3c1c3801a96303565eca8e0fa1"
BASE = "ad2732aac49280915bf4745cf0b392c1682d77a6"
BASE_TREE = "8039b13098f3ae31446b95df487b328d466d63f1"
LOCK = "a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"
GUARD = "e878cb17c783563e23c1838bdba1a76a2d63ec02f65748a4390ae4f33ff371a6"
ORIGINAL_TEST = "funded_owned_cost::strict_json_and_integer_control_refuse_ambiguous_costs"
ADDED = {
    "funded_owned_cost::strict_json_retains_original_container_and_input_bounds",
    "funded_owned_cost::strict_numeric_overflow_and_framing_are_refused_at_every_depth",
    "funded_owned_cost::strict_numeric_private_objects_and_strings_cannot_impersonate_costs",
    "funded_owned_cost::strict_numeric_tokens_keep_their_types_with_unified_features",
}
MODES = {
    "default": (142543892592, 15471049382, 46085,
                "b8eb876e9dae58cdbae57e93ba9fe9128855701ee299ded3ce40264092e8bc9b"),
    "arbitrary-precision": (142543892003, 15473705613, 48537,
                            "c222171de7ae870f6ed05b0b4a0bb0d1623a952ac2cee85dc457e728e358d19f"),
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs)


def inspect(folder, repo):
    original = lambda name: subprocess.check_output([
        "git", "show", HEAD + ":evidence/owned-cost-json-feature-20261201-fadf/first-native/" + name], cwd=repo)
    roster = original("ORIGINAL_22_TEST_LIST_RECONSTRUCTION.txt")
    need(digest(roster) == "a79fa2622510d6a0f00a530d80f4153ab3533a94ea58049a91ee5124089f57c8", "original roster differs")
    old = parse(original("READBACK.json"))
    original_names = set(old["original_roster"])
    ignored_names = set(old["original_ignored_tests"])
    need(len(original_names) == 22 and len(ignored_names) == 8, "original identities differ")
    candidate_names = original_names | ADDED
    need(len(candidate_names) == 26, "new identities overlap original controls")
    provider = parse((folder / "PROVIDER_TERMINAL.json").read_bytes())
    run = provider["run"]
    need(run["id"] == 46619122002 and run["head_sha"] == HEAD
         and run["status"] == "completed" and run["conclusion"] == "success"
         and run["run_attempt"] == 1 and run["event"] == "push", "provider run identity differs")
    jobs = {row["id"]: row for row in provider["jobs"]["jobs"]}
    artifacts = {row["id"]: row for row in provider["artifacts"]["artifacts"]}
    results = {}
    for mode, (job_id, artifact_id, size, pin) in MODES.items():
        job = jobs[job_id]
        need(job["status"] == "completed" and job["conclusion"] == "success", "job did not succeed")
        need(all(row["conclusion"] in {"success", "skipped"} for row in job["steps"]), "required job step failed")
        native_steps = [row for row in job["steps"] if row["name"] == "Execute original native baseline and all fixed controls"]
        need(len(native_steps) == 1 and native_steps[0]["conclusion"] == "success", "native step not observed")
        if mode == "arbitrary-precision":
            need(any(row["name"] == "Execute complete workspace strict Clippy" and row["conclusion"] == "success" for row in job["steps"]), "strict workspace Clippy missing")
        artifact = artifacts[artifact_id]
        need(artifact["size_in_bytes"] == size and artifact["digest"] == "sha256:" + pin
             and artifact["workflow_run"]["head_sha"] == HEAD, "provider artifact differs")
        raw = (folder / ("owned-cost-json-" + mode + "-53b82cb0.zip")).read_bytes()
        need(len(raw) == size and digest(raw) == pin, "complete ZIP identity differs")
        with zipfile.ZipFile(folder / ("owned-cost-json-" + mode + "-53b82cb0.zip")) as archive:
            infos = archive.infolist()
            names = [row.filename for row in infos]
            need(len(set(names)) == len(names) == (68 if mode == "arbitrary-precision" else 67), "ZIP roster differs")
            need(all(not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts for name in names), "unsafe ZIP path")
            need(sum(row.file_size for row in infos) < 1024 * 1024, "unexpected archive expansion")
            members = {name: archive.read(name) for name in names}
        get = lambda name: parse(members[name])
        report = get("native/RESULT.json")
        need(report["candidate_commit"] == HEAD and report["baseline_commit"] == BASE
             and report["mode"] == mode, "result source differs")
        need([report[k] for k in ["candidate_passed", "candidate_failed", "candidate_original_ignored", "candidate_filtered_out"]] == [18, 0, 8, 0], "candidate result scope differs")
        need(report["paid_execution_qualified"] is False and report["production_activation"] is False, "qualification promoted")
        before, after = get("source-before.json"), get("source-after.json")
        need(before == after == get("native/candidate-source-after.json"), "candidate source changed")
        need(before["tested_commit"] == HEAD and before["tested_tree"] == TREE
             and before["tracked_worktree_verified"] is True
             and before["tracked_entries"] == 42522 and before["tracked_bytes"] == 4036327921, "candidate full tracked-byte identity differs")
        bbefore, bafter = get("native/baseline-source-before.json"), get("native/baseline-source-after.json")
        need(bbefore == bafter and bbefore["tested_commit"] == BASE
             and bbefore["tested_tree"] == BASE_TREE and bbefore["tracked_worktree_verified"] is True, "original baseline not restored")
        need(members["native/baseline-list.stdout.log"] == roster, "baseline list differs from original raw roster")
        listing = members["native/candidate-list.stdout.log"].decode()
        need(listing.splitlines() == [name + ": test" for name in sorted(candidate_names)] + ["", "26 tests, 0 benchmarks"], "candidate roster differs")
        output = members["native/candidate-all-controls.stdout.log"].decode()
        names = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ", output, re.M)
        ignored = re.findall(r"^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ignored(?:,.*)?$", output, re.M)
        need(len(names) == 26 and set(names) == candidate_names and len(ignored) == 8 and set(ignored) == ignored_names, "actual candidate completion identities differ")
        need(re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out", output) == [("ok", "18", "0", "8", "0", "0")], "actual complete target summary differs")
        for name in ADDED:
            need(output.splitlines().count("test " + name + " ... ok") == 1, "added control did not actually succeed")
        baseline = (members["native/baseline-original-control.stdout.log"] + members["native/baseline-original-control.stderr.log"]).decode()
        arbitrary = mode == "arbitrary-precision"
        expected = ("FAILED", "0", "1", "0", "0", "21") if arbitrary else ("ok", "1", "0", "0", "0", "21")
        need(re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out", baseline) == [expected], "original exact baseline control differs")
        need(("1e999" in baseline) == arbitrary, "original numerical refusal contrast differs")
        compiled = {label: get("native/" + label + "-compiled-identity.json") for label in ["baseline", "candidate"]}
        for label, commit in [("baseline", BASE), ("candidate", HEAD)]:
            identity = compiled[label]
            need(identity["lock_sha256"] == LOCK and identity["native_compiler_artifact"]["fresh"] is False, "compile freshness/lock differs")
            need(identity["isolated_target_directory"].endswith("/" + mode + "/targets/" + commit)
                 and identity["executable"].startswith(identity["isolated_target_directory"] + "/"), "compiled output escaped its source/feature target")
            need(("arbitrary_precision" in identity["serde_json_compiler_artifact"]["features"]) == arbitrary, "actual serde feature mode differs")
            messages = [parse(line) for line in members["native/" + label + "-build.stdout.log"].splitlines()]
            native = [row for row in messages if row.get("reason") == "compiler-artifact" and row.get("target", {}).get("name") == "native_task_operation_v2" and row.get("executable")]
            need(len(native) == 1 and native[0]["fresh"] is False
                 and native[0]["target"]["src_path"] == identity["native_compiler_artifact"]["source"]
                 and native[0]["executable"] == identity["executable"], "compiler's original message does not match the recorded executable")
        need(compiled["candidate"]["guard_sha256"] == GUARD
             and compiled["candidate"]["executable_sha256"] != compiled["baseline"]["executable_sha256"], "candidate source or executable equals the stale baseline")
        job_raw = (folder / ("job-" + str(job_id) + ".log")).read_bytes()
        job_records = []
        for line in job_raw.decode().splitlines():
            body = re.sub(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z ", "", line)
            if body.startswith("{"):
                try:
                    value = parse(body)
                except ValueError:
                    continue
                if isinstance(value, dict) and "step" in value and "command" in value:
                    job_records.append(value)
        records = {}
        for name in sorted(members):
            if not name.endswith(".result.json"):
                continue
            stem = name.removeprefix("native/").removesuffix(".result.json")
            record = get(name)
            need(record["timed_out"] is False and record["returncode"] == (101 if arbitrary and stem == "baseline-original-control" else 0), "native command outcome differs")
            need(record["stdout_sha256"] == digest(members["native/" + stem + ".stdout.log"])
                 and record["stderr_sha256"] == digest(members["native/" + stem + ".stderr.log"]), "raw command log digest differs")
            need(job_records.count({"step": stem, **record}) == 1, "decoded provider log does not bind command record")
            records[stem] = record
        need(len(records) == len(job_records) == 13, "native command record inventory differs")
        results[mode] = {"job_id": job_id, "artifact_id": artifact_id, "complete_zip_sha256": pin,
                         "complete_zip_bytes": size, "zip_members": len(members),
                         "member_sha256": {name: digest(raw) for name, raw in sorted(members.items())},
                         "full_job_log_bytes": len(job_raw), "full_job_log_sha256": digest(job_raw),
                         "result": report, "candidate_source": before, "baseline_source": bbefore,
                         "candidate_list_sha256": digest(members["native/candidate-list.stdout.log"]),
                         "original_list_sha256": digest(roster), "actual_added_successes": sorted(ADDED),
                         "compiled_identities": compiled, "original_command_records_checked": len(records),
                         "executable_bytes_present_in_archive": False}
    return {"readback": "PASS", "run_id": 46619122002, "source_commit": HEAD,
            "source_tree": TREE, "modes": results, "local_native_execution": False,
            "previous_oversized_archives_recovered": False, "production_activation": False,
            "useful_work_reward_authorized": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals", type=Path, default=Path(__file__).with_name("original"))
    parser.add_argument("--source-repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.originals, args.source_repo)
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"readback": result["readback"], "run_id": result["run_id"],
                      "modes": {mode: {"candidate_passed": row["result"]["candidate_passed"],
                                        "candidate_original_ignored": row["result"]["candidate_original_ignored"],
                                        "members": row["zip_members"], "command_records": row["original_command_records_checked"]}
                                for mode, row in result["modes"].items()},
                      "local_native_execution": False}, indent=2, sort_keys=True))
