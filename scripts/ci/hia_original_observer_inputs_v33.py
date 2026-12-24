"""Bind the standalone original observer's actual Cargo inputs to the outer interval.

Workspace Cargo commands and the external observer have different compilation
roots. The frozen original reader admits the observer's real metadata, manifest,
commands and dep-info using its one recorded workspace. This adapter retains that
admission and additionally binds every original Git input to the caller's complete
reference snapshot and explicitly captured include inputs.
"""
from __future__ import annotations

import hashlib
import importlib
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
REFERENCE = "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c"
READER_SHA256 = "3cdf331fc8e22b1447bf63b40bbb322c15a97e36368165b4e5d8238e6b0407eb"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(row):
    require(isinstance(row, dict) and type(row.get("bytes")) is int
            and row["bytes"] >= 0 and isinstance(row.get("sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
            "Invalid original observer source identity")
    return {key: row[key] for key in ("bytes", "sha256")}


def source_file(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink == 1,
            "Noncanonical original observer source: " + str(path))
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def directory(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
            "Noncanonical original observer directory: " + str(path))
    return path


def original_reader():
    reader = importlib.import_module("hia_local_mutation_original_v33")
    path = CI_ROOT / "hia_local_mutation_original_v33.py"
    require(Path(reader.__file__).resolve(strict=True) == path and reader.ROOT == ROOT
            and source_file(path)["sha256"] == READER_SHA256,
            "The frozen original observer reader belongs to another source domain")
    return reader


def bind_compiled(reference, original, compiled, reference_source, extra):
    """Add the outer source interval to an already admitted observer dep-info map."""
    reference, original = directory(reference), directory(original)
    target, harness = directory(original / "target"), directory(original / "observer")
    require(isinstance(reference_source.get("sources"), dict) and isinstance(extra, dict),
            "The outer reference and compiled include snapshots are required")
    admitted = dict(reference_source["sources"])
    for name, row in extra.items():
        require(name not in admitted or identity(admitted[name]) == identity(row),
                "Conflicting outer original source identities: " + name)
        admitted[name] = row
    git_inputs = compiled["original_git_inputs"]
    observed = compiled["compiled_inputs"]
    require(git_inputs and observed and compiled["dep_infos"],
            "The original observer compiled input evidence is empty")
    main = harness / "src/main.rs"
    require([name for name, row in observed.items()
             if row["category"] == "exact-generated-observer"] == [str(main)],
            "The observer must compile its one exact generated main source")
    expected_git = {str(reference / name) for name in git_inputs}
    require({name for name, row in observed.items()
             if row["category"] == "original-git-source"} == expected_git,
            "Original observer Git input projections differ")
    captured = {}
    for name, row in observed.items():
        actual = source_file(Path(name))
        require(actual == identity(row), "Original observer compiled bytes changed: " + name)
        captured[name] = actual
    for name, row in git_inputs.items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts
                and relative.as_posix() == name and name in admitted,
                "Actual original compiled input is outside the outer snapshot: " + name)
        expected = identity(admitted[name])
        require(identity(row) == expected == captured[str(reference / name)],
                "Actual original compiled input differs from the outer snapshot: " + name)
        for key in ("blob", "mode"):
            require(key not in admitted[name] or row[key] == admitted[name][key],
                    "Original compiled Git binding differs from the outer snapshot: " + name)
    dep_paths = []
    for row in compiled["dep_infos"]:
        path = Path(row["path"])
        require(path.is_relative_to(target) and path.suffix == ".d",
                "Original dep-info is outside its actual Cargo target")
        require(source_file(path) == identity(row), "Original compiler dep-info changed")
        require(set(row["source_inputs"]) <= set(observed),
                "Original dep-info contains an unaccounted source input")
        dep_paths.append(str(path))
        captured[str(path)] = identity(row)
    require(len(dep_paths) == len(set(dep_paths))
            and sorted(dep_paths) == sorted(str(path) for path in target.rglob("*.d")),
            "The original compiler dep-info roster changed")
    return {"compilation_root": str(harness), "target_directory": str(target),
            "source_inputs": git_inputs,
            "extra_inputs": sorted(set(git_inputs) & set(extra)),
            "all_actual_checkout_inputs_admitted": True}, captured


def admit_compiled_inputs(reference, original, reference_source, extra, env):
    reference, original = directory(reference), directory(original)
    reader = original_reader()
    modules, reader_sources = reader.imported()
    admission, rows, _, retained = reader.admit_original(original, modules, env)
    require(admission["reference_root"] == str(reference)
            and admission["reference_head"] == REFERENCE and len(rows) == 58,
            "Original observer admission belongs to another reference or fixture domain")
    bound, captured = bind_compiled(reference, original, admission["compiled"], reference_source, extra)
    for name, expected in captured.items():
        require(source_file(Path(name)) == expected,
                "An original observer source changed during outer admission: " + name)
    reader.unchanged(reader_sources)
    reader.unchanged(retained)
    return {"schema": "trnm.original-observer-compiled-inputs.v1", **bound,
            "original_admission": admission, "reader_sources": reader_sources,
            "retained_source_interval_unchanged": True,
            "registry_interval_admission": "required from the enclosing runner before and after",
            "public_node_qualified": False}
