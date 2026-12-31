"""Exact current registry/collection successor with unchanged historical guards."""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from hia.platform.worker_clock_aarch64_v1 import static_build as io
from hia.platform.worker_proc_source_v1 import source_history as strict

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_registry_current_v1/"
SELF = HERE + "source_history.py"
CONTRACT = HERE + "source-transition-v2.json"
CONTRACT_SHA256 = 'a5cf3781e36643aeb97e007ebe5c4016fa93a34b3d68fb82ffab3b179587b18e'
BASE = "ef8b3d4c758e222b0cc156601f94078e5a90ef65"
BASE_TREE = "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"
PATHS = ("hia/components.json", "hia/tests/worker_audit_verified_fourteenth_parent.py")
SOURCES = tuple(sorted((
    SELF, CONTRACT, HERE + "derive.py", HERE + "dual_arch.py",
    HERE + "collector.py", HERE + "arm_history.py", HERE + "arm_decisions.py",
    HERE + "arm_collector.py", HERE + "CONTRACT.md",
    HERE + "task.py", HERE + "task_static_build.py", HERE + "task_binding.py",
    HERE + "task-receipt-fixture-v1.json", HERE + "task-receipt-fixture-v2.json",
    HERE + "source-transition.json",
    "hia/tests/test_worker_registry_current_source_history.py",
    "hia/tests/worker_audit_arm_source_view_v1.py",
    "hia/platform/worker_proc_source_v1/publish.py",
    "hia/platform/worker_proc_arm_source_v1/publish.py",
)))
ORIGINAL_SOURCES = ('hia/platform/worker_collector_aarch64_v1/publish.py', 'hia/platform/worker_collector_aarch64_v1/task.py', 'hia/platform/worker_collector_source_v1/publish.py', 'hia/platform/worker_collector_v1/static_build.py', 'hia/platform/worker_decisions_aarch64_v2/source_history.json', 'hia/platform/worker_decisions_aarch64_v2/source_history.py', 'hia/platform/worker_decisions_aarch64_v2/static_build.py', 'hia/platform/worker_group_signal_v1/static_build.py', 'hia/platform/worker_journal_read_framing/static_build.py', 'hia/platform/worker_pidfd_v1/static_build.py', 'hia/platform/worker_pipe_borrowed_v1/static_build.py', 'hia/platform/worker_proc_source_v1/source_history.py', 'hia/platform/worker_profiles_dual_arch_v1/rebind.py', 'hia/platform/worker_profiles_dual_arch_v1/source_roster.json', 'hia/platform/worker_profiles_successor_v6/rebind.py', 'hia/platform/worker_shell_leaf_v1/static_build.py', 'hia/platform/worker_task_lock_aarch64_v1/static_build.py', 'hia/platform/worker_task_lock_aarch64_v1/wide_path_binding.py', 'hia/platform/worker_waitid_v1/static_build.py')
DERIVED_SOURCES = ('hia/platform/worker_registry_current_v1/arm_collector.py', 'hia/platform/worker_registry_current_v1/arm_decisions.py', 'hia/platform/worker_registry_current_v1/arm_history.py', 'hia/platform/worker_registry_current_v1/collector.py', 'hia/platform/worker_registry_current_v1/dual_arch.py', 'hia/platform/worker_registry_current_v1/task.py', 'hia/platform/worker_registry_current_v1/task_static_build.py')
SOURCES = tuple(sorted(set(SOURCES) | set(ORIGINAL_SOURCES) | set(PATHS) | {
    "hia/platform/oracle_id_callable_v1/entry.hepta",
    "hia/platform/confirmation_query_v1/query.hepta",
    "hia/platform/oracle_deviation_callable_v1/entry.hepta",
    "hia/platform/oracle_policy_callable_v1/entry.hepta",
    "hia/platform/oracle_snapshot_guards_callable_v1/entry.hepta",
    "hia/src/oracle/values.hepta", "hia/src/control_plane/core.hepta",
    "hia/src/codec/json_primitives.hepta",
}))
LOADED = Path(__file__).read_bytes()
need, identity, read, put, encoded = io.need, io.identity, io.read, io.put, io.jb


def git(root, *args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, env=env,
                          capture_output=True, check=True, timeout=30).stdout


def canonical_root(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root,
         "canonical current registry source root required")
    return root


def document(root=ROOT):
    root = canonical_root(root)
    raw, pin = read(root / CONTRACT)
    need(pin["mode"] == 0o644 and identity(raw)["sha256"] == CONTRACT_SHA256,
         "frozen current registry transition differs")
    value = strict.exact_json(raw)
    need(encoded(value) == raw and set(value) == {
        "schema", "base_commit", "base_tree", "files", "original_readers",
        "derivations", "arm_additions"},
        "exact current registry transition fields required")
    need(value["schema"] == "trnm.worker-current-registry-transition.v1"
         and value["base_commit"] == BASE and value["base_tree"] == BASE_TREE
         and tuple(value["files"]) == PATHS
         and tuple(sorted(value["original_readers"])) == ORIGINAL_SOURCES
         and tuple(sorted(value["derivations"])) == DERIVED_SOURCES
         and set(value["arm_additions"]) == {"process", "clock", "shell_leaf", "decisions",
                                              "task", "ack", "log", "flush", "snapshot"},
         "exact registry and collection transition required")
    for path, row in value["files"].items():
        strict.validate_row(row)
    need(read(root / SELF)[0] == LOADED, "executing registry reader changed")
    return value


def contract(root=ROOT):
    root = canonical_root(root)
    value = document(root)
    git(root, "merge-base", "--is-ancestor", BASE, "HEAD")
    need(git(root, "rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE,
         "actual registry predecessor tree differs")
    for path, row in value["files"].items():
        raw, pin = read(root / path)
        old = git(root, "show", BASE + ":" + path)
        need(pin["mode"] == 0o644 and identity(old) == row["prior"]
             and strict.project(raw, row, reverse=True) == old
             and strict.project(old, row, reverse=False) == raw,
             "complete current/base registry round trip differs: " + path)
    for path, expected in value["original_readers"].items():
        raw, pin = read(root / path)
        need(pin["mode"] == 0o644 and identity(raw) == expected
             and git(root, "show", BASE + ":" + path) == raw,
             "unchanged original registry reader differs: " + path)
    return value


def python_inputs(root, names):
    from hia.platform.worker_profiles_dual_arch_v1 import rebind as original
    need(Path(root) == original.ROOT, "registry import capture root differs")
    return original.python_inputs(set(names) | set(SOURCES))


def physical(root, names):
    result = {}
    for name in sorted(names):
        path = root / name
        raw, pin = read(path)
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             "owned single-link registry input required")
        result[name] = {
            **pin, "device": info.st_dev, "inode": info.st_ino,
            "nlink": info.st_nlink, "mtime_ns": info.st_mtime_ns,
            "ctime_ns": info.st_ctime_ns,
        }
    return result


def verify_retained(root, captured, retained, *, kind):
    """Run the old guard on only two exact inverse bytes; keep native inputs current."""
    root = canonical_root(root)
    need(root == ROOT and kind in ("x64", "arm"),
         "executing current registry guard root/kind differs")
    from . import derive
    value = contract(root)
    derive.verify(root, value)
    need(set(SOURCES).issubset(captured) and set(PATHS).issubset(captured),
         "complete registry successor import closure required")
    before = physical(root, captured)
    need(all(read(root / name) == item for name, item in captured.items()),
         "current source changed before registry guard")
    frozen = {}
    for path, expected in retained["retained_hia_inputs"].items():
        need(path in captured, "retained input disappeared: " + path)
        raw = captured[path][0]
        old = strict.project(raw, value["files"][path], reverse=True) if path in PATHS else raw
        need(identity(old) == expected,
             "unchanged retained HIA reader or program required: " + path)
        frozen[path] = old
    need(set(PATHS).issubset(frozen) and len(frozen) == 280,
         "complete original 280 retained guards required")
    if kind == "x64":
        program = (
            "import json\n"
            "from hia.platform.worker_profiles_dual_arch_v1 import rebind as old\n"
            "contract,captured,previous=old.inputs()\n"
            "print(json.dumps({'sources':{n:old.identity(v[0]) for n,v in captured.items()},"
            "'native_inverse':{n:old.identity(v) for n,v in previous.items()}},sort_keys=True))\n"
        )
    else:
        program = (
            "import json\nfrom pathlib import Path\n"
            "from hia.platform.worker_decisions_aarch64_v2 import source_history as old\n"
            "from hia.platform.worker_profiles_successor_v6 import decisions_producer as producer\n"
            "sources,proof=old.current_sources(Path.cwd(),producer)\n"
            "print(json.dumps({'sources':sources,'historical_reader_proof':proof},sort_keys=True))\n"
        )
    with tempfile.TemporaryDirectory(prefix="worker-current-registry-proof-") as temporary:
        view = Path(temporary).resolve()
        expected = {}
        for name, (raw, pin) in captured.items():
            data = frozen[name] if name in PATHS else raw
            put(view / name, data, pin["mode"])
            expected[name] = (data, {**pin, **identity(data)})
        tool_paths = []
        if kind == "arm":
            package = importlib.import_module("hepta")
            tool_paths.append(str(Path(package.__file__).resolve().parents[1]))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(view), *tool_paths]),
                   PYTHONDONTWRITEBYTECODE="1", GIT_NO_REPLACE_OBJECTS="1",
                   GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
        completed = subprocess.run([sys.executable, "-B", "-c", program], cwd=view,
                                   env=env, capture_output=True, timeout=180)
        need(completed.returncode == 0,
             "unchanged original registry guard refused exact two-file proof:\n"
             + completed.stdout.decode(errors="replace") + completed.stderr.decode(errors="replace"))
        observed = strict.exact_json(completed.stdout)
        sources = observed["sources"]
        need(set(frozen).issubset(sources) and set(sources).issubset(expected)
             and all(sources[name] == identity(expected[name][0]) for name in sources),
             "complete actual original guard source map differs")
        need(all(read(view / name) == item for name, item in expected.items()),
             "owned original guard proof view changed")
    need(physical(root, captured) == before
         and all(read(root / name) == item for name, item in captured.items()),
         "physical current registry interval changed during original guard")
    return {
        "schema": "trnm.worker-current-registry-actual-original-guard.v1",
        "kind": kind, "transition": {"path": CONTRACT, **identity(read(root / CONTRACT)[0])},
        "original_guard_count": 280, "original_source_count": len(sources),
        "current_source_count": len(captured),
        "exact_inverse_paths": list(PATHS),
        "current_inputs": {name: identity(captured[name][0]) for name in PATHS},
        "original_inputs": {name: identity(frozen[name]) for name in PATHS},
        "original_guard_stdout": identity(completed.stdout),
        "original_guard_stderr": identity(completed.stderr),
        "original_guard_stdout_utf8": completed.stdout.decode(),
        "original_guard_stderr_utf8": completed.stderr.decode(),
        "original_guard_returncode": completed.returncode,
        "physical_current_interval_unchanged": True,
        "native_source_registry_and_collection_bytes_restored": False,
        "historical_guard_is_current_native_qualification": False,
    }


def binding(sources, root=ROOT):
    root = canonical_root(root)
    value = contract(root)
    from . import derive
    derive.verify(root, value)
    need(set(SOURCES).issubset(sources) and set(PATHS).issubset(sources),
         "complete published registry successor source closure required")
    pins = {name: {key: sources[name][key] for key in ("bytes", "sha256")}
            for name in (*PATHS, CONTRACT, SELF, HERE + "derive.py")}
    need(pins[CONTRACT] == identity(read(root / CONTRACT)[0])
         and all(pins[name] == value["files"][name]["current"] for name in PATHS),
         "published current registry transition source identity differs")
    return {
        "schema": "trnm.worker-current-registry-publication-binding.v1",
        "base_commit": BASE, "base_tree": BASE_TREE,
        "transition": {"path": CONTRACT, **pins[CONTRACT]},
        "reader": {"path": SELF, **pins[SELF]},
        "derivation_reader": {"path": HERE + "derive.py", **pins[HERE + "derive.py"]},
        "current_inputs": {name: pins[name] for name in PATHS},
        "original_inputs": {name: value["files"][name]["prior"] for name in PATHS},
        "original_reader_bytes_preserved": True,
        "original_280_guard_runs_in_exact_two_file_proof": True,
        "native_compilation_uses_current_registry_and_collection": True,
        "historical_guard_result_is_current_native_qualification": False,
    }


def arm_additions(profile, root=ROOT):
    value = document(root)
    need(profile in value["arm_additions"], "unreviewed ARM registry profile")
    names = value["arm_additions"][profile]
    need(isinstance(names, list) and names == sorted(set(names)) and names
         and all(isinstance(name, str) and name and not name.startswith("/")
                 and ".." not in Path(name).parts and "\\" not in name
                 and not name.startswith("trillionnium/crates/trnm-sqlite-io-boundary/native/")
                 for name in names),
         "exact finite ARM registry source additions required")
    return set(names)


def attach_history(root, view):
    """Give an owned execution view the actual source Git history without changing refs upstream."""
    root, view = canonical_root(root), canonical_root(view)
    need(not view.is_relative_to(root) and not root.is_relative_to(view),
         "independent current execution history view required")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    objects = Path(git(root, "rev-parse", "--git-path", "objects").decode().strip())
    objects = (objects if objects.is_absolute() else root / objects).resolve(strict=True)
    destination = view / ".git/objects/info/alternates"
    need(not destination.exists(), "fresh execution history alternate required")
    put(destination, (str(objects) + "\n").encode(), 0o600)
    shallow = Path(git(root, "rev-parse", "--git-path", "shallow").decode().strip())
    shallow = shallow if shallow.is_absolute() else root / shallow
    if shallow.exists():
        put(view / ".git/shallow", read(shallow)[0], 0o600)
    git(view, "update-ref", "refs/heads/feature/chain-hia-native", head)
    need(git(view, "rev-parse", "HEAD").decode().strip() == head
         and git(root, "rev-parse", "HEAD").decode().strip() == head,
         "actual source Git head changed while attaching execution history")
