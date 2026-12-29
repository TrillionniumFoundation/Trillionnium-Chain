"""Expose retained Worker guards without silently dropping opaque suites.

Discovery checks the fixed provider and source roster but executes no guard.
A proxy succeeds only after the unchanged original runner has executed its
complete family and returned every exact identity without failures or skips.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import threading
import types
import unittest

PROVIDER = "hia/tests/worker_audit_verified_fourteenth_parent.py"
PROVIDER_PIN = (17862, "1c343f419ace584a21c84e802cde17f1bfd0d5fc50e064126832ab676316cb5a")
PROVIDER_MODULE = "hia.tests.worker_audit_verified_fourteenth_parent"
TRANSITION = "hia/tests/worker_history_current_to_leaf_v1.json"
TRANSITION_PIN = (2691, "1b7954deb3bcb80c5c5e4ce24da40e073ca84ae39f257d9950ba404e75932ff6")
LEAF_COMMIT = "fb533828c6ea15e9711baea9df7b2a43748490c7"
LEAF_TREE = "fc734d01b51d0d0423bc7ce84b8b2b191ca05120"
SOURCE_NAMES = (
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
)
RESULT_FIELDS = ("run", "passed", "failures", "errors", "skipped",
                 "expected_failures", "unexpected_successes")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def regular(root, relative, expected):
    root = Path(root)
    rel = Path(relative)
    require(type(relative) is str and relative and not rel.is_absolute()
            and ".." not in rel.parts and str(rel) == relative,
            "Worker historical source path escapes its root")
    path = root / relative
    require(root.resolve(strict=True) == root and path.resolve(strict=True) == path,
            "Worker historical partition source is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and not stat.S_IMODE(before.st_mode) & 0o7022,
            "Worker historical partition source is not one safe regular file")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        require(stamp(opened) == stamp(before), "Worker historical source changed while opening")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        require(stamp(os.fstat(fd)) == stamp(before),
                "Worker historical source changed while reading")
    finally:
        os.close(fd)
    after = path.lstat()
    require(stamp(before) == stamp(after)
            and (len(raw), hashlib.sha256(raw).hexdigest()) == tuple(expected),
            "Worker historical partition source differs: " + relative)
    return raw, stamp(after)


def original_module(root):
    captured = regular(root, PROVIDER, PROVIDER_PIN)
    module = types.ModuleType("_trnm_partition_verified_fourteenth_original")
    module.__file__ = str(root / PROVIDER)
    module.__package__ = "hia.tests"
    exec(compile(captured[0], module.__file__, "exec", dont_inherit=True), module.__dict__)
    require(Path(module.ROOT).resolve() == root,
            "Worker historical projection belongs to another source root")
    require(regular(root, PROVIDER, PROVIDER_PIN) == captured,
            "Worker historical partition provider changed during loading")
    return module, captured


def roster(root, kind, original):
    from hia.tests.worker_history_roster_v1 import derive_rosters
    require(type(kind) is str and kind in original.KINDS,
            "Unknown Worker historical partition family")
    families, captured = derive_rosters(root, regular)
    record = families[kind]
    filename, count = original.KINDS[kind]
    require((filename, count) == (record["source_filename"], record["count"]),
            "Worker historical provider differs from its static source authority")
    relative = "hia/tests/" + filename
    require((len(captured[relative][0]), hashlib.sha256(captured[relative][0]).hexdigest())
            == tuple(original.ACTIVE_TESTS[filename]),
            "Worker historical active entry source differs")
    return record["names"], relative, captured[relative]


def validate_report(actual, names):
    require(type(actual) is dict and set(actual) == set(RESULT_FIELDS),
            "Worker historical result fields differ")
    require(type(actual["run"]) is int and actual["run"] == len(names)
            and type(actual["passed"]) is list
            and all(type(value) is str for value in actual["passed"])
            and len(actual["passed"]) == len(set(actual["passed"])) == len(names)
            and set(actual["passed"]) == set(names),
            "Worker historical real passed roster differs")
    require(all(type(actual[key]) is int and actual[key] == 0
                for key in RESULT_FIELDS[2:]),
            "Worker historical execution was not an unqualified pass")
    return actual


def execute_original(root, kind, original):
    return run_projected_family(root, kind, original)


class _Family:
    def __init__(self, root, kind, original, provider_capture, names, source_name, source_capture):
        self.root, self.kind, self.original = root, kind, original
        self.provider_capture, self.names = provider_capture, names
        self.source_name, self.source_capture = source_name, source_capture
        self.lock = threading.RLock()
        self.attempted = False
        self.report = None
        self.error = None

    def require_real_success(self, name):
        require(name in self.names, "Unknown retained Worker historical test identity")
        with self.lock:
            if not self.attempted:
                self.attempted = True
                try:
                    require(regular(self.root, PROVIDER, PROVIDER_PIN) == self.provider_capture,
                            "Worker historical provider changed before execution")
                    source_pin = self.original.ACTIVE_TESTS[self.source_name.rsplit("/", 1)[1]]
                    require(regular(self.root, self.source_name, source_pin) == self.source_capture,
                            "Worker historical test source changed before execution")
                    require(roster(self.root, self.kind, self.original)
                            == (self.names, self.source_name, self.source_capture),
                            "Worker historical static authority changed before execution")
                    actual = execute_original(self.root, self.kind, self.original)
                    validate_report(actual, self.names)
                    require(regular(self.root, PROVIDER, PROVIDER_PIN) == self.provider_capture
                            and regular(self.root, self.source_name, source_pin) == self.source_capture,
                            "Worker historical source interval changed during execution")
                    require(roster(self.root, self.kind, self.original)
                            == (self.names, self.source_name, self.source_capture),
                            "Worker historical static authority changed during execution")
                    self.report = actual
                except BaseException as error:
                    self.error = error
            if self.error is not None:
                raise self.error
            require(self.report is not None and name in self.report["passed"],
                    "No real Worker historical execution supports this result")


class _HistoricalCase(unittest.TestCase):
    def __init__(self, family, name):
        super().__init__("runTest")
        self.family, self.name = family, name

    def id(self):
        return self.name

    def __str__(self):
        return self.name

    def shortDescription(self):
        return None

    def runTest(self):
        self.family.require_real_success(self.name)


def expand_verified_suite(suite):
    import importlib
    retained = importlib.import_module(PROVIDER_MODULE)
    require(type(suite) is retained.VerifiedFourteenthSuite,
            "Unsupported opaque Worker historical suite implementation")
    root = Path(suite.root).absolute()
    require(root == Path(__file__).resolve().parents[2]
            and Path(retained.__file__).resolve() == root / PROVIDER,
            "Worker historical suite belongs to another checkout")
    original, provider_capture = original_module(root)
    require(type(suite).__bases__ == (unittest.TestSuite,)
            and set(vars(suite)) == {"_tests", "_removed_tests", "root", "kind"}
            and suite._tests == [] and type(suite._removed_tests) is int
            and suite._removed_tests == 0,
            "Worker historical suite carries unreviewed behavior")
    for method in ("__init__", "countTestCases", "run"):
        actual = getattr(type(suite), method)
        fixed = getattr(original.VerifiedFourteenthSuite, method)
        require(type(actual) is types.FunctionType and actual.__code__ == fixed.__code__
                and actual.__defaults__ == fixed.__defaults__
                and actual.__kwdefaults__ == fixed.__kwdefaults__
                and actual.__globals__ is retained.__dict__,
                "Worker historical suite implementation differs")
    names, source_name, source_capture = roster(root, suite.kind, original)
    require(type(suite.countTestCases()) is int and suite.countTestCases() == len(names),
            "Worker historical suite changed its declared count")
    family = _Family(root, suite.kind, original, provider_capture, names, source_name, source_capture)
    return tuple(_HistoricalCase(family, name) for name in names)


def strict_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, "Duplicate Worker historical transition field")
            value[key] = item
        return value
    def constant(value):
        raise ValueError("Non-finite Worker historical JSON value: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def checked_identity(value):
    require(type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and type(value["sha256"]) is str
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
            "Worker historical source identity fields differ")
    return value


def current_to_leaf(name, raw, row):
    require(name in SOURCE_NAMES and type(raw) is bytes,
            "Unknown Worker historical source transition")
    require(type(row) is dict and set(row) == {"current", "leaf", "leaf_git_blob", "inverse"},
            "Worker historical source transition fields differ")
    require(identity(raw) == checked_identity(row["current"]),
            "Current Worker source does not match its finite history transition: " + name)
    checked_identity(row["leaf"])
    require(type(row["leaf_git_blob"]) is str
            and re.fullmatch(r"[0-9a-f]{40}", row["leaf_git_blob"]) is not None,
            "Worker historical Git blob identity differs")
    original = raw
    previous_stop = 0
    require(type(row["inverse"]) is list and row["inverse"],
            "Worker historical source transition is empty")
    for edit in row["inverse"]:
        require(type(edit) is dict and set(edit) == {"start", "stop", "current", "leaf"}
                and type(edit["start"]) is int and type(edit["stop"]) is int
                and previous_stop <= edit["start"] <= edit["stop"] <= len(original)
                and type(edit["current"]) is str and type(edit["leaf"]) is str
                and edit["current"] != edit["leaf"]
                and original[edit["start"]:edit["stop"]] == edit["current"].encode(),
                "Worker historical inverse region differs: " + name)
        previous_stop = edit["stop"]
    for edit in reversed(row["inverse"]):
        raw = raw[:edit["start"]] + edit["leaf"].encode() + raw[edit["stop"]:]
    require(identity(raw) == row["leaf"],
            "Complete Worker historical leaf identity differs: " + name)
    git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                           usedforsecurity=False).hexdigest()
    require(git_blob == row["leaf_git_blob"],
            "Worker historical leaf differs from its genuine Git blob")
    return raw


def material_snapshot(root, original):
    material = original.fixture_sources(root)
    stamps = {}
    for name, raw in sorted(material.items()):
        read, stamp_value = regular(root, name, (len(raw), hashlib.sha256(raw).hexdigest()))
        require(read == raw, "Worker historical material changed while collecting")
        stamps[name] = stamp_value
    require(original.fixture_sources(root) == material,
            "Worker historical material roster changed while collecting")
    return material, stamps


def require_material_interval(root, original, captured):
    require(material_snapshot(root, original) == captured,
            "Current Worker source bytes, modes or identities changed during historical execution")


def run_projected_family(root, kind, original):
    import sys
    import tempfile
    transition_raw, transition_stamp = regular(root, TRANSITION, TRANSITION_PIN)
    transition = strict_json(transition_raw)
    require(type(transition) is dict
            and set(transition) == {"schema", "sources", "leaf_commit", "leaf_tree"}
            and transition["schema"] == "trnm.worker-history.current-to-leaf.v1"
            and type(transition["sources"]) is dict
            and set(transition["sources"]) == set(SOURCE_NAMES)
            and transition["leaf_commit"] == LEAF_COMMIT and transition["leaf_tree"] == LEAF_TREE,
            "Worker historical finite transition authority differs")
    legacy = original.projection.leaf_integration.contract(root)
    require(all(transition["sources"][name]["leaf"] == legacy["sources"][name]["current"]
                for name in SOURCE_NAMES),
            "Worker historical target does not match the unchanged legacy guard")
    captured = material_snapshot(root, original)
    material, stamps = captured
    recovered = {name: current_to_leaf(name, material[name], transition["sources"][name])
                 for name in SOURCE_NAMES}
    with tempfile.TemporaryDirectory(prefix="trnm-worker-current-history-") as temporary:
        parent = Path(temporary).resolve()
        for name, raw in material.items():
            require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                    "Worker historical materialization path escapes its root")
            target = parent / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(recovered.get(name, raw))
            os.chmod(target, stat.S_IMODE(stamps[name][2]))
        original.projection.capture(parent)
        try:
            report = original.run_kind(parent, kind)
        finally:
            require_material_interval(root, original, captured)
            require(regular(root, TRANSITION, TRANSITION_PIN) == (transition_raw, transition_stamp),
                    "Current Worker transition authority changed during historical execution")
    print("Worker historical source projection: " + json.dumps({
        "kind": kind, "actual_methods": report["run"],
        "transition_sha256": TRANSITION_PIN[1], "leaf_commit": transition["leaf_commit"],
        "current_source_unchanged": True, "whole_worker_qualified": False},
        sort_keys=True), file=sys.stderr, flush=True)
    return report
