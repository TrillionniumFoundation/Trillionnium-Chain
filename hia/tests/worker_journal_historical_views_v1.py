"""Explicit historical source fixtures for four retained journal unit modules.

All current-to-stage projections use the unchanged v7 through v2 readers.
The original selected test source and every reader are copied byte for byte.
A historical test observation never qualifies the current native implementation.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

SELF = "hia/tests/worker_journal_historical_views_v1.py"
JOURNAL = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
SCHEMA = "trnm.worker-journal-historical-source-view.v1"
MODULE_STAGES = {
    "hia.tests.test_worker_journal_original_v2": 2,
    "hia.tests.test_worker_journal_original_v4": 4,
    "hia.tests.test_worker_journal_original_v5": 5,
    "hia.tests.test_worker_journal_original_v6": 6,
}
PINS = {
    "hia/tests/worker_journal_original_v2.py": {
        "bytes": 5548,
        "sha256": "ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f"
    },
    "hia/tests/worker_journal_original_v3.py": {
        "bytes": 18231,
        "sha256": "08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719"
    },
    "hia/tests/test_worker_journal_original_v2.py": {
        "bytes": 4975,
        "sha256": "4569266e9e90fe869153c6aa697753eb871f732be30be7888d5607329c24514c"
    },
    "hia/tests/test_worker_journal_original_v4.py": {
        "bytes": 1249,
        "sha256": "7a4594e71a09eecac05c8823739d10ac632fb2dd38007dac1afeaa5a0d8772fe"
    },
    "hia/tests/test_worker_journal_original_v5.py": {
        "bytes": 1249,
        "sha256": "3b7c2540e1b80a0e0a84c0254da965c21336079dc37bee77432519d67d8b4d7a"
    },
    "hia/tests/test_worker_journal_original_v6.py": {
        "bytes": 1286,
        "sha256": "86f33f489bb03f62f9cb064c72cf434d890e399235c91c27bbe6df92ebcbed7d"
    },
    "hia/tests/worker_journal_original_v4.py": {
        "bytes": 4049,
        "sha256": "8fab3f5c879146258fe812d244ba51f7f9fd305c6b5b910042aec62010c10901"
    },
    "hia/tests/worker_journal_original_v5.py": {
        "bytes": 4461,
        "sha256": "7975483389771302965b2be89c08e34e7b2ae13b7ff80166aa4e0fcbaeb21782"
    },
    "hia/tests/worker_journal_original_v6.py": {
        "bytes": 5604,
        "sha256": "4fe416395e84a66b86f405bcb24fbcbcbc652a11de18d5957f0a66cd7148c815"
    },
    "hia/tests/worker_journal_original_v7.py": {
        "bytes": 3847,
        "sha256": "868b0f187f0342e8ae7477196207cb372480e92a65015f11f200caa415827e3d"
    },
    "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs": {
        "bytes": 58857,
        "sha256": "2295c6cc277365b04a67c67642097c532dd547b579a615fbe75f96c5c9bf7621"
    }
}
READERS = tuple("hia.tests.worker_journal_original_v" + str(n) for n in range(2, 8))
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
          "st_mtime_ns", "st_ctime_ns", "st_uid", "st_gid")
_LOADED = Path(__file__).read_bytes()


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def directory(value):
    path = Path(value)
    need(path.is_absolute() and ".." not in path.parts, "Noncanonical journal view directory")
    try:
        for entry in (path, *path.parents):
            need(stat.S_ISDIR(entry.lstat().st_mode), "Aliased journal view directory")
    except OSError as error:
        raise ValueError("Missing journal view directory") from error
    return path


def read(root, name):
    root = directory(root)
    need(type(name) is str and Path(name).as_posix() == name and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/"))
         and not any(c in name for c in "\\\r\n\0"), "Noncanonical journal view source")
    path = root / name
    directory(path.parent)
    try:
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "Aliased journal view file")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            raw = stream.read()
            after = os.fstat(stream.fileno())
        named = path.lstat()
        directory(path.parent)
        physical = [getattr(before, field) for field in FIELDS]
        need(all([getattr(value, field) for field in FIELDS] == physical
                 for value in (opened, after, named)) and len(raw) == before.st_size,
             "Journal view source changed during read")
        return raw, {**identity(raw), "physical": physical}
    except OSError as error:
        raise ValueError("Unreadable journal view source: " + name) from error


def canonical_record(record):
    need(type(record) is dict and set(record) == {"bytes", "sha256", "physical"},
         "Malformed journal view file record")
    need(type(record["bytes"]) is int and record["bytes"] >= 0
         and type(record["sha256"]) is str and len(record["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in record["sha256"]),
         "Malformed journal view content identity")
    physical = record["physical"]
    need(type(physical) is list and len(physical) == 9
         and all(type(value) is int for value in physical)
         and stat.S_ISREG(physical[2]) and physical[3] == 1
         and physical[4] == record["bytes"], "Malformed journal view physical identity")


def source_capture(root):
    root = directory(root)
    need(Path(__file__).absolute() == root / SELF, "Journal view helper belongs to another root")
    values, observations = {}, {}
    for name in sorted((*PINS, SELF)):
        raw, observed = read(root, name)
        if name == SELF:
            need(raw == _LOADED, "Executing journal view helper differs")
        else:
            need(identity(raw) == PINS[name], "Frozen journal source differs: " + name)
        values[name], observations[name] = raw, observed
    return values, observations


def stages(root):
    root = directory(root)
    values, before = source_capture(root)
    modules = []
    for name in READERS:
        module = importlib.import_module(name)
        path = name.replace(".", "/") + ".py"
        need(Path(module.__file__).absolute() == root / path,
             "Historical journal reader loaded from another root")
        modules.append(module)
    current = modules[-1]
    provenance = current.original_journal_binding(root)
    need(provenance["input"] == {"path": JOURNAL, **PINS[JOURNAL]}
         and provenance["complete_new_to_previous_to_original_source_inverses"] is True
         and provenance["functional_equivalence_claim"] is False
         and provenance["native_entries_executed_by_source_reader"] is False,
         "Current journal source provenance differs")
    by_stage = {7: values[JOURNAL]}
    transitions = []
    for number in range(7, 2, -1):
        module = modules[number - 2]
        original = by_stage[number]
        prior = module.recover_previous_worker_journal(original)
        need(identity(original) == module.CANDIDATE
             and identity(prior) == modules[number - 3].CANDIDATE,
             "Explicit journal stage transition differs")
        by_stage[number - 1] = prior
        transitions.append({"from": number, "to": number - 1,
                            "input": identity(original), "output": identity(prior),
                            "reader": module.READER_PATH})
    original = modules[0].recover_original_worker_journal(by_stage[2])
    need(identity(original) == modules[0].ORIGINAL == current.ORIGINAL,
         "Complete retained original journal differs")
    need(source_capture(root)[1] == before, "Current journal source interval changed")
    return by_stage, transitions, before, values


def selected_stage(module):
    need(type(module) is str and module in MODULE_STAGES,
         "Unlisted journal historical test module")
    return MODULE_STAGES[module]


def prepare(root, output, module):
    """Create one fresh, explicitly named historical fixture; execute no test."""
    root = directory(root)
    stage = selected_stage(module)
    output = Path(output)
    directory(output.parent)
    need(output.is_absolute() and ".." not in output.parts
         and not output.is_relative_to(root)
         and not output.exists() and not output.is_symlink(),
         "Journal view output must be fresh and outside current source")
    by_stage, transitions, before, values = stages(root)
    output.mkdir(mode=0o700)
    view = output / "source"
    view.mkdir(mode=0o700)
    names = sorted([name.replace(".", "/") + ".py" for name in READERS]
                   + [module.replace(".", "/") + ".py", JOURNAL])
    observed = {}
    for name in names:
        raw = by_stage[stage] if name == JOURNAL else values[name]
        target = view / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open("xb") as stream:
            stream.write(raw)
        os.chmod(target, 0o644)
        captured, observed[name] = read(view, name)
        need(captured == raw, "Historical view copy differs")
    need(source_capture(root)[1] == before, "Current journal source changed during preparation")
    result = {"schema": SCHEMA, "module": module, "stage": stage, "root": str(root),
              "view": str(view), "current_sources": before, "view_sources": observed,
              "current_journal": PINS[JOURNAL], "historical_journal": identity(by_stage[stage]),
              "transitions": transitions, "original_test_bytes_unchanged": True,
              "original_reader_bytes_unchanged": True, "test_execution_observed": False,
              "current_native_qualified": False, "whole_worker_qualified": False}
    with (output / "source-view.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    verify(result, root=root, module=module)
    return result


def verify(record, *, root, module):
    """Independently reread the current source and exact projected fixture."""
    root = directory(root)
    stage = selected_stage(module)
    need(type(record) is dict and set(record) == {
        "schema", "module", "stage", "root", "view", "current_sources", "view_sources",
        "current_journal", "historical_journal", "transitions", "original_test_bytes_unchanged",
        "original_reader_bytes_unchanged", "test_execution_observed",
        "current_native_qualified", "whole_worker_qualified"}, "Malformed historical source view")
    need(record["schema"] == SCHEMA and record["module"] == module
         and type(record["stage"]) is int and record["stage"] == stage
         and record["root"] == str(root)
         and record["original_test_bytes_unchanged"] is True
         and record["original_reader_bytes_unchanged"] is True
         and record["test_execution_observed"] is False
         and record["current_native_qualified"] is False
         and record["whole_worker_qualified"] is False, "Historical source view claim differs")
    by_stage, transitions, current, values = stages(root)
    need(type(record["current_sources"]) is dict and set(record["current_sources"]) == set(current),
         "Historical source inputs differ")
    for value in record["current_sources"].values():
        canonical_record(value)
    need(record["current_sources"] == current and record["transitions"] == transitions
         and record["current_journal"] == PINS[JOURNAL]
         and record["historical_journal"] == identity(by_stage[stage]),
         "Current-to-historical journal binding differs")
    need(type(record["view"]) is str, "Invalid historical view path")
    view = directory(record["view"])
    need(not view.is_relative_to(root), "Historical fixture aliases current source")
    expected = sorted([name.replace(".", "/") + ".py" for name in READERS]
                      + [module.replace(".", "/") + ".py", JOURNAL])
    names = []
    for path in view.rglob("*"):
        mode = path.lstat().st_mode
        need(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "Aliased historical view entry")
        if stat.S_ISREG(mode):
            names.append(path.relative_to(view).as_posix())
    need(sorted(names) == expected and type(record["view_sources"]) is dict
         and sorted(record["view_sources"]) == expected, "Historical source roster differs")
    for name in expected:
        canonical_record(record["view_sources"][name])
        raw, observed = read(view, name)
        wanted = by_stage[stage] if name == JOURNAL else values[name]
        need(raw == wanted and observed == record["view_sources"][name],
             "Historical source bytes or full identity changed: " + name)
    need(source_capture(root)[1] == current, "Current source changed during historical verification")
    return record


@contextmanager
def activate(record, *, root, module):
    """Temporarily load only the named original readers and original test module."""
    need(sys.dont_write_bytecode and not sys.flags.optimize,
         "Historical journal execution requires -B and unoptimized Python")
    verify(record, root=root, module=module)
    package = importlib.import_module("hia.tests")
    names = (*READERS, module)
    absent = object()
    saved_modules = {name: sys.modules.get(name, absent) for name in names}
    saved_attributes = {name: getattr(package, name.rsplit(".", 1)[1], absent) for name in names}
    view = directory(record["view"])
    try:
        for name in names:
            sys.modules.pop(name, None)
            attribute = name.rsplit(".", 1)[1]
            if hasattr(package, attribute):
                delattr(package, attribute)
        for name in names:
            path = view / (name.replace(".", "/") + ".py")
            raw, observed = read(view, name.replace(".", "/") + ".py")
            need(observed == record["view_sources"][name.replace(".", "/") + ".py"],
                 "Historical source changed before loading")
            spec = importlib.util.spec_from_file_location(name, path)
            need(spec is not None and spec.loader is not None, "Historical source cannot load")
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[name] = loaded
            setattr(package, name.rsplit(".", 1)[1], loaded)
            exec(compile(raw, str(path), "exec", dont_inherit=True), loaded.__dict__)
            need(Path(loaded.__file__).absolute() == path, "Historical module path differs")
        yield sys.modules[module]
    finally:
        for name in reversed(names):
            old = saved_modules[name]
            if old is absent:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
            attribute = name.rsplit(".", 1)[1]
            old = saved_attributes[name]
            if old is absent:
                if hasattr(package, attribute):
                    delattr(package, attribute)
            else:
                setattr(package, attribute, old)
        verify(record, root=root, module=module)
