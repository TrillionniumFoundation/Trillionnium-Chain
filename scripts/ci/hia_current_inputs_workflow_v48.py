#!/usr/bin/env python3
"""Finite reversible current-input reroute for the original five V48 groups.

All original source/job/archive arguments, deadlines, contexts and join steps
are preserved. Only the input-reader namespace and exact retained Cargo proof
checkout paths differ. This source control performs no native qualification.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_inputs_workflow_v48.py"
WORKFLOW = ".github/workflows/generation-current-consumers-v42.yml"
DIGEST_WORKFLOW = ".github/workflows/generation-recovery-digests-v47.yml"
PREVIOUS_READER = "scripts/ci/hia_exact_ci_inputs_v42.py"
CURRENT_READER = "scripts/ci/hia_exact_ci_inputs_current_v48.py"
PREVIOUS_LABEL = "Prepare explicit V42 inputs and exact compiler fixed point"
CURRENT_LABEL = "Prepare current V48 inputs and exact compiler fixed point"
HISTORICAL_HEAD = "fab5b33ef9aebc5e76d6753523a9bc1364f1d282"
HISTORICAL_TREE = "285e2b15b4a57ae216a5f484bafd01d870650796"
SPARSE_ANCHOR = "            /hia/qualification/compiler-cold-full.json.xz\n"
ORIGINAL_WORKFLOW = {'bytes': 11423, 'sha256': 'ece85f6542f0756a081ca8093eb2d2bb219c356e569bb44a12e7687063427f19'}
RETAINED_GRAPH_INPUTS = ('hia/qualification/current-cargo-graph-v49/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v50/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v50/observation.json',
 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v51/observation.json',
 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v52/observation.json',
 'hia/qualification/current-cargo-graph-v53/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v53/observation.json',
 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v54/observation.json',
 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v55/observation.json',
 'hia/qualification/current-cargo-graph-v56/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v56/observation.json',
 'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json',
 'hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v60/README.md',
 'hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v61/README.md',
 'hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz')
SOURCE_NAMES = ('.github/workflow-history/current-cargo-v62/scripts/ci/hia_current_execution_scope_v48.py',
 '.github/workflow-history/current-cargo-v62/scripts/ci/join_generation_current_consumers_v48.py',
 '.github/workflows/hia-current-cargo-graph-v56.yml',
 '.github/workflows/hia-current-cargo-graph-v58.yml',
 '.github/workflows/hia-current-cargo-graph-v60.yml',
 '.github/workflows/hia-current-cargo-graph-v61.yml',
 '.github/workflows/hia-current-cargo-graph-v62.yml',
 'config/pon/hia-current-cargo-graph-v49.json',
 'config/pon/hia-current-cargo-graph-v50.json',
 'config/pon/hia-current-cargo-graph-v51.json',
 'config/pon/hia-current-cargo-graph-v52.json',
 'config/pon/hia-current-cargo-graph-v53.json',
 'config/pon/hia-current-cargo-graph-v54.json',
 'config/pon/hia-current-cargo-graph-v55.json',
 'config/pon/hia-current-cargo-graph-v56.json',
 'config/pon/hia-current-cargo-graph-v58.json',
 'config/pon/hia-current-cargo-graph-v60.json',
 'config/pon/hia-current-cargo-graph-v61.json',
 'config/pon/hia-current-cargo-graph-v62.json',
 'hia/qualification/current-cargo-graph-v49/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v50/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v50/observation.json',
 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v51/observation.json',
 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v52/observation.json',
 'hia/qualification/current-cargo-graph-v53/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v53/observation.json',
 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v54/observation.json',
 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v55/observation.json',
 'hia/qualification/current-cargo-graph-v56/historical-workflow.yml',
 'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v56/observation.json',
 'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json',
 'hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v60/README.md',
 'hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v61/README.md',
 'hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz',
 'hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml',
 'hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz',
 'scripts/ci/hia_current_cargo_graph_v48.py',
 'scripts/ci/hia_current_execution_scope_current_v48.py',
 'scripts/ci/hia_current_execution_scope_v48.json',
 'scripts/ci/hia_current_graph_compat_current_v48.py',
 'scripts/ci/hia_current_inputs_workflow_v48.py',
 'scripts/ci/hia_current_v61_history_v1.py',
 'scripts/ci/hia_exact_ci_graph_v42.py',
 'scripts/ci/hia_exact_ci_graph_v49.py',
 'scripts/ci/hia_exact_ci_graph_v50.py',
 'scripts/ci/hia_exact_ci_graph_v51.py',
 'scripts/ci/hia_exact_ci_graph_v52.py',
 'scripts/ci/hia_exact_ci_graph_v53.py',
 'scripts/ci/hia_exact_ci_graph_v54.py',
 'scripts/ci/hia_exact_ci_graph_v55.py',
 'scripts/ci/hia_exact_ci_graph_v56.py',
 'scripts/ci/hia_exact_ci_graph_v58.py',
 'scripts/ci/hia_exact_ci_graph_v60.py',
 'scripts/ci/hia_exact_ci_graph_v61.py',
 'scripts/ci/hia_exact_ci_graph_v62.py',
 'scripts/ci/hia_exact_ci_inputs_current_v48.py',
 'scripts/ci/hia_exact_ci_inputs_v42.py',
 'scripts/ci/test_hia_current_cargo_graph_v48.py',
 'scripts/ci/test_hia_current_execution_scope_current_v48.py',
 'scripts/ci/test_hia_current_v61_history_v1.py',
 'scripts/ci/test_hia_exact_ci_graph_v42.py',
 'scripts/ci/test_hia_exact_ci_graph_v49.py',
 'scripts/ci/test_hia_exact_ci_graph_v50.py',
 'scripts/ci/test_hia_exact_ci_graph_v51.py',
 'scripts/ci/test_hia_exact_ci_graph_v52.py',
 'scripts/ci/test_hia_exact_ci_graph_v53.py',
 'scripts/ci/test_hia_exact_ci_graph_v54.py',
 'scripts/ci/test_hia_exact_ci_graph_v55.py',
 'scripts/ci/test_hia_exact_ci_graph_v56.py',
 'scripts/ci/test_hia_exact_ci_graph_v58.py',
 'scripts/ci/test_hia_exact_ci_graph_v60.py',
 'scripts/ci/test_hia_exact_ci_graph_v61.py',
 'scripts/ci/test_hia_exact_ci_graph_v62.py',
 'scripts/ci/test_hia_exact_ci_inputs_current_v48.py')


ORIGINAL_WORKFLOWS = {WORKFLOW: ORIGINAL_WORKFLOW, DIGEST_WORKFLOW: {
    "bytes": 12022, "sha256": "ab5303392adbaf813fcbad06b8b927043e0526ecfcde2985da15077422b9e904",
}}

def require(condition, message):
    if not condition:
        raise ValueError("Current V48 input route: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def assert_source(root):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF,
            "input routing authority belongs to another checkout")


def original_workflow(root=ROOT, workflow=WORKFLOW):
    assert_source(root)
    require(workflow in ORIGINAL_WORKFLOWS, "unknown current workflow")
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    def git(*args):
        return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args],
            cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)
    require(git("rev-parse", HISTORICAL_HEAD + "^{tree}").decode().strip() == HISTORICAL_TREE,
            "genuine preceding workflow source tree differs")
    raw = git("show", HISTORICAL_HEAD + ":" + workflow)
    require(identity(raw) == ORIGINAL_WORKFLOWS[workflow], "genuine preceding workflow bytes differ")
    return raw


def current_consumers(raw, workflow=WORKFLOW):
    require(workflow in ORIGINAL_WORKFLOWS, "unknown current workflow")
    require(identity(raw) == ORIGINAL_WORKFLOWS[workflow],
            "original complete consumer workflow changed")
    text = raw.decode("utf-8")
    require(text.count(PREVIOUS_READER) == 3 and CURRENT_READER not in text,
            "original input prepare/archive invocation roster changed")
    require(text.count(PREVIOUS_LABEL) == 1 and text.count(SPARSE_ANCHOR) == 2,
            "original group/join preparation or checkout scope changed")
    addition = "".join("            /" + name + "\n" for name in RETAINED_GRAPH_INPUTS)
    require(all(("            /" + name + "\n") not in text for name in RETAINED_GRAPH_INPUTS),
            "original checkout already contains an unreviewed Cargo proof alias")
    text = text.replace(PREVIOUS_READER, CURRENT_READER)
    text = text.replace(PREVIOUS_LABEL, CURRENT_LABEL)
    text = text.replace(SPARSE_ANCHOR, SPARSE_ANCHOR + addition)
    return text.encode("utf-8")


def original_consumers(raw, workflow=WORKFLOW):
    require(workflow in ORIGINAL_WORKFLOWS, "unknown current workflow")
    text = raw.decode("utf-8")
    require(text.count(CURRENT_READER) == 3 and PREVIOUS_READER not in text,
            "current input prepare/archive invocation roster changed")
    require(text.count(CURRENT_LABEL) == 1, "current input preparation label changed")
    addition = "".join("            /" + name + "\n" for name in RETAINED_GRAPH_INPUTS)
    require(text.count(SPARSE_ANCHOR + addition) == 2,
            "complete exact Cargo proof scope is absent or ambiguous")
    text = text.replace(SPARSE_ANCHOR + addition, SPARSE_ANCHOR)
    text = text.replace(CURRENT_READER, PREVIOUS_READER)
    text = text.replace(CURRENT_LABEL, PREVIOUS_LABEL)
    original = text.encode("utf-8")
    require(identity(original) == ORIGINAL_WORKFLOWS[workflow],
            "original full execution/context/job arguments or source bytes changed")
    return original


def current_digests(raw):
    return current_consumers(raw, DIGEST_WORKFLOW)

def original_digests(raw):
    return original_consumers(raw, DIGEST_WORKFLOW)
