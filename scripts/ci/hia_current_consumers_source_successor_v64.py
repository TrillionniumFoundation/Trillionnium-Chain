#!/usr/bin/env python3
"""Bind the complete additive V64 workflow to its unchanged V63 programs.

Every predecessor is checked in full. The explicit, reversible replacements
change namespaces and add source controls while retaining original executions,
deadlines, failure evidence and the independent five-group native join.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import stat
import traceback
import hia_current_workflow_v42 as retained

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_consumers_source_successor_v64.py"
RETAINED = "scripts/ci/hia_current_workflow_v42.py"
RETAINED_IDENTITY = {'bytes': 43188,
 'sha256': '55605db0d9cbd9d5ca03520d8dab65671147065c3cfc6cbc72a7c3fc118173a2'}
SCHEMA = "trnm.hia-current-consumers-source-successor.v64"
PROGRAMS = {'.github/workflows/generation-current-consumers-v42.yml': {'git_blob': 'c7b1518b8dad2ab5bd23299b3aa42697576cf925',
                                                            'identity': {'bytes': 17574,
                                                                         'sha256': 'b59c283996d52b501a1c184ed3ca7c796785d6570b0a9489f7ea1a28cd360b0f'},
                                                            'replacements': [['name: HIA current V48 complete '
                                                                              'combinations with G47 recovery '
                                                                              'digests',
                                                                              'name: HIA current V48 V64 complete '
                                                                              'combinations and recovery digests',
                                                                              1],
                                                                             ['generation-current-consumers-v48-',
                                                                              'generation-current-consumers-v48-v64-',
                                                                              5],
                                                                             ['current-complete-generation-v42',
                                                                              'current-complete-generation-v48-v64',
                                                                              4],
                                                                             ['hia_exact_ci_inputs_current_v48_v63.py',
                                                                              'hia_exact_ci_inputs_current_v48_v64.py',
                                                                              3],
                                                                             ['run_generation_current_consumers_v48.py',
                                                                              'run_generation_current_consumers_v48_v64.py',
                                                                              1],
                                                                             ['join_generation_current_consumers_v48.py',
                                                                              'join_generation_current_consumers_v48_v64.py',
                                                                              1],
                                                                             ['hia_current_workflow_v42.py',
                                                                              'hia_current_consumers_source_successor_v64.py',
                                                                              2],
                                                                             ['Prepare current V48/V63 inputs',
                                                                              'Prepare current V48/V64 inputs',
                                                                              1],
                                                                             ['          python3 -B '
                                                                              'scripts/ci/hia_current_inputs_workflow_v48_v63.py '
                                                                              '--hydrate-historical-git '
                                                                              '--expected-head "$EXPECTED_HEAD" '
                                                                              '--output '
                                                                              '"$RUNNER_TEMP/hia-v63-historical-git-source.json"\n',
                                                                              '          python3 -B '
                                                                              'scripts/ci/hia_current_inputs_workflow_v48_v63.py '
                                                                              '--hydrate-historical-git '
                                                                              '--expected-head "$EXPECTED_HEAD" '
                                                                              '--output '
                                                                              '"$RUNNER_TEMP/hia-v63-historical-git-source.json"\n'
                                                                              '          python3 -B '
                                                                              'scripts/ci/hia_current_source_successor_v64.py '
                                                                              '--hydrate-source-git '
                                                                              '--expected-head "$EXPECTED_HEAD" '
                                                                              '--output '
                                                                              '"$RUNNER_TEMP/hia-v64-source-git.json"\n',
                                                                              2]],
                                                            'target': '.github/workflows/generation-current-consumers-v48-v64.yml'},
 'scripts/ci/join_generation_current_consumers_v48.py': {'git_blob': '88b71db7b9461cc0ef29ab8ee4fe6f04d8071789',
                                                         'identity': {'bytes': 49187,
                                                                      'sha256': 'c71180e8a2153a3c255114f7301d0b56f55e53ebdbbcb1c20aa49ad62ca7655b'},
                                                         'replacements': [['run_generation_current_consumers_v48',
                                                                           'run_generation_current_consumers_v48_v64',
                                                                           1],
                                                                          ['hia_current_cargo_graph_v48_v63',
                                                                           'hia_current_cargo_graph_v48_v64',
                                                                           2],
                                                                          ['hia_exact_ci_inputs_current_v48_v63',
                                                                           'hia_exact_ci_inputs_current_v48_v64',
                                                                           1],
                                                                          ['current-v48-v63',
                                                                           'current-v48-v64',
                                                                           2],
                                                                          ['graph.v48-v63', 'graph.v48-v64', 1],
                                                                          ['V48/V63', 'V48/V64', 2],
                                                                          ['current V63 authority',
                                                                           'current V64 authority',
                                                                           2],
                                                                          ['exact V63 Cargo graph',
                                                                           'exact V64 Cargo graph',
                                                                           1]],
                                                         'target': 'scripts/ci/join_generation_current_consumers_v48_v64.py'},
 'scripts/ci/run_generation_current_consumers_v48.py': {'git_blob': 'c77ad9a2c181daf741a39d9ee52a9ef757fe7d5c',
                                                        'identity': {'bytes': 68636,
                                                                     'sha256': '64fdf398400f932a2bea5b24ea826c244a7b7e8b09436f5fad4b6cc871c579d1'},
                                                        'replacements': [['hia_current_execution_scope_current_v48_v63',
                                                                          'hia_current_execution_scope_current_v48_v64',
                                                                          3],
                                                                         ['hia_current_graph_compat_current_v48_v63',
                                                                          'hia_current_graph_compat_current_v48_v64',
                                                                          2],
                                                                         ['hia_exact_ci_inputs_current_v48_v63',
                                                                          'hia_exact_ci_inputs_current_v48_v64',
                                                                          2],
                                                                         ['current-v48-v63', 'current-v48-v64', 1],
                                                                         ['graph.v48-v63', 'graph.v48-v64', 1],
                                                                         ['requires its exact V8/V42 source '
                                                                          'authority',
                                                                          'requires its exact V48/V64 source '
                                                                          'authority',
                                                                          1],
                                                                         ['This current V48 execution scope uses '
                                                                          'the V62 Cargo authority and all 31 '
                                                                          'selections.',
                                                                          'This current V48/V64 execution scope '
                                                                          'uses the exact M14 source successor '
                                                                          'and all 31 selections.',
                                                                          1],
                                                                         ['("current-registry-source-controls", '
                                                                          '"test_hia_registry_source_snapshot_current_v48_v63.py")):',
                                                                          '("current-registry-source-controls", '
                                                                          '"test_hia_registry_source_snapshot_current_v48_v63.py"),\n'
                                                                          '                              '
                                                                          '("current-v64-input-scope-controls", '
                                                                          '"test_hia_current_execution_scope_current_v48_v64.py"),\n'
                                                                          '                              '
                                                                          '("current-v64-consumer-controls", '
                                                                          '"test_hia_generation_current_consumers_v48_v64.py"),\n'
                                                                          '                              '
                                                                          '("current-v64-join-controls", '
                                                                          '"test_hia_generation_current_join_v48_v64.py")):',
                                                                          1],
                                                                         ['CI_ROOT / '
                                                                          '"test_hia_current_cargo_graph_v48_v63.py", '
                                                                          '"--metadata"',
                                                                          'CI_ROOT / '
                                                                          '"test_hia_current_cargo_graph_v48_v64.py", '
                                                                          '"--metadata"',
                                                                          1]],
                                                        'target': 'scripts/ci/run_generation_current_consumers_v48_v64.py'},
 'scripts/ci/test_hia_generation_current_consumers_v48_v63.py': {'git_blob': 'a1be2eb9fdd76f8cea196b991595fc3ecae7efd6',
                                                                 'identity': {'bytes': 36783,
                                                                              'sha256': 'c8437af194b4d533624a361e3b8daa6120c109dcb3cab506b0563fb82f9aa458'},
                                                                 'replacements': [['run_generation_current_consumers_v48',
                                                                                   'run_generation_current_consumers_v48_v64',
                                                                                   2],
                                                                                  ['join_generation_current_consumers_v48',
                                                                                   'join_generation_current_consumers_v48_v64',
                                                                                   1],
                                                                                  ['hia_exact_ci_inputs_current_v48_v63',
                                                                                   'hia_exact_ci_inputs_current_v48_v64',
                                                                                   2],
                                                                                  ['current-v48-v63',
                                                                                   'current-v48-v64',
                                                                                   1],
                                                                                  ['graph.v48-v63',
                                                                                   'graph.v48-v64',
                                                                                   1],
                                                                                  ['.github/workflows/generation-recovery-digests-v47.yml',
                                                                                   '.github/workflows/generation-current-consumers-v48-v64.yml',
                                                                                   1]],
                                                                 'target': 'scripts/ci/test_hia_generation_current_consumers_v48_v64.py'},
 'scripts/ci/test_hia_generation_current_join_v48_v63.py': {'git_blob': '1ba1c99cc059d61fd56eeeedefcdcad28222f079',
                                                            'identity': {'bytes': 41645,
                                                                         'sha256': '9595d5d4bc775190c75cbd94302368c56bb5fa912d8f5dff4c721d6199c46ad2'},
                                                            'replacements': [['join_generation_current_consumers_v48',
                                                                              'join_generation_current_consumers_v48_v64',
                                                                              1],
                                                                             ['test_hia_generation_current_consumers_v48_v63',
                                                                              'test_hia_generation_current_consumers_v48_v64',
                                                                              1],
                                                                             ['hia_exact_ci_inputs_current_v48_v63',
                                                                              'hia_exact_ci_inputs_current_v48_v64',
                                                                              1],
                                                                             ['current-v48-v63',
                                                                              'current-v48-v64',
                                                                              2],
                                                                             ['graph.v48-v63', 'graph.v48-v64', 1],
                                                                             ['test_only_the_current_v48_v63_preparation_pair_is_admitted',
                                                                              'test_only_the_current_v48_v64_preparation_pair_is_admitted',
                                                                              1]],
                                                            'target': 'scripts/ci/test_hia_generation_current_join_v48_v64.py'}}
SUCCESSOR_READERS = ('.github/workflows/generation-current-consumers-v48-v64.yml',
 'scripts/ci/hia_current_consumers_source_successor_v64.py',
 'scripts/ci/hia_current_execution_scope_current_v48_v64.py',
 'scripts/ci/join_generation_current_consumers_v48_v64.py',
 'scripts/ci/run_generation_current_consumers_v48_v64.py',
 'scripts/ci/test_hia_current_execution_scope_current_v48_v64.py',
 'scripts/ci/test_hia_generation_current_consumers_v48_v64.py',
 'scripts/ci/test_hia_generation_current_join_v48_v64.py')
FALSE_FLAGS = ("native_execution_performed", "historical_results_qualify_current",
               "current_native_profiles_qualified", "current_31_contexts_qualified",
               "whole_chain_native", "production_activation")


def require(condition, message):
    if not condition:
        raise ValueError("V64 complete consumer source: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def ordinary(root, name):
    path = Path(root) / name
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Source is not an ordinary file: " + name)
    return path.read_bytes()


def current_program(name, raw):
    require(type(name) is str and name in PROGRAMS and type(raw) is bytes,
            "Unknown complete predecessor program")
    spec = PROGRAMS[name]
    require(identity(raw) == spec["identity"], "Complete predecessor bytes differ: " + name)
    current = raw
    for before, after, count in spec["replacements"]:
        before, after = before.encode("utf-8"), after.encode("utf-8")
        require(type(count) is int and count > 0 and current.count(before) == count,
                "A source transition is missing or ambiguous: " + name)
        current = current.replace(before, after)
    return current


def previous_program(name, raw):
    require(type(name) is str and name in PROGRAMS and type(raw) is bytes,
            "Unknown complete successor program")
    prior = raw
    for before, after, count in reversed(PROGRAMS[name]["replacements"]):
        before, after = before.encode("utf-8"), after.encode("utf-8")
        require(prior.count(after) == count, "A successor transition is missing or ambiguous: " + name)
        prior = prior.replace(after, before)
    require(identity(prior) == PROGRAMS[name]["identity"] and current_program(name, prior) == raw,
            "A successor changed an original execution, control or deadline: " + name)
    return prior


def validate(root=ROOT):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(retained.__file__).resolve(strict=True) == root / RETAINED,
            "Workflow source reader belongs to another checkout")
    require(identity(ordinary(root, RETAINED)) == RETAINED_IDENTITY,
            "The complete original workflow source reader changed")
    observed = {}
    for name, spec in PROGRAMS.items():
        old, new = ordinary(root, name), ordinary(root, spec["target"])
        require(current_program(name, old) == new and previous_program(name, new) == old,
                "The complete additive route differs from its finite transition: " + name)
        observed[name] = {"previous": identity(old), "current_path": spec["target"],
                          "current": identity(new)}
    for name in SUCCESSOR_READERS:
        ordinary(root, name)
    return {"schema": SCHEMA, "programs": observed,
            "execution_groups": 5, "group_context_executions": 35, "unique_contexts": 31,
            "actual_metadata_commands_per_group": 16,
            "original_control_subprocesses_preserved": 9,
            "additional_current_control_subprocesses": 3,
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False}


def snapshot(root, head):
    require(Path(root).resolve(strict=True) == ROOT, "Source coverage belongs to another producer")
    original = retained.snapshot(ROOT, head)
    transition = validate(ROOT)
    captured = {name: identity(retained.source.tracked(ROOT, head, name))
                for name in SUCCESSOR_READERS}
    return {"retained_source_coverage": original,
            "current_source_transition": transition, "successor_sources": captured}


def previous_scope(before, after):
    require(type(before) is dict and before.get("schema") == SCHEMA
            and before.get("status") == "PASS" and before.get("phase") == "before"
            and type(before.get("source")) is dict
            and json.dumps(before["source"], sort_keys=True, allow_nan=False)
                == json.dumps(after, sort_keys=True, allow_nan=False)
            and all(before.get(name) is False for name in FALSE_FLAGS),
            "Source interval changed or source controls were promoted to native qualification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists() and not output.is_relative_to(ROOT), "Fresh external source evidence required")
    result = {"schema": SCHEMA, "status": "FAIL", "phase": args.phase,
              **{name: False for name in FALSE_FLAGS}}
    try:
        result["source"] = snapshot(ROOT, args.expected_head)
        if args.phase == "after":
            previous_scope(json.loads(output.with_name("source-scope-before.json").read_bytes()),
                           result["source"])
        result["status"] = "PASS"
    except BaseException as error:
        result["failure"] = repr(error)
        result["traceback"] = traceback.format_exc()
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x") as stream:
            json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    print(json.dumps({key: result[key] for key in ("schema", "status", "phase")}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
