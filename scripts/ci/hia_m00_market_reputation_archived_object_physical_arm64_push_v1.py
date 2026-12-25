#!/usr/bin/env python3
"""Independent archived-object Market Reputation native ARM64 push experiment.

The original PR-only hosted gate is not invoked or satisfied. This wrapper
independently binds the push-run environment, then calls the original supported
local-mode pure scalar replay without changing its fixtures or acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import struct
import subprocess
import sys

REPOSITORY = "TrillionniumFoundation/Trillionnium-Chain"
BRANCH = "refs/heads/feature/chain-hia-native"
WORKFLOW = ".github/workflows/hia-m00-market-reputation-archived-object-physical-arm64-push-v1.yml"
WRAPPER = "scripts/ci/hia_m00_market_reputation_archived_object_physical_arm64_push_v1.py"
TESTS = "scripts/ci/test_hia_m00_market_reputation_archived_object_physical_arm64_push_v1.py"
OLD = "3c6d6da586a1bad0d72612fc9495b2b8ea934548"
OLD_TREE = "9aa96d5d7575ac029ba9f8744b9bf9090a01b99c"
SCHEMA = "trnm.hia.experimental.m00-market-reputation-archived-object-native-arm64-push.v1"
ORIGINAL = "trillionnium/crates/trnm-types/src/market_reputation.rs"
ORIGINAL_BLOB = "5579dde5b81e177d597df8d3d78dcc332539a091"
PINS = {
    ".github/workflows/hia-m00-market-reputation-native-replay.yml": "9a21f317e2f852ebecc10c03b35cd08ed9dc63a0",
    "scripts/ci/hia_m00_market_reputation_native_replay.py": "96bd7787d7cbe1580cff6132b89db4a1e24ceb2a",
    "scripts/ci/test_hia_m00_market_reputation_native_replay.py": "5dc5bda53875fc6ebdc673514cf990e51dbcabfa",
    "scripts/ci/hia_nds1_m04_native_replay.py": "21b932b661b11cf96809a91f72520f5fec2ecd01",
    "hia/qualification/chain-m00-market-reputation-cross-target-20261224/observation.json": "9a57c4b1b77365ea3459872dbaadd1aa058ce5c7",
    "hia/qualification/chain-m00-market-reputation-cross-target-20261224/artifacts.tar.xz": "dfdfd7e14293b4d75f12ea151b274a16fca4b997",
    "hia/src/types/market_reputation.hepta": "f4e66a89d635f202a324d5a3218afec1d20f8620",
    "hia/tests/test_market_reputation.py": "1588d7df65ebbf8b837fed8d9f71148a5417eb6e",
    "hia/toolchain.lock.json": "72455394a26b79b134218b1f3a6d010ac9f7c0f6",
    "hia/tools/toolchain.py": "fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8",
    "hia/components.json": "c90fc158da92ac97bf57b749a66a949882e62005",
    "config/hia-migration-v1.json": "8a71d5b73355efccfb16680f8c5e6597d211e59f",
    "rust-toolchain.toml": "8770b1d875864c5356dc4abad904b69ec484817f",
}
# The previous pin is a qualified ordinary source roster, not permission to
# materialize unrelated historical blobs. The original Rust is checked by
# tree identity only here; the existing original replay reads its exact history.
CORPUS = {"rows": 71178, "tier_rows": 65536, "score_rows": 5642,
          "explicit_score_rows": 10, "cartesian_score_rows": 3584,
          "seeded_score_rows": 2048, "tier_counts": [2001, 3000, 60535]}
HEX40 = re.compile(r"[0-9a-f]{40}")
POSITIVE_DECIMAL = re.compile(r"[1-9][0-9]{0,19}")

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def push_identity(env, head, event):
    need(isinstance(head, str) and HEX40.fullmatch(head), "invalid head")
    required = {
        "GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux", "RUNNER_ARCH": "ARM64", "EXPECTED_RUNNER_ARCH": "ARM64",
        "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_EVENT_NAME": "push",
        "GITHUB_REF": BRANCH, "GITHUB_SHA": head, "GITHUB_WORKFLOW_SHA": head,
        "GITHUB_WORKFLOW_REF": REPOSITORY + "/" + WORKFLOW + "@" + BRANCH,
    }
    need(all(env.get(k) == v for k, v in required.items()), "wrong push runner identity")
    run_id, attempt = env.get("GITHUB_RUN_ID", ""), env.get("GITHUB_RUN_ATTEMPT", "")
    need(POSITIVE_DECIMAL.fullmatch(run_id) and POSITIVE_DECIMAL.fullmatch(attempt),
         "wrong run identity")
    need(isinstance(event, dict) and event.get("ref") == BRANCH and
         event.get("after") == head and isinstance(event.get("before"), str) and
         HEX40.fullmatch(event["before"]) and event["before"] != "0" * 40 and
         event["before"] != head and event.get("created") is False and
         event.get("deleted") is False and event.get("forced") is False and
         isinstance(event.get("repository"), dict) and
         event["repository"].get("full_name") == REPOSITORY and
         isinstance(event.get("head_commit"), dict) and
         event["head_commit"].get("id") == head, "wrong exact push event")
    return {"repository": REPOSITORY, "event": "push", "ref": BRANCH, "head": head,
            "before": event["before"], "run_id": run_id, "run_attempt": attempt,
            "workflow": WORKFLOW, "runner_environment": "github-hosted",
            "runner_os": "Linux", "runner_architecture": "ARM64"}

def platform_identity(system, machine, pointer_bytes):
    need((system, machine, pointer_bytes) == ("Linux", "aarch64", 8),
         "not native Linux AArch64 platform")
    return machine

def read_public_file(path, limit):
    need(not path.is_symlink() and path.is_file() and
         stat.S_ISREG(path.stat().st_mode) and path.stat().st_size <= limit,
         "invalid bounded file")
    data = path.read_bytes()
    need(len(data) <= limit, "bounded file changed")
    return data

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   timeout=20).decode("ascii").strip()

def exact_sources(root, head):
    need(git(root, "rev-parse", "HEAD") == head and
         not git(root, "status", "--porcelain=v1", "--untracked-files=no"),
         "wrong or dirty source head")
    tree = git(root, "rev-parse", "HEAD^{tree}")
    need(HEX40.fullmatch(tree) and git(root, "rev-parse", OLD + "^{tree}") == OLD_TREE,
         "historical or current tree differs")
    need(git(root, "rev-parse", head + ":" + ORIGINAL) == ORIGINAL_BLOB and
         git(root, "rev-parse", OLD + ":" + ORIGINAL) == ORIGINAL_BLOB,
         "original Rust tree identity differs")
    current = {}
    for rel in sorted(set(PINS) | {WORKFLOW, WRAPPER, TESTS}):
        p = root / rel
        need(p.is_file() and not p.is_symlink() and
             not any(x.is_symlink() for x in p.parents), "nonregular reviewed source")
        tree_blob = git(root, "rev-parse", head + ":" + rel)
        need(HEX40.fullmatch(tree_blob) and git(root, "hash-object", "--", rel) == tree_blob,
             "reviewed source differs from tree")
        need(rel not in PINS or tree_blob == PINS[rel], "original reviewed role changed")
        current[rel] = tree_blob
    return {"head": head, "tree": tree, "historical_commit": OLD,
            "historical_tree": OLD_TREE, "original_rust_blob": ORIGINAL_BLOB,
            "source_blobs": current}

def valid_artifact(info):
    return (isinstance(info, dict) and isinstance(info.get("bytes"), int) and info["bytes"] > 0
            and isinstance(info.get("sha256"), str) and
            re.fullmatch(r"[0-9a-f]{64}", info["sha256"]) is not None
            and info.get("machine") == 183 and info.get("elf_type") == 3)

def primary_report(report, head, tree, expected_output, expected_tests):
    need(isinstance(report, dict) and
         report.get("schema") == "trnm.hia.experimental.m00-market-reputation-native-replay.v1" and
         report.get("status") == "finite_m00_scalar_native_replay_pass" and
         report.get("architecture") == "aarch64" and report.get("mode") == "local",
         "underlying primary report scope differs")
    true_fields = ("native_direct_execution", "original_rust_oracle_reexecuted",
                   "original_inline_rust_tests_reexecuted")
    false_fields = ("github_hosted_native", "physical_bare_metal_asserted", "qemu_used",
                    "fresh_hia_recompile", "fresh_original_rust_recompile",
                    "selected_ordinary_consumer_qualified", "whole_m00_qualified",
                    "whole_chain_qualified", "stock_cross_target_gate_qualified")
    need(all(report.get(k) is True for k in true_fields) and
         all(report.get(k) is False for k in false_fields), "underlying scope flags differ")
    need(report.get("original_output") == expected_output, "original result identity differs")
    bind = report.get("source_binding")
    need(isinstance(bind, dict) and bind.get("head") == head and bind.get("tree") == tree and
         bind.get("original_commit") == OLD and bind.get("original_tree") == OLD_TREE,
         "underlying exact source binding differs")
    original, runs = report.get("original"), report.get("runs")
    need(isinstance(original, dict) and set(original) == {"original", "original-tests"} and
         isinstance(runs, dict) and set(runs) == {"aarch64"}, "native actual roster differs")
    need(all(valid_artifact(x) for x in (original["original"], original["original-tests"], runs["aarch64"])),
         "native artifact architecture/identity differs")
    need(original["original"].get("corpus") == CORPUS and runs["aarch64"].get("corpus") == CORPUS,
         "complete scalar corpus differs")
    test_names = original["original-tests"].get("test_names")
    need(isinstance(test_names, list) and len(test_names) == len(expected_tests) == 5 and
         set(test_names) == set(expected_tests), "complete original tests differ")
    runtime = report.get("observed_native_runtime")
    need(isinstance(runtime, dict) and isinstance(runtime.get("resolved"), dict) and
         isinstance(runtime.get("matches_previous_sysroot_bytes"), bool),
         "native runtime observation missing")
    return {"corpus": CORPUS, "original_inline_rust_tests": test_names,
            "original_output": expected_output,
            "original_artifacts": {k: {field: value[field] for field in ("bytes", "sha256", "machine", "elf_type")}
                                   for k, value in original.items()},
            "native_artifact": {field: runs["aarch64"][field] for field in ("bytes", "sha256", "machine", "elf_type")},
            "runtime_dependencies": len(runtime["resolved"]),
            "runtime_matches_previous_sysroot_bytes": runtime["matches_previous_sysroot_bytes"]}

def failure_summary(stage, error_class):
    return {"schema": SCHEMA, "status": "FAIL", "failure_stage": stage,
            "refusal_class": error_class, "archived_object_native_arm64_qualified": False,
            "original_hosted_pr_gate_qualified": False, "physical_bare_metal_asserted": False,
            "fresh_native_recompile": False, "whole_m00_qualified": False,
            "whole_chain_qualified": False, "selected_ordinary_consumer_qualified": False,
            "stock_cross_target_gate_qualified": False, "production_activation": False}

def write_summary(output, report):
    raw = json.dumps(report, sort_keys=True, indent=2).encode() + b"\n"
    need(len(raw) < 16384 and b"/data/" not in raw and b"/home/" not in raw,
         "unsafe or oversized public summary")
    with output.open("xb") as stream:
        stream.write(raw)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--head", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = a.output
    need(output.is_absolute() and output == output.resolve(strict=False) and
         root not in output.parents and output.parent.is_dir() and not output.exists() and
         not output.is_symlink() and not any(x.is_symlink() for x in output.parents),
         "fresh external summary required")
    stage = "push_metadata"
    identity = None
    try:
        event_path = Path(os.environ["GITHUB_EVENT_PATH"])
        event_raw = read_public_file(event_path, 4 << 20)
        identity = push_identity(os.environ, a.head, json.loads(event_raw))
        stage = "native_platform"
        platform_identity(platform.system(), platform.machine(), struct.calcsize("P"))
        stage = "exact_source_binding"
        before = exact_sources(root, a.head)
        # Deliberately use the supported original local mode. No mutation of
        # original hosted PR gate, helper, test, fixture, or native loader.
        import hia_m00_market_reputation_native_replay as market
        need(market.native.native_host("local", a.head) == "aarch64", "wrong native Python ELF")
        stage = "archived_object_local_replay"
        replay_output = output.parent / "underlying-local-replay"
        result = market.replay(root, a.head, "local", replay_output)
        stage = "primary_report_and_interval"
        actual = primary_report(result, a.head, before["tree"], market.OUTPUT, market.TESTS)
        report_bytes = read_public_file(replay_output / "report.json", 1 << 20)
        need(json.loads(report_bytes) == result and exact_sources(root, a.head) == before and
             read_public_file(event_path, 4 << 20) == event_raw and
             push_identity(os.environ, a.head, json.loads(event_raw)) == identity and
             market.native.native_host("local", a.head) == "aarch64",
             "actual report or source interval changed")
        summary = {"schema": SCHEMA, "status": "PASS_ARCHIVED_OBJECT_NATIVE_ARM64_LOCAL_REPLAY_ONLY",
                   "push_binding": identity, "source_binding": before,
                   "underlying_mode": "local",
                   "underlying_report_schema": result["schema"],
                   "underlying_report_sha256": hashlib.sha256(report_bytes).hexdigest(),
                   "underlying_report_bytes": len(report_bytes),
                   "actual": actual, "archived_object_native_arm64_qualified": True,
                   "original_hosted_pr_gate_qualified": False, "physical_bare_metal_asserted": False,
                   "fresh_native_recompile": False, "whole_m00_qualified": False,
                   "whole_chain_qualified": False, "selected_ordinary_consumer_qualified": False,
                   "stock_cross_target_gate_qualified": False, "production_activation": False}
        stage = "public_summary"
        write_summary(output, summary)
        print("PASS independent archived-object native ARM64 local replay: 71178 rows, 5 original tests")
        return 0
    except Exception as error:
        refusal_class = type(error).__name__
        if refusal_class not in {"ValueError", "KeyError", "OSError", "FileNotFoundError",
                                 "CalledProcessError", "TimeoutExpired", "AssertionError", "RuntimeError"}:
            refusal_class = "OtherError"
        summary = failure_summary(stage, refusal_class)
        if identity is not None:
            summary["push_binding"] = identity
        write_summary(output, summary)
        print("FAIL independent Market archived-object experiment: " + stage, file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
