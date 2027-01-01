"""Run the unchanged named-29 clock source controls in an explicit historical view.

Current thirty-member inputs and all their physical identities stay separate.
This is source/audit testing, never current native or complete Worker qualification.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tomllib

from hia.platform.worker_profiles_successor_v5 import clock_preflight_v2 as current

ROOT = Path(__file__).resolve().parents[2]
SELF = "hia/tests/worker_clock_named29_historical_view_v1.py"
DATA = "hia/tests/worker_clock_named29_historical_sources_v1.json"
MODULE = "hia.tests.test_worker_clock_preflight"
STAGE = "genuine-9aaaf2f5-named-clock-29-source-only"
SCHEMA = "trnm.worker-clock-named29-historical-source-view.v1"
ANCHOR = {'commit': '9aaaf2f508101d6547aa94aeebb917460863f80c', 'tree': 'c56e642067c719491b41c2c04dc41e4a83be859a'}
DATA_PIN = {'bytes': 107237, 'sha256': '635a77b4caef49f8bb027c89147f8ac5ad8ca650976c44a9b177cc2fe6495e19'}
FIXED = {'hia/platform/qualification_preflight.py': {'bytes': 1904, 'sha256': '5e870ef20c2feb0eeb2408398172e6089b2143a9b5d1163326fea76e70d21c2a'}, 'hia/platform/worker_clock/preflight.py': {'bytes': 13548, 'sha256': '92156cfe1ed70f683c946933a04c29e0fbd3a4c3aeda7446a98bef44c32e0b79'}, 'hia/platform/worker_clock/workspace-roster-v1.json': {'bytes': 4073, 'sha256': '02474d29d6d99fc66f632689fab061151b3b4a8e5c3c0899b42631225d18f809'}, 'hia/platform/worker_profiles_successor_v5/clock_preflight_v2.py': {'bytes': 14769, 'sha256': '3886039a7413d4f71081b1a14d3c7b76e27dbb348fc9caef0ed2fdb3cf3ac97e'}, 'hia/platform/worker_profiles_successor_v5/clock_workspace_roster_v2.json': {'bytes': 4513, 'sha256': '60f8cb94b4b6b07610758d92b16d0221610aee1362b1600d450c8a3c94deb9a4'}, 'hia/tests/test_worker_clock_preflight.py': {'bytes': 16107, 'sha256': '7b7ea8caa78f2de16981b3b9d39821257fa5a11c8d9aed37e9ed1c780ade3c7a'}}
METHODS = ('hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_actual_read_only_audit_round_trip_and_old_reader_remains_strict', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_audit_count_type_project_mode_and_policy_are_not_substitutable', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_current_named_inventory_workspace_and_every_package_match', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_duplicate_json_keys_and_executing_or_historical_helper_changes_refuse', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_duplicate_missing_and_wrong_inventory_entries_are_refused', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_evidence_aliases_missing_snapshot_and_raw_duplicates_refuse', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_execution_deadline_kills_group_and_preserves_output', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_failure_receipts_timeouts_and_stderr_are_preserved', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_receipt_metadata_stream_binding_and_identity_types_are_strict', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_same_count_substitution_cannot_replace_a_versioned_named_member', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_source_drift_during_audit_is_retained_and_refused', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_source_files_parent_directories_and_root_aliases_are_refused', 'hia.tests.test_worker_clock_preflight.WorkerClockPreflight.test_workspace_duplicate_exclusion_and_package_identity_are_refused')
VIEW_RETAINED = ("hia/platform/worker_clock/preflight.py",
                 "hia/platform/worker_clock/workspace-roster-v1.json",
                 "hia/tests/test_worker_clock_preflight.py")
LOAD_ORDER = ("hia.platform.qualification_preflight",
              "hia.platform.worker_clock.preflight", MODULE)
RECORD_FIELDS = frozenset(("schema", "stage", "module", "root", "view_root", "methods",
    "current_source", "current_nonobject_git", "historical_anchor", "view_source",
    "view_nonobject_git", "source_provenance", "original_audit_timeout_seconds",
    "current_native_qualified", "whole_worker_qualified", "complete_historical_checkout_claimed"))
LOADED = Path(__file__).read_bytes()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    need(type(raw) is bytes, "Complete byte input required")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()


def document(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "Duplicate historical-view JSON field")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("Non-finite historical-view JSON value: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def same(left, right, message):
    need(left == right and encoded(left) == encoded(right), message)


def physical(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns, value.st_uid, value.st_gid]


def canonical(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "Canonical existing historical-view path required")
    for item in (path, *path.parents):
        need(not item.is_symlink(), "Historical-view path alias refused")
    return path


def relative(name):
    need(type(name) is str and name and not any(c in name for c in "\\\r\n\0"),
         "Canonical historical-view source name required")
    value = PurePosixPath(name)
    need(bool(value.parts) and name != "." and not value.is_absolute() and str(value) == name
         and all(part not in (".", "..", ".git") for part in value.parts),
         "Historical-view source cannot escape its root")
    return name


def read(path):
    path = canonical(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "Single-link regular historical-view file required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(physical(os.fstat(stream.fileno())) == physical(before), "Historical-view open owner changed")
        raw = stream.read()
        need(physical(os.fstat(stream.fileno())) == physical(before), "Historical-view held owner changed")
    need(physical(path.lstat()) == physical(before) and len(raw) == before.st_size,
         "Historical-view file changed during read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                 "git_blob": blob(raw), "physical": physical(before)}


def capture(root, names):
    result = {}
    for name in sorted(names):
        relative(name)
        raw, row = read(root / name)
        need(row["mode"] in (0o644, 0o755), "Source mode is outside the exact Git permission classes")
        result[name] = row
    return result


def verify_rows(rows):
    need(type(rows) is dict and rows, "Complete physical source map required")
    for name, row in rows.items():
        relative(name)
        need(type(row) is dict and set(row) == {"bytes", "sha256", "mode", "git_blob", "physical"},
             "Exact physical source row required")
        values = row["physical"]
        need(type(values) is list and len(values) == 9 and all(type(v) is int for v in values),
             "Full nine physical fields must be integers")
        need(type(row["bytes"]) is int and row["bytes"] >= 0 and row["bytes"] == values[4]
             and type(row["mode"]) is int and row["mode"] == stat.S_IMODE(values[2])
             and row["mode"] in (0o644, 0o755) and stat.S_ISREG(values[2]) and values[3] == 1,
             "Physical source row fields disagree")
        need(type(row["sha256"]) is str and len(row["sha256"]) == 64
             and type(row["git_blob"]) is str and len(row["git_blob"]) == 40,
             "Complete source digests required")


def environment():
    value = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    value.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                 GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                 GIT_ATTR_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
    return value


def git(root, *arguments):
    process = subprocess.run(["git", "--no-replace-objects", "--no-optional-locks", *arguments],
        cwd=root, env=environment(), stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    need(process.returncode == 0,
         "Actual historical-view Git command refused: " + repr(arguments) + "\n"
         + process.stderr.decode("utf-8", errors="replace"))
    return process.stdout


def git_context(root):
    directory = canonical(Path(git(root, "rev-parse", "--absolute-git-dir").decode().strip()))
    files, directories = {}, {}
    for parent, children, names in os.walk(directory, followlinks=False):
        folder = canonical(Path(parent))
        directories[folder.relative_to(directory).as_posix()] = physical(folder.lstat())
        if folder == directory:
            children[:] = [name for name in children if name != "objects"]
        for name in children:
            need(stat.S_ISDIR(canonical(folder / name).lstat().st_mode), "Git directory alias refused")
        for name in names:
            raw, row = read(folder / name)
            files[(folder / name).relative_to(directory).as_posix()] = row
    alternate = directory / "objects/info/alternates"
    if alternate.exists() or alternate.is_symlink():
        files["objects/info/alternates"] = read(alternate)[1]
    return {"directory": str(directory), "files": files, "directories": directories,
            "head": git(root, "rev-parse", "HEAD").decode().strip(),
            "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "stage": identity(git(root, "ls-files", "--stage", "-z")),
            "refs": identity(git(root, "for-each-ref", "--format=%(refname) %(objectname)"))}


def current_source(root):
    root = canonical(root)
    need(root == ROOT and Path(__file__).resolve(strict=True) == root / SELF,
         "Historical-view helper belongs to another source root")
    need(Path(current.__file__).resolve(strict=True) == root / "hia/platform/worker_profiles_successor_v5/clock_preflight_v2.py",
         "Current thirty-member reader has a foreign origin")
    need(read(root / SELF)[0] == LOADED, "Executing historical-view helper changed")
    for name, expected in FIXED.items():
        raw, row = read(root / name)
        same(identity(raw), expected, "Frozen original clock source changed: " + name)
        need(row["mode"] == 0o644, "Frozen original clock source mode changed")
    data_raw, data_row = read(root / DATA)
    same(identity(data_raw), DATA_PIN, "Frozen genuine historical capsule changed")
    need(data_row["mode"] == 0o644, "Historical capsule source mode changed")
    observed = current.capture_roster(root)
    need(len(observed["packages"]) == 30, "Exact original current thirty-member roster required")
    names = set(observed["source"]) | {SELF, DATA, "hia/tests/test_worker_clock_preflight.py"}
    rows = capture(root, names)
    for name, expected in observed["source"].items():
        same({k: rows[name][k] for k in ("bytes", "sha256")}, expected,
             "Current named source changed during physical capture")
    return {"files": rows, "named_current_source": observed}


def capsule(root):
    raw = read(root / DATA)[0]
    same(identity(raw), DATA_PIN, "Frozen genuine historical capsule changed")
    value = document(raw)
    need(encoded(value) == raw and type(value) is dict and set(value) == {
        "schema", "stage", "anchor", "files", "genuine_source_observation", "complete_package_observation"},
        "Exact historical capsule fields required")
    need(value["schema"] == "trnm.worker-clock-named29-genuine-source-capsule.v1"
         and value["stage"] == STAGE and value["anchor"] == ANCHOR,
         "Exact genuine named-29 source anchor required")
    rows = value["files"]
    need(type(rows) is dict and len(rows) == 36, "Complete genuine named-29 audit source closure required")
    files = {}
    for name, row in rows.items():
        relative(name)
        need(type(row) is dict and set(row) == {"bytes", "sha256", "mode", "git_blob", "data_base64"}
             and type(row["bytes"]) is int and row["bytes"] > 0
             and type(row["mode"]) is int and row["mode"] in (0o644, 0o755),
             "Exact complete historical source row required")
        body = base64.b64decode(row["data_base64"], validate=True)
        same(identity(body), {k: row[k] for k in ("bytes", "sha256")}, "Historical source bytes changed")
        need(blob(body) == row["git_blob"], "Historical Git blob differs")
        files[name] = (body, row["mode"])
    roster = document(read(root / "hia/platform/worker_clock/workspace-roster-v1.json")[0])
    expected = {"PROJECT_ID", "PROJECT_BOUNDARY.json", "scripts/project-preflight.sh",
        "scripts/ci/project_boundary.py", "config/portability-inventory-v1.json",
        "trillionnium/Cargo.toml", "hia/platform/qualification_preflight.py"}
    expected.update(row["path"] + "/Cargo.toml" for row in roster["packages"])
    need(set(files) == expected and len(roster["packages"]) == 29
         and roster["source_commit"] == ANCHOR["commit"], "Historical named source domain differs")
    inventory = document(files["config/portability-inventory-v1.json"][0])
    names = {row["name"] for row in roster["packages"]}
    need(len(inventory["packages"]) == 29
         and {row["package"] for row in inventory["packages"]} == names,
         "Genuine historical inventory does not match the retained named roster")
    workspace = tomllib.loads(files["trillionnium/Cargo.toml"][0].decode())["workspace"]
    need(len(workspace["members"]) == 29
         and set(workspace["members"]) == {"crates/" + name for name in names}
         and workspace.get("exclude", []) == [], "Historical Cargo workspace differs")
    for row in roster["packages"]:
        package = tomllib.loads(files[row["path"] + "/Cargo.toml"][0].decode())["package"]
        need(package["name"] == row["name"] and package["version"] == row["version"],
             "Historical named package identity differs")
    return value, files


def genuine(root, value, files):
    raw = git(root, "cat-file", "commit", ANCHOR["commit"])
    need(hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == ANCHOR["commit"]
         and raw.splitlines()[0] == ("tree " + ANCHOR["tree"]).encode(),
         "Actual historical commit or tree differs")
    entries_raw = git(root, "ls-tree", "-r", "-z", ANCHOR["commit"], "--", *sorted(files))
    entries = {}
    for line in entries_raw.split(b"\0"):
        if not line:
            continue
        header, name = line.split(b"\t")
        mode, kind, digest = header.decode().split(" ")
        name = name.decode()
        need(name in files and name not in entries and kind == "blob"
             and mode in ("100644", "100755"), "Genuine historical source entry differs")
        expected = value["files"][name]
        need(digest == expected["git_blob"] and int(mode, 8) == (stat.S_IFREG | expected["mode"]),
             "Historical source Git mode or complete blob differs")
        need(git(root, "cat-file", "blob", digest) == files[name][0],
             "Historical source is not the actual genuine Git blob")
        entries[name] = {"mode": mode, "git_blob": digest, **identity(files[name][0])}
    need(set(entries) == set(files), "Missing genuine historical source member")
    return {"anchor": dict(ANCHOR), "commit_raw": identity(raw),
            "tree_entries_raw": identity(entries_raw), "entries": entries,
            "original_git_timeout_seconds": 30, "network_hydration": False}


def write_new(path, raw, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    canonical(path.parent)
    need(not path.exists() and not path.is_symlink(), "Fresh source-view destination required")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
    saved, row = read(path)
    need(saved == raw and row["mode"] == mode, "Historical-view write readback differs")


def inventory(root):
    names = []
    for parent, children, files in os.walk(root, followlinks=False):
        folder = canonical(Path(parent))
        if folder == root:
            children[:] = [name for name in children if name != ".git"]
        for name in children:
            need(stat.S_ISDIR(canonical(folder / name).lstat().st_mode), "View directory alias refused")
        names.extend((folder / name).relative_to(root).as_posix() for name in files)
    return capture(root, names)


def provenance(root, historical):
    result = {name: {"kind": "genuine-historical-Git-source", "commit": ANCHOR["commit"],
        "git_blob": row["git_blob"], "mode": row["mode"], "bytes": row["bytes"], "sha256": row["sha256"]}
        for name, row in historical["files"].items()}
    for name in VIEW_RETAINED:
        raw, row = read(root / name)
        result[name] = {"kind": "unchanged-retained-reader-or-test", **identity(raw),
                        "git_blob": row["git_blob"], "mode": row["mode"]}
    return result


def prepare(root, output, module):
    need(__debug__ and not os.environ.get("PYTHONOPTIMIZE"), "Optimized historical validation refused")
    need(module == MODULE, "Module has no declared historical clock view")
    root = canonical(root)
    output = Path(output)
    canonical(output.parent)
    need(output.is_absolute() and not output.exists() and not output.is_symlink()
         and not output.is_relative_to(root) and not root.is_relative_to(output),
         "Fresh external historical clock output required")
    before = current_source(root)
    before_git = git_context(root)
    data, files = capsule(root)
    anchor = genuine(root, data, files)
    current_names = set(before["named_current_source"]["packages"])
    old_names = {row["name"] for row in document(read(root / "hia/platform/worker_clock/workspace-roster-v1.json")[0])["packages"]}
    need(current_names == old_names | {current.REVIEWED_ADDED_PACKAGE["name"]}
         and len(current_names - old_names) == 1, "Exact original current-to-historical named relation required")
    execution = dict(files)
    execution.update({name: (read(root / name)[0], 0o644) for name in VIEW_RETAINED})
    output.mkdir(mode=0o700)
    view = output / "source"
    view.mkdir(mode=0o700)
    objects = Path(git(root, "rev-parse", "--git-path", "objects").decode().strip())
    objects = objects if objects.is_absolute() else root / objects
    canonical(objects)
    git(view, "init", "-q", "-b", "feature/chain-clock-historical-source")
    write_new(view / ".git/objects/info/alternates", (str(objects) + "\n").encode(), 0o644)
    git(view, "remote", "add", "origin", "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git")
    git(view, "update-ref", "refs/heads/feature/chain-clock-historical-source", ANCHOR["commit"])
    for name, (raw, mode) in sorted(execution.items()):
        write_new(view / name, raw, mode)
    rows = inventory(view)
    need(set(rows) == set(execution) and len(rows) == 39, "Complete historical source-view domain differs")
    view_git = git_context(view)
    need(view_git["head"] == ANCHOR["commit"] and view_git["tree"] == ANCHOR["tree"],
         "Historical view must retain its genuine commit and tree")
    record = {"schema": SCHEMA, "stage": STAGE, "module": module, "root": str(root),
        "view_root": str(view), "methods": list(METHODS), "current_source": before,
        "current_nonobject_git": before_git, "historical_anchor": anchor,
        "view_source": rows, "view_nonobject_git": view_git,
        "source_provenance": provenance(root, data), "original_audit_timeout_seconds": 30,
        "current_native_qualified": False, "whole_worker_qualified": False,
        "complete_historical_checkout_claimed": False}
    same(current_source(root), before, "Current source changed while preparing historical view")
    same(git_context(root), before_git, "Current nonobject Git changed while preparing historical view")
    verify(record, root=root, module=module)
    return record


def verify(record, *, root, module):
    root = canonical(root)
    need(type(record) is dict and set(record) == RECORD_FIELDS, "Exact historical-view record fields required")
    need(record["schema"] == SCHEMA and record["stage"] == STAGE and module == MODULE
         and record["module"] == module and record["root"] == str(root),
         "Historical source-view role or root differs")
    need(record["current_native_qualified"] is False and record["whole_worker_qualified"] is False
         and record["complete_historical_checkout_claimed"] is False
         and type(record["original_audit_timeout_seconds"]) is int
         and record["original_audit_timeout_seconds"] == 30, "Historical source-only scope differs")
    same(record["methods"], list(METHODS), "Complete original thirteen-method roster differs")
    need(type(record["current_source"]) is dict
         and set(record["current_source"]) == {"files", "named_current_source"},
         "Complete current source capture required")
    verify_rows(record["current_source"]["files"])
    verify_rows(record["view_source"])
    same(current_source(root), record["current_source"], "Current source full-nine interval changed")
    same(git_context(root), record["current_nonobject_git"], "Current nonobject Git interval changed")
    view = canonical(Path(record["view_root"]))
    need(not view.is_relative_to(root) and not root.is_relative_to(view), "Historical source view overlaps current root")
    data, files = capsule(root)
    same(genuine(root, data, files), record["historical_anchor"], "Genuine historical source binding changed")
    expected = dict(files)
    expected.update({name: (read(root / name)[0], 0o644) for name in VIEW_RETAINED})
    actual = inventory(view)
    need(set(actual) == set(expected) and len(actual) == 39, "Historical source-view file domain changed")
    same(actual, record["view_source"], "Historical source-view full-nine interval changed")
    for name, (raw, mode) in expected.items():
        body, row = read(view / name)
        need(body == raw and row["mode"] == mode, "Complete historical execution source differs")
    same(git_context(view), record["view_nonobject_git"], "Historical nonobject Git interval changed")
    same(provenance(root, data), record["source_provenance"], "Historical/current source provenance changed")
    return record


@contextmanager
def activate(record, *, root, module):
    need(sys.dont_write_bytecode and not sys.flags.optimize,
         "Historical clock activation requires -B and unoptimized Python")
    verify(record, root=root, module=module)
    root = canonical(root)
    view = canonical(Path(record["view_root"]))
    missing = object()
    modules, attributes = {}, {}
    for name in LOAD_ORDER:
        parent_name, attribute = name.rsplit(".", 1)
        parent = importlib.import_module(parent_name)
        previous = sys.modules.get(name, missing)
        if previous is not missing:
            need(Path(previous.__file__).resolve(strict=True) == root / (name.replace(".", "/") + ".py"),
                 "Foreign preloaded original clock module refused")
        modules[name] = previous
        attributes[name] = (parent, attribute, getattr(parent, attribute, missing))
    old_environment = dict(os.environ)
    old_bytecode_setting = sys.dont_write_bytecode
    original_error = None
    try:
        sys.dont_write_bytecode = True
        os.environ.clear()
        os.environ.update(environment_from_saved(old_environment))
        for name in LOAD_ORDER:
            path = view / (name.replace(".", "/") + ".py")
            spec = importlib.util.spec_from_file_location(name, path)
            need(spec is not None and spec.loader is not None, "Original clock module cannot be loaded")
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[name] = loaded
            parent, attribute, _ = attributes[name]
            setattr(parent, attribute, loaded)
            raw, observed = read(path)
            same(observed, record["view_source"][name.replace(".", "/") + ".py"],
                 "Historical module changed before exact-byte loading")
            exec(compile(raw, str(path), "exec", dont_inherit=True), loaded.__dict__)
            need(Path(loaded.__file__).resolve(strict=True) == path, "Original clock module origin differs")
        test = sys.modules[MODULE]
        need(test.ROOT == view, "Original clock test did not select its natural source root")
        yield test
    except BaseException as error:
        original_error = error
        raise
    finally:
        for name in reversed(LOAD_ORDER):
            previous = modules[name]
            if previous is missing:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
            parent, attribute, previous_attribute = attributes[name]
            if previous_attribute is missing:
                if hasattr(parent, attribute):
                    delattr(parent, attribute)
            else:
                setattr(parent, attribute, previous_attribute)
        sys.dont_write_bytecode = old_bytecode_setting
        os.environ.clear()
        os.environ.update(old_environment)
        try:
            verify(record, root=root, module=module)
        except BaseException as error:
            if original_error is None:
                raise
            original_error.add_note("Historical clock final interval also failed: " + repr(error))


def environment_from_saved(saved):
    value = {k: v for k, v in saved.items() if not k.startswith("GIT_")}
    value.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                 GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                 GIT_ATTR_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
    return value
