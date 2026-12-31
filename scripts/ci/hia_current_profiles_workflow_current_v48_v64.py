#!/usr/bin/env python3
"""Additive current V64 coverage without changing the three retained workflows."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import traceback
import hia_current_workflow_v42 as retained
import hia_current_profiles_current_v48_v64 as profiles

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_profiles_workflow_current_v48_v64.py"
WORKFLOW = ".github/workflows/hia-current-profiles-v48-v64.yml"
SOURCE_JOB = "source-and-current-v48-v64-profiles"
CONTROL = "scripts/ci/test_hia_current_profile_retained_controls_v48_v64.py"
CURRENT_CONTROL = "scripts/ci/test_hia_current_profiles_current_v48_v64.py"
HISTORY_PATH = "v42-profile-control-source"
SCHEMA = "trnm.hia-current-workflow-source-coverage.v48-v64"
FROZEN_WORKFLOWS = {
    ".github/workflows/hia-current-profiles-v42.yml": {"bytes": 169465, "git_blob": "f24a11e64f7a24482d66321b61a2a1f96c487be3"},
    ".github/workflows/generation-current-consumers-v42.yml": {"bytes": 17574, "git_blob": "c7b1518b8dad2ab5bd23299b3aa42697576cf925"},
    ".github/workflows/generation-recovery-digests-v47.yml": {"bytes": 18181, "git_blob": "1c36ef8a3fefb321955a19c68b45fbeda74bbd29"},
}
EXTRA_RETAINED_CONTROLS = ("test_hia_exact_ci_graph_v42.py", "test_hia_release_unsigned_full_v4.py")
require = retained.require

def verify_frozen_workflows(root=ROOT):
    for name, expected in FROZEN_WORKFLOWS.items():
        raw, mode = profiles.regular(root, name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == expected["bytes"] and blob == expected["git_blob"] and stat.S_IMODE(mode) == 0o644,
                "A retained workflow changed: " + name)

def retained_controls():
    module = importlib.import_module("test_hia_current_profile_retained_controls_v48_v64")
    require(Path(module.__file__).resolve(strict=True) == ROOT / CONTROL,
            "Retained controls belong to another producer")
    return module

def native_job_roster(root=ROOT):
    catalog = retained.reviewed_catalog(root)
    result = {}
    coverage = []
    for row in catalog["workflows"]:
        for name in retained.historical.jobs(retained.historical.archive(root, row))[1]:
            profile = retained.original_profile(row, name)
            coverage.append((row["path"], name, profile))
            if profile not in ("current-consumers-v42", profiles.SEPARATE_PUBLIC_PROFILE["id"]):
                require(name not in result, "A native job was duplicated")
                result[name] = profile
    require(tuple(coverage) == retained.OBLIGATIONS and len(result) == 26
            and len(set(result.values())) == 24, "The original job denominator changed")
    return result

def native_deadlines(body):
    return re.findall(r"(?m)^    timeout-minutes: [0-9]+\n", body)

def steps(body):
    starts = list(re.finditer(r"(?m)^      - name: .+\n", body))
    return [body[m.start():starts[i+1].start() if i+1 < len(starts) else len(body)]
            for i, m in enumerate(starts)]

def checkout_path(step):
    match = re.search(r"(?m)^          path: ([^\n]+)\n", step)
    return match.group(1) if match else None

def donor_checkouts(body):
    return [step for step in steps(body) if "        uses: actions/checkout@" in step
            and checkout_path(step) != "chain"
            and not (checkout_path(step) or "").startswith(HISTORY_PATH + "/")]

def validate_checkout_placement(body):
    checked = [step for step in steps(body) if "        uses: actions/checkout@" in step]
    current = [step for step in checked if checkout_path(step) == "chain"]
    require(len(current) == 1 and "sparse-checkout" not in current[0],
            "One complete current chain checkout is required")
    specs = retained_controls().CHECKOUTS
    for step in checked:
        name = checkout_path(step)
        require(name != "chain/" + HISTORY_PATH and not (name or "").startswith("chain/" + HISTORY_PATH + "/"),
                "Historical controls cannot be placed inside the current producer")
        if (name or "").startswith(HISTORY_PATH + "/"):
            alias = name[len(HISTORY_PATH)+1:]
            require(alias in specs and "sparse-checkout" not in step
                    and "          fetch-depth: 0\n" in step
                    and "          ref: " + specs[alias]["head"] + "\n" in step,
                    "Historical source must be a complete immutable sibling checkout")
            require(body.index(current[0]) < body.index(step),
                    "Historical checkout must follow the complete current checkout")
            consumers = [i for i in (body.find(CONTROL),) if i >= 0]
            require(not consumers or body.index(step) < min(consumers),
                    "Historical source was placed after its first consumer")

def with_historical_checkouts(body, control_names):
    controls = retained_controls()
    aliases = controls.required_checkouts(control_names)
    if not aliases:
        validate_checkout_placement(body)
        return body
    blocks = []
    for alias in aliases:
        spec = controls.CHECKOUTS[alias]
        require(re.fullmatch(r"[a-z0-9-]+", alias) is not None
                and re.fullmatch(r"[0-9a-f]{40}", spec["head"]) is not None
                and re.fullmatch(r"[0-9a-f]{40}", spec["tree"]) is not None,
                "A historical checkout lacks its complete reviewed Git identity")
        blocks.append("      - name: Checkout complete retained control source " + alias + "\n"
            "        uses: " + retained.CHECKOUT + "\n"
            "        with:\n"
            "          ref: " + spec["head"] + "\n"
            "          path: " + HISTORY_PATH + "/" + alias + "\n"
            "          fetch-depth: 0\n"
            "          persist-credentials: false\n")
    producer = [step for step in steps(body) if "        uses: actions/checkout@" in step
                and checkout_path(step) == "chain"]
    require(len(producer) == 1 and body.count(producer[0]) == 1, "Current checkout is ambiguous")
    body = body.replace(producer[0], producer[0] + "".join(blocks))
    validate_checkout_placement(body)
    return body

def route_retained_controls(body):
    names = []
    for name in retained_controls().ROUTED_CONTROLS:
        old = "python3 -B scripts/ci/" + name
        count = body.count(old)
        if not count:
            continue
        require(count == 1, "An original control invocation is ambiguous: " + name)
        names.append(name)
        new = ("python3 -B " + CONTROL + " --control " + name
               + " --historical-root \"$GITHUB_WORKSPACE/" + HISTORY_PATH + "\""
               + " --output \"$EVIDENCE/retained-" + name[:-3] + "\" --")
        body = body.replace(old, new)
    return body, names

def transform_job(body, profile, row):
    old_body = body
    if profile == "generation-witness-owned-transport-v25":
        # Preserve the original fresh mkdir and every native command. Only the
        # added source guard moves inside the original block after that mkdir.
        guard = retained.current_source_step(phase="before")
        mkdir = '          mkdir -m 700 "$EVIDENCE"\n'
        require(body.count(guard) == body.count(mkdir) == 1
                and body.index(guard) < body.index(mkdir),
                "The reviewed V25 source-guard placement changed")
        commands = guard.split("        run: |\n", 1)[1]
        commands = commands.removeprefix("          set -euo pipefail\n")
        body = body.replace(guard, "")
        body = body.replace(mkdir, mkdir + commands)
    substitutions = (
        ("    needs: " + retained.SOURCE_JOB + "\n", "    needs: " + SOURCE_JOB + "\n", 1),
        ("scripts/ci/hia_exact_ci_inputs_v42.py", "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py", None),
        (row["retained_driver"], row["current_driver"], 1),
        (retained.HELPER, HELPER, 2),
        ("current-v42-", "current-v48-v64-", None),
    )
    for old, new, count in substitutions:
        found = body.count(old)
        require(found == count if count is not None else found > 0,
                "A reviewed native source substitution changed: " + old)
        body = body.replace(old, new)
    body, names = route_retained_controls(body)
    body = with_historical_checkouts(body, names)
    require(native_deadlines(body) == native_deadlines(old_body)
            and donor_checkouts(body) == donor_checkouts(old_body),
            "Original native deadline or donor checkout changed")
    require(row["current_driver"] in body and row["retained_driver"] not in body,
            "Native execution did not reach the current adapter")
    return body

def source_job():
    body = retained.source_job()
    body = body.replace("  " + retained.SOURCE_JOB + ":\n", "  " + SOURCE_JOB + ":\n", 1)
    body = body.replace(retained.HELPER, HELPER)
    body = body.replace("current-v42-", "current-v48-v64-")
    hydration = ('          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py'
        ' --hydrate-historical-git --expected-head "$EXPECTED_HEAD"'
        ' --output "$EVIDENCE/historical-git-source.json"\n')
    require(body.count(hydration) == 1, "Original historical Git materialization was lost")
    body = body.replace(hydration, hydration +
        '          python3 -B scripts/ci/hia_current_source_successor_v64.py'
        ' --hydrate-source-git --expected-head "$EXPECTED_HEAD"'
        ' --output "$EVIDENCE/current-source-successor-git.json"\n')
    body, names = route_retained_controls(body)
    require(set(names) == set(retained_controls().ROUTED_CONTROLS),
            "The concrete retained current-refusal roster changed")
    for name in retained.CONTROL_FILES:
        marker = (" --control " + name + " ") if name in names else ("python3 -B scripts/ci/" + name + " -v")
        require(body.count(marker) == 1, "An original source-control invocation was lost: " + name)
    marker = "      - name: Check the original complete repository gate on this current checkout\n"
    require(body.count(marker) == 1, "Original complete repository gate disappeared")
    controls = (
        "      - name: Check all additive current source relations and exact Release admission\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          python3 -B " + CURRENT_CONTROL + ' -v > "$EVIDENCE/additive-current-controls.stdout.raw"'
        ' 2> "$EVIDENCE/additive-current-controls.stderr.raw"\n'
        '          python3 -B scripts/ci/test_hia_release_unsigned_current_v64.py -v'
        ' > "$EVIDENCE/current-release-controls.stdout.raw" 2> "$EVIDENCE/current-release-controls.stderr.raw"\n')
    body = body.replace(marker, controls + marker)
    return with_historical_checkouts(body, names)

def current_workflow(root=ROOT):
    verify_frozen_workflows(root)
    relations = profiles.reviewed_relations(root, require_complete=True)
    old = retained.current_workflow(root)
    header, jobs = retained.historical.jobs(old)
    roster = native_job_roster(root)
    require(set(jobs) == {retained.SOURCE_JOB, *roster, "native-typed-result-v23"},
            "The complete retained 27-job workflow differs")
    header = header.replace("name: Current V48 complete retained native profiles with G47 digests\n",
        "name: Current V48 V64 additive retained native profiles\n", 1)
    header = header.replace("group: hia-current-profiles-v42-", "group: hia-current-profiles-v48-v64-", 1)
    body = source_job() + "".join(
        transform_job(jobs[name], profile, relations["profiles"][profile])
        for name, profile in roster.items())
    raw = (header + "jobs:\n" + body).encode()
    require(len(raw) < 490000, "The complete current workflow exceeds its original byte budget")
    retained.historical.validate_job_env_contexts(raw)
    return raw

def validate(root=ROOT, *, actual_git=False):
    root = Path(root).resolve(strict=True)
    verify_frozen_workflows(root)
    old = retained.validate(root, actual_git=actual_git)
    value = profiles.reviewed_relations(root, require_complete=True)
    for profile in value["profiles"]:
        profiles.source_relation(profile, root)
    require(profiles.regular(root, WORKFLOW)[0] == current_workflow(root),
            "Current workflow changed a complete original native obligation")
    retained.historical.validate_job_env_contexts(profiles.regular(root, WORKFLOW)[0])
    return {"current_native_jobs": 26, "current_native_profiles": 24,
        "original_native_jobs": 27, "separate_public_native_jobs": 1,
        "separate_public_profile": profiles.SEPARATE_PUBLIC_PROFILE,
        "separate_current_consumer_contexts": 31, "old_three_workflows_modified": False,
        "retained_coverage": old, "historical_results_qualify_current": False,
        "native_execution_performed": False, "whole_chain_qualified": False}

def source_names(root=ROOT):
    catalog = retained.reviewed_catalog(root)
    names = [HELPER, CONTROL, CURRENT_CONTROL, WORKFLOW, retained.HELPER,
             retained.historical.HELPER, profiles.previous.HELPER, profiles.previous.CATALOG,
             profiles.previous.RELATIONS, *FROZEN_WORKFLOWS, retained.CONSUMER_ARCHIVE,
             profiles.previous.ROUTING_HISTORY, *profiles.previous.ROUTING_HISTORY_FILES,
             "scripts/ci/README-hia-current-source-routing-v42.md",
             *("scripts/ci/" + n for n in (*retained.CONTROL_FILES, *EXTRA_RETAINED_CONTROLS)),
             *profiles.COMMON_SOURCES, *retained.current_inputs.SOURCE_NAMES]
    for name, spec in catalog["profiles"].items():
        if "retained_driver" in spec:
            names.extend(profiles.previous.source_files(name, root))
    for name in profiles.reviewed_relations(root, require_complete=True)["profiles"]:
        names.extend(profiles.source_files(name, root))
    for row in catalog["workflows"]:
        names.extend((row["path"], row["archive"]))
        names.extend(v["archive"] for v in row.get("historical_job_scopes", {}).values())
    return tuple(dict.fromkeys(names))

def git(root, *args):
    import subprocess
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)

def snapshot(root, head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head)
            and git(root, "rev-parse", "HEAD").decode().strip() == head,
            "Current source coverage requires the genuine triggering head")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Actual current source has local changes")
    coverage = validate(root, actual_git=True)
    names = source_names(root)
    captured = {name: profiles.tracked(root, head, name) for name in names}
    reader = profiles.compat.load_reader(root, head)
    actual = reader.source_snapshot(root, head)
    identities = {name: profiles.identity(raw) for name, raw in captured.items()}
    require(all(actual["sources"].get(name) == expected for name, expected in identities.items()),
            "A current route source escaped the actual complete producer capture")
    require(captured == {name: profiles.tracked(root, head, name) for name in names}
            and git(root, "rev-parse", "HEAD").decode().strip() == head
            and not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Current route source or Git context changed during admission")
    python = Path(sys.executable).resolve(strict=True)
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "coverage": coverage, "sources": identities, "actual_complete_capture": actual,
            "python": {"path": str(python), **profiles.identity(python.read_bytes())}}

def previous_scope(before, current):
    require(type(before) is dict and before.get("schema") == SCHEMA
            and before.get("phase") == "before" and before.get("status") == "PASS_SOURCE"
            and before.get("native_execution_performed") is False
            and before.get("historical_results_qualify_current") is False
            and before.get("whole_chain_native") is False
            and before.get("production_activation") is False
            and before.get("source") == current,
            "Missing or changed complete current source interval")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink()
            and not output.resolve().is_relative_to(ROOT),
            "Fresh external source evidence is required")
    report = {"schema": SCHEMA, "status": "FAIL", "phase": args.phase,
              "native_execution_performed": False, "historical_results_qualify_current": False,
              "current_native_profiles_qualified": False, "current_31_contexts_qualified": False,
              "whole_chain_native": False, "production_activation": False}
    try:
        report["source"] = snapshot(ROOT, args.expected_head)
        if args.phase == "after":
            before = profiles.strict_json(output.with_name("source-scope-before.json").read_bytes())
            previous_scope(before, report["source"])
        report["status"] = "PASS_SOURCE"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        require(output.parent.resolve(strict=True) == output.parent, "Linked evidence parent")
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({key: report[key] for key in ("schema", "status", "phase", "native_execution_performed")}))
    return 0 if report["status"] == "PASS_SOURCE" else 1

if __name__ == "__main__":
    raise SystemExit(main())
