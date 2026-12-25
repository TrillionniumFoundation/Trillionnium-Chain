"""Exact byte views of unpublished engineering source layers.

Every file read is an actual regular file. Historical bytes are reconstructed
through pinned, complete inverses and are never compilation inputs or Git
parents. This module executes no product, compiler, Git command, or publication.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
import threading
import types

PREFIX = "hia/platform/node_initialization_current_v1/"
HISTORY_PATH = PREFIX + "combined4fa_source_history.json"
READER_PATH = PREFIX + "combined4fa_source_history.py"
HISTORY_PIN = {"bytes":19887360,"sha256":"996ddc07fc6760d8041f867a6812d1caa8f0b11ef3ddf80fffa028de40a26fb5"}
ROOT = Path(__file__).absolute().parents[3]
_LOCK = threading.RLock()


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def frame(st):
    return tuple(getattr(st, key) for key in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
                  "st_mtime_ns", "st_ctime_ns"))


def relative(name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "combined source path is not canonical")
    return name


def read(root, name):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "combined source root is not canonical")
    path = root / relative(name)
    require(path.resolve(strict=True) == path, "combined source is linked: " + name)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "combined source is not one regular file: " + name)
    raw = path.read_bytes()
    require(frame(path.lstat()) == frame(before),
            "combined source changed during read: " + name)
    return raw, frame(before)


def _pin(row):
    require(isinstance(row, dict) and set(row) == {"identity", "mode"}
            and set(row["identity"]) == {"bytes", "sha256"}
            and type(row["identity"]["bytes"]) is int
            and row["identity"]["bytes"] >= 0
            and isinstance(row["identity"]["sha256"], str)
            and len(row["identity"]["sha256"]) == 64
            and all(ch in "0123456789abcdef" for ch in row["identity"]["sha256"])
            and type(row["mode"]) is int and 0 <= row["mode"] <= 0o7777,
            "complete historical source pin differs")
    return row


def splice(raw, row, direction):
    require(direction in ("forward", "inverse"), "unknown combined source direction")
    forward = direction == "forward"
    source = row["before"] if forward else row["after"]
    target = row["after"] if forward else row["before"]
    require((raw is None) == (source is None), "historical source existence differs")
    if source is not None:
        _pin(source)
        require(type(raw) is bytes and identity(raw) == source["identity"],
                "complete historical source input differs")
    if target is not None:
        _pin(target)
    raw = raw or b""
    pieces, cursor, old_end, new_end, growth = [], 0, 0, 0, 0
    require(isinstance(row["edits"], list), "historical edit list differs")
    for edit in row["edits"]:
        require(set(edit) == {"before_offset", "after_offset", "before_hex", "after_hex"}
                and type(edit["before_offset"]) is int
                and type(edit["after_offset"]) is int,
                "historical source edit shape differs")
        old, new = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
        require(old != new and edit["before_offset"] >= old_end
                and edit["after_offset"] >= new_end
                and edit["after_offset"] == edit["before_offset"] + growth,
                "historical source edits overlap or have invalid coordinates")
        at = edit["before_offset" if forward else "after_offset"]
        wanted, replacement = (old, new) if forward else (new, old)
        require(at >= cursor and raw[at:at + len(wanted)] == wanted,
                "historical source edit bytes differ")
        pieces.extend((raw[cursor:at], replacement))
        cursor = at + len(wanted)
        old_end = edit["before_offset"] + len(old)
        new_end = edit["after_offset"] + len(new)
        growth += len(new) - len(old)
    result = b"".join(pieces) + raw[cursor:]
    if target is None:
        require(result == b"", "inverse of new source is not empty")
        return None
    require(identity(result) == target["identity"],
            "complete historical source output differs")
    return result


class History:
    def __init__(self, root=ROOT, *, overlays=()):
        self.root = Path(root)
        self.observed = {}
        self.verified = {}
        authority = self.actual(HISTORY_PATH)
        require(identity(authority[0]) == HISTORY_PIN,
                "complete combined source-history document differs")
        self.value = json.loads(authority[0])
        require(self.value["schema"] == "trnm.fixed4fa.complete-source-history.v1"
                and self.value["status"] == "SOURCE_HISTORY_NOT_QUALIFICATION"
                and self.value["actual_git_parent"] == "4fa93f305488edd3adb7192d3d4683c93f53e6af"
                and self.value["retained_snapshot"] == "80aa9d3fc145a498acbaf0983037c17544de3392"
                and self.value["retained_snapshot_final_postflight_pass"] is False
                and self.value["all_intermediate_stages_unpublished"] is True
                and self.value["old_pass_used_as_current"] is False
                and self.value["research_targets"] == [],
                "combined source-history roles differ")
        self.layers = list(self.value["layers"])
        require(len(self.layers) == len({row["name"] for row in self.layers})
                and all(row["source_only"] is True and row["intermediate_git_parent"] is None
                        for row in self.layers), "unpublished source-layer order differs")
        self.overlays = list(overlays)
        require(len(self.overlays) == len({row["name"] for row in self.overlays})
                and all(row["source_only"] is True and row["intermediate_git_parent"] is None
                        for row in self.overlays), "current reader overlay order differs")
        self.sequence = self.layers + self.overlays
        require(self.actual(READER_PATH)[0] == Path(__file__).read_bytes(),
                "executing combined history reader differs from actual source")
        self.names = ["retained_joint17"] + [row["name"] for row in self.sequence]

    def actual(self, name, expected=None, mode=None):
        value = read(self.root, name)
        if expected is not None:
            require(identity(value[0]) == expected, "combined source identity differs: " + name)
        if mode is not None:
            require(stat.S_IMODE(value[1][2]) == mode, "combined source mode differs: " + name)
        require(name not in self.observed or self.observed[name] == value,
                "combined source interval changed: " + name)
        self.observed[name] = value
        return value

    def at(self, name, stage, *, raw=None):
        require(stage in self.names, "unknown complete source-history stage")
        actual = self.actual(name)
        if raw is not None:
            require(type(raw) is bytes and raw == actual[0],
                    "provided complete consumer bytes differ from actual source")
        value, mode = actual[0], stat.S_IMODE(actual[1][2])
        latest = next((layer["changes"][name]["after"] for layer in reversed(self.sequence)
                       if name in layer["changes"]), None)
        if latest is not None:
            require(identity(value) == _pin(latest)["identity"] and mode == latest["mode"],
                    "combined current source differs from complete history: " + name)
        index = self.names.index(stage) - 1
        rows = []
        for layer in reversed(self.sequence[index + 1:]):
            if name not in layer["changes"]:
                continue
            change = layer["changes"][name]
            require(change["after"] is not None and mode == _pin(change["after"])["mode"],
                    "historical source mode transition differs: " + name)
            prior = splice(value, change, "inverse")
            require(splice(prior, change, "forward") == value,
                    "complete source-history roundtrip differs: " + name)
            rows.append({"layer": layer["name"], "before": change["before"],
                         "after": change["after"], "complete_roundtrip_verified": True})
            value = prior
            mode = None if change["before"] is None else change["before"]["mode"]
        require(value is not None, "source did not exist in requested historical stage: " + name)
        self.verified[(name, stage)] = rows
        return value, mode

    def historical_read(self, stage):
        def reader(root, name, mode=0o644):
            require(Path(root) == self.root, "source-only historical reader root differs")
            raw, historical_mode = self.at(name, stage)
            require(historical_mode == mode, "historical source mode differs: " + name)
            return raw, self.actual(name)[1]
        return reader

    def regular(self, stage):
        def reader(path, mode=0o644):
            path = Path(path)
            require(path.is_relative_to(self.root), "historical regular source escapes root")
            name = path.relative_to(self.root).as_posix()
            raw, historical_mode = self.at(name, stage)
            require(historical_mode == mode, "historical regular mode differs: " + name)
            return raw
        return reader

    def module(self, name, stage=None):
        raw = self.actual(name)[0] if stage is None else self.at(name, stage)[0]
        module = types.ModuleType("_combined_history_" + name.replace("/", "_"))
        module.__file__ = str(self.root / name)
        with _LOCK:
            saved = list(sys.path)
            try:
                sys.path.insert(0, str(self.root / PREFIX))
                exec(compile(raw, module.__file__, "exec"), module.__dict__)
            finally:
                sys.path[:] = saved
        self.actual(name)
        return module

    def check(self):
        require({name: read(self.root, name) for name in self.observed} == self.observed,
                "combined source-history interval changed")

    def evidence(self):
        self.check()
        return {
            "schema": "trnm.fixed4fa.consumer-source-history.v1",
            "history": {"path": HISTORY_PATH, "identity": HISTORY_PIN},
            "source_layers": [row["name"] for row in self.sequence],
            "sources": {name: identity(value[0]) for name, value in self.observed.items()},
            "source_modes": {name: stat.S_IMODE(value[1][2]) for name, value in self.observed.items()},
            "verified_inverses": [{"path": name, "stage": stage, "layers": rows}
                                 for (name, stage), rows in sorted(self.verified.items())],
            "complete_observed_source_inverses_verified": True,
            "source_interval_unchanged": True,
            "historical_bytes_used_as_compilation_inputs": False,
            "unpublished_stages_used_as_git_parents": False,
            "old_qualification_used_as_current": False}
