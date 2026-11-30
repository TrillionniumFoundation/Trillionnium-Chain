#!/usr/bin/env python3
"""Recompute retained CodeQL API absence; never grants a security verdict."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

if not __debug__:
    raise RuntimeError("optimized mode is unsupported")

ARCHIVE_SHA256 = "a9dcdb968e6184c88ce30b88c90cb7220fc4568375caeddb648a79cae0658525"
HEAD = "fac333f1ba9c0c376a0987f65bb2a8181a437130"
BASE = "e0991042067e775e90ad9604a4bf1890b8cdc754"
MERGE = "ce905b39d9e75064ef7196d0a05769b026f30273"

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def audit(path):
    raw = path.read_bytes()
    need(len(raw) == 200145 and sha(raw) == ARCHIVE_SHA256, "original archive identity")
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == 210, "original archive roster size")
        for item in infos:
            name = PurePosixPath(item.filename)
            need(not item.is_dir() and not name.is_absolute() and ".." not in name.parts
                 and "\\" not in item.filename and item.filename not in members,
                 "unsafe or duplicate member")
            need(0 <= item.file_size <= 2 * 1024 * 1024 and not (item.flag_bits & 1),
                 "member size or encryption")
            mode = item.external_attr >> 16
            need(mode & 0o170000 != 0o120000, "symlink member")
            data = archive.read(item)
            need(len(data) == item.file_size, "member length")
            members[item.filename] = data
    need(sum(map(len, members.values())) == 977456, "original inflated size")
    read = lambda name: json.loads(members[name])
    target = read("analysis/target.json")
    need(target["head"] == HEAD and target["base"] == BASE
         and target["merge"] == MERGE and target["pr"] == 1042
         and target["head_ref"] == "refs/pull/1042/head"
         and target["ref"] == "refs/pull/1042/merge", "exact source identity")
    polls = []
    for index in range(1, 40):
        prefix = "analysis/poll-%03d/" % index
        expected = {prefix + x for x in (
            "analyses-1.json", "checks-" + HEAD + "-1.json",
            "checks-" + MERGE + "-1.json", "pr.json", "selection.json")}
        need({name for name in members if name.startswith(prefix)} == expected,
             "complete poll roster")
        need(read(prefix + "analyses-1.json") == [], "nonempty analyses")
        for commit in (HEAD, MERGE):
            checks = read(prefix + "checks-" + commit + "-1.json")
            need(type(checks["total_count"]) is int and checks["total_count"] == 0
                 and checks["check_runs"] == [], "nonempty check observations")
        selection = read(prefix + "selection.json")
        need(selection["analyses"] == [] and selection["checks"] == []
             and selection["ready"] is False, "poll qualified absence")
        pr = read(prefix + "pr.json")
        need(pr["number"] == 1042 and pr["head"]["sha"] == HEAD
             and pr["base"]["sha"] == BASE, "poll source drift")
        polls.append(index)
    need({name.split("/")[1] for name in members if name.startswith("analysis/poll-")}
         == {"poll-%03d" % index for index in polls}, "extra poll")
    result = read("analysis/result.json")
    availability = read("analysis/default-setup-availability/observation.json")
    need(result["complete"] is False and result["target_pr_gate_authenticated"] is False
         and result["target_pr_gate_verdict"] is None
         and result["analyses"] == [] and result["last_checks"] == []
         and result["security_gate_changed"] is False
         and result["full_original_sarif_upload"] is False, "original failed export")
    need(availability == result["default_setup_availability"], "availability binding")
    need(availability["head"] == HEAD and availability["base"] == BASE
         and availability["configuration_http_status"] == 403
         and availability["configuration_observation"] == "unknown"
         and availability["base_protected"] is False
         and availability["default_branch"] == "main"
         and availability["default_setup_state"] is None
         and availability["default_setup_trigger_covered"] is None
         and availability["security_gate_changed"] is False, "unknown configuration remains unknown")
    roster = [{"path": name, "bytes": len(data), "sha256": sha(data)}
              for name, data in sorted(members.items())]
    digest = sha(json.dumps(roster, sort_keys=True, separators=(",", ":")).encode())
    return {
        "schema": "codeql-retained-empty-api-audit-v1",
        "archive_sha256": sha(raw), "archive_bytes": len(raw),
        "member_count": len(members), "members_rehashed": len(roster),
        "member_roster_sha256": digest, "uncompressed_bytes": sum(map(len, members.values())),
        "source_head": HEAD, "source_base": BASE, "source_merge": MERGE,
        "empty_exact_source_polls": len(polls),
        "configuration_observation": "UNKNOWN_HTTP_403",
        "original_export_complete": False,
        "security_gate_authenticated": False, "security_gate_verdict": None,
        "new_analysis_executed": False, "security_policy_changed": False,
        "scope": "Integrity and retained observations only; API absence is not a no-vulnerability finding.",
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path,
                        default=Path(__file__).with_name("codeql-analysis-export-46346496235-2.zip"))
    args = parser.parse_args()
    print(json.dumps(audit(args.archive), indent=2))

if __name__ == "__main__":
    main()
