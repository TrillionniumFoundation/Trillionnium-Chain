#!/usr/bin/env python3
"""Exact current V48/V64 admission for the retained V23 physical-result unit.

This separately tracked successor preserves the complete prior driver and all
native observations. Source controls alone never qualify native execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import types

import hia_current_profile_v42 as retained
import hia_current_graph_compat_current_v48_v64 as compat

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_current_profile_v48_v64.py"
RELATIONS = "scripts/ci/hia_current_profile_adapters_v48_v64.json"
CONTROL = "scripts/ci/test_hia_current_profile_v48_v64.py"
PROFILE = "generation-physical-result-v23"
RETAINED_DRIVER = "scripts/ci/run_current_profile_v42_generation_physical_result_v23.py"
DRIVER = "scripts/ci/run_current_profile_v48_v64_generation_physical_result_v23.py"
RETAINED_WORKFLOW = ".github/workflows/hia-current-profiles-v42.yml"
WORKFLOW = ".github/workflows/hia-current-profile-physical-result-v48-v64.yml"
NATIVE_JOB = "native-typed-result-v23"
SOURCE_JOB = "source-and-current-v48-v64-v23"
CURRENT_COMPAT = "scripts/ci/hia_current_graph_compat_current_v48_v64.py"
CURRENT_GRAPH = "scripts/ci/hia_current_cargo_graph_v48_v64.py"
INPUT_SCHEMA = "trnm.hia-public-exact-ci-inputs.current-v48-v64"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
METADATA_SCHEMA = "trnm.generation-current-default-metadata.v48-v64"
PROFILE_SCHEMA = "trnm.hia-current-profile.generation-physical-result-v23.v48-v64"
SCHEMA = "trnm.hia-current-profile-adapter-relations.v48-v64"
SOURCE_SCHEMA = "trnm.hia-current-profile-source-interval.v48-v64"
OWN_FILES = (SELF, RELATIONS, CONTROL, DRIVER, WORKFLOW)
ADMISSION_FILES = (CURRENT_COMPAT, compat.CURRENT_INPUTS, CURRENT_GRAPH,
    "scripts/ci/hia_current_source_successor_v64.py",
    "config/pon/hia-current-source-successor-v64.json",
    "scripts/ci/test_hia_current_source_successor_v64.py",
    "scripts/ci/test_hia_current_cargo_graph_v48_v64.py",
    "scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py")
DRIVER_EDITS = [{'new': "'Execute the complete retained V23 physical-result unit under actual V48/V64 "
         'admission.\\n\\nThe prior V42 driver remains unchanged. Both fresh native backends, all '
         '664 calls,\\nthe complete byte-observation readback and the original 300-second budget '
         'remain.\\nHistorical execution and source-only controls do not qualify this current '
         "profile.'\n",
  'occurrences': 1,
  'old': "'Execute retained generation-physical-result-v23 native observations under genuine "
         'current V42 admission.\\n\\nThe separately versioned source route preserves the '
         'historical driver. Native\\ncommands, deadlines, observers, comparison counts and '
         "refusal gates are retained.\\nHistorical execution is not current qualification.'\n"},
 {'new': 'import hia_current_profile_v48_v64 as current_profile\n',
  'occurrences': 1,
  'old': 'import hia_current_profile_v42 as current_profile\n'},
 {'new': "'trnm.hia-current-profile.generation-physical-result-v23.v48-v64'",
  'occurrences': 1,
  'old': "'trnm.hia-current-profile.generation-physical-result-v23.v42'"}]
WORKFLOW_EDITS = [{'new': '    needs: source-and-current-v48-v64-v23\n',
  'occurrences': 1,
  'old': '    needs: source-and-archive-current-v42\n'},
 {'new': 'EVIDENCE=%s/generation-physical-result-v23-current-v48-v64-',
  'occurrences': 1,
  'old': 'EVIDENCE=%s/generation-physical-result-v23-'},
 {'new': 'INPUT_RUNTIME=%s/generation-physical-result-v23-current-v48-v64-inputs-',
  'occurrences': 1,
  'old': 'INPUT_RUNTIME=%s/generation-physical-result-v23-inputs-'},
 {'new': 'scripts/ci/hia_exact_ci_inputs_current_v48_v64.py',
  'occurrences': 2,
  'old': 'scripts/ci/hia_exact_ci_inputs_v42.py'},
 {'new': 'scripts/ci/run_current_profile_v48_v64_generation_physical_result_v23.py',
  'occurrences': 1,
  'old': 'scripts/ci/run_current_profile_v42_generation_physical_result_v23.py'},
 {'new': 'current-v48-v64-generation-physical-result-v23-',
  'occurrences': 1,
  'old': 'current-v42-generation-physical-result-v23-'},
 {'new': '          mkdir -m 700 "$EVIDENCE"\n'
         '          python3 -B scripts/ci/hia_current_inputs_workflow_v48_v63.py '
         '--hydrate-historical-git --expected-head "$EXPECTED_HEAD" --output '
         '"$EVIDENCE/historical-git-source.json"\n'
         '          python3 -B scripts/ci/hia_current_source_successor_v64.py --hydrate-source-git '
         '--expected-head "$EXPECTED_HEAD" --output "$EVIDENCE/source-successor-git.json"\n'
         '          python3 -B scripts/ci/hia_current_workflow_v42.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase before --output "$EVIDENCE/source-scope-before.json"\n'
         '          python3 -B scripts/ci/hia_current_profile_v48_v64.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase before --output "$EVIDENCE/current-profile-before.json"\n',
  'occurrences': 1,
  'old': '          python3 -B scripts/ci/hia_current_workflow_v42.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase before --output "$EVIDENCE/source-scope-before.json"\n'},
 {'new': '          python3 -B scripts/ci/hia_current_workflow_v42.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase after --output "$EVIDENCE/source-scope-after.json"\n'
         '          python3 -B scripts/ci/hia_current_profile_v48_v64.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase after --before "$EVIDENCE/current-profile-before.json" \\\n'
         '            --output "$EVIDENCE/current-profile-after.json"\n',
  'occurrences': 1,
  'old': '          python3 -B scripts/ci/hia_current_workflow_v42.py --expected-head '
         '"$EXPECTED_HEAD" \\\n'
         '            --phase after --output "$EVIDENCE/source-scope-after.json"\n'}]
WORKFLOW_PREFIX_IDENTITY = {'bytes': 4707, 'sha256': '1822d8e7310b2956e5a4a25e0b8d0ea56a558529eccd53d33fc804fb89300b59'}


def require(condition, message):
    if not condition:
        raise ValueError("Current V23/V64 profile: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact(actual, expected, message):
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate relation or interval JSON field")
        result[key] = value
    return result


def physical(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def regular(root, name):
    require(type(name) is str and name and not name.startswith("/")
            and all(part not in ("", ".", "..") for part in name.split("/"))
            and not any(c in name for c in "\0\r\n\\"),
            "noncanonical source path")
    root = Path(root).resolve(strict=True)
    path = root / name
    before = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1, "linked or nonregular source: " + name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        require(physical(os.fstat(fd)) == physical(before), "source changed before open: " + name)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        require(physical(os.fstat(fd)) == physical(before)
                and physical(path.lstat()) == physical(before), "source changed while read: " + name)
    finally:
        os.close(fd)
    return raw, stat.S_IMODE(before.st_mode)


def git(root, *arguments):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", *arguments],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)


def tracked(root, expected_head, name):
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
            "immutable triggering head required")
    raw, mode = regular(root, name)
    records = [row for row in git(root, "ls-tree", "-z", expected_head, "--", name).split(b"\0")
               if row]
    require(len(records) == 1, "source has no unique actual Git blob: " + name)
    header, actual_name = records[0].split(b"\t", 1)
    git_mode, kind, oid = header.decode("ascii").split()
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                           usedforsecurity=False).hexdigest()
    require(actual_name.decode("utf-8") == name and kind == "blob"
            and git_mode in ("100644", "100755") and observed == oid
            and mode == int(git_mode[-3:], 8),
            "source bytes or complete mode differ from actual Git: " + name)
    return raw


def job_bytes(raw, name):
    text = raw.decode("utf-8")
    require(text.count("\njobs:\n") == 1, "one complete workflow jobs mapping required")
    jobs = text.split("\njobs:\n", 1)[1]
    headers = list(re.finditer(r"^  ([a-z0-9-]+):\n", jobs, re.MULTILINE))
    found = [i for i, match in enumerate(headers) if match.group(1) == name]
    require(len(found) == 1, "the complete retained native job is absent or duplicated")
    index = found[0]
    end = headers[index + 1].start() if index + 1 < len(headers) else len(jobs)
    return jobs[headers[index].start():end].encode("utf-8")


def apply_edits(raw, edits):
    text = raw.decode("utf-8")
    for row in edits:
        require(type(row) is dict and set(row) == {"old", "new", "occurrences"}
                and type(row["old"]) is str and row["old"]
                and type(row["new"]) is str and row["new"]
                and type(row["occurrences"]) is int and row["occurrences"] > 0
                and text.count(row["old"]) == row["occurrences"],
                "ambiguous or incomplete successor source edit")
        text = text.replace(row["old"], row["new"])
    return text.encode("utf-8")


def render_driver(raw, relation):
    require(set(relation) == {"retained_driver", "retained_identity", "current_driver",
                             "current_identity", "current_schema", "edits"},
            "complete driver relation fields required")
    exact(relation["edits"], DRIVER_EDITS, "native driver changes exceed current admission and namespace")
    require(relation["retained_driver"] == RETAINED_DRIVER
            and relation["current_driver"] == DRIVER and relation["current_schema"] == PROFILE_SCHEMA,
            "driver source or namespace differs")
    exact(identity(raw), relation["retained_identity"], "complete prior V42 driver changed")
    current = apply_edits(raw, relation["edits"])
    exact(identity(current), relation["current_identity"], "complete successor driver identity differs")
    return current


def render_workflow(raw, relation):
    require(set(relation) == {"retained_path", "retained_identity", "retained_job",
                             "retained_job_identity", "current_path", "current_identity",
                             "source_job", "prefix", "prefix_identity", "edits",
                             "runtime_job_timeout_minutes", "native_command_timeout_seconds",
                             "retained_native_jobs_unchanged"},
            "complete workflow relation fields required")
    require(relation["retained_path"] == RETAINED_WORKFLOW
            and relation["current_path"] == WORKFLOW and relation["retained_job"] == NATIVE_JOB
            and relation["source_job"] == SOURCE_JOB,
            "workflow source or job namespace differs")
    exact({key: relation[key] for key in (
        "runtime_job_timeout_minutes", "native_command_timeout_seconds", "retained_native_jobs_unchanged")},
        {"runtime_job_timeout_minutes": 30, "native_command_timeout_seconds": 300,
         "retained_native_jobs_unchanged": 27}, "original budgets or retained job obligations changed")
    exact(identity(raw), relation["retained_identity"], "complete original 27-job workflow changed")
    original = job_bytes(raw, NATIVE_JOB)
    exact(identity(original), relation["retained_job_identity"], "complete prior native job changed")
    exact(relation["edits"], WORKFLOW_EDITS, "workflow changed outside its explicit current route")
    require(type(relation["prefix"]) is str, "complete new source-job prefix required")
    prefix = relation["prefix"].encode("utf-8")
    exact(identity(prefix), WORKFLOW_PREFIX_IDENTITY, "new source-control job changed")
    exact(relation["prefix_identity"], WORKFLOW_PREFIX_IDENTITY, "new source-job identity differs")
    current = prefix + apply_edits(original, relation["edits"])
    exact(identity(current), relation["current_identity"], "complete current workflow identity differs")
    return current


def source_files(profile=PROFILE, root=ROOT):
    require(profile == PROFILE, "this successor admits only the complete V23 profile")
    return tuple(dict.fromkeys((*retained.source_files(profile, root), *OWN_FILES, *ADMISSION_FILES)))


def source_relation(profile=PROFILE, root=ROOT):
    root = Path(root).resolve(strict=True)
    require(profile == PROFILE
            and Path(retained.__file__).resolve(strict=True) == root / retained.HELPER
            and Path(compat.__file__).resolve(strict=True) == root / CURRENT_COMPAT,
            "profile or source-admission helper belongs to another checkout")
    previous = retained.source_relation(profile, root)
    document = json.loads(regular(root, RELATIONS)[0], object_pairs_hook=unique)
    require(set(document) == {"schema", "input_schema", "graph_schema", "metadata_schema",
                             "historical_execution_qualifies_current", "runtime_obligations_changed",
                             "profiles", "workflow"}
            and document["schema"] == SCHEMA and document["input_schema"] == INPUT_SCHEMA
            and document["graph_schema"] == GRAPH_SCHEMA and document["metadata_schema"] == METADATA_SCHEMA
            and document["historical_execution_qualifies_current"] is False
            and document["runtime_obligations_changed"] is False
            and set(document["profiles"]) == {PROFILE}, "complete single-profile current relation required")
    relation = document["profiles"][PROFILE]
    exact(relation["retained_identity"], previous["current_identity"],
          "the complete prior adapter relation is not retained")
    require(regular(root, DRIVER)[0] == render_driver(regular(root, RETAINED_DRIVER)[0], relation),
            "actual new driver exceeds its complete source relation")
    require(regular(root, WORKFLOW)[0] ==
            render_workflow(regular(root, RETAINED_WORKFLOW)[0], document["workflow"]),
            "actual new workflow exceeds its complete source relation")
    return document


def admit_pair(prepared, namespace=compat):
    selected = namespace.input_profile(prepared)
    require(selected["input_schema"] == INPUT_SCHEMA
            and prepared["producer_graph"]["schema"] == GRAPH_SCHEMA,
            "only the genuine current V48/V64 input/graph pair is admitted")
    namespace.metadata_profile(prepared["producer_graph"], prepared.get("producer_metadata"))
    return prepared


def reader_and_sources(profile, root, expected_head):
    root = Path(root).resolve(strict=True)
    require(root == ROOT and Path(__file__).resolve(strict=True) == root / SELF
            and git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "current admission requires its own immutable triggering checkout")
    source_relation(profile, root)
    captured = {name: tracked(root, expected_head, name) for name in source_files(profile, root)}
    namespace = types.ModuleType("trnm_current_v23_v64_compat")
    namespace.__file__ = str(root / CURRENT_COMPAT)
    exec(compile(captured[CURRENT_COMPAT], namespace.__file__, "exec", dont_inherit=True),
         namespace.__dict__)
    reader = namespace.load_reader(root, expected_head)
    return reader, namespace, captured


def unchanged_sources(profile, root, expected_head, captured):
    require(captured == {name: tracked(root, expected_head, name) for name in source_files(profile, root)}
            and git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "current profile admission source changed during its actual interval")


def load_inputs(profile, receipt, root, expected_head):
    reader, namespace, captured = reader_and_sources(profile, root, expected_head)
    prepared, env = reader.load_inputs(receipt, root, expected_head)
    admit_pair(prepared, namespace)
    require(not any(value for name, value in env.items()
                    if re.match(r"TRNM_V[0-9]+_GRAPH_TEST_", name)),
            "native execution cannot consume a synthetic graph control")
    unchanged_sources(profile, root, expected_head, captured)
    return prepared, env


def capture(root, expected_head):
    reader, _, captured = reader_and_sources(PROFILE, root, expected_head)
    source = reader.source_snapshot(root, expected_head)
    for name, raw in captured.items():
        exact(source["sources"].get(name), identity(raw),
              "new or retained route source escaped the complete actual snapshot: " + name)
    unchanged_sources(PROFILE, root, expected_head, captured)
    return source


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require((args.phase == "after") == (args.before is not None),
            "only the after phase requires its complete actual before interval")
    output = args.output.absolute()
    require(output.parent.resolve(strict=True) == output.parent
            and not output.is_relative_to(ROOT) and not output.exists() and not output.is_symlink(),
            "fresh canonical external source evidence required")
    value = {"schema": SOURCE_SCHEMA, "profile": PROFILE, "phase": args.phase,
             "expected_head": args.expected_head, "status": "FAIL",
             "source_controls_are_native_qualification": False,
             "historical_execution_qualifies_current": False, "production_activation": False}
    try:
        value["snapshot"] = capture(ROOT, args.expected_head)
        if args.before is not None:
            before = json.loads(args.before.read_bytes(), object_pairs_hook=unique)
            require(before.get("schema") == SOURCE_SCHEMA and before.get("profile") == PROFILE
                    and before.get("phase") == "before" and before.get("status") == "PASS_SOURCE"
                    and before.get("expected_head") == args.expected_head
                    and before.get("source_controls_are_native_qualification") is False,
                    "missing or foreign complete source-before observation")
            exact(value["snapshot"], before["snapshot"], "actual current source interval changed")
        value["status"] = "PASS_SOURCE"
    except Exception as error:
        value["error"] = repr(error)
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({key: value[key] for key in ("schema", "profile", "phase", "status")}, sort_keys=True))
    return 0 if value["status"] == "PASS_SOURCE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
