#!/usr/bin/env python3
"""Execute retained positives on genuine complete history and keep current refusals.

The original test sources, method bodies, assertions and result streams remain
unchanged. A retained rejection is reported as a rejection, alongside a separate
historical positive and an actual V64 source admission. None certifies native
execution, the Worker donor transition, or production activation.
"""
from __future__ import annotations
import argparse
import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import traceback
import hia_current_profiles_current_v48_v64 as profiles

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/test_hia_current_profile_retained_controls_v48_v64.py"
SCHEMA = "trnm.retained-source-controls.current-v48-v64.v1"
CHECKOUTS = {"v42-final": {
    "head": "2976afcf61a3498feea180aef5f1a2926b16d995",
    "tree": "36fe205973054de44320335cfe8460d2e99b5924",
    "tracked_files": 52597,
    "tracked_bytes": 8143949649,
}}
GRAPH_CONTROL = "test_hia_exact_ci_graph_v42.py"
CURRENT_GRAPH_CONTROL = "test_hia_current_cargo_graph_v48_v64.py"
CURRENT_PINS = {
    "test_generation_witness_owned_transport_current_v3.py": {
        "bytes": 16884,
        "sha256": "b7bdbebdd28f1089dcad69ca49dd07e88b3b1d163a65216727d3f9c910bd05e3"
    },
    "test_worker_current_graph_v12.py": {
        "bytes": 31116,
        "sha256": "b5d6a9d04af1119d93c70f631624aefda65f93a71966e0eb775bdd37c27c0618"
    },
    "test_hia_release_unsigned_current_v6.py": {
        "bytes": 14986,
        "sha256": "22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c"
    },
    "test_hia_exact_ci_graph_v42.py": {
        "bytes": 27444,
        "sha256": "c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0"
    }
}
POSITIVES = {
    "test_generation_witness_owned_transport_current_v3.py": {
        "current": {
            "bytes": 16884,
            "sha256": "b7bdbebdd28f1089dcad69ca49dd07e88b3b1d163a65216727d3f9c910bd05e3"
        },
        "historical": {
            "bytes": 15959,
            "sha256": "990674de6abc30b1353f1d15a0d91de67d780b030fbe912abc4a6c216110dabf"
        },
        "count": 15,
        "methods": {
            "CompleteHistoricalAndCurrentScope.test_actual_b84_documents_belong_to_v41_and_current_documents_require_v42": {
                "bytes": 1357,
                "sha256": "fe319bf830f14b373289cfe75fd3f8357dfb7edffad92044a57f8f76518d27d7",
                "error": "ValueError: V42 producer graph: the V33 lock bytes changed"
            }
        }
    },
    "test_worker_current_graph_v12.py": {
        "current": {
            "bytes": 31116,
            "sha256": "b5d6a9d04af1119d93c70f631624aefda65f93a71966e0eb775bdd37c27c0618"
        },
        "historical": {
            "bytes": 31116,
            "sha256": "b5d6a9d04af1119d93c70f631624aefda65f93a71966e0eb775bdd37c27c0618"
        },
        "count": 37,
        "methods": {
            "SourceControls.test_current_actual_cargo_graph_uses_the_distinct_v42_authority": {
                "bytes": 322,
                "sha256": "2d805ddb92d8d9c231b3514632e33f96583796c4a769d768454fa50c9584a1d7",
                "error": "ValueError: V42 producer graph: the V33 lock bytes changed"
            },
            "SourceControls.test_actual_worker_and_type_git_rosters_equal_the_genuine_donor": {
                "bytes": 1361,
                "sha256": "a027742e5d3c1260a961837a21f54a8e4081bc5ca7bba28299292329af7ae42d",
                "error": "ValueError: Complete original Worker/types source and test roster changed"
            }
        }
    },
    "test_hia_release_unsigned_current_v6.py": {
        "current": {
            "bytes": 14986,
            "sha256": "22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c"
        },
        "historical": {
            "bytes": 14986,
            "sha256": "22dba92db32f9bbba85ee4da866b04d7ecf600f95e1d7adf7ee9c6407d851f5c"
        },
        "count": 17,
        "methods": {
            "ReleaseNamespaceMigrationControls.test_genuine_dca_graph_passes_v41_and_actual_current_graph_is_refused": {
                "bytes": 1343,
                "sha256": "ba0e274d3fc25592d488039a66021ed8cc4e56898e96ba606cdf03ae5ad118b3",
                "error": "ValueError: V42 producer graph: the V33 lock bytes changed"
            },
            "ReleaseCurrentSourceControls.test_actual_tracked_reader_admits_only_current_v42_documents": {
                "bytes": 655,
                "sha256": "9235b69d25580867400e27da21e9d265d7073d350273edda468965fb63ae6e7c",
                "error": "ValueError: V42 producer graph: the V33 lock bytes changed"
            }
        }
    }
}
ROUTED_CONTROLS = (*POSITIVES, GRAPH_CONTROL)
require = profiles.require
identity = profiles.identity

def required_checkouts(control_names):
    require(all(type(name) is str for name in control_names), "Invalid retained control name")
    return ("v42-final",) if set(control_names) & set(ROUTED_CONTROLS) else ()

def clean_environment(*, historical=False):
    env = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_COUNT"):
        require(not env.get(name), "Foreign Git context: " + name)
    if historical:
        for name in list(env):
            if name in ("PYTHONPATH", "PYTHONHOME", "PYTHONPYCACHEPREFIX") or re.fullmatch(
                    r"TRNM_V[0-9]+_GRAPH_TEST_.*", name):
                env.pop(name)
    env.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C", LANG="C", NO_COLOR="1")
    return env

def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *args],
        cwd=root, env=clean_environment(historical=True), stderr=subprocess.PIPE, timeout=60)

def physical(info):
    return {name: getattr(info, name) for name in
            ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
             "st_size", "st_mtime_ns", "st_ctime_ns")}

def file_identity(path, *, expected_oid=None, expected_mode=None):
    require(path.resolve(strict=True) == path, "Linked historical source: " + str(path))
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "Historical source must be an independent regular file: " + str(path))
    if expected_mode is not None:
        require(stat.S_IMODE(before.st_mode) == int(expected_mode[-3:], 8),
                "Historical source mode changed: " + str(path))
    sha = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
    size = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        require(physical(os.fstat(stream.fileno())) == physical(before),
                "Historical descriptor differs: " + str(path))
        while True:
            raw = stream.read(1024 * 1024)
            if not raw:
                break
            size += len(raw); sha.update(raw); blob.update(raw)
        require(physical(os.fstat(stream.fileno())) == physical(before),
                "Historical source changed while reading: " + str(path))
    require(physical(path.lstat()) == physical(before) and size == before.st_size,
            "Historical source changed after reading: " + str(path))
    require(expected_oid is None or blob.hexdigest() == expected_oid,
            "Historical file is not its genuine Git blob: " + str(path))
    return {"bytes": size, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest(),
            "mode": stat.S_IMODE(before.st_mode), "physical": physical(before)}

def tree_entries(raw):
    result = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = name.decode("utf-8")
        require(kind == "blob" and mode in ("100644", "100755")
                and re.fullmatch(r"[0-9a-f]{40}", oid)
                and name not in result and Path(name).as_posix() == name
                and not name.startswith("/") and ".." not in Path(name).parts,
                "Unexpected genuine historical Git tree entry")
        result[name] = (mode, oid)
    return result

def historical_checkout(root):
    root = Path(root).absolute()
    require(root.resolve(strict=True) == root and root.is_dir()
            and root != ROOT and not root.is_relative_to(ROOT)
            and not ROOT.is_relative_to(root),
            "Historical source must be a complete independent checkout")
    spec = CHECKOUTS["v42-final"]
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "HEAD").decode().strip() == spec["head"]
            and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == spec["tree"],
            "Historical source has another genuine Git head or tree")
    raw = git(root, "ls-tree", "-r", "-z", spec["head"])
    entries = tree_entries(raw)
    require(len(entries) == spec["tracked_files"], "Historical checkout is incomplete")
    stage = git(root, "ls-files", "--stage", "-z")
    wanted = b"".join((mode + " " + oid + " 0\t" + name).encode() + b"\0"
                      for name, (mode, oid) in entries.items())
    require(stage == wanted, "Historical index differs from its entire committed tree")
    flags = git(root, "ls-files", "-v", "-z")
    require(flags == b"".join(b"H " + name.encode() + b"\0" for name in entries),
            "Historical sources are sparse, assumed unchanged, or otherwise omitted")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Historical checkout has local changes")
    names = set()
    for base, directories, files in os.walk(root, followlinks=False):
        at = Path(base)
        if at == root:
            directories[:] = [name for name in directories if name != ".git"]
        require(all(not (at / name).is_symlink() for name in directories),
                "Historical checkout contains a linked directory")
        names.update((at / name).relative_to(root).as_posix() for name in files)
    require(names == set(entries), "Historical physical source is not the complete tracked tree")
    source = {name: file_identity(root / name, expected_oid=oid, expected_mode=mode)
              for name, (mode, oid) in entries.items()}
    require(sum(row["bytes"] for row in source.values()) == spec["tracked_bytes"],
            "Historical complete source byte count differs")
    index = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "index").decode().strip())
    result = {"head": spec["head"], "tree": spec["tree"], "root": str(root),
              "git_tree": identity(raw), "git_index": identity(index.read_bytes()),
              "git_stage": identity(stage), "git_flags": identity(flags),
              "sources": source, "complete_tracked_files": len(source)}
    require(git(root, "rev-parse", "HEAD").decode().strip() == spec["head"]
            and git(root, "ls-files", "--stage", "-z") == stage
            and git(root, "ls-files", "-v", "-z") == flags
            and not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Historical Git interval changed")
    return result

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return {"path": str(path), **identity(raw)}

def save_compressed(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    packed = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(packed)
    return {"path": str(path), **identity(packed), "decoded": identity(raw)}

def test_methods(raw):
    text = raw.decode("utf-8")
    result = {}
    for owner in ast.parse(text).body:
        if isinstance(owner, ast.ClassDef):
            for node in owner.body:
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    name = owner.name + "." + node.name
                    require(name not in result, "Duplicate original test method")
                    result[name] = ast.get_source_segment(text, node).encode()
    return result

def test_label(method, owner):
    # Both original Python unittest label forms are accepted; the method and
    # class names must still exactly match the frozen source roster.
    fields = owner.split(".")
    require(fields and fields[0] == "__main__", "Unexpected original test module")
    fields = fields[1:]
    if fields and fields[-1] == method:
        fields.pop()
    require(len(fields) == 1, "Unexpected original test class")
    return fields[0] + "." + method

def original_unittest_outcome(stderr, roster, expected_errors):
    text = stderr.decode("utf-8")
    rows = {}
    for match in re.finditer(r"(?m)^(test_[A-Za-z0-9_]+) \(([^)\n]+)\) \.\.\. (ok|ERROR|FAIL|skipped .*)$", text):
        label = test_label(match.group(1), match.group(2))
        require(label not in rows, "Duplicate original unittest result")
        rows[label] = match.group(3)
    require(set(rows) == set(roster), "The complete original unittest method roster was not executed")
    counts = re.findall(r"(?m)^Ran ([0-9]+) tests? in [0-9.]+s$", text)
    require(counts == [str(len(roster))], "The original unittest count changed")
    error_rows = {name for name, status in rows.items() if status == "ERROR"}
    require(error_rows == set(expected_errors)
            and all(status == ("ERROR" if name in expected_errors else "ok")
                    for name, status in rows.items()),
            "An original method failed for an unreviewed reason")
    sections = re.split(r"(?m)^={70}\n", text)[1:]
    failures = {}
    for block in sections:
        header = re.match(r"(ERROR|FAIL): (test_[A-Za-z0-9_]+) \(([^)\n]+)\)\n", block)
        require(header is not None and header.group(1) == "ERROR",
                "An original result contains an unexpected failure section")
        label = test_label(header.group(2), header.group(3))
        require(label in expected_errors and label not in failures,
                "An unreviewed original method was rejected")
        trace = block[header.end():]
        require("\nTraceback (most recent call last):\n" in trace,
                "The original refusal has no complete traceback")
        final = trace.split("\n" + "-" * 70 + "\n", 1)[0].rstrip().splitlines()[-1]
        require(final == expected_errors[label],
                "The original rejection is not the reviewed exact failure: " + label)
        failures[label] = {"kind": "ERROR", "exception": final}
    require(set(failures) == set(expected_errors), "Original refusal traceback is incomplete")
    if expected_errors:
        require(re.findall(r"(?m)^FAILED \(([^)\n]+)\)$", text)
                == ["errors=" + str(len(expected_errors))],
                "The original unsuccessful result changed")
    else:
        require(re.findall(r"(?m)^OK$", text) == ["OK"] and "FAILED (" not in text,
                "The original positive test suite did not pass")
    return {"tests_run": len(rows), "successful_original_methods": len(rows) - len(failures),
            "original_failures": failures, "original_result": "FAIL" if failures else "PASS"}

def command(output, label, argv, cwd, *, historical=False):
    folder = output / "commands" / label
    folder.mkdir(parents=True, exist_ok=False)
    env = clean_environment(historical=historical)
    started = time.monotonic()
    with (folder / "stdout.raw").open("xb") as stdout, (folder / "stderr.raw").open("xb") as stderr:
        result = subprocess.run(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr, check=False)
    rec = {"argv": argv, "cwd": str(cwd), "exit_code": result.returncode,
           "seconds": time.monotonic() - started,
           "inner_timeout_added": False,
           "historical_python_path_isolated": historical,
           "original_workflow_outer_budget_retained": True,
           "stdout": identity((folder / "stdout.raw").read_bytes()),
           "stderr": identity((folder / "stderr.raw").read_bytes())}
    save(folder / "command.json", rec)
    return rec, (folder / "stdout.raw").read_bytes(), (folder / "stderr.raw").read_bytes()

def current_original(control):
    relative = "scripts/ci/" + control
    raw, mode = profiles.regular(ROOT, relative)
    require(identity(raw) == CURRENT_PINS[control] and stat.S_IMODE(mode) == 0o644,
            "The retained current test source changed")
    head = git(ROOT, "rev-parse", "HEAD").decode().strip()
    tracked = git(ROOT, "ls-tree", "-z", head, "--", relative)
    wanted = ("100644 blob " + hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
              + "\t" + relative).encode() + b"\0"
    require(tracked == wanted, "The original current control is not its actual committed source")
    return raw, head

def historical_methods(control, historical_root, current_raw, output):
    spec = POSITIVES[control]
    path = historical_root / "scripts/ci" / control
    raw = path.read_bytes()
    require(identity(raw) == spec["historical"], "The original historical test source changed")
    old_methods, current_methods = test_methods(raw), test_methods(current_raw)
    for name, expected in spec["methods"].items():
        pin = {key: expected[key] for key in ("bytes", "sha256")}
        require(name in old_methods and name in current_methods
                and old_methods[name] == current_methods[name]
                and identity(old_methods[name]) == pin,
                "A retained positive method changed: " + name)
    rec, stdout, stderr = command(output, "genuine-historical-positives",
        [sys.executable, "-B", str(path), "-v", *spec["methods"]], historical_root, historical=True)
    require(rec["exit_code"] == 0, "A genuine complete historical positive failed")
    observed = original_unittest_outcome(stderr, set(spec["methods"]), {})
    return {"status": "PASS_ACTUAL_GENUINE_HISTORY_POSITIVES",
            "complete_historical_head": CHECKOUTS["v42-final"]["head"],
            "unchanged_method_count": len(spec["methods"]), "observed": observed,
            "command": rec, "qualifies_current_native": False}

def original_current_refusals(control, current_raw, output, arguments):
    spec = POSITIVES[control]
    methods = test_methods(current_raw)
    require(len(methods) == spec["count"]
            and set(spec["methods"]) <= set(methods),
            "The complete retained method roster changed")
    errors = {name: row["error"] for name, row in spec["methods"].items()}
    rec, stdout, stderr = command(output, "original-current-unchanged-suite",
        [sys.executable, "-B", str(ROOT / "scripts/ci" / control), *arguments], ROOT)
    require(rec["exit_code"] == 1, "The original current rejection changed its exit status")
    outcome = original_unittest_outcome(stderr, methods, errors)
    return {"status": "EXPECTED_SPECIFIC_ORIGINAL_CURRENT_REFUSALS",
            "original_status": "FAIL", "command": rec, "observed": outcome,
            "original_tests_relabelled_pass": False}

def actual_current_source_admission():
    head = git(ROOT, "rev-parse", "HEAD").decode().strip()
    reader = profiles.compat.load_reader(ROOT, head)
    graph, authority = reader.producer_graph(ROOT, head)
    require(graph["schema"] == profiles.GRAPH_SCHEMA
            and type(graph["workspace_members"]) is int and graph["workspace_members"] == 30
            and type(graph["registry_packages"]) is int and graph["registry_packages"] == 162
            and graph["runtime_equivalence_claimed"] is False
            and Path(authority.__file__).resolve(strict=True)
                == ROOT / "scripts/ci/hia_current_cargo_graph_v48_v64.py",
            "Actual current V64 source graph admission failed")
    relations = profiles.reviewed_relations(ROOT, require_complete=True)
    for name in relations["profiles"]:
        profiles.source_relation(name, ROOT)
    return {"status": "PASS_ACTUAL_CURRENT_V64_SOURCE_GRAPH",
            "actual_current_head": head, "graph": graph,
            "current_input_reader": profiles.compat.CURRENT_READER_IDENTITY,
            "source_profile_relations": len(relations["profiles"]),
            "source_component_relations": len(relations["components"]),
            "actual_cargo_metadata_executed": False, "native_execution_qualified": False,
            "worker_current_lineage_qualified": False}

def original_graph_controls(historical_root, current_raw, output, arguments):
    require("--metadata" not in arguments and "--document-fixture" not in arguments
            and "--root" not in arguments, "Retained source routing cannot alter original graph inputs")
    original, stdout, stderr = command(output, "original-current-graph-refusal",
        [sys.executable, "-B", str(ROOT / "scripts/ci" / GRAPH_CONTROL), *arguments], ROOT)
    text = stderr.decode("utf-8")
    require(original["exit_code"] == 1
            and "Traceback (most recent call last):" in text
            and text.rstrip().splitlines()[-1] == "ValueError: V42 producer graph: the V33 lock bytes changed"
            and not re.search(r"(?m)^Ran [0-9]+ tests?", text),
            "Original graph source refusal was not its exact reviewed pre-test rejection")
    path = historical_root / "scripts/ci" / GRAPH_CONTROL
    require(path.read_bytes() == current_raw,
            "The full original graph control differs in the genuine historical checkout")
    historical_result = output / "historical-graph-original.json"
    historical, stdout, stderr = command(output, "genuine-historical-full-graph-controls",
        [sys.executable, "-B", str(path), "-v", "--result", str(historical_result)],
        historical_root, historical=True)
    require(historical["exit_code"] == 0, "The full original historical graph source controls failed")
    value = profiles.strict_json(historical_result.read_bytes())
    require(value.get("status") == "PASS" and value.get("schema") == "trnm.v42.cargo-document-controls.v1"
            and value.get("input_provenance") == "actual-git-baseline"
            and value.get("workspace_members") == 29 and value.get("registry_packages") == 162
            and type(value.get("tests_run")) is int and value["tests_run"] > 0
            and value.get("errors") == 0 and value.get("failures") == 0
            and value.get("actual_cargo_metadata_executed") is False
            and value.get("native_consumer_executed") is False and value.get("public_qualified") is False,
            "The full genuine historical graph result is incomplete")
    current_result = output / "current-graph-v64.json"
    actual, stdout, stderr = command(output, "actual-current-v64-full-source-controls",
        [sys.executable, "-B", str(ROOT / "scripts/ci" / CURRENT_GRAPH_CONTROL),
         "-v", "--result", str(current_result)], ROOT)
    require(actual["exit_code"] == 0, "The actual current V64 full source controls failed")
    current = profiles.strict_json(current_result.read_bytes())
    require(current.get("status") == "PASS" and current.get("tests_run") == 107
            and type(current.get("tests_run")) is int and current.get("errors") == 0
            and current.get("failures") == 0 and current.get("actual_cargo_metadata_executed") is False,
            "The full current V64 source-control result is incomplete")
    return {"original_current": {"original_status": "FAIL", "command": original,
                "exact_refusal": text.rstrip().splitlines()[-1], "tests_run": 0},
            "historical_positive": {"command": historical, "result": value},
            "current_positive": {"command": actual, "result": current},
            "original_tests_relabelled_pass": False}

def original_arguments(control, values):
    values = list(values)
    if values and values[0] == "--":
        values.pop(0)
    if control in POSITIVES:
        require(values in (["-v"], ["--verbose"]),
                "Every original retained unittest method must run without filtering")
    else:
        require(values and values[0] in ("-v", "--verbose"),
                "Original graph control verbosity changed")
        require(len(values) == 1 or (len(values) == 3 and values[1] == "--result"),
                "Original source graph invocation changed")
        if len(values) == 3:
            result = Path(values[2]).absolute()
            require(not result.exists() and not result.is_relative_to(ROOT),
                    "Original result path must be fresh external evidence")
    return values

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", choices=ROUTED_CONTROLS, required=True)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    output = args.output.absolute()
    require(output.parent.resolve(strict=True) == output.parent
            and not output.exists() and not output.is_relative_to(ROOT),
            "Retained source control evidence must be fresh and external")
    historical_root = (args.historical_root / "v42-final").absolute()
    require(not output.is_relative_to(historical_root),
            "Historical evidence cannot change the genuine checkout")
    arguments = original_arguments(args.control, args.arguments)
    output.mkdir(mode=0o700)
    report = {"schema": SCHEMA, "status": "FAIL", "control": args.control,
              "historical_execution_qualifies_current": False,
              "original_tests_relabelled_pass": False,
              "native_execution_performed": False, "production_activation": False}
    before = None
    current_raw = None
    try:
        current_raw, head = current_original(args.control)
        report["current_source_head"] = head
        report["original_current_control"] = identity(current_raw)
        before = historical_checkout(historical_root)
        report["historical_source_before"] = save_compressed(
            output / "complete-historical-source-before.json.gz", before)
        preflight, _, _ = command(output, "genuine-historical-dev-audit",
            ["bash", "scripts/project-preflight.sh", "--audit"], historical_root, historical=True)
        require(preflight["exit_code"] == 0, "Genuine historical project preflight failed")
        report["historical_preflight"] = preflight
        if args.control in POSITIVES:
            # First preserve the complete original current run and its concrete
            # refusal. A general exception never counts as a retained result.
            report["original_current"] = original_current_refusals(
                args.control, current_raw, output, arguments)
            report["historical_positive"] = historical_methods(
                args.control, historical_root, current_raw, output)
        else:
            report.update(original_graph_controls(historical_root, current_raw, output, arguments))
        report["actual_current_positive"] = actual_current_source_admission()
        after = historical_checkout(historical_root)
        report["historical_source_after"] = save_compressed(
            output / "complete-historical-source-after.json.gz", after)
        require(after == before, "The complete genuine historical source or Git context changed")
        report["complete_historical_source_and_git_unchanged"] = True
        final_raw, final_head = current_original(args.control)
        require(final_head == head and final_raw == current_raw,
                "Original current source or actual HEAD changed")
        report["original_current_test_and_head_unchanged"] = True
        report["status"] = "PASS_SEPARATE_RETAINED_POSITIVES_SPECIFIC_REFUSALS_AND_CURRENT_SOURCE"
    except BaseException as exc:
        report["failure"] = repr(exc)
        report["traceback"] = traceback.format_exc()
        if before is not None and "historical_source_after" not in report:
            try:
                after = historical_checkout(historical_root)
                report["historical_source_after"] = save_compressed(
                    output / "complete-historical-source-after.json.gz", after)
                report["complete_historical_source_and_git_unchanged"] = after == before
            except BaseException as observation:
                report["final_historical_observation_failure"] = repr(observation)
    save(output / "result.json", report)
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
                      "control": args.control, "result": str(output / "result.json")}))
    return 0 if report["status"].startswith("PASS_") else 1

if __name__ == "__main__":
    raise SystemExit(main())
