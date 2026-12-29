#!/usr/bin/env python3
"""C1 -> Profile/Bench twelve-graph Cargo successor; source and metadata only.

The original eight workspace/fuzz roles remain independently executed. Four
additional crate-manifest roles preserve the actual Executor or Bench resolve
root and single default member. Retained V62/56eb records are historical evidence,
not a replay of their commands and not current native qualification.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
import json
import os
import platform
import re
import sys
import tomllib
from pathlib import Path

import hia_exact_ci_graph_v58 as core
import hia_exact_ci_graph_v62 as predecessor
import hia_exact_c1_baseline_v63 as baseline
import hia_selected_consumer_graph_v63 as selected

SCHEMA = "trnm.current-cargo-graph-observation.v63"
AUTHORITY = "config/pon/hia-current-cargo-graph-v63.json"
AUTHORITY_SHA = "29ea4c4250d9341ce691d5067c05c79775224f345a8cdf5b68452d2125774320"
GRAPHS = "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
OLD, OLD_TREE = baseline.C1, baseline.C1_TREE
DISPATCHER = baseline.DISPATCH_ORIGINAL
HISTORICAL_WORKFLOW = "hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml"
FEATURE = "hia-profile-native"
SCHEDULE = "hia-schedule-native"
EXECUTOR = "local:crates/trnm-executor@0.1.0"
EXECUTOR_MANIFEST = "trillionnium/crates/trnm-executor/Cargo.toml"
EXECUTOR_LIB = "trillionnium/crates/trnm-executor/src/lib.rs"
EXECUTOR_BUILD = "trillionnium/crates/trnm-executor/build.rs"
WORKER = "local:crates/trnm-worker-agent@0.1.0"
WORKER_FEATURE = "worker-proc-children-candidate"
WORKER_MANIFEST = "trillionnium/crates/trnm-worker-agent/Cargo.toml"
WORKER_BUILD = "trillionnium/crates/trnm-worker-agent/build.rs"
WORKER_DISPATCHER = ".github/workflows/hia-current-cargo-graph-v63-worker-source.yml"

WORKER_PROFILE_HOSTED_MODE = "hosted-worker-profile"
WORKER_PROFILE_PR = 1121  # Actual same-repository Z draft PR; base/head SHA remain event-bound.
WORKER_PROFILE_REPOSITORY = "TrillionniumFoundation/Trillionnium-Chain"
WORKER_PROFILE_REPOSITORY_ID = 1323087357
WORKER_PROFILE_BASE = "feature/chain-hia-native"
WORKER_PROFILE_HEAD = "feature/chain-hia-worker-profile-integration-6e614e15bc40"
WORKER_PROFILE_DISPATCHER = ".github/workflows/hia-current-cargo-graph-v63-worker-profile.yml"
WORKER_PROFILE_REUSABLE = ".github/workflows/hia-current-cargo-graph-v63-worker-profile-reusable.yml"
WORKER_PROFILE_REUSABLE_ORIGIN = {
    "bytes": 11296,
    "sha256": "4e2eb7e61ede26606856b1fde813a9177bbd2cedbdb6938417e01fca1f5dca27",
}


WORKER_PROFILE_NATIVE_MANUAL = ".github/workflows/hia-worker-proc-children-profile-v1.yml"
WORKER_PROFILE_NATIVE_WORKFLOW = ".github/workflows/hia-worker-proc-children-profile-pr-v1.yml"
WORKER_PROFILE_NATIVE_ORIGIN = {
    "bytes": 7469,
    "sha256": "cd4f2d7b1ff6335ad8b0f9cd48eff8f48134e62540caee01d75eaef711fe67fc",
}
WORKER_PROFILE_NATIVE_GUARD = "      - name: Bind the actual Worker Profile draft event and merge\n        run: |\n          set -euo pipefail\n          evidence=\"$RUNNER_TEMP/worker-children-profile-observations\"\n          export GIT_OPTIONAL_LOCKS=0 GIT_NO_REPLACE_OBJECTS=1 GIT_TERMINAL_PROMPT=0\n          git -c credential.helper= -c http.extraHeader= fetch --no-tags --depth=1 --filter=blob:none origin \"$GITHUB_SHA\" \\\n            > \"$evidence/event-merge-fetch.stdout.raw\" 2> \"$evidence/event-merge-fetch.stderr.raw\"\n          test \"$(git rev-parse FETCH_HEAD)\" = \"$GITHUB_SHA\"\n          python3 -I -B -S - \"$GITHUB_WORKSPACE/chain\" \"$HIA_DIAGNOSTIC_HEAD\" \"$evidence\" \\\n            > \"$evidence/hosted-domain.stdout.raw\" 2> \"$evidence/hosted-domain.stderr.raw\" <<'PY'\n          import hashlib, json, os, pathlib, re, subprocess, sys\n          root, head, evidence = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])\n          assert root.resolve(strict=True) == root and re.fullmatch(\"[0-9a-f]{40}\", head)\n          env = {key: value for key, value in os.environ.items() if not key.startswith(\"GIT_\")}\n          env.update(GIT_OPTIONAL_LOCKS=\"0\", GIT_NO_REPLACE_OBJECTS=\"1\", GIT_NO_LAZY_FETCH=\"1\",\n                     GIT_CONFIG_NOSYSTEM=\"1\", GIT_CONFIG_GLOBAL=\"/dev/null\", GIT_TERMINAL_PROMPT=\"0\")\n          def git(*args):\n              run = subprocess.run([\"git\", \"--no-replace-objects\", *args], cwd=root, env=env,\n                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, check=True)\n              return run.stdout\n          assert git(\"rev-parse\", \"--show-toplevel\").decode().strip() == str(root)\n          assert git(\"rev-parse\", \"HEAD\").decode().strip() == head\n          assert not git(\"status\", \"--porcelain=v1\", \"-z\", \"--untracked-files=all\")\n          sys.path.insert(0, str(root / \"scripts/ci\"))\n          import hia_exact_ci_graph_v63 as graph\n          assert pathlib.Path(graph.__file__).resolve(strict=True) == root / \"scripts/ci/hia_exact_ci_graph_v63.py\"\n          paths = {\".github/workflows/hia-worker-proc-children-profile-pr-v1.yml\"}\n          for module in tuple(sys.modules.values()):\n              filename = getattr(module, \"__file__\", None)\n              if filename and not (getattr(module, \"__name__\", None) == \"__main__\" and filename == \"<stdin>\"):\n                  path = pathlib.Path(filename).resolve(strict=True)\n                  if path.is_relative_to(root):\n                      assert path.suffix == \".py\"\n                      paths.add(path.relative_to(root).as_posix())\n          sources = {}\n          for name in sorted(paths):\n              path = root / name\n              assert path.resolve(strict=True) == path and path.stat().st_nlink == 1\n              body = path.read_bytes()\n              assert git(\"show\", head + \":\" + name) == body\n              sources[name] = {\"bytes\": len(body), \"sha256\": hashlib.sha256(body).hexdigest()}\n          architecture, binding = graph.hosted_binding(root, head, graph.WORKER_PROFILE_HOSTED_MODE)\n          assert architecture == \"x86_64\"\n          assert binding[\"head\"] == head and binding[\"merge\"] == os.environ[\"GITHUB_SHA\"]\n          for name, pin in sources.items():\n              body = (root / name).read_bytes()\n              assert pin == {\"bytes\": len(body), \"sha256\": hashlib.sha256(body).hexdigest()}\n          assert git(\"rev-parse\", \"HEAD\").decode().strip() == head\n          assert not git(\"status\", \"--porcelain=v1\", \"-z\", \"--untracked-files=all\")\n          result = {\"schema\": \"trnm.worker-profile-native-hosted-admission.v1\",\n                    \"status\": \"PASS\", \"binding\": binding, \"source_files\": sources,\n                    \"metadata_or_native_qualification_performed\": False}\n          raw = (json.dumps(result, sort_keys=True, indent=2) + \"\\n\").encode()\n          with (evidence / \"hosted-domain.json\").open(\"xb\") as stream:\n              stream.write(raw)\n          print(raw.decode(), end=\"\")\n          PY\n"


def worker_profile_native_workflow(original, *, number):
    """Keep the manual full gate; bind a distinct actual draft PR entrypoint."""
    need(type(original) is bytes and same(ident(original), WORKER_PROFILE_NATIVE_ORIGIN),
         "complete original manual Worker workflow differs")
    condition = worker_profile_workflow_condition(number)
    text = original.decode("utf-8")
    replacements = (
        ("name: HIA ordinary Worker child-list with Profile\n",
         "name: HIA ordinary Worker child-list Profile draft PR\n"),
        ("on:\n  workflow_dispatch:\n",
         "on:\n  pull_request:\n    types: [opened, reopened, synchronize]\n"
         "    branches: [" + WORKER_PROFILE_BASE + "]\n"),
        ("group: hia-worker-children-profile-${{ github.sha }}",
         "group: hia-worker-children-profile-pr-${{ github.event.pull_request.number }}-${{ github.event.pull_request.head.sha }}"),
        ("    if: github.repository == 'TrillionniumFoundation/Trillionnium-Chain'\n",
         "    if: " + condition + "\n"),
        ("          ref: ${{ github.sha }}\n",
         "          ref: ${{ github.event.pull_request.head.sha }}\n"),
        ("      PYTHONDONTWRITEBYTECODE: \"1\"\n",
         "      HIA_DIAGNOSTIC_HEAD: ${{ github.event.pull_request.head.sha }}\n"
         "      EXPECTED_RUNNER_ARCH: X64\n      PYTHONDONTWRITEBYTECODE: \"1\"\n"),
        ("name: ordinary-worker-children-profile-${{ github.sha }}-",
         "name: ordinary-worker-children-profile-pr-${{ env.HIA_DIAGNOSTIC_HEAD }}-"),
    )
    for old, new in replacements:
        need(text.count(old) == 1, "exact original native workflow field required")
        text = text.replace(old, new, 1)
    need(text.count('"$GITHUB_SHA"') == 5, "exact original current-head uses required")
    text = text.replace('"$GITHUB_SHA"', '"$HIA_DIAGNOSTIC_HEAD"')
    marker = "      - name: Apply current and historical explicit source modes\n"
    need(text.count(marker) == 1, "original source-mode stage required")
    return text.replace(marker, WORKER_PROFILE_NATIVE_GUARD + marker, 1).encode()


def worker_profile_domain(number):
    need(type(number) is int and 0 < number < 1 << 31 and number != 949,
         "bind the actual separate Z draft PR number before hosted qualification")
    return {"schema": "trnm.v63-worker-profile-hosted-domain.v1",
            "repository": WORKER_PROFILE_REPOSITORY,
            "repository_id": WORKER_PROFILE_REPOSITORY_ID,
            "base_ref": WORKER_PROFILE_BASE, "head_ref": WORKER_PROFILE_HEAD,
            "pull_request": number}


def worker_profile_event_identity(event, environment, head, domain, architecture):
    """Validate event data only; real runner and Git checks remain in the caller."""
    need(type(domain) is dict and type(domain.get("pull_request")) is int
         and same(domain, worker_profile_domain(domain["pull_request"])),
         "exact versioned hosted domain required")
    need(type(event) is dict and type(environment) is dict
         and type(head) is str and re.fullmatch("[0-9a-f]{40}", head) is not None,
         "typed current hosted inputs required")
    need(type(architecture) is str and architecture in ("x86_64", "aarch64"),
         "unsupported current hosted architecture")
    runner = "X64" if architecture == "x86_64" else "ARM64"
    expected_environment = {
        "GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux", "RUNNER_ARCH": runner, "EXPECTED_RUNNER_ARCH": runner,
        "GITHUB_REPOSITORY": WORKER_PROFILE_REPOSITORY,
        "GITHUB_EVENT_NAME": "pull_request", "GITHUB_BASE_REF": WORKER_PROFILE_BASE,
        "GITHUB_HEAD_REF": WORKER_PROFILE_HEAD,
        "GITHUB_REF": "refs/pull/" + str(domain["pull_request"]) + "/merge",
        "HIA_DIAGNOSTIC_HEAD": head,
    }
    need(all(type(environment.get(name)) is str and environment[name] == value
             for name, value in expected_environment.items()),
         "unexpected versioned hosted runner or ref")
    pr = event.get("pull_request")
    need(type(pr) is dict and type(event.get("number")) is int
         and type(pr.get("number")) is int
         and event["number"] == pr["number"] == domain["pull_request"]
         and event.get("action") in ("opened", "reopened", "synchronize")
         and pr.get("draft") is True and pr.get("state") == "open",
         "actual open draft PR event required")
    repository, base, source = event.get("repository"), pr.get("base"), pr.get("head")
    need(type(repository) is dict and type(base) is dict and type(source) is dict,
         "complete actual repository and PR roots required")
    for repo in (repository, base.get("repo"), source.get("repo")):
        need(type(repo) is dict and repo.get("full_name") == WORKER_PROFILE_REPOSITORY
             and type(repo.get("id")) is int and repo["id"] == WORKER_PROFILE_REPOSITORY_ID,
             "same actual repository required for both PR roots")
    need(base.get("ref") == WORKER_PROFILE_BASE and source.get("ref") == WORKER_PROFILE_HEAD
         and source.get("sha") == head, "exact Z to integration-candidate branch relation required")
    base_sha, merge_sha = base.get("sha"), pr.get("merge_commit_sha")
    need(all(type(value) is str and re.fullmatch("[0-9a-f]{40}", value) is not None
             for value in (base_sha, head, merge_sha))
         and environment.get("GITHUB_SHA") == merge_sha,
         "immutable current head/base/merge identity differs")
    return {"schema": "trnm.v63-worker-profile-hosted-binding.v1",
            "domain": copy.deepcopy(domain), "head": head, "base": base_sha, "merge": merge_sha}


def worker_profile_merge_parents(raw, binding):
    need(type(raw) is bytes and raw and len(raw) <= 16 << 20,
         "bounded actual synthetic merge object required")
    parents = [line.removeprefix(b"parent ").decode("ascii")
               for line in raw.split(b"\n\n", 1)[0].splitlines()
               if line.startswith(b"parent ")]
    need(parents == [binding["base"], binding["head"]],
         "actual versioned synthetic merge parents differ")
    return parents


def hosted_binding(root, head, mode):
    """Preserve the old local/PR949 path; admit the separate Z domain explicitly."""
    if mode != WORKER_PROFILE_HOSTED_MODE:
        need(mode in ("local", "hosted"), "unreviewed hosted binding mode")
        return core.prior.hosted_binding(root, head, mode)
    domain = worker_profile_domain(WORKER_PROFILE_PR)
    need(platform.system() == "Linux", "unsupported current metadata host")
    architecture = platform.machine()
    environment = dict(os.environ)
    need(type(environment.get("GITHUB_EVENT_PATH")) is str
         and environment["GITHUB_EVENT_PATH"], "actual hosted event path required")
    event = strict_json(read_regular(Path(environment["GITHUB_EVENT_PATH"]), 4 << 20))
    binding = worker_profile_event_identity(event, environment, head, domain, architecture)
    raw = git(root, "cat-file", "commit", binding["merge"], raw=True)
    worker_profile_merge_parents(raw, binding)
    return architecture, binding



def worker_profile_workflow_condition(number):
    """None is an explicitly disabled preview, never an admitted hosted domain."""
    if number is None:
        prefix, value = "false && ", "null"
    else:
        worker_profile_domain(number)
        prefix, value = "", str(number)
    return (prefix + "github.repository == '" + WORKER_PROFILE_REPOSITORY + "' && "
            "github.event.pull_request.number == " + value + " && "
            "github.event.pull_request.draft == true && "
            "github.event.pull_request.base.repo.full_name == github.repository && "
            "github.event.pull_request.head.repo.full_name == github.repository && "
            "github.event.pull_request.base.ref == '" + WORKER_PROFILE_BASE + "' && "
            "github.event.pull_request.head.ref == '" + WORKER_PROFILE_HEAD + "'")


def worker_profile_dispatcher(original, worker, *, number):
    patterns = dispatcher_patterns(original, worker)
    patterns |= {WORKER_PROFILE_DISPATCHER, WORKER_PROFILE_REUSABLE}
    text = original.decode("utf-8")
    old_name = "name: HIA exact current Cargo graph V63 successor"
    old_group = "group: hia-current-cargo-graph-v63-"
    need(text.count(old_name) == text.count(old_group) == 1, "original dispatcher fields differ")
    text = text.replace(old_name, "name: HIA V63 Worker Profile draft domain", 1)
    text = text.replace(old_group, "group: hia-v63-worker-profile-domain-", 1)
    need(text.count("    branches: [main]\n") == 1, "original base trigger differs")
    text = text.replace("    branches: [main]\n", "    branches: [" + WORKER_PROFILE_BASE + "]\n", 1)
    start = text.index("    paths:\n") + len("    paths:\n")
    end = text.index("permissions:\n", start)
    text = text[:start] + "".join("      - " + path + "\n" for path in sorted(patterns)) + text[end:]
    conditions = re.findall(r"(?m)^    if: (.+)$", text)
    need(len(conditions) == 1, "single original dispatcher condition required")
    text = text.replace("    if: " + conditions[0] + "\n",
                        "    if: " + worker_profile_workflow_condition(number) + "\n", 1)
    old_use = "    uses: ./.github/workflows/hia-current-cargo-graph-v63.yml\n"
    need(text.count(old_use) == 1, "original reusable workflow differs")
    return text.replace(old_use, "    uses: ./" + WORKER_PROFILE_REUSABLE + "\n", 1).encode()


def worker_profile_reusable(original, *, number):
    need(type(original) is bytes and same(ident(original), WORKER_PROFILE_REUSABLE_ORIGIN),
         "complete original reusable workflow bytes differ")
    text = original.decode("utf-8")
    text = text.replace("name: HIA exact current Cargo graph V63 twelve-role metadata\n",
                        "name: HIA V63 Worker Profile draft metadata\n", 1)
    conditions = re.findall(r"(?m)^    if: (.+)$", text)
    need(len(conditions) == 1, "single original reusable condition required")
    text = text.replace("    if: " + conditions[0] + "\n",
        "    if: " + worker_profile_workflow_condition(number)
        + " && inputs.head_sha == github.event.pull_request.head.sha\n", 1)
    old_mode = "scripts/ci/hia_exact_ci_graph_v63.py --mode hosted "
    need(text.count(old_mode) == 1, "single original hosted verification command required")
    text = text.replace(old_mode, "scripts/ci/hia_exact_ci_graph_v63.py --mode "
                        + WORKER_PROFILE_HOSTED_MODE + " ", 1)
    marker = "          run identity python3 -B -m unittest test_hia_exact_ci_graph_v42.MetadataIdentityRows -v\n"
    need(text.count(marker) == 1, "original metadata identity command required")
    text = text.replace(marker,
        "          run hosted-domain-controls python3 -B -m unittest test_hia_exact_ci_graph_v63.HostedWorkerProfileDomain -v\n"
        + "          run hosted-native-workflow-controls python3 -B -m unittest test_hia_exact_ci_graph_v63.HostedWorkerProfileNativeWorkflow -v\n"
        + marker, 1)
    text = text.replace("name: hia-v63-metadata-${{ matrix.arch }}",
                        "name: hia-v63-worker-profile-metadata-${{ matrix.arch }}", 1)
    return text.encode()


def worker_profile_dispatcher_patterns(original, worker, dispatch, reusable, original_reusable):
    worker_profile_domain(WORKER_PROFILE_PR)
    need(type(dispatch) is bytes
         and dispatch == worker_profile_dispatcher(original, worker, number=WORKER_PROFILE_PR),
         "complete current Z dispatcher differs")
    need(type(reusable) is bytes
         and reusable == worker_profile_reusable(original_reusable, number=WORKER_PROFILE_PR),
         "complete current Z reusable workflow differs")
    patterns = set(re.findall(r"(?m)^      - (.+)$", dispatch.decode().split("permissions:", 1)[0]))
    need(dispatcher_patterns(original, worker) <= patterns,
         "new PR domain dropped original source triggers")
    return patterns

FROZEN_DISPATCHER = {"bytes": 11680, "sha256": "a9859a862479ec1d58a9c185ddf7ab133914a620cf48ddfe9815505e7becf80d"}
WORKER_BASE_FEATURES = {
    "worker-clock-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/clock-candidate"
    ],
    "worker-collector-candidate": [],
    "worker-decisions-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/decisions-candidate"
    ],
    "worker-group-signal-candidate": [],
    "worker-ingress-snapshot-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/ingress-snapshot-candidate"
    ],
    "worker-journal-append-line-break-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/journal-append-line-break-candidate"
    ],
    "worker-journal-blank-record-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/journal-blank-record-candidate"
    ],
    "worker-journal-byte-extent-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/journal-byte-extent-candidate"
    ],
    "worker-journal-read-framing-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/journal-read-framing-candidate"
    ],
    "worker-journal-record-capacity-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/journal-record-capacity-candidate"
    ],
    "worker-pidfd-candidate": [],
    "worker-pipe-drain-candidate": [],
    "worker-proc-identity-candidate": [],
    "worker-shell-program-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/shell-program-candidate"
    ],
    "worker-task-lock-candidate": [
        "dep:trnm-worker-task-state-boundary",
        "trnm-worker-task-state-boundary/task-lock-candidate"
    ],
    "worker-task-state-candidate": [
        "dep:trnm-worker-task-state-boundary"
    ],
    "worker-waitid-candidate": []
}
WORKER_TRIGGER_PATHS = ('hia/platform/worker_proc_children_consumer_v1/CONTRACT.md',
 'hia/platform/worker_proc_children_consumer_v1/binding.rs',
 'hia/platform/worker_proc_children_consumer_v1/coexist.py',
 'hia/platform/worker_proc_children_consumer_v1/publish.py',
 'hia/platform/worker_proc_children_consumer_v1/qualify.py',
 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs',
 '.github/workflows/hia-current-cargo-graph-v63-worker-source.yml',
 '.github/workflows/hia-worker-proc-children-profile-v1.yml',
 'config/hia-migration-worker-children-v1.json',
 'hia/platform/worker_proc_children_profile_source_v1/README.md',
 'hia/platform/worker_proc_children_profile_source_v1/__init__.py',
 'hia/platform/worker_proc_children_profile_source_v1/arm.py',
 'hia/platform/worker_proc_children_profile_source_v1/node.py',
 'hia/platform/worker_proc_children_profile_source_v1/publish.py',
 'hia/platform/worker_proc_children_profile_source_v1/source-transition.json',
 'hia/platform/worker_proc_children_profile_source_v1/source_history.py',
 'hia/platform/worker_proc_children_profile_v1/CONTRACT.md',
 'hia/platform/worker_proc_children_profile_v1/__init__.py',
 'hia/platform/worker_proc_children_profile_v1/coexist.py',
 'hia/platform/worker_proc_children_profile_v1/qualify.py',
 'hia/tools/worker_children_migration_v1.py',
 '.github/workflows/hia-current-cargo-graph-v63-worker-profile-reusable.yml',
 '.github/workflows/hia-current-cargo-graph-v63-worker-profile.yml',
 'hia/platform/mempool_durable_node_v1/qualify_children_profile_v2.py',
 'hia/tests/test_mempool_durable_children_profile_qualification_v2.py',
 '.github/workflows/hia-worker-proc-children-profile-pr-v1.yml')
CHANGED = frozenset((EXECUTOR_MANIFEST, WORKER_MANIFEST))
TARGET_CHANGES = frozenset((EXECUTOR_LIB, EXECUTOR_BUILD, WORKER_BUILD))
TARGET_ADDITIONS = frozenset()
BUILD_TARGET = predecessor.BUILD_TARGET
LEGACY_KEYS = baseline.LEGACY_KEYS
SELECTED_KEYS = {
    "current_executor_profile_only": "executor-profile-only",
    "current_executor_native_both": "executor-native-both",
    "current_bench_profile_only": "bench-profile-only",
    "current_bench_native_both": "bench-native-both",
}
GRAPH_KEYS = LEGACY_KEYS | frozenset(SELECTED_KEYS)
METADATA_COMMAND_COUNT = 12
COMMAND_COUNT = 14
RAW_STREAM_COUNT = 28
# This external draft cannot capture or admit an unfinished integrated source set.
DRAFT_PENDING_FINAL_SCOPE = False
EXTRA_POLICY = {'.github/workflows/generation-witness-owned-transport-current-v4.yml': 'added',
 '.github/workflows/hia-bench-corrected-evidence.yml': 'changed',
 '.github/workflows/hia-checked-checkout-modes-v1.yml': 'unchanged',
 '.github/workflows/hia-current-cargo-graph-v63-worker-profile-reusable.yml': 'added',
 '.github/workflows/hia-current-cargo-graph-v63-worker-profile.yml': 'added',
 '.github/workflows/hia-executor-profile-native-v1.yml': 'added',
 '.github/workflows/hia-executor-schedule-native-v1.yml': 'unchanged',
 '.github/workflows/hia-mempool-durable-node-v1.yml': 'unchanged',
 '.github/workflows/hia-release-unsigned-current-graph-v7.yml': 'added',
 '.github/workflows/hia-worker-proc-children-profile-pr-v1.yml': 'added',
 '.github/workflows/hia-worker-proc-children-profile-v1.yml': 'added',
 '.github/workflows/hia-worker-proc-identity-v1.yml': 'unchanged',
 'config/hia-migration-additions-v2.json': 'changed',
 'config/hia-migration-worker-children-v1.json': 'added',
 'config/hia/checkout-source-modes-v1.json': 'unchanged',
 'config/pon/pq-cross-branch-corpus-v1.json': 'changed',
 'config/systemd/trnmponpublic.slice': 'unchanged',
 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md': 'changed',
 'hia/components.json': 'changed',
 'hia/platform/bench_packed_v1/CONTRACT.md': 'added',
 'hia/platform/bench_packed_v1/build.py': 'added',
 'hia/platform/bench_packed_v1/emitter.hepta': 'added',
 'hia/platform/executor_profile_arm_source_v1/README.md': 'added',
 'hia/platform/executor_profile_arm_source_v1/native_components.py': 'added',
 'hia/platform/executor_profile_arm_source_v1/publish.py': 'added',
 'hia/platform/executor_profile_native_v1/README.md': 'added',
 'hia/platform/executor_profile_native_v1/abi.h': 'added',
 'hia/platform/executor_profile_native_v1/bridge.rs': 'added',
 'hia/platform/executor_profile_native_v1/build.py': 'added',
 'hia/platform/executor_profile_native_v1/c_consumer.c': 'added',
 'hia/platform/executor_profile_native_v1/log-compat-origin.json': 'added',
 'hia/platform/executor_profile_native_v1/oracle.rs': 'added',
 'hia/platform/executor_profile_native_v1/original_oracle.py': 'added',
 'hia/platform/executor_profile_native_v1/publish.py': 'added',
 'hia/platform/executor_profile_native_v1/qualify.py': 'added',
 'hia/platform/executor_profile_native_v1/qualify_bench.py': 'added',
 'hia/platform/executor_profile_native_v1/qualify_ordinary.py': 'added',
 'hia/platform/executor_profile_native_v1/rust_consumer.rs': 'added',
 'hia/platform/executor_profile_native_v1/upstream-log-MIT.txt': 'added',
 'hia/platform/executor_profile_source_v1/README.md': 'added',
 'hia/platform/executor_profile_source_v1/__init__.py': 'added',
 'hia/platform/executor_profile_source_v1/profile-components-origin.json': 'added',
 'hia/platform/executor_profile_source_v1/profile-dispatch-origin.json': 'added',
 'hia/platform/executor_profile_source_v1/publish.py': 'added',
 'hia/platform/executor_profile_source_v1/source-transition.json': 'added',
 'hia/platform/executor_profile_source_v1/source_history.py': 'added',
 'hia/platform/executor_schedule_arm_source_v1/README.md': 'unchanged',
 'hia/platform/executor_schedule_arm_source_v1/publish.py': 'unchanged',
 'hia/platform/executor_schedule_native_v1/README.md': 'unchanged',
 'hia/platform/executor_schedule_native_v1/abi.h': 'unchanged',
 'hia/platform/executor_schedule_native_v1/build.py': 'unchanged',
 'hia/platform/executor_schedule_native_v1/c_consumer.c': 'unchanged',
 'hia/platform/executor_schedule_native_v1/publish.py': 'unchanged',
 'hia/platform/executor_schedule_native_v1/qualify.py': 'unchanged',
 'hia/platform/executor_schedule_native_v1/rust_consumer.rs': 'unchanged',
 'hia/platform/executor_schedule_source_v1/README.md': 'unchanged',
 'hia/platform/executor_schedule_source_v1/publish.py': 'unchanged',
 'hia/platform/executor_schedule_source_v1/source-transition.json': 'unchanged',
 'hia/platform/executor_schedule_source_v1/source_history.py': 'unchanged',
 'hia/platform/mempool_durable_batch_v1/batch.hepta': 'unchanged',
 'hia/platform/mempool_durable_batch_v1/consumer.rs': 'unchanged',
 'hia/platform/mempool_durable_node_v1/qualify.py': 'unchanged',
 'hia/platform/mempool_durable_node_v1/qualify_children_profile_v2.py': 'added',
 'hia/platform/mempool_durable_node_v1/test_runner.py': 'changed',
 'hia/platform/mempool_terminal_gc_v1/bridge.rs': 'unchanged',
 'hia/platform/mempool_terminal_gc_v1/decision.hepta': 'unchanged',
 'hia/platform/node_init_guard_validation_v1/qualification_test_fixtures.py': 'changed',
 'hia/platform/node_init_path_validation_v1/qualification_test_fixtures.py': 'changed',
 'hia/platform/node_init_schema_validation_v1/qualification_test_fixtures.py': 'changed',
 'hia/platform/node_integrated_source_v4/README.md': 'unchanged',
 'hia/platform/node_integrated_source_v4/publish.py': 'unchanged',
 'hia/platform/node_integrated_source_v5/README.md': 'added',
 'hia/platform/node_integrated_source_v5/publish.py': 'added',
 'hia/platform/release_unsigned_current_graph_v7/README.md': 'added',
 'hia/platform/release_unsigned_current_graph_v7/__init__.py': 'added',
 'hia/platform/release_unsigned_current_graph_v7/contract.py': 'added',
 'hia/platform/release_unsigned_current_graph_v7/current.py': 'added',
 'hia/platform/release_unsigned_current_graph_v7/source-transition.json': 'added',
 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md': 'added',
 'hia/platform/worker_proc_children_callable_v1/binding.rs': 'added',
 'hia/platform/worker_proc_children_callable_v1/static_build.py': 'added',
 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h': 'added',
 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md': 'added',
 'hia/platform/worker_proc_children_consumer_v1/binding.rs': 'added',
 'hia/platform/worker_proc_children_consumer_v1/coexist.py': 'added',
 'hia/platform/worker_proc_children_consumer_v1/publish.py': 'added',
 'hia/platform/worker_proc_children_consumer_v1/qualify.py': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/README.md': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/__init__.py': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/arm.py': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/node.py': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/publish.py': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/source-transition.json': 'added',
 'hia/platform/worker_proc_children_profile_source_v1/source_history.py': 'added',
 'hia/platform/worker_proc_children_profile_v1/CONTRACT.md': 'added',
 'hia/platform/worker_proc_children_profile_v1/__init__.py': 'added',
 'hia/platform/worker_proc_children_profile_v1/coexist.py': 'added',
 'hia/platform/worker_proc_children_profile_v1/qualify.py': 'added',
 'hia/platform/worker_proc_identity_callable_v1/CONTRACT.md': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/binding.rs': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/static_build.py': 'unchanged',
 'hia/platform/worker_proc_identity_callable_v1/worker_proc_identity.h': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/CONTRACT.md': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/publish.py': 'unchanged',
 'hia/platform/worker_proc_identity_consumer_v1/qualify.py': 'unchanged',
 'hia/qualification/bench-oracle-artifacts-20261228-8497/README.md': 'added',
 'hia/qualification/bench-oracle-artifacts-20261228-8497/original-validation-evidence.json': 'added',
 'hia/qualification/bench-oracle-artifacts-20261228-8497/resolver-18-tests.stderr.txt': 'added',
 'hia/qualification/bench-oracle-artifacts-20261228-8497/validation-evidence.json': 'added',
 'hia/qualification/bootstrap-dependency-admission-20261228-8497/README.md': 'added',
 'hia/qualification/bootstrap-dependency-admission-20261228-8497/bootstrap-30-tests.stderr.txt': 'added',
 'hia/qualification/bootstrap-dependency-admission-20261228-8497/bootstrap-optimized.stderr.txt': 'added',
 'hia/qualification/current-cargo-graph-v63/README.md': 'added',
 'hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml': 'added',
 'hia/qualification/worker-proc-children-callable-20261228-8497/README.md': 'added',
 'hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_migration.stderr': 'added',
 'hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_native_build.json': 'added',
 'hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_rust_observation.json': 'added',
 'hia/qualification/worker-proc-children-callable-20261228-8497/project-boundary.stderr.txt': 'added',
 'hia/src/bench/logarithm.hepta': 'unchanged',
 'hia/src/bench/profile.hepta': 'unchanged',
 'hia/src/bench/workload.hepta': 'unchanged',
 'hia/src/codec/json_primitives.hepta': 'unchanged',
 'hia/src/executor/profile.hepta': 'added',
 'hia/src/executor/schedule.hepta': 'unchanged',
 'hia/src/math/binary64.hepta': 'unchanged',
 'hia/src/worker_agent/audit_metadata_normalize.hepta': 'unchanged',
 'hia/src/worker_agent/proc_identity.hepta': 'unchanged',
 'hia/tests/README-node-init-fixtures-v2.md': 'added',
 'hia/tests/bench_epoch_basename_unittest_v1.py': 'added',
 'hia/tests/bench_oracle_artifacts.py': 'added',
 'hia/tests/c_worker_proc_children_callable.c': 'added',
 'hia/tests/c_worker_proc_identity_callable.c': 'unchanged',
 'hia/tests/component_partition_worker_original_v1.py': 'added',
 'hia/tests/native_support.py': 'unchanged',
 'hia/tests/node_init_fixture_transition_v2.json': 'added',
 'hia/tests/node_init_path_fixtures_original_v18.py': 'added',
 'hia/tests/node_init_qualification_fixtures_v2.py': 'added',
 'hia/tests/node_init_test_fixtures.py': 'changed',
 'hia/tests/node_init_test_fixtures_original_v15.py': 'added',
 'hia/tests/oracles/executor_original.rs': 'unchanged',
 'hia/tests/oracles/executor_original_sources.json': 'unchanged',
 'hia/tests/rust_worker_proc_children_callable.rs': 'added',
 'hia/tests/rust_worker_proc_identity.rs': 'unchanged',
 'hia/tests/rust_worker_proc_identity_callable.rs': 'unchanged',
 'hia/tests/test_bench_environment.py': 'changed',
 'hia/tests/test_bench_native.py': 'changed',
 'hia/tests/test_bench_packed_construction.py': 'added',
 'hia/tests/test_bench_profile.py': 'changed',
 'hia/tests/test_bench_profile_epoch_basename_differential.py': 'changed',
 'hia/tests/test_bench_reader_high_water.py': 'changed',
 'hia/tests/test_bench_report.py': 'changed',
 'hia/tests/test_component_partition.py': 'changed',
 'hia/tests/test_executor_profile_arm_source_publication.py': 'added',
 'hia/tests/test_executor_profile_bench_qualification.py': 'added',
 'hia/tests/test_executor_profile_native.py': 'added',
 'hia/tests/test_executor_profile_native_publication.py': 'added',
 'hia/tests/test_executor_profile_source_epoch.py': 'added',
 'hia/tests/test_executor_profile_source_publication.py': 'added',
 'hia/tests/test_executor_schedule.py': 'unchanged',
 'hia/tests/test_executor_schedule_arm_source_publication.py': 'unchanged',
 'hia/tests/test_executor_schedule_native_publication.py': 'unchanged',
 'hia/tests/test_executor_schedule_source_publication.py': 'unchanged',
 'hia/tests/test_mempool_durable_children_profile_qualification_v2.py': 'added',
 'hia/tests/test_mempool_durable_node_publication.py': 'unchanged',
 'hia/tests/test_migration_external_executor_profile_witness_paths.py': 'added',
 'hia/tests/test_migration_external_executor_schedule_witness_paths.py': 'unchanged',
 'hia/tests/test_node_init_qualification_fixtures_v2.py': 'added',
 'hia/tests/test_node_integrated_publication_v4.py': 'unchanged',
 'hia/tests/test_node_integrated_publication_v5.py': 'added',
 'hia/tests/test_worker_children_migration_v1.py': 'added',
 'hia/tests/test_worker_history_partition.py': 'added',
 'hia/tests/test_worker_proc_children_callable.py': 'added',
 'hia/tests/test_worker_proc_children_coexist.py': 'added',
 'hia/tests/test_worker_proc_children_consumer.py': 'added',
 'hia/tests/test_worker_proc_children_profile.py': 'added',
 'hia/tests/test_worker_proc_children_profile_source.py': 'added',
 'hia/tests/test_worker_proc_identity.py': 'unchanged',
 'hia/tests/test_worker_proc_identity_callable.py': 'unchanged',
 'hia/tests/test_worker_proc_identity_consumer.py': 'unchanged',
 'hia/tests/worker_history_current_to_leaf_v1.json': 'added',
 'hia/tests/worker_history_partition_v1.md': 'added',
 'hia/tests/worker_history_partition_v1.py': 'added',
 'hia/tests/worker_history_roster_v1.py': 'added',
 'hia/toolchain.lock.json': 'unchanged',
 'hia/tools/bench_corrected_evidence.py': 'changed',
 'hia/tools/bench_packed_evidence_v2.py': 'added',
 'hia/tools/check_migration.py': 'changed',
 'hia/tools/component_partition.py': 'changed',
 'hia/tools/qualify_executor_original.py': 'unchanged',
 'hia/tools/toolchain.py': 'unchanged',
 'hia/tools/worker_children_migration_v1.py': 'added',
 'rust-toolchain.toml': 'unchanged',
 'scripts/ci/README-hia-current-execution-v48.md': 'unchanged',
 'scripts/ci/checkout_source_permissions_v1.py': 'unchanged',
 'scripts/ci/hia_current_execution_scope_v48.py': 'unchanged',
 'scripts/ci/hia_exact_c1_baseline_v63.py': 'added',
 'scripts/ci/hia_exact_ci_inputs_v63.py': 'added',
 'scripts/ci/hia_exact_current_graph_v63.py': 'added',
 'scripts/ci/hia_selected_consumer_graph_v63.py': 'added',
 'scripts/ci/public_host_ci_observation.py': 'unchanged',
 'scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py': 'added',
 'scripts/ci/run_generation_witness_owned_transport_current_v4.py': 'added',
 'scripts/ci/test_bench_oracle_artifacts.py': 'added',
 'scripts/ci/test_bench_packed_evidence_v2.py': 'added',
 'scripts/ci/test_generation_witness_owned_transport_current_v4.py': 'added',
 'scripts/ci/test_hia_current_execution_scope_v48.py': 'unchanged',
 'scripts/ci/test_hia_release_unsigned_current_v7.py': 'added',
 'scripts/ci/test_hia_workflow_bootstrap.py': 'changed',
 'scripts/ci/tests/test_checkout_source_permissions_v1.py': 'unchanged',
 'scripts/ci/verify_checked_checkout_publications_v1.py': 'unchanged',
 'trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-bench/native/profile_report_combined_blog_v3_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-bench/native/profile_report_ln3_v2_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-bench/native/profile_report_structural_lf_v4_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-bench/src/profile_epoch_text_native/mod.rs': 'unchanged',
 'trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs': 'unchanged',
 'trillionnium/crates/trnm-executor/build_profile_native.rs': 'added',
 'trillionnium/crates/trnm-executor/build_schedule_native.rs': 'unchanged',
 'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex': 'added',
 'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.manifest': 'added',
 'trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.manifest': 'changed',
 'trillionnium/crates/trnm-executor/src/profile_native.rs': 'added',
 'trillionnium/crates/trnm-executor/src/schedule_native.rs': 'unchanged',
 'trillionnium/crates/trnm-executor/src/tests/hot_bucket_tests.rs': 'unchanged',
 'trillionnium/crates/trnm-mempool/durable_build.rs': 'unchanged',
 'trillionnium/crates/trnm-mempool/native/mempool_durable_batch_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest': 'changed',
 'trillionnium/crates/trnm-mempool/native/mempool_terminal_gc_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/store/mempool.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/src/store/mempool_durable_tests.rs': 'unchanged',
 'trillionnium/crates/trnm-pon-node/tests/support/current_elf_host.rs': 'unchanged',
 'trillionnium/crates/trnm-types/README.md': 'unchanged',
 'trillionnium/crates/trnm-types/build_request_status.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/error.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/hashing.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/identity.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/identity/audit.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/identity/capability.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/identity/did_validation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/normalize.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/settlement.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/mod.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/audit.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/activity_windows.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/issuance.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/renewal.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/renewal_error_paths.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/capability/revocation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/did.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/controller_mismatch.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/lifecycle_and_issue_inputs.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/missing_subject_and_unknown_token.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/renew_actor_sanitation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/revoke_actor_sanitation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/failure_paths/verify_actor_sanitation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/registry_core.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/controller.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/error_paths.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/happy_path.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/registry/verify/proof_claim_binding.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/error_paths.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/revert_reason_aliases.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/terminal_conflicts.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/lifecycle/terminal_reapply.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/route.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/interop_identity/tests/settlement/status.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/market_reputation.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/market_reputation_selected.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/relay.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/relay/auth_envelope.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/relay/records.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/relay/verifier.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/request_status/mod.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/request_status/models.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/request_status/parsing.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/request_status/selected.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/request_status/transitions.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/transcript/mod.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/transcript/normalization.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/transcript/records.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/transcript/verification.rs': 'unchanged',
 'trillionnium/crates/trnm-types/src/transfer.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_fail_closed_precedence/i3_capability_fail_closed_precedence_boundary.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_fail_closed_precedence/i3_capability_fail_closed_precedence_did.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_fail_closed_precedence/i3_capability_fail_closed_precedence_token.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_issue_renew_revoke_competition/i3_capability_issue_renew_revoke_competition_did_boundary.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_issue_renew_revoke_competition/i3_capability_issue_renew_revoke_competition_race.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_issue_renew_revoke_competition/i3_capability_issue_renew_revoke_competition_verify.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_nonexpiring_revoke_competition/i3_capability_nonexpiring_revoke_competition_boundary.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_capability_nonexpiring_revoke_competition/i3_capability_nonexpiring_revoke_competition_side_effects.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_did_revoke_cascade_same_height/i3_did_revoke_cascade_same_height_boundary.rs': 'unchanged',
 'trillionnium/crates/trnm-types/tests/i3_did_revoke_cascade_same_height/i3_did_revoke_cascade_same_height_replay.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/README.md': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/build_worker_proc_identity.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex': 'added',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest': 'added',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.hex': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/native/worker_proc_identity_selfhost.manifest': 'changed',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs': 'changed',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs': 'added',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs': 'unchanged',
 'trillionnium/crates/trnm-worker-task-state-boundary/README.md': 'unchanged'}

RUNNERS = (
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63.py",
    DISPATCHER,
    WORKER_DISPATCHER,
    WORKER_PROFILE_DISPATCHER,
    WORKER_PROFILE_REUSABLE,
    WORKER_PROFILE_NATIVE_WORKFLOW,
    ".github/workflows/hia-current-cargo-graph-v63.yml",
)

DOWNSTREAM_CHECKOUT_CONSUMERS = (
    "scripts/ci/checkout_source_permissions_v2.py",
    "config/hia/checkout-source-modes-v2.json",
    "scripts/ci/verify_checked_checkout_publications_v2.py",
    "scripts/ci/tests/test_checkout_source_permissions_v2.py",
    "scripts/ci/tests/test_verify_checked_checkout_publications_v2.py",
    ".github/workflows/hia-checked-checkout-modes-v2.yml",
)


def source_dependency_direction():
    """Keep independently verified checkout consumers after native and graph publication."""
    overlap = (set(EXTRA_POLICY) | set(RUNNERS)) & set(DOWNSTREAM_CHECKOUT_CONSUMERS)
    need(not overlap, "downstream checkout consumer entered upstream V63 source graph: "
         + repr(sorted(overlap)))


README_PATHS = core.BASE_README_PATHS
WORKFLOW_ADDED_PATHS = [
    ".github/workflows/hia-current-cargo-graph-v63.yml",
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63.py",
    "config/pon/hia-current-cargo-graph-v63.json",
    "hia/qualification/current-cargo-graph-v63/**",
    "scripts/ci/hia_exact_c1_baseline_v63.py",
    "scripts/ci/hia_selected_consumer_graph_v63.py",
    "scripts/ci/hia_exact_current_graph_v63.py",
    "scripts/ci/hia_exact_ci_inputs_v63.py",
    "scripts/ci/checkout_source_permissions_v1.py",
    "config/hia/checkout-source-modes-v1.json",
    "scripts/ci/tests/test_checkout_source_permissions_v1.py",
    "scripts/ci/verify_checked_checkout_publications_v1.py",
    ".github/workflows/hia-checked-checkout-modes-v1.yml",
    "hia/platform/executor_profile_native_v1/**",
    "hia/src/bench/**",
    "hia/platform/bench_profile_epoch_text_v1/**",
    "hia/platform/bench_profile_report_v1/**",
    ".github/workflows/generation-witness-owned-transport-current-v4.yml",
    ".github/workflows/hia-bench-corrected-evidence.yml",
    ".github/workflows/hia-executor-profile-native-v1.yml",
    ".github/workflows/hia-release-unsigned-current-graph-v7.yml",
    "config/pon/pq-cross-branch-corpus-v1.json",
    "hia/platform/bench_packed_v1/CONTRACT.md",
    "hia/platform/bench_packed_v1/build.py",
    "hia/platform/bench_packed_v1/emitter.hepta",
    "hia/platform/node_init_guard_validation_v1/qualification_test_fixtures.py",
    "hia/platform/node_init_path_validation_v1/qualification_test_fixtures.py",
    "hia/platform/node_init_schema_validation_v1/qualification_test_fixtures.py",
    "hia/platform/release_unsigned_current_graph_v7/README.md",
    "hia/platform/release_unsigned_current_graph_v7/__init__.py",
    "hia/platform/release_unsigned_current_graph_v7/contract.py",
    "hia/platform/release_unsigned_current_graph_v7/current.py",
    "hia/platform/release_unsigned_current_graph_v7/source-transition.json",
    "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_callable_v1/binding.rs",
    "hia/platform/worker_proc_children_callable_v1/static_build.py",
    "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
    "hia/qualification/bench-oracle-artifacts-20261228-8497/README.md",
    "hia/qualification/bench-oracle-artifacts-20261228-8497/original-validation-evidence.json",
    "hia/qualification/bench-oracle-artifacts-20261228-8497/resolver-18-tests.stderr.txt",
    "hia/qualification/bench-oracle-artifacts-20261228-8497/validation-evidence.json",
    "hia/qualification/bootstrap-dependency-admission-20261228-8497/README.md",
    "hia/qualification/bootstrap-dependency-admission-20261228-8497/bootstrap-30-tests.stderr.txt",
    "hia/qualification/bootstrap-dependency-admission-20261228-8497/bootstrap-optimized.stderr.txt",
    "hia/qualification/worker-proc-children-callable-20261228-8497/README.md",
    "hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_migration.stderr",
    "hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_native_build.json",
    "hia/qualification/worker-proc-children-callable-20261228-8497/proc_children_rust_observation.json",
    "hia/qualification/worker-proc-children-callable-20261228-8497/project-boundary.stderr.txt",
    "hia/tools/bench_corrected_evidence.py",
    "hia/tools/bench_packed_evidence_v2.py",
    "hia/tools/component_partition.py",
    "scripts/ci/run_current_profile_v63_release_unsigned_current_v7.py",
    "scripts/ci/run_generation_witness_owned_transport_current_v4.py",
    "scripts/ci/test_bench_oracle_artifacts.py",
    "scripts/ci/test_bench_packed_evidence_v2.py",
    "scripts/ci/test_generation_witness_owned_transport_current_v4.py",
    "scripts/ci/test_hia_release_unsigned_current_v7.py",
    "scripts/ci/test_hia_workflow_bootstrap.py",
    "trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex",
    "trillionnium/crates/trnm-bench/native/profile_report_combined_blog_v3_selfhost.hex",
    "trillionnium/crates/trnm-bench/native/profile_report_ln3_v2_selfhost.hex",
    "trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex",
    "trillionnium/crates/trnm-bench/native/profile_report_structural_lf_v4_selfhost.hex",
    "trillionnium/crates/trnm-executor/build_profile_native.rs",
    "trillionnium/crates/trnm-types/build_request_status.rs",
    "hia/platform/executor_profile_source_v1/**",
    "hia/platform/executor_profile_arm_source_v1/**",
    "hia/platform/node_integrated_source_v5/**",
    "trillionnium/crates/trnm-sqlite-io-boundary/native/**",
    "trillionnium/crates/trnm-transport/native/**",
    "trillionnium/crates/trnm-worker-agent/native/**",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/**"
]

WORKFLOW_CONES = [
    "trillionnium",
    "tests/fuzz",
    "scripts/ci",
    "config/pon",
    "config/systemd",
    "hia/qualification/current-cargo-graph-v49",
    "hia/qualification/current-cargo-graph-v50",
    "hia/qualification/current-cargo-graph-v51",
    "hia/qualification/current-cargo-graph-v52",
    "hia/qualification/current-cargo-graph-v53",
    "hia/qualification/current-cargo-graph-v54",
    "hia/qualification/current-cargo-graph-v55",
    "hia/qualification/current-cargo-graph-v56",
    "hia/qualification/current-cargo-graph-v58",
    "hia/qualification/current-cargo-graph-v60",
    "hia/qualification/current-cargo-graph-v62",
    "hia/qualification/current-cargo-graph-v57-bpro-inert-20261224",
    "hia/platform/mempool_durable_batch_v1",
    "hia/platform/mempool_terminal_gc_v1",
    "hia/platform/mempool_durable_node_v1",
    "hia/platform/worker_proc_identity_callable_v1",
    "hia/platform/worker_proc_identity_consumer_v1",
    "hia/src/codec",
    "hia/src/worker_agent",
    "hia/tests",
    "hia/tools",
    ".github/workflows",
    "hia/qualification/current-cargo-graph-v61",
    "hia/platform/executor_schedule_native_v1",
    "hia/platform/executor_schedule_source_v1",
    "hia/platform/executor_schedule_arm_source_v1",
    "hia/platform/node_integrated_source_v4",
    "hia/src/executor",
    "hia/src/math",
    "docs/development",
    "config/hia",
    "hia/qualification/current-cargo-graph-v63",
    "hia/platform/executor_profile_native_v1",
    "hia/src/bench",
    "hia/platform/bench_profile_epoch_text_v1",
    "hia/platform/bench_profile_report_v1",
    "hia/platform/bench_packed_v1",
    "hia/platform/node_init_guard_validation_v1",
    "hia/platform/node_init_path_validation_v1",
    "hia/platform/node_init_schema_validation_v1",
    "hia/platform/release_unsigned_current_graph_v7",
    "hia/platform/worker_proc_children_callable_v1",
    "hia/platform/worker_proc_children_consumer_v1",
    "hia/qualification/bench-oracle-artifacts-20261228-8497",
    "hia/qualification/bootstrap-dependency-admission-20261228-8497",
    "hia/qualification/worker-proc-children-callable-20261228-8497",
    "hia/platform/executor_profile_source_v1",
    "hia/platform/executor_profile_arm_source_v1",
    "hia/platform/node_integrated_source_v5",
    "hia/platform/worker_proc_children_profile_source_v1",
    "hia/platform/worker_proc_children_profile_v1"
]

WORKSPACE, LOCK = core.WORKSPACE, core.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = core.FUZZ_MANIFEST, core.FUZZ_LOCK
ident, blob, read_regular, git = core.ident, core.blob, core.read_regular, core.git
canonical, strict_json = baseline.canonical, baseline.strict_json
docs, summary, archive_union = core.docs, core.summary, core.archive_union


def need(condition, message):
    if not condition:
        raise ValueError("V63 graph: " + message)


def same(left, right):
    return canonical(left) == canonical(right)


def source_identity(raw):
    return ident(raw) | {"git_blob": blob(raw)}


def worker_dispatcher(original):
    """Add a versioned source dispatcher while preserving the frozen V56 bytes."""
    need(type(original) is bytes and same(ident(original), FROZEN_DISPATCHER),
         "frozen V56 dispatcher bytes differ")
    text = original.decode("utf-8")
    old_name = "name: HIA exact current Cargo graph V63 successor"
    old_group = "group: hia-current-cargo-graph-v63-"
    need(text.count(old_name) == text.count(old_group) == 1, "frozen dispatcher fields differ")
    text = text.replace(old_name, "name: HIA exact current Cargo graph V63 Worker source successor", 1)
    text = text.replace(old_group, "group: hia-current-cargo-graph-v63-worker-source-", 1)
    start = text.index("    paths:\n") + len("    paths:\n")
    end = text.index("permissions:\n", start)
    text = text[:start] + "".join("      - " + path + "\n" for path in WORKER_TRIGGER_PATHS) + text[end:]
    return text.encode("utf-8")


def dispatcher_patterns(original, worker):
    need(type(worker) is bytes and worker == worker_dispatcher(original),
         "versioned Worker source dispatcher differs")
    return set(re.findall(r"(?m)^      - (.+)$", original.decode().split("permissions:", 1)[0])) | set(
        re.findall(r"(?m)^      - (.+)$", worker.decode().split("permissions:", 1)[0]))


def manifest_transition(old, current):
    need(set(old) == set(current), "manifest document roster differs")
    need({path for path in old if old[path] != current[path]} == CHANGED,
         "only the finite Executor Profile and Worker children feature manifests may differ")
    path = EXECUTOR_MANIFEST
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need(same(before.get("features"), {SCHEDULE: []}), "C1 Executor feature declaration differs")
    expected = copy.deepcopy(before)
    expected["features"][FEATURE] = []
    need(same(expected, after), "unreviewed manifest/default/dependency transition")
    result = {path: {"old": source_identity(old[path]), "current": source_identity(current[path]),
                   "added_features": {FEATURE: []}, "default_route_changed": False,
                   "dependency_declarations_changed": False}}
    path = WORKER_MANIFEST
    before, after = tomllib.loads(old[path].decode()), tomllib.loads(current[path].decode())
    need(same(before.get("features"), WORKER_BASE_FEATURES), "C1 Worker feature declaration differs")
    expected = copy.deepcopy(before)
    expected["features"][WORKER_FEATURE] = []
    need(same(expected, after), "unreviewed Worker manifest/default/dependency transition")
    result[path] = {"old": source_identity(old[path]), "current": source_identity(current[path]),
                    "added_features": {WORKER_FEATURE: []}, "default_route_changed": False,
                    "dependency_declarations_changed": False}
    return result


def denominator(graph, family, mode):
    need(family in ("workspace", "fuzz") and mode in ("default", "all"), "unknown graph family/mode")
    row = summary(graph)
    expected = ((30, 187 if mode == "default" else 192,
                 157 if mode == "default" else 162, 480)
                if family == "workspace" else (1, 155, 142, 416))
    need((row["workspace_members"], row["packages"], row["active_registry_packages"],
          row["local_targets"]) == expected and row["nodes"] == row["packages"],
         "finite workspace/fuzz graph denominator differs")
    need(type(graph.get("version")) is int and graph["version"] == 1,
         "typed Cargo graph version differs")


def expected_current_graph(old, family, mode):
    denominator(old, family, mode)
    expected = copy.deepcopy(old)
    owners = [package for package in expected["packages"] if package["name"] == "trnm-executor"]
    if family == "fuzz":
        need(not owners, "fuzz graph must not acquire Executor")
        need(not any(p["name"] == "trnm-worker-agent" for p in expected["packages"]),
             "fuzz graph must not acquire Worker")
        return expected
    need(len(owners) == 1 and owners[0]["id"] == EXECUTOR and owners[0]["source"] is None
         and same(owners[0]["features"], {SCHEDULE: []}), "C1 Executor package features differ")
    owners[0]["features"][FEATURE] = []
    nodes = [node for node in expected["resolve"]["nodes"] if node["id"] == EXECUTOR]
    need(len(nodes) == 1 and nodes[0]["features"] == ([SCHEDULE] if mode == "all" else []),
         "C1 Executor resolved feature selection differs")
    if mode == "all":
        nodes[0]["features"] = [FEATURE, SCHEDULE]
    workers = [package for package in expected["packages"] if package["name"] == "trnm-worker-agent"]
    need(len(workers) == 1 and workers[0]["id"] == WORKER and workers[0]["source"] is None
         and same(workers[0]["features"], WORKER_BASE_FEATURES), "C1 Worker package features differ")
    workers[0]["features"][WORKER_FEATURE] = []
    worker_nodes = [node for node in expected["resolve"]["nodes"] if node["id"] == WORKER]
    need(len(worker_nodes) == 1
         and worker_nodes[0]["features"] == (sorted(WORKER_BASE_FEATURES) if mode == "all" else []),
         "C1 Worker resolved feature selection differs")
    if mode == "all":
        worker_nodes[0]["features"] = sorted((*WORKER_BASE_FEATURES, WORKER_FEATURE))
    return expected


def expected_selected_graph(current_default, role):
    need(type(role) is str and role in selected.ROLES, "unknown selected-consumer role")
    denominator(current_default, "workspace", "default")
    need(current_default["resolve"]["root"] is None
         and current_default["workspace_default_members"] == current_default["workspace_members"],
         "selected graph requires the complete current workspace default graph")
    consumer, both = selected.ROLES[role]
    expected = copy.deepcopy(current_default)
    consumer_id = "local:crates/" + consumer + "@0.1.0"
    owners = [p for p in expected["packages"] if p["id"] == consumer_id]
    need(len(owners) == 1 and owners[0]["source"] is None
         and owners[0]["manifest_path"] == "@workspace/crates/" + consumer + "/Cargo.toml",
         "actual selected consumer package differs")
    expected["resolve"]["root"] = consumer_id
    expected["workspace_default_members"] = [consumer_id]
    executors = [n for n in expected["resolve"]["nodes"] if n["id"] == EXECUTOR]
    need(len(executors) == 1 and executors[0]["features"] == [],
         "current default Executor feature selection differs")
    executors[0]["features"] = [FEATURE] + ([SCHEDULE] if both else [])
    return expected


def graph_transition(graphs):
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS, "complete twelve-graph roster differs")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            need(same(expected_current_graph(old, family, mode), current),
                 "unreviewed complete package/resolve/target/feature transition: " + key)
            denominator(current, family, mode)
            result[key] = core._row_changes(old, current)
    for key, role in SELECTED_KEYS.items():
        expected = expected_selected_graph(graphs["current_workspace_default"], role)
        need(same(expected, graphs[key]), "complete selected-consumer graph differs: " + role)
        result[key] = {
            "role": role, "consumer": selected.ROLES[role][0],
            "resolve_root": graphs[key]["resolve"]["root"],
            "workspace_default_members": graphs[key]["workspace_default_members"],
            "relative_to_current_workspace_default": core._row_changes(
                graphs["current_workspace_default"], graphs[key]),
            "normalized_graph": ident(canonical(graphs[key])),
        }
    return result


def seed_source_graphs(retained):
    # Source-reading shape only. Actual capture always executes all twelve commands.
    graphs = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            graphs["old_" + key] = copy.deepcopy(retained["current_" + key])
            graphs["current_" + key] = expected_current_graph(graphs["old_" + key], family, mode)
    for key, role in SELECTED_KEYS.items():
        graphs[key] = expected_selected_graph(graphs["current_workspace_default"], role)
    return graphs


def baseline_binding(graphs, maps, retained_doc, retained_graphs, proof):
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS, "baseline graph roster differs")
    graph_binding = baseline.validate_baseline_graphs(
        {key: graphs[key] for key in baseline.BASELINE_KEYS}, retained_graphs)
    retained = retained_doc["source_maps"]["current"]
    projected = {field: {name: maps["old"][field][name] for name in retained[field]}
                 for field in baseline.MAP_COUNTS}
    baseline.validate_retained_source_maps(projected, retained)
    for name, wanted in proof["c1_added_products"].items():
        need(same(maps["old"]["extra"].get(name), wanted),
             "C1 added product source binding differs: " + name)
    return {"commit": OLD, "tree": OLD_TREE,
            "retained_v62_authority": proof["retained_v62_products"][baseline.AUTHORITY],
            "retained_v62_source_maps": ident(canonical(projected)),
            "c1_source_evidence": ident(canonical(proof)),
            "old_graphs_equal_retained_v62_current": graph_binding,
            "historical_v62_qualifies_current": False,
            "historical_56eb_metadata_reexecuted": False}


def target_paths(graphs, period):
    need(period in ("old", "current"), "unknown target period")
    paths = sorted({target["src_path"].replace("@workspace/", "trillionnium/", 1)
                    .removeprefix("@repository/")
                    for key, graph in graphs.items() if key.startswith(period + "_")
                    for package in graph["packages"] if package["source"] is None
                    for target in package["targets"]})
    need(len(paths) == 483
         and all(path.startswith(("trillionnium/crates/", "tests/fuzz/"))
                 and ".." not in Path(path).parts for path in paths), "exact source target roster differs")
    return paths


def git_mode_for_source(mode):
    """Keep safe actual permissions while binding the execution bit Git records."""
    need(type(mode) is int and mode in (0o600, 0o644, 0o700, 0o755),
         "actual committed bytes/mode differ: unsafe source permissions")
    return "100755" if mode & 0o111 else "100644"



def _bind_records(root, commit, records):
    names = sorted(records)
    tree = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *names, raw=True).split(b"\0"):
        if row:
            metadata, path = row.split(b"\t", 1)
            tree[path.decode()] = tuple(metadata.decode().split())
    for path, record in records.items():
        if record is None:
            need(path not in tree and not (root / path).exists() and not (root / path).is_symlink(),
                 "expected absent baseline source exists: " + path)
            continue
        mode = git_mode_for_source((root / path).stat().st_mode & 0o7777)
        need(tree.get(path) == (mode, "blob", record["git_blob"]),
             "actual committed bytes/mode differ: " + path)



def supplemental_transition(maps):
    source_dependency_direction()
    need(set(maps["old"]["extra"]) == set(maps["current"]["extra"]) == set(EXTRA_POLICY),
         "supplemental source roster differs")
    result = {}
    for path, policy in EXTRA_POLICY.items():
        old, current = maps["old"]["extra"][path], maps["current"]["extra"][path]
        need(current is not None, "current imported source is missing: " + path)
        if policy == "added":
            need(old is None, "new imported source existed in baseline: " + path)
        elif policy == "changed":
            need(old is not None and current != old, "reviewed imported source did not change: " + path)
        elif policy == "unchanged":
            need(old == current, "retained supplemental source changed: " + path)
        else:
            raise ValueError("unreviewed supplemental source policy")
        result[path] = {"policy": policy, "old": old, "current": current}
    return result



def target_transition(maps):
    old, current = maps["old"]["targets"], maps["current"]["targets"]
    need(set(current) - set(old) == TARGET_ADDITIONS and not set(old) - set(current),
         "finite source target additions/removals differ")
    changed = {path: {"old": old[path], "current": current[path]}
               for path in old if old[path] != current[path]}
    need(set(changed) == TARGET_CHANGES, "unreviewed existing target source byte transition")
    added = {path: {"old": None, "current": current[path]} for path in sorted(TARGET_ADDITIONS)}
    need(all(row["current"] is not None for row in added.values()), "new custom-build source missing")
    return {"changed": changed, "added": added, "removed": []}



def source_maps(root, old_root, graphs, committed_head=None):
    source_dependency_direction()
    old, old_members = docs(old_root)
    current, current_members = docs(root)
    need(len(old_members) == len(current_members) == 30 and old_members == current_members
         and set(old) == set(current) and len(old) == 34, "workspace/fuzz document roster differs")
    manifest_transition(old, current)
    need(set(target_paths(graphs, "current")) == set(target_paths(graphs, "old")) | TARGET_ADDITIONS,
         "finite Cargo target roster differs")
    for path in TARGET_ADDITIONS:
        need(not (old_root / path).exists() and not (old_root / path).is_symlink(),
             "new target source exists in genuine baseline: " + path)
    maps = {}
    for period, base, documents in (("old", old_root, old), ("current", root, current)):
        targets = {path: source_identity(read_regular(base / path, 16 << 20))
                   for path in target_paths(graphs, period)}
        readmes = {path: source_identity(read_regular(base / path, 4 << 20)) for path in README_PATHS}
        extra = {}
        for path, policy in EXTRA_POLICY.items():
            if period == "old" and policy == "added":
                need(not (base / path).exists() and not (base / path).is_symlink(),
                     "new imported input present in baseline: " + path)
                extra[path] = None
            else:
                extra[path] = source_identity(read_regular(base / path, 16 << 20))
        maps[period] = {"documents": {path: source_identity(raw) for path, raw in sorted(documents.items())},
                        "targets": targets, "readmes": readmes, "extra": extra}
        commit = OLD if period == "old" else committed_head
        if commit is not None:
            _bind_records(base, commit, maps[period]["documents"] | targets | readmes | extra
                          | ({path: None for path in TARGET_ADDITIONS} if period == "old" else {}))
    need(maps["old"]["readmes"] == maps["current"]["readmes"], "README source bytes changed")
    target_transition(maps)
    supplemental_transition(maps)
    return old, current, maps



def historical_evidence(root, old_root, head=None):
    _, _, proof = baseline.load_c1_baseline(old_root)
    expected = dict(proof["retained_v62_products"]) | dict(proof["c1_added_products"])
    # The sole current dispatcher successor retains its genuine C1 bytes here.
    expected[HISTORICAL_WORKFLOW] = expected.pop(DISPATCHER)
    for path, record in proof["historical_evidence"].items():
        if record["source_domain"] == "genuine-v61-baseline":
            need(path == baseline.HISTORICAL_ONLY, "unknown historical-only input")
            continue
        wanted = {key: record[key] for key in ("bytes", "sha256", "git_blob")}
        need(path not in expected or same(expected[path], wanted), "conflicting retained source")
        expected[path] = wanted
    observed = {path: source_identity(read_regular(root / path, 8 << 20))
                for path in sorted(expected)}
    need(same(observed, expected), "retained V62/C1/current-and-history source changed")
    if head is not None:
        _bind_records(root, head, observed)
    return {"c1_baseline": proof, "current_preserved_sources": observed,
            "c1_historical_aliases": {HISTORICAL_WORKFLOW: DISPATCHER},
            "historical_only_domain": {"commit": baseline.HISTORY, "tree": baseline.HISTORY_TREE},
            "historical_56eb_metadata_reexecuted": False,
            "historical_v62_qualifies_current": False}


def _read_graphs(root, doc):
    compressed = read_regular(root / GRAPHS, 8 << 20)
    need(same(ident(compressed), doc["normalized_graph_archive"]), "graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    need(len(payload) <= 32 << 20 and same(ident(payload), doc["normalized_graph_payload"]),
         "graph payload differs")
    graphs = strict_json(payload)
    need(type(graphs) is dict and set(graphs) == GRAPH_KEYS and canonical(graphs) == payload,
         "complete canonical twelve-graph roster differs")
    return graphs


def authority(root, old_root):
    _source_tree_admission(root, old_root)
    raw = read_regular(root / AUTHORITY, 8 << 20)
    need(re.fullmatch("[0-9a-f]{64}", AUTHORITY_SHA) is not None
         and ident(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V63 authority")
    doc = strict_json(raw)
    need(doc["schema"] == "trnm.current-cargo-graph-authority.v63"
         and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
         and doc["historical_v62_qualifies_current"] is False
         and doc["historical_56eb_metadata_reexecuted"] is False
         and doc["native_execution_qualified"] is False,
         "historical/current qualification scope differs")
    need(same(doc["command_roles"], command_roles()), "finite command role authority differs")
    graphs = _read_graphs(root, doc)
    retained_doc, retained_graphs, proof = baseline.load_c1_baseline(old_root)
    need(same(baseline_binding(graphs, doc["source_maps"], retained_doc, retained_graphs, proof),
              doc["baseline_binding"]), "C1 baseline authority differs")
    need(same(graph_transition(graphs), doc["graph_transition"]), "graph transition authority differs")
    need(same(target_transition(doc["source_maps"]), doc["target_transition"]),
         "target transition authority differs")
    need(same(supplemental_transition(doc["source_maps"]), doc["supplemental_transition"]),
         "supplemental source transition authority differs")
    for period in ("old", "current"):
        need(set(doc["source_maps"][period]["targets"]) == set(target_paths(graphs, period))
             and set(doc["source_maps"][period]["readmes"]) == set(README_PATHS),
             "source identity roster differs")
    need(same({key: summary(graph) for key, graph in graphs.items()}, doc["graph_summaries"]),
         "complete graph summaries differ")
    need(same(historical_evidence(root, old_root), doc["historical_evidence"]),
         "historical evidence differs")
    return doc, graphs


def _source_tree_admission(root, old_root):
    need(not DRAFT_PENDING_FINAL_SCOPE, "draft has no final integrated supplemental source scope")
    need(root.is_absolute() and old_root.is_absolute()
         and root.resolve(strict=True) == root and old_root.resolve(strict=True) == old_root,
         "canonical actual source roots required")
    need(root != old_root and root not in old_root.parents and old_root not in root.parents,
         "independent source roots required")
    baseline.admit(old_root)
    need(git(root, "rev-parse", "--show-toplevel") == str(root), "actual current Git root required")
    need(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"),
         "replacement current history is not admitted")
    graft = Path(git(root, "rev-parse", "--git-path", "info/grafts"))
    need(not (graft if graft.is_absolute() else root / graft).exists(), "grafted current history")
    head = git(root, "rev-parse", "HEAD")
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "current Git head required")
    patterns = worker_profile_dispatcher_patterns(
        read_regular(root / DISPATCHER), read_regular(root / WORKER_DISPATCHER),
        read_regular(root / WORKER_PROFILE_DISPATCHER), read_regular(root / WORKER_PROFILE_REUSABLE),
        read_regular(root / RUNNERS[-1]))
    need(read_regular(root / WORKER_PROFILE_NATIVE_WORKFLOW) ==
         worker_profile_native_workflow(read_regular(root / WORKER_PROFILE_NATIVE_MANUAL), number=WORKER_PROFILE_PR),
         "complete current full native PR workflow differs")
    from fnmatch import fnmatchcase
    missing = sorted(name for name in set(EXTRA_POLICY) | CHANGED | TARGET_CHANGES | {WORKER_DISPATCHER}
                     if not any(fnmatchcase(name, pattern) for pattern in patterns))
    need(not missing, "current finite source has no exact dispatcher trigger: " + repr(missing))
    return head


def _runner_sources(root, require_runners=False):
    source_dependency_direction()
    names = set(predecessor.HISTORICAL_AUTHORITIES) - {baseline.HISTORICAL_ONLY, DISPATCHER}
    names.update(set(baseline.PINNED_V62) - {DISPATCHER})
    names.add(HISTORICAL_WORKFLOW)
    allowed = names | set(EXTRA_POLICY) | set(RUNNERS)
    # The fixed runners and full source map bind application entrypoints.
    # This closure contains graph-reader imports, independent of its caller.
    for module_name, module in tuple(sys.modules.items()):
        if module_name == "__main__":
            continue
        filename = getattr(module, "__file__", None)
        if not filename or Path(filename).suffix != ".py":
            continue
        actual = Path(filename).resolve(strict=True)
        if actual.is_relative_to(root):
            name = actual.relative_to(root).as_posix()
            need(name in allowed, "executed Python dependency outside finite source roster: " + name)
            names.add(name)
        elif Path(filename).name.startswith("hia_"):
            raise ValueError("V63 graph: imported graph dependency came from another checkout")
    need(Path(__file__).resolve() == root / RUNNERS[0], "executing V63 runner differs")
    for path in RUNNERS:
        if require_runners or (root / path).exists():
            names.add(path)
    result = {path: source_identity(read_regular(root / path, 8 << 20)) for path in sorted(names)}
    # Presence is also required by candidate controls; exact Git binding belongs
    # to verify_documents and its finite source/history/runner domains.
    return result


def verify_documents(root, old_root, head, doc):
    need(type(head) is str and re.fullmatch("[0-9a-f]{40}", head) is not None
         and _source_tree_admission(root, old_root) == head, "exact current Git head differs")
    need(not git(root, "status", "--porcelain=v1", "--untracked-files=all"), "current source is not clean")
    graphs = _read_graphs(root, doc)
    old, current, maps = source_maps(root, old_root, graphs, committed_head=head)
    need(same(maps, doc["source_maps"]), "exact C1/current source binding differs")
    need(same(manifest_transition(old, current), doc["manifest_transition"]), "manifest transition differs")
    locks = {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
             "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)}
    need(same(locks, doc["registry_transition"]), "exact registry locks differ")
    need(same(historical_evidence(root, old_root, head), doc["historical_evidence"]),
         "retained historical evidence differs")
    obsolete = core.predecessor.OLD_WORKFLOW
    need(not (root / obsolete).exists() and not git(root, "ls-tree", head, obsolete),
         "obsolete V55 current-only workflow remains active")
    runners = {path: source_identity(read_regular(root / path, 8 << 20))
               for path in (*RUNNERS, AUTHORITY, GRAPHS)}
    _bind_records(root, head, runners)
    return old, current, {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
                          "historical_commit": OLD, "historical_tree": OLD_TREE,
                          "maps": maps, "runners": runners}


def command_roles():
    roles = {}
    for period in ("old", "current"):
        for family, manifest in (("workspace", WORKSPACE), ("fuzz", FUZZ_MANIFEST)):
            for mode in ("default", "all"):
                key = period + "_" + family + "_" + mode
                roles[key] = {"period": period, "family": family, "mode": mode,
                              "manifest": manifest, "all_features": mode == "all",
                              "selected_consumer": None}
    need(set(selected.ROLES) == set(SELECTED_KEYS.values()), "selected-consumer normalizer roles differ")
    for key, role in SELECTED_KEYS.items():
        consumer, both = selected.ROLES[role]
        features = [FEATURE] + ([SCHEDULE] if both else [])
        selection = ",".join((name if consumer == "trnm-executor" else "trnm-executor/" + name)
                             for name in features)
        roles[key] = {"period": "current", "family": "selected", "role": role,
                      "manifest": "trillionnium/crates/" + consumer + "/Cargo.toml",
                      "all_features": False, "features_argument": selection,
                      "selected_consumer": consumer,
                      "resolve_root": "local:crates/" + consumer + "@0.1.0",
                      "workspace_default_members": ["local:crates/" + consumer + "@0.1.0"]}
    need(set(roles) == GRAPH_KEYS and len(roles) == METADATA_COMMAND_COUNT,
         "complete twelve command roles required")
    return roles


def command_plan(root, old_root):
    plan = {
        "cargo-version": {"argv": ["cargo", "--version"], "cwd": str(root), "timeout_seconds": 15},
        "rustc-version": {"argv": ["rustc", "-Vv"], "cwd": str(root), "timeout_seconds": 15},
    }
    for key, row in command_roles().items():
        source = old_root if row["period"] == "old" else root
        argv = ["cargo", "metadata", "--locked", "--offline", "--manifest-path",
                str(source / row["manifest"]), "--format-version", "1"]
        if row["all_features"]:
            argv.append("--all-features")
        if row["family"] == "selected":
            argv.extend(("--features", row["features_argument"]))
        plan[key] = {"argv": argv, "cwd": str(source), "timeout_seconds": 120}
    need(len(plan) == COMMAND_COUNT, "complete fourteen command plan required")
    return plan


def _actual_graphs(output, receipt, root, old_root, home):
    # Execute the original eight unchanged primitive commands, then the four new roles.
    graphs = core._actual_graphs(output, receipt, root, old_root, home)
    need(set(graphs) == LEGACY_KEYS, "original eight actual metadata observations incomplete")
    env = core._metadata_env(home)
    plan = command_plan(root, old_root)
    for key, role in SELECTED_KEYS.items():
        row = plan[key]
        raw = core._execute(output, receipt, key, row["argv"], root, env, row["timeout_seconds"])
        graphs[key] = selected.normalize_selected_consumer(
            strict_json(raw), root / "trillionnium", home, role,
            target_directory=root / "trillionnium/target")
    need(set(graphs) == GRAPH_KEYS, "twelve actual metadata observations incomplete")
    return graphs


def _readback_commands(output, receipt, root, old_root):
    plan = command_plan(root, old_root)
    rows = receipt["commands"]
    need(type(rows) is list and len(rows) == COMMAND_COUNT
         and {r["key"] for r in rows} == set(plan), "actual fourteen command outcome roster differs")
    streams = 0
    for row in rows:
        wanted = plan[row["key"]]
        need(type(row["returncode"]) is int and row["returncode"] == 0
             and row["timed_out"] is False and "launch_failure" not in row,
             "actual command did not finish successfully")
        need(same({field: row[field] for field in ("argv", "cwd", "timeout_seconds")}, wanted),
             "actual Cargo command selection differs: " + row["key"])
        for stream in ("stdout", "stderr"):
            ref = row[stream]
            expected_path = "raw/" + row["key"] + "." + stream
            need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}
                 and ref["path"] == expected_path and type(ref["bytes"]) is int,
                 "exact raw command stream reference differs")
            raw = read_regular(output / expected_path, 32 << 20)
            need(same(ident(raw), {key: ref[key] for key in ("bytes", "sha256")}),
                 "actual command stream changed")
            streams += 1
    need(streams == RAW_STREAM_COUNT, "complete twenty-eight raw streams required")
    return {"commands": COMMAND_COUNT, "metadata_commands": METADATA_COMMAND_COUNT,
            "raw_streams": streams}


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {"schema": "trnm.current-cargo-graph-capture.v63", "status": "RUNNING", "mode": mode,
               "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
               "commands": [], "command_roles": command_roles(), "command_plan": command_plan(root, old_root),
               "selected_target_directory": str(root / "trillionnium/target"),
               "native_execution_qualified": False, "fuzz_execution_qualified": False,
               "whole_chain_native": False, "production_activation": False}
    core._write_json(output / "capture.json", receipt)
    return receipt


def generate(root, old_root, home, output):
    core._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, "generate")
    try:
        receipt["input_base_head"] = _source_tree_admission(root, old_root)
        retained_doc, retained_graphs, proof = baseline.load_c1_baseline(old_root)
        evidence = historical_evidence(root, old_root)
        seed = seed_source_graphs(retained_graphs)
        old, current, before = source_maps(root, old_root, seed)
        receipt["source_before"] = before
        receipt["runner_sources_before"] = _runner_sources(root)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(output, receipt, root, home)
        archives = archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = _actual_graphs(output, receipt, root, old_root, home)
        binding = baseline_binding(graphs, before, retained_doc, retained_graphs, proof)
        transition = graph_transition(graphs)
        old_after, current_after, after = source_maps(root, old_root, graphs)
        receipt["source_after"] = after
        need((old_after, current_after) == (old, current) and same(after, before),
             "source interval changed during metadata")
        receipt["runner_sources_after"] = _runner_sources(root)
        receipt["tools_after"] = core._tool_paths()
        need(same(receipt["runner_sources_after"], receipt["runner_sources_before"])
             and same(receipt["tools_after"], receipt["tools_before"]), "runner/tool interval changed")
        receipt["registry_archives_after"] = archive_union(old, current, home)
        need(same(receipt["registry_archives_after"], archives)
             and same(historical_evidence(root, old_root), evidence)
             and same(baseline.load_c1_baseline(old_root), (retained_doc, retained_graphs, proof)),
             "C1/historical/archive interval changed")
        need(_source_tree_admission(root, old_root) == receipt["input_base_head"], "Git source interval changed")
        receipt["raw_readback"] = _readback_commands(output, receipt, root, old_root)
        payload = canonical(graphs)
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(payload)
        compressed = buffer.getvalue()
        (output / "normalized-graphs.json.gz").write_bytes(compressed)
        doc = {"schema": "trnm.current-cargo-graph-authority.v63",
               "historical_commit": OLD, "historical_tree": OLD_TREE,
               "historical_v62_qualifies_current": False,
               "historical_56eb_metadata_reexecuted": False, "native_execution_qualified": False,
               "command_roles": command_roles(),
               "source_maps": before, "historical_evidence": evidence,
               "manifest_transition": manifest_transition(old, current),
               "registry_transition": {"workspace": core.lock_transition(old[LOCK], current[LOCK], 162),
                                       "fuzz": core.lock_transition(old[FUZZ_LOCK], current[FUZZ_LOCK], 142)},
               "registry_archives": archives, "normalized_graph_archive": ident(compressed),
               "normalized_graph_payload": ident(payload),
               "graph_summaries": {key: summary(graph) for key, graph in sorted(graphs.items())},
               "baseline_binding": binding, "graph_transition": transition,
               "target_transition": target_transition(before),
               "supplemental_transition": supplemental_transition(before)}
        authority_identity = core._write_json(output / "authority.json", doc, exclusive=True)
        need(same(ident(read_regular(output / "authority.json", 8 << 20)), authority_identity)
             and read_regular(output / "normalized-graphs.json.gz", 8 << 20) == compressed,
             "generated authority readback differs")
        receipt.update(status="GENERATED_V63_TWELVE_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                       exact_committed_current_qualified=False, metadata_command_count=METADATA_COMMAND_COUNT,
                       raw_stream_count=RAW_STREAM_COUNT,
                       authority={"path": "authority.json", **authority_identity},
                       normalized_graph_archive={"path": "normalized-graphs.json.gz", **ident(compressed)})
        core._write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(output / "capture.json", receipt)
        raise


def verify(root, old_root, home, head, output, mode="local"):
    need(mode in ("local", "hosted", WORKER_PROFILE_HOSTED_MODE), "unreviewed verification mode")
    core._fresh_output(output, root, old_root)
    capture_dir = output.with_name(output.name + ".commands")
    core._fresh_output(capture_dir, root, old_root)
    arch, hosting = hosted_binding(root, head, mode)
    doc, graphs = authority(root, old_root)
    old, current, binding = verify_documents(root, old_root, head, doc)
    archives = archive_union(old, current, home)
    need(same(archives, doc["registry_archives"]), "locked registry archives differ")
    receipt = _new_capture(capture_dir, root, old_root, home, mode)
    try:
        receipt["source_before"] = binding
        receipt["runner_sources_before"] = _runner_sources(root, require_runners=True)
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(capture_dir, receipt, root, home)
        actual = _actual_graphs(capture_dir, receipt, root, old_root, home)
        need(same(actual, graphs), "actual locked twelve-graph set differs")
        targets = {}
        for key, role in command_roles().items():
            base, commit = (old_root, OLD) if role["period"] == "old" else (root, head)
            family = role["family"]
            targets[key] = (core.verify_fuzz_targets(base, base, commit, actual[key])
                            if family == "fuzz" else
                            core.v49.verify_target_bytes(base, base, commit, actual[key]))
            need(targets[key] == (416 if family == "fuzz" else 480),
                 "bound target count differs: " + key)
        after_old, after_current, after_binding = verify_documents(root, old_root, head, doc)
        need((after_old, after_current) == (old, current) and same(after_binding, binding),
             "source interval changed")
        receipt["source_after"] = after_binding
        need(same(authority(root, old_root), (doc, graphs))
             and same(archive_union(old, current, home), archives), "authority/archive interval changed")
        receipt["runner_sources_after"] = _runner_sources(root, require_runners=True)
        receipt["tools_after"] = core._tool_paths()
        need(same(receipt["runner_sources_after"], receipt["runner_sources_before"])
             and same(receipt["tools_after"], receipt["tools_before"]), "runner/tool interval changed")
        need(_source_tree_admission(root, old_root) == head
             and same(hosted_binding(root, head, mode), (arch, hosting))
             and not git(root, "status", "--porcelain=v1", "--untracked-files=all"),
             "Git/hosted interval changed")
        receipt["raw_readback"] = _readback_commands(capture_dir, receipt, root, old_root)
        receipt.update(status="PASS_EXACT_COMMITTED_V63_TWELVE_GRAPH_METADATA_CAPTURE",
                       metadata_command_count=METADATA_COMMAND_COUNT, raw_stream_count=RAW_STREAM_COUNT,
                       exact_committed_current_qualified=True)
        capture_identity = core._write_json(capture_dir / "capture.json", receipt)
        report = {"schema": SCHEMA,
                  "status": "CURRENT_V63_TWELVE_LOCKED_METADATA_GRAPHS_PASS_NOT_NATIVE_QUALIFICATION",
                  "mode": mode, "hosted_interval": hosting, "metadata_host_architecture": arch,
                  "historical_v62_qualifies_current": False,
                  "historical_56eb_metadata_reexecuted": False,
                  "native_execution_qualified": False, "physical_arm64_qualified": False,
                  "fuzz_execution_qualified": False, "sqlite_writer_qualified": False,
                  "production_activation": False, "whole_chain_native": False,
                  "source_binding": binding, "graphs": {key: summary(graph) for key, graph in actual.items()},
                  "command_roles": command_roles(), "raw_readback": receipt["raw_readback"],
                  "target_files_bound": targets, "registry_archives": archives,
                  "manifest_transition": doc["manifest_transition"], "target_transition": doc["target_transition"],
                  "supplemental_transition": doc["supplemental_transition"],
                  "baseline_binding": doc["baseline_binding"], "graph_transition": doc["graph_transition"],
                  "capture": {"path": str(capture_dir / "capture.json"), **capture_identity}}
        output.parent.mkdir(parents=True, exist_ok=True)
        core._write_json(output, report, exclusive=True)
        return report
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(capture_dir / "capture.json", receipt)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("generate", "local", "hosted", WORKER_PROFILE_HOSTED_MODE), default="local")
    args = parser.parse_args()
    root, old_root, home = (path.resolve(strict=True) for path in (args.root, args.historical_root, args.cargo_home))
    if args.mode == "generate":
        need(args.head is None, "generation cannot claim exact committed-current qualification")
        report = generate(root, old_root, home, args.output.absolute())
    else:
        need(args.head is not None, "exact current head required")
        report = verify(root, old_root, home, args.head, args.output.absolute(), args.mode)
    print(report["status"])


if __name__ == "__main__":
    main()
