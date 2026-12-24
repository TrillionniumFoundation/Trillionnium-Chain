#!/usr/bin/env python3
"""Explicit fixed-source historical workflow admission, separate from current CI.

Historical jobs retain their original commands and execute genuine historical
Git trees. Their receipts never qualify the triggering current source. The
current profile route independently retains the original native obligations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import traceback

import hia_current_profile_v42 as source

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_workflow_source_scope_v42.py"
CHECKOUT = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"
ARCHIVE_ROOT = ".github/workflow-history/exact-source-v1/"
ANCHORS = (
    "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
    "523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b",
    "f8b26a32b3767600c15be1167bf76b5dc7eb4a04",
    "c8f1837dd06584ad3b6d4924588386e6e50cc87a",
    "c7e2f81f332cc40c4294729cb1529bc71ab85b97",
    "b84fd5dd5900bd563c07e77cd8cc80a9c752bd04",
    "8eafe632e77abc78cd74b3a7b92bc56de27a3c82",
    "dca41bf0a11451e7e19f01f49708eae26124713a",
)
RELEASE_V2_SCOPE = {
    "historical_head": "c7e2f81f332cc40c4294729cb1529bc71ab85b97",
    "historical_blob": "aab6a3bd6b4383ff955a40d8f4fd9e42eadf3c31",
    "archive": ARCHIVE_ROOT + "worker-persisted-v9-release-v2-c7e2.yml",
    "historical_rust_tree": "590c080d68b458b7cfc574ed368bb7bfc271a63c",
}


def require(condition, message):
    source.require(condition, message)


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                        usedforsecurity=False).hexdigest()


def catalog(root):
    observed = json.loads(source.regular(root, source.CATALOG)[0])
    require(observed.get("schema") == "trnm.hia-current-profile-source-routing.v42"
            and observed.get("historical_execution_qualifies_current") is False
            and observed.get("current_qualification_claimed") is False
            and observed.get("workflow_scope_version") == "exact-source-v1"
            and type(observed.get("workflows")) is list and len(observed["workflows"]) == 29,
            "Complete explicit historical/current workflow scope is required")
    names = [row.get("path") for row in observed["workflows"]]
    require(len(set(names)) == len(names), "A retained workflow source scope is repeated")
    return observed


def archive(root, row):
    name = row.get("path")
    require(type(name) is str and re.fullmatch(r"\.github/workflows/[a-z0-9-]+\.yml", name)
            and row.get("archive") == ARCHIVE_ROOT + Path(name).name
            and row.get("historical_head") in ANCHORS
            and type(row.get("historical_blob")) is str
            and re.fullmatch(r"[0-9a-f]{40}", row["historical_blob"]),
            "A workflow must name an explicit reviewed genuine historical source")
    raw = source.regular(root, row["archive"])[0]
    require(blob(raw) == row["historical_blob"], "Retained historical workflow bytes changed")
    return raw


def jobs(raw):
    text = raw.decode("utf-8")
    header, separator, body = text.partition("\njobs:\n")
    require(separator and "\njobs:\n" not in body, "One exact workflow job mapping is required")
    starts = list(re.finditer(r"(?m)^  ([a-zA-Z0-9_-]+):\n", body))
    require(starts and starts[0].start() == 0, "Unaccounted workflow job mapping")
    result = {}
    for index, match in enumerate(starts):
        name = match[1]
        require(name not in result, "Repeated retained workflow job")
        result[name] = body[match.start():starts[index + 1].start() if index + 1 < len(starts) else len(body)]
    return header + "\n", result


def validate_job_env_contexts(raw):
    """Check the job env scope before a generated workflow reaches Actions.

    Runner, step and env contexts are available only after job allocation. The
    allowlist follows GitHub's jobs.<job_id>.env context table; step mappings
    and run scripts deliberately stay outside this job-level check.
    """
    allowed = {"github", "needs", "strategy", "matrix", "vars", "secrets", "inputs"}
    restricted_functions = {"always", "cancelled", "success", "failure", "hashfiles"}
    checked = 0
    for name, body in jobs(raw)[1].items():
        mappings = list(re.finditer(r"(?m)^    env:[^\n]*\n", body))
        require(len(mappings) <= 1, "Repeated job-level env mapping: " + name)
        for mapping in mappings:
            following = re.search(r"(?m)^    \S", body[mapping.end():])
            end = mapping.end() + following.start() if following else len(body)
            block = body[mapping.start():end]
            expressions = list(re.finditer(r"\$\{\{(.*?)\}\}", block, re.S))
            require(len(expressions) == block.count("${{"),
                    "Unclosed job-level env expression: " + name)
            for expression in expressions:
                # Single-quoted expression literals may contain apparent
                # context names. Doubled apostrophes escape an apostrophe.
                value = re.sub(r"'(?:[^']|'')*'", "''", expression[1])
                for token in re.finditer(r"(?<![A-Za-z0-9_-])([A-Za-z_][A-Za-z0-9_-]*)", value):
                    if value[:token.start()].rstrip().endswith("."):
                        continue
                    word = token[1].lower()
                    if value[token.end():].lstrip().startswith("("):
                        require(word not in restricted_functions,
                                "Unavailable job-level env function: " + name + ": " + token[1])
                    else:
                        require(word in allowed or word in {"true", "false", "null"},
                                "Unavailable job-level env context: " + name + ": " + token[1])
            checked += 1
    return checked


def job_scope(root, row, name, original):
    """The V2 job needs its actual original Rust tree, unlike the later Worker."""
    overrides = row.get("historical_job_scopes", {})
    require(type(overrides) is dict, "Historical per-job source scopes must be explicit")
    if row["path"] == ".github/workflows/worker-persisted-v9-qualification.yml":
        require(overrides == {"complete-release-unsigned-v2": RELEASE_V2_SCOPE},
                "Unreviewed historical per-job source selection")
    else:
        require(not overrides, "Unreviewed historical per-job source selection")
    if name not in overrides:
        return {key: row[key] for key in ("historical_head", "historical_blob", "archive")}, original
    selected = overrides[name]
    raw = source.regular(root, selected["archive"])[0]
    require(blob(raw) == selected["historical_blob"]
            and jobs(raw)[1].get(name) == jobs(original)[1].get(name),
            "The genuine V2 historical anchor changed its retained complete job")
    return dict(selected), raw


def historical_step(row, job, phase):
    name = "Admit genuine historical source scope" if phase == "before" else "Recheck historical source scope without current qualification"
    guard = "        if: always()\n" if phase == "after" else ""
    return ("      - name: " + name + "\n" + guard
        + "        working-directory: ${{ github.workspace }}\n"
        + "        run: |\n"
        + "          set -euo pipefail\n"
        + "          python3 -B routing/" + HELPER + " \\\n"
        + "            --routing-root \"$GITHUB_WORKSPACE/routing\" --trigger-head \"$ROUTING_HEAD\" \\\n"
        + "            --historical-root \"$GITHUB_WORKSPACE/chain\" --workflow " + row["path"] + " \\\n"
        + "            --job " + job + " \\\n"
        + "            --phase " + phase + " --output \"$HISTORICAL_SCOPE/historical-source-scope-" + phase + ".json\"\n")


def historical_workflow(raw, row, root=ROOT):
    """Deterministic source-scope adapter; original native job bodies remain present."""
    header, bodies = jobs(raw)
    event = re.search(r"(?ms)^on:\n.*?(?=^[A-Za-z_])", header)
    require(event is not None and "push:" in event[0], "Retained automatic source event is absent")
    header = header[:event.start()] + "on:\n  workflow_dispatch:\n" + header[event.end():]
    header = re.sub(r"(?m)^name: (.+)$", r"name: Historical source / \1", header, count=1)
    header = header.replace("  group: ", "  group: historical-", 1)
    header = ("# Explicit historical execution only. Current obligations run in the V42 routes.\n"
              "# The original bytes and their immutable historical digest are preserved separately.\n" + header)
    selected = []
    for name, body in bodies.items():
        scope, _ = job_scope(root, row, name, raw)
        body = body.replace("  " + name + ":\n", "  historical-" + name + ":\n", 1)
        needs = re.search(r"(?m)^    needs: (.+)$", body)
        if needs:
            original_needs = needs[1]
            bracketed = original_needs.startswith("[") and original_needs.endswith("]")
            names = [item.strip() for item in (original_needs[1:-1] if bracketed else original_needs).split(",")]
            require(names and all(item in bodies for item in names), "Unaccounted historical job dependency")
            rewritten = ", ".join("historical-" + item for item in names)
            if bracketed:
                rewritten = "[" + rewritten + "]"
            body = body[:needs.start(1)] + rewritten + body[needs.end(1):]
        for dependency in bodies:
            body = body.replace("needs." + dependency + ".", "needs.historical-" + dependency + ".")
            for quote in ("'", '"'):
                body = body.replace("needs[" + quote + dependency + quote + "]",
                                    "needs[" + quote + "historical-" + dependency + quote + "]")
        expected = "      EXPECTED_HEAD: ${{ github.sha }}\n"
        require(body.count(expected) == 1, "Each historical job must bind one exact source head")
        body = body.replace(expected, "      EXPECTED_HEAD: " + scope["historical_head"] + "\n"
            + "      ROUTING_HEAD: ${{ github.sha }}\n")
        runtime = ("      - name: Bind historical scope after runner allocation\n"
            + "        working-directory: ${{ github.workspace }}\n"
            + "        run: |\n"
            + "          set -euo pipefail\n"
            + "          printf 'HISTORICAL_SCOPE=%s/historical-scope-%s-%s-" + name
            + "\\n' \"$RUNNER_TEMP\" \"$GITHUB_RUN_ID\" \"$GITHUB_RUN_ATTEMPT\" >> \"$GITHUB_ENV\"\n")
        checkout = ("      - name: Checkout the triggering routing authority\n"
            + "        uses: " + CHECKOUT + "\n"
            + "        with:\n"
            + "          ref: ${{ env.ROUTING_HEAD }}\n"
            + "          path: routing\n"
            + "          fetch-depth: 1\n"
            + "          persist-credentials: false\n"
            + "          sparse-checkout-cone-mode: false\n"
            + "          sparse-checkout: |\n"
            + "            /.github/\n"
            + "            /scripts/ci/hia_current_profile_v42.py\n"
            + "            /scripts/ci/hia_current_profiles_v42.json\n"
            + "            /scripts/ci/hia_workflow_source_scope_v42.py\n")
        require(body.count("    steps:\n") == 1, "A historical job needs its original steps")
        body = body.replace("    steps:\n", "    steps:\n" + runtime + checkout, 1)
        # The V41 join job does not prepare inputs; it still checks the same
        # genuine historical source before replaying any downloaded evidence.
        prepare = re.search(r"(?m)^      - name: (?:Prepare|Join|Independently).+\n", body)
        if prepare is None:
            steps = list(re.finditer(r"(?m)^      - name: .+\n", body))
            prepare = next((step for index, step in enumerate(steps)
                            if "scripts/ci/join_generation_current_consumers_" in
                            body[step.start():steps[index + 1].start() if index + 1 < len(steps) else len(body)]), None)
        require(prepare is not None, "Historical native/replay entry is unaccounted")
        body = body[:prepare.start()] + historical_step(row, name, "before") + body[prepare.start():]
        packaging = re.search(r"(?m)^      - name: (?:Package|Archive|Retain|Upload).+\n", body)
        require(packaging is not None, "Complete retained historical artifacts are required")
        body = body[:packaging.start()] + historical_step(row, name, "after") + body[packaging.start():]
        body = re.sub(r"(?m)^(          name: )", r"\1historical-", body)
        body = re.sub(r"(?m)^(          pattern: )", r"\1historical-", body)
        matrix_suffix = "-${{ matrix.group }}" if "    strategy:\n" in body else ""
        body += ("      - name: Retain explicit historical source scope\n"
            + "        if: always()\n"
            + "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02\n"
            + "        with:\n"
            + "          name: historical-source-scope-" + name + matrix_suffix + "-${{ github.run_id }}-${{ github.run_attempt }}\n"
            + "          path: ${{ env.HISTORICAL_SCOPE }}\n"
            + "          if-no-files-found: error\n"
            + "          retention-days: 14\n")
        selected.append(body)
    rendered = (header + "jobs:\n" + "".join(selected)).encode("utf-8")
    validate_job_env_contexts(rendered)
    return rendered


def git(root, *args):
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args], cwd=root,
        env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
             "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
        stderr=subprocess.PIPE, timeout=60)


def snapshot(routing, trigger, historical, workflow, job):
    routing, historical = Path(routing).resolve(strict=True), Path(historical).resolve(strict=True)
    require(routing == ROOT and routing != historical and not routing.is_relative_to(historical)
            and not historical.is_relative_to(routing), "Historical and current routing sources must be independent")
    require(type(trigger) is str and re.fullmatch(r"[0-9a-f]{40}", trigger)
            and git(routing, "rev-parse", "HEAD").decode().strip() == trigger,
            "Routing checkout is not the actual triggering source")
    rows = [row for row in catalog(routing)["workflows"] if row["path"] == workflow]
    require(len(rows) == 1, "An explicit historical workflow scope is required")
    row = rows[0]
    original = archive(routing, row)
    require(job in jobs(original)[1], "The historical job is outside its retained workflow")
    selected, historical_workflow_raw = job_scope(routing, row, job, original)
    require(git(historical, "rev-parse", "HEAD").decode().strip() == selected["historical_head"],
            "Historical execution requires the genuine fixed Git source, not a projected current graph")
    require(git(historical, "show", selected["historical_head"] + ":" + workflow) == historical_workflow_raw
            and source.regular(historical, workflow)[0] == historical_workflow_raw,
            "Historical source workflow is not its exact original Git blob")
    if "historical_rust_tree" in selected:
        require(git(historical, "rev-parse", "HEAD:trillionnium").decode().strip() == selected["historical_rust_tree"],
                "The historical V2 job requires its actual unchanged original Rust tree")
    require(not git(historical, "status", "--porcelain", "--untracked-files=all"),
            "Historical source has local changes")
    names = tuple(dict.fromkeys((HELPER, source.HELPER, source.CATALOG, row["archive"], selected["archive"], workflow)))
    captured = {name: source.identity(source.tracked(routing, trigger, name)) for name in names}
    require(source.regular(routing, workflow)[0] == historical_workflow(original, row, routing),
            "Historical workflow changes more than its explicit fixed-source adapter")
    return {"trigger_head": trigger, "historical_head": selected["historical_head"], "job": job,
        "historical_tree": git(historical, "rev-parse", "HEAD^{tree}").decode().strip(),
        "historical_workflow_blob": selected["historical_blob"], "workflow": workflow,
        "routing_sources": captured, "python": {"path": str(Path(sys.executable).resolve(strict=True)),
            **source.identity(Path(sys.executable).resolve(strict=True).read_bytes())}}


def previous_scope(before, after):
    require(type(before) is dict and before.get("schema") == "trnm.historical-workflow-source-scope.v42"
            and before.get("status") == "PASS" and before.get("phase") == "before"
            and before.get("current_source_qualified") is False
            and before.get("historical_native_execution_claimed") is False
            and before.get("old_results_promoted") is False
            and before.get("production_activation") is False
            and type(before.get("source")) is dict
            and json.dumps(before["source"], sort_keys=True, allow_nan=False)
                == json.dumps(after, sort_keys=True, allow_nan=False),
            "Historical workflow routing or actual fixed-source interval changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--routing-root", required=True, type=Path)
    parser.add_argument("--trigger-head", required=True)
    parser.add_argument("--historical-root", required=True, type=Path)
    parser.add_argument("--workflow", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(args.routing_root.resolve())
            and not output.is_relative_to(args.historical_root.resolve()), "Fresh external scope receipt required")
    report = {"schema": "trnm.historical-workflow-source-scope.v42", "status": "FAIL",
        "phase": args.phase, "current_source_qualified": False,
        "historical_native_execution_claimed": False, "old_results_promoted": False,
        "production_activation": False}
    try:
        report["source"] = snapshot(args.routing_root, args.trigger_head, args.historical_root, args.workflow, args.job)
        if args.phase == "after":
            before_path = output.with_name("historical-source-scope-before.json")
            before = json.loads(before_path.read_bytes())
            previous_scope(before, report["source"])
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
    print(json.dumps({key: report[key] for key in ("schema", "status", "phase", "current_source_qualified")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
