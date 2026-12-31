#!/usr/bin/env python3
"""Finite V48/V63 route over the complete immutable V48/V62 workflow.

The original five groups, 31 contexts, command arguments, budgets and join are
preserved. Only versioned admission modules and their exact source closure move.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import traceback
from pathlib import Path
import subprocess

import hia_current_inputs_workflow_v48 as previous

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_inputs_workflow_v48_v63.py"
PREVIOUS = "scripts/ci/hia_current_inputs_workflow_v48.py"
PREVIOUS_IDENTITY = {"bytes": 12298, "sha256": "3b1834b81468fbd423d5102f18b8e40ecb550e82627de05504c2a887c4eb8a94"}
WORKFLOW, DIGEST_WORKFLOW = previous.WORKFLOW, previous.DIGEST_WORKFLOW
ORIGINAL_WORKFLOWS = previous.ORIGINAL_WORKFLOWS
PREVIOUS_READER = previous.CURRENT_READER
CURRENT_READER = "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py"
PREVIOUS_LABEL = previous.CURRENT_LABEL
CURRENT_LABEL = "Prepare current V48/V63 inputs and exact compiler fixed point"
SPARSE_ANCHOR = previous.SPARSE_ANCHOR
ADDED_GRAPH_INPUTS = (
    "hia/qualification/current-cargo-graph-v63/historical-v62-dispatcher.yml",
    "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz",
)
RETAINED_GRAPH_INPUTS = (*previous.RETAINED_GRAPH_INPUTS, *ADDED_GRAPH_INPUTS)
SOURCE_NAMES = tuple(dict.fromkeys((*previous.SOURCE_NAMES, SELF,
    "scripts/ci/hia_current_cargo_graph_v48_v63.py",
    "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v63.py",
    "scripts/ci/hia_current_execution_scope_current_v48_v63.py",
    "scripts/ci/hia_registry_source_snapshot_current_v48_v63.py",
    "scripts/ci/test_hia_current_cargo_graph_v48_v63.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48_v63.py",
    "scripts/ci/test_hia_current_execution_scope_current_v48_v63.py",
    "scripts/ci/test_hia_current_execution_scope_v48_v63.py",
    "scripts/ci/test_hia_registry_source_snapshot_current_v48_v63.py",
    "scripts/ci/test_hia_generation_current_consumers_v48_v63.py",
    "scripts/ci/test_hia_generation_current_join_v48_v63.py",
    "scripts/ci/hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63.py",
    "scripts/ci/test_hia_exact_ci_graph_v63_observed.py",
    "scripts/ci/test_hia_workflow_source_scope_v42_v63.py",
    "config/pon/hia-current-cargo-graph-v63.json",
    ".github/workflows/hia-current-cargo-graph-v63.yml",
    *ADDED_GRAPH_INPUTS)))
BIND_PREFLIGHT_LINE = '          bash scripts/project-preflight.sh --dev\n'
HYDRATE_STEP = '      - name: Materialize exact retained Git blobs before offline readers\n        run: |\n          set -euo pipefail\n          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py --hydrate-historical-git --expected-head "$EXPECTED_HEAD" --output "$RUNNER_TEMP/hia-v63-historical-git-source.json"\n'
SOURCE_HYDRATE_LINE = '          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py --hydrate-historical-git --expected-head "$EXPECTED_HEAD" --output "$EVIDENCE/historical-git-source.json"\n'
PROGRAM_HEAD = "e982b70904538c1a05288a9573e9b429de08ec61"
# Genuine single-leaf input for the separately identified historical test view.
LEGACY_SCOPE_COMPONENTS = {'revision': 'ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'tree': 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf', 'path': 'hia/components.json', 'bytes': 1100655, 'sha256': '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'}
LEGACY_SCOPE_NODE = {"revision": "76b1501f93ad219d105696b381bd338289f99e38", "tree": "72d79157c5a88350d69bc604e54365dbc05919a7", "path": "trillionnium/crates/trnm-pon-node/Cargo.toml", "bytes": 5359, "sha256": "218c690ce4c93ae1e28fd1d97e1f069315540394a164cceadc26b53081f11ea3"}
PROGRAM_TREE = "1cfc22d98da5755ba02611ffc25a6c93de2eb2e8"
PROGRAM_IDENTITIES = {'.github/workflows/hia-current-profiles-v42.yml': {'bytes': 169240,
                                                    'sha256': '515601e1eeee9dbc39763bcced5573afbe66dfab8fd89dad31b3fdba55e7422d'},
 'scripts/ci/hia_current_workflow_v42.py': {'bytes': 42975,
                                            'sha256': 'a2a74435febc0723ca7a88110c77a056b9d23ca271e9c5cf69a0e825a7719e70'},
 'scripts/ci/join_generation_current_consumers_v48.py': {'bytes': 49171,
                                                         'sha256': '3d983e08e79606a3d93be12910f7e93af309e1f158ca2f30c65f4b18c6e6cc8d'},
 'scripts/ci/run_generation_current_consumers_v48.py': {'bytes': 68538,
                                                        'sha256': '825fa42f002ce290bd27add24eed76841bcef14edd46c127db0b92dbd6e70adf'},
 'scripts/ci/test_hia_generation_current_consumers_v48.py': {'bytes': 36775,
                                                             'sha256': '81da976450979673edb62e2ba2f0a4d9f63aa64f2587022a1f10292797d1f0d9'},
 'scripts/ci/test_hia_generation_current_join_v48.py': {'bytes': 41633,
                                                        'sha256': 'cea4327025661048f0ac262cea565a87268e6e81d40c7d448658c23758e197e7'}}
PROGRAM_REPLACEMENTS = {'.github/workflows/hia-current-profiles-v42.yml': (('test_hia_generation_current_consumers_v48.py',
                                                     'test_hia_generation_current_consumers_v48_v63.py',
                                                     1),
                                                    ('test_hia_generation_current_join_v48.py',
                                                     'test_hia_generation_current_join_v48_v63.py',
                                                     1)),
 'scripts/ci/hia_current_workflow_v42.py': (('hia_current_inputs_workflow_v48 '
                                             'as current_inputs',
                                             'hia_current_inputs_workflow_v48_v63 '
                                             'as current_inputs',
                                             1),
                                            ('test_hia_generation_current_consumers_v48.py',
                                             'test_hia_generation_current_consumers_v48_v63.py',
                                             1),
                                            ('test_hia_generation_current_join_v48.py',
                                             'test_hia_generation_current_join_v48_v63.py',
                                             1)),
 'scripts/ci/join_generation_current_consumers_v48.py': (('hia_current_cargo_graph_v48',
                                                          'hia_current_cargo_graph_v48_v63',
                                                          2),
                                                         ('hia_exact_ci_inputs_current_v48',
                                                          'hia_exact_ci_inputs_current_v48_v63',
                                                          1),
                                                         ('current-v48-v62',
                                                          'current-v48-v63',
                                                          1),
                                                         ('graph.v48-v62',
                                                          'graph.v48-v63',
                                                          1),
                                                         ('current-v48.cargo-document-controls.v1',
                                                          'current-v48-v63.cargo-document-controls.v1',
                                                          1),
                                                         ('V48/V62',
                                                          'V48/V63',
                                                          2),
                                                         ('current V62 '
                                                          'authority',
                                                          'current V63 '
                                                          'authority',
                                                          2),
                                                         ('exact V62 Cargo '
                                                          'graph',
                                                          'exact V63 Cargo '
                                                          'graph',
                                                          1)),
 'scripts/ci/run_generation_current_consumers_v48.py': (('hia_current_execution_scope_current_v48',
                                                         'hia_current_execution_scope_current_v48_v63',
                                                         3),
                                                        ('hia_current_graph_compat_current_v48',
                                                         'hia_current_graph_compat_current_v48_v63',
                                                         2),
                                                        ('hia_exact_ci_inputs_current_v48',
                                                         'hia_exact_ci_inputs_current_v48_v63',
                                                         2),
                                                        ('hia_registry_source_snapshot_current_v48',
                                                         'hia_registry_source_snapshot_current_v48_v63',
                                                         3),
                                                        ('test_hia_generation_current_consumers_v48.py',
                                                         'test_hia_generation_current_consumers_v48_v63.py',
                                                         1),
                                                        ('test_hia_generation_current_join_v48.py',
                                                         'test_hia_generation_current_join_v48_v63.py',
                                                         1),
                                                        ('current-v48-v62',
                                                         'current-v48-v63',
                                                         1),
                                                        ('graph.v48-v62',
                                                         'graph.v48-v63',
                                                         1)),
 'scripts/ci/test_hia_generation_current_consumers_v48.py': (('hia_exact_ci_inputs_current_v48.py',
                                                              'hia_exact_ci_inputs_current_v48_v63.py',
                                                              2),
                                                             ('current-v48-v62',
                                                              'current-v48-v63',
                                                              1),
                                                             ('graph.v48-v62',
                                                              'graph.v48-v63',
                                                              1)),
 'scripts/ci/test_hia_generation_current_join_v48.py': (('import '
                                                         'test_hia_generation_current_consumers_v48 '
                                                         'as contexts',
                                                         'import '
                                                         'test_hia_generation_current_consumers_v48_v63 '
                                                         'as contexts',
                                                         1),
                                                        ('hia_exact_ci_inputs_current_v48.py',
                                                         'hia_exact_ci_inputs_current_v48_v63.py',
                                                         1),
                                                        ('current-v48-v62',
                                                         'current-v48-v63',
                                                         1),
                                                        ('graph.v48-v62',
                                                         'graph.v48-v63',
                                                         1),
                                                        ('test_only_the_current_v48_v62_preparation_pair_is_admitted',
                                                         'test_only_the_current_v48_v63_preparation_pair_is_admitted',
                                                         1),
                                                        ('current-v48.cargo-document-controls.v1',
                                                         'current-v48-v63.cargo-document-controls.v1',
                                                         1))}

# The final reload observes the same prepared compiler scope as native readback.
PROGRAM_REPLACEMENTS["scripts/ci/run_generation_current_consumers_v48.py"] += (
    ('        reader.load_inputs(input_receipt, ROOT, expected_head)\n',
     '        with reader_environment(env):\n            reader.load_inputs(input_receipt, ROOT, expected_head)\n', 1),
)


PROGRAM_REPLACEMENTS["scripts/ci/run_generation_current_consumers_v48.py"] += (
    ("test_hia_current_execution_scope_v48.py", "test_hia_current_execution_scope_v48_v63.py", 1),
    ("test_hia_current_cargo_graph_v48.py", "test_hia_current_cargo_graph_v48_v63.py", 1),
)


# Current source-gate outputs use the same fully versioned names as the generator.
PROGRAM_REPLACEMENTS['.github/workflows/hia-current-profiles-v42.yml'] = (('test_hia_generation_current_consumers_v48', 'test_hia_generation_current_consumers_v48_v63', 3), ('test_hia_generation_current_join_v48', 'test_hia_generation_current_join_v48_v63', 3), ('test_hia_workflow_source_scope_v42', 'test_hia_workflow_source_scope_v42_v63', 3), ('          mkdir -m 700 "$EVIDENCE"\n          bash scripts/project-preflight.sh --audit\n', '          mkdir -m 700 "$EVIDENCE"\n          bash scripts/project-preflight.sh --audit\n          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py --hydrate-historical-git --expected-head "$EXPECTED_HEAD" --output "$EVIDENCE/historical-git-source.json"\n', 1))
PROGRAM_REPLACEMENTS['scripts/ci/hia_current_workflow_v42.py'] += (('test_hia_workflow_source_scope_v42.py', 'test_hia_workflow_source_scope_v42_v63.py', 1), ('        "          bash scripts/project-preflight.sh --audit\\n"\n', '        "          bash scripts/project-preflight.sh --audit\\n"\n        "          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py --hydrate-historical-git --expected-head \\"$EXPECTED_HEAD\\" --output \\"$EVIDENCE/historical-git-source.json\\"\\n"\n', 1))


# Every current hosted source gate uses the complete retained-suite adapter.
PROGRAM_REPLACEMENTS[".github/workflows/hia-current-profiles-v42.yml"] += (
    ("test_hia_current_execution_scope_v48", "test_hia_current_execution_scope_v48_v63", 3),
)
PROGRAM_REPLACEMENTS["scripts/ci/hia_current_workflow_v42.py"] += (
    ('    "test_hia_current_execution_scope_v48.py",\n',
     '    "test_hia_current_execution_scope_v48_v63.py",\n', 1),
)
SCOPE_CONTROL = "scripts/ci/test_hia_current_execution_scope_v48.py"
CURRENT_SCOPE_CONTROL = "scripts/ci/test_hia_current_execution_scope_v48_v63.py"


def require(condition, message):
    if not condition:
        raise ValueError("Current V48/V63 input route: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def assert_source(root):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(previous.__file__).resolve(strict=True) == root / PREVIOUS
            and identity((root / PREVIOUS).read_bytes()) == PREVIOUS_IDENTITY,
            "complete retained workflow routing authority changed or is foreign")
    previous.assert_source(root)


def original_workflow(root=ROOT, workflow=WORKFLOW):
    assert_source(root)
    return previous.original_workflow(root, workflow)


def current_consumers(raw, workflow=WORKFLOW):
    text = previous.current_consumers(raw, workflow).decode("utf-8")
    require(text.count(PREVIOUS_READER) == 3 and CURRENT_READER not in text
            and text.count(PREVIOUS_LABEL) == 1 and text.count(SPARSE_ANCHOR) == 2,
            "complete previous group/prepare/archive route differs")
    addition = "".join("            /" + name + "\n" for name in ADDED_GRAPH_INPUTS)
    require(all(("            /" + name + "\n") not in text for name in ADDED_GRAPH_INPUTS),
            "current checkout already contains a V63 artifact alias")
    text = text.replace(PREVIOUS_READER, CURRENT_READER).replace(PREVIOUS_LABEL, CURRENT_LABEL)
    require(text.count(BIND_PREFLIGHT_LINE) == 2 and HYDRATE_STEP not in text,
            "complete retained-object preparation placement differs")
    text = text.replace(BIND_PREFLIGHT_LINE, BIND_PREFLIGHT_LINE + HYDRATE_STEP)
    expected = 2 if workflow == DIGEST_WORKFLOW else 0
    require(text.count(SCOPE_CONTROL) == expected and CURRENT_SCOPE_CONTROL not in text,
            "the complete original digest scope-control route differs")
    text = text.replace(SCOPE_CONTROL, CURRENT_SCOPE_CONTROL)
    return text.replace(SPARSE_ANCHOR, SPARSE_ANCHOR + addition).encode("utf-8")


def original_consumers(raw, workflow=WORKFLOW):
    text = raw.decode("utf-8")
    expected = 2 if workflow == DIGEST_WORKFLOW else 0
    require(text.count(CURRENT_SCOPE_CONTROL) == expected and SCOPE_CONTROL not in text,
            "the complete current digest scope-control route differs")
    text = text.replace(CURRENT_SCOPE_CONTROL, SCOPE_CONTROL)
    require(text.count(BIND_PREFLIGHT_LINE + HYDRATE_STEP) == 2
            and text.count(HYDRATE_STEP) == 2,
            "exact retained-object preparation is absent, repeated or moved")
    text = text.replace(BIND_PREFLIGHT_LINE + HYDRATE_STEP, BIND_PREFLIGHT_LINE)
    require(text.count(CURRENT_READER) == 3 and PREVIOUS_READER + " " not in text
            and text.count(CURRENT_LABEL) == 1,
            "current V63 input invocation roster differs")
    addition = "".join("            /" + name + "\n" for name in ADDED_GRAPH_INPUTS)
    require(text.count(SPARSE_ANCHOR + addition) == 2,
            "complete V63 proof scope is absent or repeated")
    text = text.replace(SPARSE_ANCHOR + addition, SPARSE_ANCHOR)
    text = text.replace(CURRENT_READER, PREVIOUS_READER).replace(CURRENT_LABEL, PREVIOUS_LABEL)
    return previous.original_consumers(text.encode("utf-8"), workflow)


def current_digests(raw):
    return current_consumers(raw, DIGEST_WORKFLOW)


def original_digests(raw):
    return original_consumers(raw, DIGEST_WORKFLOW)


def current_program(raw, name):
    require(name in PROGRAM_IDENTITIES and identity(raw) == PROGRAM_IDENTITIES[name],
            "complete original runtime/control source changed: " + name)
    text = raw.decode("utf-8")
    for before, after, count in PROGRAM_REPLACEMENTS[name]:
        require(text.count(before) == count and after not in text,
                "runtime namespace replacement is ambiguous: " + name + ": " + before)
        text = text.replace(before, after)
    return text.encode("utf-8")


def previous_program(raw, name):
    require(name in PROGRAM_IDENTITIES, "unknown original runtime/control source")
    text = raw.decode("utf-8")
    for before, after, count in reversed(PROGRAM_REPLACEMENTS[name]):
        require(text.count(after) == count, "runtime inverse is absent or repeated: " + name)
        text = text.replace(after, before)
    result = text.encode("utf-8")
    require(identity(result) == PROGRAM_IDENTITIES[name],
            "original runtime functions, assertions, parameters or budgets changed: " + name)
    return result


def original_program(root, name):
    assert_source(root)
    require(name in PROGRAM_IDENTITIES, "unknown original runtime/control source")
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    def git(*args):
        return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args],
            cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)
    require(git("rev-parse", PROGRAM_HEAD + "^{tree}").decode().strip() == PROGRAM_TREE,
            "genuine preceding runtime tree differs")
    raw = git("show", PROGRAM_HEAD + ":" + name)
    require(identity(raw) == PROGRAM_IDENTITIES[name], "genuine preceding runtime bytes differ")
    return raw


def historical_git_records():
    """Preserve all eight original objects and add both exact historical test inputs."""
    return tuple(
        {"revision": previous.HISTORICAL_HEAD, "tree": previous.HISTORICAL_TREE,
         "path": name, **expected}
        for name, expected in ORIGINAL_WORKFLOWS.items()
    ) + tuple(
        {"revision": PROGRAM_HEAD, "tree": PROGRAM_TREE, "path": name, **expected}
        for name, expected in PROGRAM_IDENTITIES.items()
    ) + (dict(LEGACY_SCOPE_COMPONENTS), dict(LEGACY_SCOPE_NODE))


def _materialize_git_records(root, records, *, expected_head, commands=None, objects=None):
    """Fetch exact missing Git objects before the retained offline readers run."""
    root = Path(root).absolute()
    require(root.resolve(strict=True) == root, "historical Git root is not canonical")
    require(type(expected_head) is str and re.fullmatch("[0-9a-f]{40}", expected_head),
            "a complete triggering head is required")
    require(type(records) in (tuple, list) and records, "empty historical Git roster")
    selected = set()
    for row in records:
        require(type(row) is dict and set(row) == {"revision", "tree", "path", "bytes", "sha256"},
                "historical Git record fields differ")
        require(all(type(row[key]) is str and re.fullmatch("[0-9a-f]{40}", row[key])
                    for key in ("revision", "tree"))
                and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"])
                and type(row["bytes"]) is int and row["bytes"] > 0,
                "historical Git identity is incomplete")
        name = row["path"]
        require(type(name) is str and name and not name.startswith(("/", "-"))
                and "\\" not in name and "\x00" not in name and "\n" not in name
                and all(part not in ("", ".", "..") for part in name.split("/")),
                "historical Git path is not an exact relative path")
        key = (row["revision"], name)
        require(key not in selected, "duplicate historical Git record")
        selected.add(key)
    commands = [] if commands is None else commands
    objects = [] if objects is None else objects

    def git(*args, allow_fetch=False):
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
               "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0",
               "GIT_TERMINAL_PROMPT": "0"}
        if not allow_fetch:
            env["GIT_NO_LAZY_FETCH"] = "1"
        argv = ["/usr/bin/git", "--no-replace-objects", *args]
        result = subprocess.run(argv, cwd=root, env=env, capture_output=True, timeout=60)
        commands.append({"argv": argv, "cwd": str(root), "timeout_seconds": 60,
                         "lazy_fetch_permitted": allow_fetch, "returncode": result.returncode,
                         "stdout": identity(result.stdout), "stderr": identity(result.stderr),
                         "stderr_text": result.stderr.decode("utf-8", errors="backslashreplace")})
        if result.returncode:
            raise subprocess.CalledProcessError(result.returncode, argv, result.stdout, result.stderr)
        return result.stdout

    require(git("rev-parse", "--show-toplevel").decode().strip() == str(root),
            "historical Git source belongs to another repository")
    head = git("rev-parse", "HEAD").decode().strip()
    tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    require(head == expected_head, "triggering head changed before historical object preparation")
    for row in records:
        revision, name = row["revision"], row["path"]
        require(git("rev-parse", revision + "^{tree}").decode().strip() == row["tree"],
                "fixed historical Git tree changed: " + name)
        entry = git("ls-tree", "-z", revision, "--", name)
        parts = entry.split(b"\t", 1)
        require(len(parts) == 2 and parts[1] == name.encode() + b"\0",
                "historical Git path is absent or aliased: " + name)
        fields = parts[0].split()
        require(len(fields) == 3 and fields[:2] == [b"100644", b"blob"]
                and re.fullmatch(b"[0-9a-f]{40}", fields[2]),
                "historical source is not the exact regular 100644 Git blob: " + name)
        raw = git("show", revision + ":" + name, allow_fetch=True)
        require(identity(raw) == {key: row[key] for key in ("bytes", "sha256")},
                "fixed historical source bytes changed: " + name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == fields[2].decode(), "materialized bytes differ from their Git object")
        require(git("show", revision + ":" + name) == raw,
                "historical Git source cannot be reread without lazy fetching: " + name)
        objects.append({**row, "git_blob": blob, "git_mode": "100644",
                        "offline_readback_equal": True})
    require(git("rev-parse", "HEAD").decode().strip() == head
            and git("rev-parse", "HEAD^{tree}").decode().strip() == tree,
            "triggering head or tree changed during historical object preparation")
    return {"head": head, "tree": tree, "objects": objects, "commands": commands,
            "all_fixed_objects_materialized_and_read_back_offline": True}


def materialize_historical_git(root, expected_head):
    assert_source(root)
    return _materialize_git_records(root, historical_git_records(), expected_head=expected_head)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hydrate-historical-git", required=True, action="store_true")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    require(output.parent.resolve(strict=True) == output.parent and not output.exists()
            and not output.is_symlink() and not output.is_relative_to(ROOT),
            "a fresh canonical external historical-object receipt is required")
    report = {"schema": "trnm.current-v48-v63-historical-git-materialization.v1",
              "status": "FAIL", "native_execution_performed": False,
              "historical_execution_qualifies_current": False,
              "current_31_contexts_qualified": False, "whole_chain_native": False,
              "production_activation": False, "commands": [], "objects": []}
    try:
        assert_source(ROOT)
        source = _materialize_git_records(
            ROOT, historical_git_records(), expected_head=args.expected_head,
            commands=report["commands"], objects=report["objects"])
        report.update(source)
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        with output.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
