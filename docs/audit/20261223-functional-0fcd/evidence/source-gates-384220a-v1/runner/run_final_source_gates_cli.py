#!/usr/bin/env python3
"""Run five reviewed functional/source gates on the final CLI integration tree.

Retains all 98 original methods and adds four explicit ordinary source guards.
The new source stage uses standard unittest for the same reviewed fourteen
methods; the prior isolated loader command and output remain unchanged evidence.

This runner never discovers the research suite, runs a workflow, fetches Git
objects, changes repository files, or treats source integrity as qualification.
The two discovery commands each use one literal reviewed test filename.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
from datetime import datetime, timezone


EVIDENCE = "docs/audit/20261223-functional-0fcd/evidence"
EXPECTED_TOTAL = 102
SOURCE_SELECTORS = (
    "test_valid_offline_fixture_is_still_hold",
    "test_changed_signature_or_source_refuses",
    "test_default_chain_activation_refuses",
    "test_malformed_pq_gate_refuses",
    "test_missing_source_refuses",
    "test_source_symlink_refuses",
    "test_traversal_pin_refuses",
    "test_missing_source_pin_refuses",
    "test_duplicate_json_field_refuses",
    "test_new_unpinned_pq_implementations_fail_closed",
    "test_all_global_acceptance_flags_stay_false",
    "test_ordinary_bep52_release_cli_requires_each_path_and_pin",
    "test_ordinary_bep52_release_cli_missing_source_refuses",
    "test_ordinary_bep52_release_cli_changed_source_refuses",
)
VIEW_SELECTOR = (
    "test_ci_contract.CiContractTests."
    "test_summary_is_derived_and_cannot_promote_a_manual_claim"
)
STAGES = (
    ("ci-ingress", 17, "audit-node_ingress_ci_after.json",
     "audit-node_ingress_ci_after.stderr", None,
     ("-B", "-m", "unittest", "discover", "-s", "scripts/ci", "-p",
      "test_node_authenticated_ingress_ci.py", "-v")),
    ("project-boundary", 28, "project-boundary.json", "project-boundary.stderr", None,
     ("-B", "-m", "unittest", "discover", "-s", "scripts/ci", "-p",
      "test_project_boundary.py", "-v")),
    ("source-negative", 14, "cli-source-controls-v1/summary.json", "cli-source-controls-v1/stderr", None,
     ("-B", "-m", "unittest", "-v") + tuple(
         "test_pq_research_integration.CorpusGateTests." + name
         for name in SOURCE_SELECTORS)),
    ("applicability", 42, "applicability-verification.json", "test_applicability.log", 0,
     ("-B", "scripts/ci/test_applicability.py")),
    ("current-view", 1, "applicability-verification.json", "test_current_view.log", 1,
     ("-B", "-m", "unittest", "-v", VIEW_SELECTOR)),
)

# These are byte identities of reviewed receipts, logs and executable inputs.
# They are populated once during preparation, never derived from the commit
# being tested. A changed command or executable requires a fresh scope review.
REVIEWED_SHA256 = {
    ".github/workflows/hia-native-migration.yml": "48351c6d2f2cbc767a7773bb15a28f7cdd597d4be90bf87c2129b664a9cece42",
    "config/pon/applicability-v1.json": "a9bc6aaaafa62a25144cd972f76b0fc6093cccede15f292ffec2343925de6d64",
    "docs/architecture/CURRENT_IMPLEMENTATION.md": "7cb765825ee845ee28c484106831d339edadd599aa8ab3210dfdf0608c40a963",
    "docs/architecture/TRNM_DOCUMENTATION_AUTHORITY_V1.md": "63439a1785777ebebfc65df187ff19cae732a404b4891d4dde2417e749f70b0b",
    "docs/audit/20261223-functional-0fcd/evidence/applicability-source_manifest.json": "9659dcf7ee80d9ac6da30652fdef5e8c527b78cc26f8ccf2be94e1b7b4ecb200",
    "docs/audit/20261223-functional-0fcd/evidence/applicability-verification.json": "f5ea6fdb32ee5094cbbb676aaf12197748aba840205ed84093178e19fe798543",
    "docs/audit/20261223-functional-0fcd/evidence/audit-node_ingress_ci_after.json": "31105d6727fd97a7ed97bf7e5997489f6fae5137aea8508659fbf26bc0431835",
    "docs/audit/20261223-functional-0fcd/evidence/audit-node_ingress_ci_after.stderr": "3a8f3fd9eb65f46bf33aaf79f7cf2ba0d0af2a6c7db51a5fef60a53b566ff5e1",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/command.json": "6f8f528f2e5b707c741b4104822410b3ea1aa9ab6efcc7a8a8a4f8c05cfbe2cf",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/inputs.after.json": "0e3cc0f1a633beaef1563bd7f12b1af43f9d8fc6acee40fa1ef8347ea9fe4b95",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/inputs.before.json": "0e3cc0f1a633beaef1563bd7f12b1af43f9d8fc6acee40fa1ef8347ea9fe4b95",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/runner.py": "c1a557d961352e70db61836e0e11daa25892bbc9b57b84f695703f8ab9b51214",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/selected-roster.json": "d4fcbff97754ba7386f7219ba39e221eb16986dd1dc102ec7b557f5a017910dc",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/stderr": "96d7a9a0383a5bcc58d5b62874bf3626b8023a2997851cf8267fc72493fd84dd",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/stdout": "eec1aea9e0055b8459ca0633878aed284794edd406cf896773f1b0d83fe59f1f",
    "docs/audit/20261223-functional-0fcd/evidence/cli-source-controls-v1/summary.json": "dc624eae73b78c67af71ad5bf034ba9e76881602d25b92263b09f2eb20fa0d1f",
    "docs/audit/20261223-functional-0fcd/evidence/project-boundary.json": "e7a3b648d1e653173fe74ab47e1f457cb12e33ff0a3b813174eb33027e1b8107",
    "docs/audit/20261223-functional-0fcd/evidence/project-boundary.stderr": "2568c5b27ed59e33a57cf6deabffba608a22f1aacb8f72d358a115228e58e81c",
    "docs/audit/20261223-functional-0fcd/evidence/root-source-controls.json": "670187be08617779f0fdc23a92ec4367e407a9971e3c059bafceab3858fb08c8",
    "docs/audit/20261223-functional-0fcd/evidence/source-negative.json": "f720243d9312cfe38c1ad5c3e9b9b4e10e75add078f5ebde77aec77dd3abc86c",
    "docs/audit/20261223-functional-0fcd/evidence/source-negative.stderr": "b8492a2dbc372d710676daca7c82c59fd9cc8cdc8ec46f6b91bd262def1ae718",
    "docs/audit/20261223-functional-0fcd/evidence/test_applicability.log": "a287a29024bda4e36aa24ee0c4f8d6f0fd6bc449204b7a0c386b63f7c4157bdf",
    "docs/audit/20261223-functional-0fcd/evidence/test_current_view.log": "7fde89dbaefd13339d786083e9df7c9e63b28c5e8672d3018943293c9fdddb99",
    "evidence/pon-client-confirmation-v1/manifest.json": "51dc20f9272786ccb515097fa424867f87b8989d1679e3d92b5033de624ba197",
    "evidence/pon-client-confirmation-v1/qualification.json": "854ad8635d7b72ac24a09552471bf3c0ba0aba4cdd4b88001588f01de85c38ab",
    "evidence/pon-evaluation-bundle-v1/manifest.json": "e19feae902111144122233a1c3d87df5b1e85b8d2b22b00706ab163b57470daa",
    "evidence/pon-evaluation-bundle-v1/qualification.json": "0a981c45dd383cb03785c31cc71ff943a40b13fb3a4b4c825b0c9c67ba67b236",
    "evidence/pon-native-node-v1/manifest.json": "47e85f19c611f03603da46e154fb9659e35b2d23a67d8808932c163adbdb4a9d",
    "evidence/pon-native-node-v1/qualification.json": "3731cf8676f10ee3a7a3eabe4f5b838fb72f946ad6f0c7d0ed1e539c163056cc",
    "evidence/pon-native-session-v1/manifest.json": "eb44dba1760646e527a7dca011845e48eaa0ae6a7f88933dd889d36945ad4a51",
    "evidence/pon-native-session-v1/qualification.json": "d10f36925390ece01c137cd4db48bb0ff5f5c8b8967c3707251134c3d6f59043",
    "evidence/pon-v1/manifest.json": "b0d8d0e3ffdd9a11b554384380e1b337e3caf463abd121b4531555d63ade3eeb",
    "evidence/pon-v3/manifest.json": "ae24a1be50ee493bcaa438ee1561f9321d996cae3912bb1ecc60c41aaaba6357",
    "evidence/pon-v3/qualification/report.json": "259090b26c6e125c112a55bce4106b61cbbb6ba446d97a96bff737aa899098dc",
    "evidence/pon-v4/manifest.json": "2e3150087f03ca3d3903253c8a5a496110e9e370eb951d749f7306b0ec982537",
    "evidence/pon-v4/qualification/report.json": "6841a58160616acbcd4285698b3436955af3a293a3f76970adc8fb6b023ddea8",
    "hia/platform/build.py": "b99abc5b06230d186b45dab86af4124246515de4a294531c69d83747e8a05129",
    "hia/platform/node_authenticated_ingress/build.py": "286b09cb068b478924d6d6db697651f9bd65697fef1ac0865b1c46a654e5a894",
    "hia/platform/node_authenticated_ingress/qualify.py": "e559c5bf6f7fef24479a4b0d45635666dbaeef4e8fe436cb079b27894164f2ff",
    "hia/platform/transport_request/build.py": "5fc8b16481f1346b5f05d2834217d8ee6d10f3481ce3144c09196e58f6f6c1b4",
    "hia/platform/transport_request/rust_oracle.py": "7e365a548154f235c9032b70827328a288e35db837483d25b14a37e4b5a60f9f",
    "scripts/ci/check_applicability.py": "24f985a5fa6771dc6729a73422f61ea418af59ebbb0af5c273372cc22a6e3eb5",
    "scripts/ci/check_ci_contract.py": "d9ee0bf6388ed4a41526506a50b2a82c6bcf286d5fac909c0e53ec2b80e7c027",
    "scripts/ci/check_cross_arch_cost.py": "f8f0f99c1f4a48d16d51f9257472645532626fc5202faa08c1453eaab9f4984f",
    "scripts/ci/check_invariant_evidence.py": "1d21d001c3de0305e4718de76daf79c9f74a7cfc66522484b1db3e76c409a6ff",
    "scripts/ci/check_maintenance_cost.py": "373b83538fa1fbf50c4c203e7fb90b21eeb33c5b0c7df171a3e64783177e9f96",
    "scripts/ci/check_one_zero_locality_cost.py": "8285a801bc71703594cd375df8e90b07e55a22d443bee427d5eacfd5634b4eb1",
    "scripts/ci/check_pq_research_integration.py": "ba55133218c43c2801bb2727c702b6ace21a562c2575a1731e97fd9e90a74a4c",
    "scripts/ci/check_zero_locality_cost.py": "4c118e22783b7acd434c6853ed0110c8ce1ac6c9aa999980e2fc58dd1f24697f",
    "scripts/ci/ci_observation.py": "389154c792fd3c734621278fb4188e9863ff599efb0c9b863316f540a94eab4a",
    "scripts/ci/pq_chain_claim_guard.py": "ae1c9d908115aac21f3b7f1c91ba37ba58b3e653eba645579af66a5ef9c8efb8",
    "scripts/ci/pq_lifetime_budget.py": "eba31bee86b025a55c45cf8a86ad95bb85db1221af9c1ccd38799666e512555e",
    "scripts/ci/pq_lifetime_current_v2.py": "f336aed02dd321da5e7460482a634cee2970009c3ab72b8b5b8f97b0c9dae0e0",
    "scripts/ci/pq_source_reader.py": "b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb",
    "scripts/ci/prepare_node_authenticated_ingress.sh": "f35433e25986d416f61d6519df8e2fca34fd165058435ce93142380c9d76d249",
    "scripts/ci/project_boundary.py": "e16f2f7de5f774417ab8832c867e340e7def58a4e4b04421eed6de713e03b85c",
    "scripts/ci/report_current_implementation.py": "07332fe871f501a0e0ba71ab0bc8474b89d4208244589dfb8d356afa38320c24",
    "scripts/ci/report_module_evidence.py": "70941e508e48ef2f82553482b39b2b104bede82edfd9963e0d7e8f23343ff8bb",
    "scripts/ci/test_applicability.py": "1d8037a114d6d58a10c50716a203ebe92cf64c48142615b058e830325d9d34b9",
    "scripts/ci/test_ci_contract.py": "0c807fa6933364d295b2ef6b0091f2a86cc6611bcc5a88005b77d54259053089",
    "scripts/ci/test_node_authenticated_ingress_ci.py": "3fb27f0e2de3fa351eafdf56d54575316647dd8332a26669301dee3fbcb9ba92",
    "scripts/ci/test_pq_chain_claim_guard.py": "d7d5b4a1982de7151384567e509f0a96ac20945592e6be9f45491e4a63ab42e9",
    "scripts/ci/test_pq_research_integration.py": "6e426a5d0d6ec8f46b3ba8963a19968ba854155d76bc3f6eed152b5597785094",
    "scripts/ci/test_project_boundary.py": "69717cf5e55737a7e911ef84352d8fcac17d4063c61482dd4b7ddb19fe432efc",
    "scripts/ci/verify_ci_source.py": "0ddfd07719eae98913348c82b06d3e4522d721c353d9b01d6deac0dfda619946",
    "scripts/project-preflight.sh": "08645a9c6c8ab5cd9a92aa24e1c19fb71e7330d28e379b805d8e3f81ce8ede1f"
}
REQUIRED_HISTORICAL_FIXTURES = frozenset(('evidence/pon-client-confirmation-v1/manifest.json', 'evidence/pon-client-confirmation-v1/qualification.json', 'evidence/pon-evaluation-bundle-v1/manifest.json', 'evidence/pon-evaluation-bundle-v1/qualification.json', 'evidence/pon-native-node-v1/manifest.json', 'evidence/pon-native-node-v1/qualification.json', 'evidence/pon-native-session-v1/manifest.json', 'evidence/pon-native-session-v1/qualification.json', 'evidence/pon-v1/manifest.json', 'evidence/pon-v3/manifest.json', 'evidence/pon-v3/qualification/report.json', 'evidence/pon-v4/manifest.json', 'evidence/pon-v4/qualification/report.json'))


class Refusal(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Refusal(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_raw(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def write_json(path, value):
    path.write_bytes(json_raw(value))


def regular_identity(path):
    """Hash original bytes; refuse symlink/non-regular final components."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), f"non-regular input: {path}")
        sha256 = hashlib.sha256()
        blob = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
        count = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha256.update(chunk)
            blob.update(chunk)
            count += len(chunk)
        after = os.fstat(stream.fileno())
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
             before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
             after.st_ctime_ns) and count == before.st_size,
            f"input changed while being read: {path}")
    return {"bytes": count, "sha256": sha256.hexdigest(), "git_blob": blob.hexdigest()}


def safe_repository_path(repo, relative):
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts,
            f"unsafe repository path: {relative}")
    result = repo / path
    require(result.parent.resolve().is_relative_to(repo), f"escaped parent: {relative}")
    return result


def clean_environment(python, out):
    # Do not inherit an injected Python module path, Git replacement object,
    # lazy-fetch configuration, alternate index, or repository override.
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("PYTHON", "GIT_"))}
    env.update({
        "PATH": str(python.parent) + os.pathsep + env.get("PATH", os.defpath),
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
        "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
        "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0",
        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.allow",
        "GIT_CONFIG_VALUE_0": "never", "LC_ALL": "C.UTF-8",
        "TMPDIR": str(out / "tmp"),
    })
    return env


def git(repo, env, *args):
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=repo,
                            env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    require(result.returncode == 0,
            "local Git read failed: " + " ".join(args) + ": " +
            result.stderr.decode("utf-8", "replace")[:2000])
    return result.stdout


def parse_unittest_log(raw):
    text = raw.decode("utf-8", "strict")
    entries = []
    for match in re.finditer(
            r"^(test\S+) \(([^()\r\n]+)\)(?:\n[^\n]*)? \.\.\. ([^\r\n]+)$",
            text, re.MULTILINE):
        # unittest has displayed both module.Class and module.Class.method.
        # Normalize only that formatting difference; preserve the original
        # display and require the same complete method identity and order.
        displayed_id = match[2]
        test_id = displayed_id if displayed_id.endswith("." + match[1]) else displayed_id + "." + match[1]
        entries.append({"short_name": match[1], "id": test_id,
                        "displayed_id": displayed_id, "status": match[3]})
    counts = [int(value) for value in re.findall(r"^Ran (\d+) tests? in .+$", text, re.MULTILINE)]
    failure_headers = re.findall(r"^(?:FAIL|ERROR): .+$", text, re.MULTILINE)
    return {"entries": entries, "reported_counts": counts,
            "terminal_ok": bool(re.search(r"\nOK\s*\Z", text)),
            "failure_headers": failure_headers}


def validate_tests(parsed, count, expected_ids=None):
    require(parsed["reported_counts"] == [count],
            f"reported test count differs: expected {count}, got {parsed['reported_counts']}")
    entries = parsed["entries"]
    ids = [entry["id"] for entry in entries]
    require(len(ids) == len(set(ids)) == count and count > 0,
            f"actual unique test roster differs: expected {count}, got {len(set(ids))}")
    require(all(entry["status"] == "ok" for entry in entries)
            and parsed["terminal_ok"] and not parsed["failure_headers"],
            "a failure, error, skip, expected failure, or non-OK completion was observed")
    if expected_ids is not None:
        require(ids == expected_ids,
                "actual ordered test roster differs from reviewed successful raw log")
    return ids


def reviewed_plan(repo, python, allow_absent_fixtures=False):
    require(REVIEWED_SHA256, "runner has not been finalized with reviewed byte identities")
    identities = {}
    for relative, expected in sorted(REVIEWED_SHA256.items()):
        try:
            identity = regular_identity(safe_repository_path(repo, relative))
        except FileNotFoundError:
            if allow_absent_fixtures and relative in REQUIRED_HISTORICAL_FIXTURES:
                identities[relative] = {"state": "absent", "expected_sha256": expected}
                continue
            raise
        require(identity["sha256"] == expected, f"reviewed input identity differs: {relative}")
        identities[relative] = identity
    plan = []
    for name, count, receipt_name, log_name, regression_index, arguments in STAGES:
        receipt_path = f"{EVIDENCE}/{receipt_name}"
        receipt = json.loads((repo / receipt_path).read_bytes())
        record = receipt if regression_index is None else receipt["regressions"][regression_index]
        recorded_env = {}
        if name == "source-negative":
            # The four additional ordinary source guards were reviewed and run in
            # an isolated candidate loader. Preserve that actual command; execute
            # these same fourteen explicit methods through standard unittest here.
            require(record["status"] == "PASS" and record["returncode"] == 0
                    and record["test_methods_expected"] == 14
                    and record["input_sources_unchanged"]
                    and record["isolated_sources_match_inputs"],
                    "reviewed ordinary source-control candidate did not pass")
            scope = repo / EVIDENCE / "cli-source-controls-v1"
            original = json.loads((scope / "command.json").read_bytes())["argv"]
            roster = json.loads((scope / "selected-roster.json").read_bytes())["selectors"]
            observation = json.loads((scope / "stdout").read_bytes())
            require(roster == list(arguments[4:]) and observation["methods"] == roster
                    and observation["tests_run"] == 14 and observation["successful"]
                    and all(observation[key] == 0 for key in (
                        "failures", "errors", "skipped", "expected_failures", "unexpected_successes")),
                    "reviewed ordinary source-control roster/result differs")
            prior_inputs = json.loads((scope / "inputs.before.json").read_bytes())
            require(prior_inputs == json.loads((scope / "inputs.after.json").read_bytes()),
                    "ordinary source-control candidate inputs changed")
            require(all(REVIEWED_SHA256.get(path) == pin["sha256"]
                        for path, pin in prior_inputs.items()),
                    "ordinary source-control candidate differs from reviewed current inputs")
        else:
            require(record["exit_code"] == 0, f"historical receipt was not successful: {name}")
            original = record["command"]
            tokens = shlex.split(original) if isinstance(original, str) else list(original)
            if tokens and tokens[0] == "PYTHONPATH=scripts/ci":
                recorded_env["PYTHONPATH"] = "scripts/ci"
                tokens.pop(0)
            require(len(tokens) > 1 and tuple(tokens[1:]) == arguments,
                    f"historical command differs from literal allowlist: {name}")
            if regression_index is not None:
                require(record["tests"] == count, f"historical count differs: {name}")
        prior = parse_unittest_log((repo / EVIDENCE / log_name).read_bytes())
        expected_ids = validate_tests(prior, count)
        if name == "source-negative":
            require(expected_ids == list(arguments[4:]), "reviewed explicit source-selector roster differs")
        environment = {"PYTHONPATH": str(repo / "scripts/ci")} if name in (
            "source-negative", "current-view") else {}
        plan.append({"name": name, "expected_count": count,
                     "command": [str(python), *arguments], "environment": environment,
                     "historical_command": original, "historical_environment": recorded_env,
                     "receipt_path": receipt_path, "historical_log": f"{EVIDENCE}/{log_name}",
                     "expected_test_ids": expected_ids})
    require(sum(stage["expected_count"] for stage in plan) == EXPECTED_TOTAL,
            "total expected count differs")
    return plan, identities


def tree_entries(raw):
    entries = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        require(kind == "blob" and mode in {"100644", "100755", "120000"},
                "unsupported Git tree entry; this runner does not omit submodules")
        entries.append((os.fsdecode(path), mode, oid))
    require(entries, "empty committed source tree")
    return entries


def source_snapshot(repo, env, expected_head, entries):
    actual_head = git(repo, env, "rev-parse", "HEAD").decode().strip()
    require(actual_head == expected_head, "HEAD changed or does not equal --expected-head")
    status = git(repo, env, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    require(not status, "repository is not clean; commit/stage repair is outside this runner")
    files = {}
    for relative, mode, oid in entries:
        path = safe_repository_path(repo, relative)
        try:
            current = path.lstat()
        except FileNotFoundError:
            # Sparse, absent blobs are recorded explicitly. The runner never
            # fetches, repairs, substitutes, or claims coverage of absent files.
            files[relative] = {"state": "absent", "tree_mode": mode, "tree_blob": oid}
            continue
        if mode == "120000":
            require(stat.S_ISLNK(current.st_mode), f"symlink type differs: {relative}")
            raw = os.readlink(os.fsencode(path))
            identity = {"bytes": len(raw), "sha256": digest(raw),
                        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
        else:
            require(stat.S_ISREG(current.st_mode), f"regular source type differs: {relative}")
            identity = regular_identity(path)
        require(identity["git_blob"] == oid, f"working bytes differ from committed blob: {relative}")
        files[relative] = {"state": "materialized", "tree_mode": mode, "tree_blob": oid,
                           "observed_mode": oct(stat.S_IMODE(current.st_mode)), **identity}
    return files


def execute(stage, repo, env, out, timeout):
    name = stage["name"]
    stdout = out / (name + ".stdout")
    stderr = out / (name + ".stderr")
    started = time.monotonic()
    result = {**stage, "started_utc": utc_now(), "cwd": str(repo),
              "stdout": stdout.name, "stderr": stderr.name,
              "timed_out": False, "launch_error": None}
    print(f"Running {name}; expected tests: {stage.get('expected_count', 0)}", flush=True)
    with stdout.open("xb") as output, stderr.open("xb") as errors:
        try:
            child = subprocess.Popen(stage["command"], cwd=repo, env={**env, **stage.get("environment", {})},
                                     stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                                     start_new_session=True)
            try:
                result["exit_code"] = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                result["timed_out"] = True
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                result["exit_code"] = child.returncode
        except OSError as error:
            result["launch_error"] = repr(error)
            result["exit_code"] = None
    result.update({"finished_utc": utc_now(), "wall_seconds": time.monotonic() - started,
                   "stdout_identity": regular_identity(stdout), "stderr_identity": regular_identity(stderr)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory outside the Git repository")
    parser.add_argument("--expected-head", help="explicit full 40-hex committed SHA; required to execute")
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--stage-timeout", type=int, default=900)
    parser.add_argument("--plan-only", action="store_true", help="verify the reviewed plan only; execute no gate")
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    out = args.output.resolve()
    require(not out.is_relative_to(repo), "output must be outside the repository")
    require(not out.exists(), "output already exists; preserve prior observations with a fresh path")
    require(args.stage_timeout > 0, "stage timeout must be positive")
    if not args.plan_only:
        require(bool(args.expected_head and re.fullmatch(r"[0-9a-f]{40}", args.expected_head)),
                "execution requires an explicit full --expected-head; it is never inferred")
    out.mkdir(parents=True, exist_ok=False)
    (out / "tmp").mkdir()
    python = args.python.resolve(strict=True)
    env = clean_environment(python, out)
    records = []
    summary = {"schema": "trnm-fixed-functional-source-gates-v1", "started_utc": utc_now(),
               "result": "INCOMPLETE", "scope": "functional/source controls only",
               "expected_head": args.expected_head, "repository": str(repo),
               "expected_test_count": EXPECTED_TOTAL, "plan_only": args.plan_only,
               "tests_executed": 0, "hosted_ci_claimed": False,
               "native_qualification_claimed": False, "cryptographic_acceptance_claimed": False,
               "production_acceptance_claimed": False, "stages": records,
               "runner_identity": regular_identity(Path(__file__).resolve()),
               "python_identity": {"path": str(python), **regular_identity(python)}}
    exit_code = 1
    try:
        require(Path(git(repo, env, "rev-parse", "--show-toplevel").decode().strip()).resolve() == repo,
                "--repo must name the repository root")
        summary["observed_head"] = git(repo, env, "rev-parse", "HEAD").decode().strip()
        summary["observed_tree"] = git(repo, env, "rev-parse", "HEAD^{tree}").decode().strip()
        require(git(repo, env, "rev-parse", "--show-object-format").strip() == b"sha1",
                "unsupported Git object format")
        plan, inputs = reviewed_plan(repo, python, allow_absent_fixtures=args.plan_only)
        summary["missing_required_fixtures"] = [
            path for path, identity in inputs.items() if identity.get("state") == "absent"]
        write_json(out / "reviewed-inputs.json", inputs)
        write_json(out / "plan.json", {"stages": plan, "expected_test_count": EXPECTED_TOTAL,
                                        "scope": summary["scope"]})
        status = git(repo, env, "status", "--porcelain=v1", "-z", "--untracked-files=all")
        (out / "initial-git-status.raw").write_bytes(status)
        summary["initial_worktree_clean"] = not status
        if args.plan_only:
            summary["result"] = "PLAN_VERIFIED_GATES_NOT_RUN"
            summary["fixed_commit_validation_performed"] = False
            exit_code = 0
        else:
            require(summary["observed_head"] == args.expected_head, "HEAD differs from --expected-head")
            require(not status, "final fixed-commit execution requires a clean worktree")
            require(Path(shutil.which("python3", path=env["PATH"]) or "").resolve() == python,
                    "preflight python3 would differ from the selected interpreter")
            raw_tree = git(repo, env, "ls-tree", "-r", "-z", "--full-tree", args.expected_head)
            (out / "committed-tree.raw").write_bytes(raw_tree)
            entries = tree_entries(raw_tree)
            baseline = source_snapshot(repo, env, args.expected_head, entries)
            for relative in inputs:
                require(relative in baseline and baseline[relative]["state"] == "materialized",
                        f"reviewed input is not materialized in the expected commit: {relative}")
            write_json(out / "source-inputs.json", baseline)
            baseline_digest = digest(json_raw(baseline))
            summary.update({"source_manifest_sha256": baseline_digest,
                            "committed_paths": len(entries),
                            "materialized_paths": sum(v["state"] == "materialized" for v in baseline.values()),
                            "absent_paths": sum(v["state"] == "absent" for v in baseline.values()),
                            "fixed_commit_validation_performed": True})
            preflight = {"name": "preflight", "command": ["bash", "scripts/project-preflight.sh", "--dev"],
                         "expected_count": 0, "environment": {}}
            for stage in [preflight, *plan]:
                require(source_snapshot(repo, env, args.expected_head, entries) == baseline,
                        f"source changed before {stage['name']}")
                result = execute(stage, repo, env, out, args.stage_timeout)
                records.append(result)
                errors = []
                try:
                    after = source_snapshot(repo, env, args.expected_head, entries)
                    require(after == baseline, "source changed during stage")
                    result["source_manifest_sha256_after"] = digest(json_raw(after))
                    require(result["exit_code"] == 0 and not result["timed_out"] and not result["launch_error"],
                            "stage process did not succeed")
                    if stage["name"] == "preflight":
                        preflight_report = json.loads((out / result["stdout"]).read_bytes())
                        require(preflight_report.get("result") == "PASS" and
                                preflight_report.get("remote_policy_mutated") is False,
                                "preflight did not preserve the expected boundary")
                        result["preflight_report"] = preflight_report
                    else:
                        parsed = parse_unittest_log((out / result["stderr"]).read_bytes())
                        result["actual_tests"] = parsed
                        if len(parsed["reported_counts"]) == 1:
                            summary["tests_executed"] += parsed["reported_counts"][0]
                        validate_tests(parsed, stage["expected_count"], stage["expected_test_ids"])
                except Exception as error:
                    errors.append(str(error))
                    # Keep an actual failed/partial roster even on nonzero exit.
                    if stage["expected_count"] and "actual_tests" not in result:
                        try:
                            parsed = parse_unittest_log((out / result["stderr"]).read_bytes())
                            result["actual_tests"] = parsed
                            if len(parsed["reported_counts"]) == 1:
                                summary["tests_executed"] += parsed["reported_counts"][0]
                        except Exception as parse_error:
                            result["log_parse_error"] = repr(parse_error)
                result["validation_errors"] = errors
                result["result"] = "PASS" if not errors else "FAIL"
                write_json(out / (stage["name"] + ".json"), result)
                write_json(out / "summary.json", summary)
                require(not errors, stage["name"] + ": " + "; ".join(errors))
            require(summary["tests_executed"] == EXPECTED_TOTAL, "executed total differs from 98")
            summary["result"] = "PASS"
            exit_code = 0
    except Exception as error:
        summary["result"] = "FAIL"
        summary["failure"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        summary["finished_utc"] = utc_now()
        summary["nonzero_exit_stages"] = [
            {"name": result["name"], "exit_code": result.get("exit_code")}
            for result in records if result.get("exit_code") not in (0, None)]
        summary["failed_stages"] = [result["name"] for result in records if result.get("result") != "PASS"]
        completed = {result["name"] for result in records}
        summary["not_run_stages"] = [stage[0] for stage in STAGES if stage[0] not in completed]
        summary["exit_code"] = exit_code
        write_json(out / "summary.json", summary)
        print(json.dumps({"result": summary["result"], "tests_executed": summary["tests_executed"],
                          "expected_test_count": EXPECTED_TOTAL, "output": str(out),
                          "failure": summary.get("failure")}, ensure_ascii=False), flush=True)
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Refusal, OSError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        sys.exit(2)
