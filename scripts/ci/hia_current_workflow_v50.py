#!/usr/bin/env python3
"""Source-only V50 coverage for five separate Worker V14 / unsigned Release V8 jobs.

The retained V49 workflow and tests remain byte-for-byte unchanged. This gate
does not execute or claim the old complete source gate, any native job, any
historical result or the rest of the chain's workflows.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import traceback

if __package__:
    from . import hia_current_profile_v50 as source
    from . import hia_workflow_source_scope_v42 as historical
else:
    import hia_current_profile_v50 as source
    import hia_workflow_source_scope_v42 as historical

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = source.WORKFLOW
SOURCE_JOB = "source-and-archive-current-v50"
SCHEMA = "trnm.hia-current-workflow-source-coverage.v50"
CONTROL_FILES = (
    "test_hia_current_profiles_v50.py",
    "test_worker_current_graph_v14.py",
    "test_hia_release_unsigned_current_v8.py",
)


def reviewed_catalog(root=ROOT):
    return source.catalogue(root)


def replace_exact(text, old, new, count):
    source.require(type(count) is int and count > 0 and text.count(old) == count,
                   "A retained job no longer has the exact reviewed source entry")
    return text.replace(old, new)


def current_job(name, body, catalog):
    row = source.JOB_PROFILES[name]
    profile = source.PROFILE_SPECS[row["profile"]]
    body = replace_exact(body, "  " + row["retained_job"] + ":\n", "  " + name + ":\n", 1)
    body = replace_exact(body, "    needs: source-and-archive-current-v42\n",
                         "    needs: " + SOURCE_JOB + "\n", 1)
    body = replace_exact(body, profile["retained_driver"], profile["current_driver"], 1)
    body = replace_exact(body, "scripts/ci/hia_current_workflow_v42.py",
                         source.WORKFLOW_HELPER, 2)
    body = replace_exact(body, "          name: current-v42-", "          name: current-v50-", 1)
    source.require(body.count("--phase before") == body.count("--phase after") == 1
                   and "    timeout-minutes: 240\n" in body
                   and "scripts/ci/hia_exact_ci_inputs_v49.py prepare" in body
                   and "scripts/ci/hia_exact_ci_inputs_v49.py archive" in body
                   and "ref: d7624f818394c5d365f5d610dbd125396aa3cf7d\n" in body
                   and "ref: f33d8da316de8fdf27b504371f1a5310997ff548\n" in body,
                   "A V50 job lost its actual preparation, interval, source or archive obligation")
    if row["retained_job"] == "current-release-unsigned-current-graph-v5":
        source.require("ref: 61e9e73113653c23fc53e6dba5e8bd68a1a08577\n" in body
                       and "path: unsigned-v4-controls\n" in body,
                       "The distinct V5 job must retain its independent V4 source-control producer")
    return body


def source_job():
    controls = "".join(
        '          python3 -B scripts/ci/' + name + ' -v > "$EVIDENCE/' + name[:-3]
        + '.stdout.raw" 2> "$EVIDENCE/' + name[:-3] + '.stderr.raw"\n'
        for name in CONTROL_FILES)
    return (
        "  " + SOURCE_JOB + ":\n"
        "    if: github.repository == 'TrillionniumFoundation/Trillionnium-Chain' && github.ref == 'refs/heads/feature/chain-hia-native'\n"
        "    runs-on: ubuntu-24.04\n"
        "    timeout-minutes: 30\n"
        "    defaults:\n"
        "      run:\n"
        "        shell: bash\n"
        "        working-directory: chain\n"
        "    env:\n"
        "      EXPECTED_HEAD: ${{ github.sha }}\n"
        '      PYTHONDONTWRITEBYTECODE: "1"\n'
        "    steps:\n"
        "      - name: Bind a fresh V50 source-only evidence directory\n"
        "        working-directory: ${{ github.workspace }}\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        '          printf \'EVIDENCE=%s/current-v50-source-%s-%s\\n\' "$RUNNER_TEMP" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" >> "$GITHUB_ENV"\n'
        "      - name: Checkout exact source and retained historical Git objects\n"
        "        uses: " + historical.CHECKOUT + "\n"
        "        with:\n"
        "          ref: ${{ env.EXPECTED_HEAD }}\n"
        "          path: chain\n"
        "          fetch-depth: 0\n"
        "          persist-credentials: false\n"
        "      - name: Check only the three V50 source profiles and ordinary controls\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        '          mkdir -m 700 "$EVIDENCE"\n'
        "          bash scripts/project-preflight.sh --audit\n"
        "          python3 -B " + source.WORKFLOW_HELPER
        + ' --expected-head "$EXPECTED_HEAD" --phase before --output "$EVIDENCE/source-scope-before.json"\n'
        + controls
        + "      - name: Recheck only the V50 source interval on every outcome\n"
        "        if: always()\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          python3 -B " + source.WORKFLOW_HELPER
        + ' --expected-head "$EXPECTED_HEAD" --phase after --output "$EVIDENCE/source-scope-after.json"\n'
        + "      - name: Retain source controls with no native qualification claim\n"
        "        if: always()\n"
        "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
        "        with:\n"
        "          name: current-v50-source-${{ env.EXPECTED_HEAD }}-${{ github.run_id }}-${{ github.run_attempt }}\n"
        "          path: ${{ env.EVIDENCE }}\n"
        "          if-no-files-found: error\n"
        "          retention-days: 14\n")


def current_workflow(root=ROOT):
    catalog = reviewed_catalog(root)
    baseline = source.regular(root, source.BASE_WORKFLOW)[0]
    source.require(source.identity(baseline) == source.BASE_WORKFLOW_IDENTITY,
                   "V50 jobs require the complete unchanged published V49 workflow")
    original_jobs = historical.jobs(baseline)[1]
    bodies = [current_job(name, original_jobs[row["retained_job"]], catalog)
              for name, row in source.JOB_PROFILES.items()]
    header = (
        "name: Independent V50 Worker V14 and unsigned Release V8 profiles\n"
        "# Exactly three profiles and five separate native jobs; V49 is retained unchanged.\n"
        "# Source PASS does not execute the old complete source gate or qualify native work.\n"
        "on:\n"
        "  workflow_dispatch:\n"
        "  push:\n"
        "    branches: [feature/chain-hia-native]\n"
        "permissions:\n"
        "  contents: read\n"
        "concurrency:\n"
        "  group: hia-current-profiles-v50-${{ github.sha }}\n"
        "  cancel-in-progress: false\n"
        "jobs:\n")
    result = (header + source_job() + "".join(bodies)).encode()
    historical.validate_job_env_contexts(result)
    return result


def validate(root=ROOT):
    expected = current_workflow(root)
    actual = source.regular(root, WORKFLOW)[0]
    source.require(actual == expected, "The actual V50 workflow differs from its five declared job transformations")
    _, jobs = historical.jobs(actual)
    source.require(set(jobs) == {SOURCE_JOB, *source.JOB_PROFILES},
                   "The actual V50 workflow omitted or merged a separate obligation")
    for profile in source.PROFILE_SPECS:
        source.source_relation(profile, root)
    return {"profiles": list(source.PROFILE_SPECS), "jobs": list(source.JOB_PROFILES),
            "workflow": source.identity(actual), "retained_workflow": source.BASE_WORKFLOW_IDENTITY,
            "native_execution_performed": False, "retained_native_execution_performed": False,
            "original_complete_source_gate_executed": False}


def snapshot(root, expected_head):
    before = {profile: source.capture_sources(profile, root, expected_head)
              for profile in source.PROFILE_SPECS}
    coverage = validate(root)
    after = {profile: source.capture_sources(profile, root, expected_head)
             for profile in source.PROFILE_SPECS}
    source.require(before == after, "The V50 source interval changed while checking five job routes")
    return {"sources": before, "coverage": coverage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    source.require(not output.is_relative_to(ROOT) and not output.exists(),
                   "V50 source evidence needs a fresh path outside the producer checkout")
    report = {"schema": SCHEMA, "status": "FAIL", "phase": args.phase,
              "expected_head": args.expected_head, "native_execution_performed": False,
              "retained_native_execution_performed": False,
              "original_complete_source_gate_executed": False,
              "historical_qualification_transferred": False, "production_activation": False}
    try:
        report.update(snapshot(ROOT, args.expected_head))
        if args.phase == "after":
            previous = json.loads(output.with_name("source-scope-before.json").read_bytes())
            source.require(previous.get("schema") == SCHEMA and previous.get("phase") == "before"
                           and previous.get("status") == "PASS"
                           and previous.get("expected_head") == args.expected_head
                           and previous.get("sources") == report["sources"]
                           and previous.get("coverage") == report["coverage"]
                           and previous.get("native_execution_performed") is False,
                           "The actual V50 before/after source receipts do not close")
        report["status"] = "PASS"
    except Exception as error:
        report.update(failure=repr(error), traceback=traceback.format_exc())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in (
        "schema", "status", "phase", "native_execution_performed",
        "retained_native_execution_performed", "original_complete_source_gate_executed")}))
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
