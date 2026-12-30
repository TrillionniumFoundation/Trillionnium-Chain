"""Read genuine C1 six-archive production in an isolated interpreter.

This verifier performs no emission, installation, source projection or product
execution. Its only repository import is the declared genuine C1 publisher.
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
import sys

BASELINE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASELINE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
SCHEMA = "trnm.node-combined-snapshot.genuine-c1-native-receipts.v1"
MEMBERS = {"initialization": 29, "directory": 2, "database": 2,
           "owner": 2, "path": 12, "existing": 2}


def need(ok, message):
    if not ok:
        raise ValueError("genuine C1 Node receipts: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact_json(raw):
    def pairs(values):
        result = {}
        for name, value in values:
            need(name not in result, "duplicate JSON key")
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def state(info):
    return [getattr(info, name) for name in ("st_dev", "st_ino", "st_mode",
        "st_nlink", "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")]


def read(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical input required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= 512 << 20, "bounded single-link input required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "input changed before read")
        raw = stream.read((512 << 20) + 1)
        need(len(raw) == before.st_size and state(os.fstat(stream.fileno())) == state(before),
             "input changed during read")
    need(state(path.lstat()) == state(before), "input path changed during read")
    return raw, {**identity(raw), "state": state(before)}


def reference(value):
    need(type(value) is dict and set(value) == {"path", "bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 512 << 20
         and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "exact result reference required")
    raw, row = read(Path(value["path"]))
    need(identity(raw) == {key: value[key] for key in ("bytes", "sha256")}, "referenced bytes differ")
    return raw, row


def environment():
    value = {key: val for key, val in os.environ.items() if not key.startswith("GIT_")}
    value.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                 GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                 PYTHONDONTWRITEBYTECODE="1")
    value.pop("PYTHONPATH", None)
    value.pop("PYTHONHOME", None)
    return value


def git(root, *args):
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", *args],
                            cwd=root, env=environment(), capture_output=True, timeout=120)
    need(result.returncode == 0, "real C1 Git input unavailable: " + result.stderr.decode(errors="replace"))
    return result.stdout


def genuine_root(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "canonical genuine C1 checkout required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
         and git(root, "rev-parse", "HEAD").decode().strip() == BASELINE_COMMIT
         and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == BASELINE_TREE
         and not git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "exact clean genuine C1 HEAD and tree required")
    return root


def capture(root, names):
    return {name: read(root / name)[1] for name in sorted(names)}


def tree_capture(folder):
    folder = Path(folder)
    need(folder.is_absolute() and folder.resolve(strict=True) == folder and folder.is_dir(),
         "canonical retained producer directory required")
    result = {}
    for path in sorted(folder.rglob("*")):
        before = path.lstat()
        need(stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode),
             "producer directory contains an alias or special input")
        if stat.S_ISREG(before.st_mode):
            result[str(path)] = read(path)[1]
    need(result, "complete native evidence is absent")
    return result


def locator_rows(rows):
    """Index complete verified observations by JSON field path, never walk order."""
    need(type(rows) is list and rows, "complete locator observation list required")
    result = {}
    for row in rows:
        need(type(row) is dict and set(row) == {"field", "output", "artifact"},
             "exact locator observation fields required")
        field = row["field"]
        need(type(field) is list and field and all(
            (type(value) is str and value) or (type(value) is int and value >= 0) for value in field),
             "exact typed JSON locator field path required")
        key = json.dumps(field, separators=(",", ":"), ensure_ascii=True)
        need(key not in result, "duplicate locator field observation")
        output = row["output"]
        need(type(output) is str and output and not Path(output).is_absolute()
             and Path(output).as_posix() == output and ".." not in Path(output).parts
             and "." not in Path(output).parts and "\\" not in output,
             "one exact relative native artifact locator required")
        artifact = row["artifact"]
        need(type(artifact) is dict and set(artifact) == {"bytes", "sha256"}
             and type(artifact["bytes"]) is int and 0 < artifact["bytes"] <= 512 << 20
             and type(artifact["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]),
             "exact complete native artifact identity required")
        result[key] = row
    return result


def verify_locator_observations(actual, declared):
    need(locator_rows(actual) == locator_rows(declared),
         "complete locator fields, paths or artifact identities differ")


def validate_result_shape(result, publisher):
    keys = {"schema", "status", "installed", "compiler", "parent_source_roster",
            "source_count", "source_map_identity", "archives", "generated",
            "whole_node_qualified", "whole_chain_native", "production_activation",
            "ordinary_arm_execution_claimed", "ordinary_executor_execution_claimed"}
    need(type(result) is dict and set(result) == keys
         and result["schema"] == "trnm.node-integrated-source.publication.v4"
         and result["status"] == "EMITTED_AND_VALIDATED" and result["installed"] is False,
         "actual uninstalled original C1 v4 production required")
    need(result["compiler"] == publisher.prior.COMPILER_ID
         and result["parent_source_roster"] == publisher.prior.ROSTER_ID
         and all(result[name] is False for name in ("whole_node_qualified", "whole_chain_native",
             "production_activation", "ordinary_arm_execution_claimed", "ordinary_executor_execution_claimed")),
         "original compiler, roster or execution scope differs")
    need(set(result["archives"]) == set(MEMBERS)
         and set(result["generated"]) == set(publisher.NODE_OUTPUTS),
         "complete original six-archive output roster required")


def verify(root, result_ref):
    root = genuine_root(root)
    need(not any(name == "hia" or name.startswith("hia.") for name in sys.modules),
         "C1 receipts require an isolated repository import domain")
    sys.path.insert(0, str(root))
    from hia.platform.node_integrated_source_v4 import publish as publisher
    need(Path(publisher.__file__).resolve() ==
         root / "hia/platform/node_integrated_source_v4/publish.py"
         and publisher.ROOT == root, "publisher was not loaded from genuine C1")
    result_raw, result_state = reference(result_ref)
    result = exact_json(result_raw)
    validate_result_shape(result, publisher)
    folder = Path(result_ref["path"]).parent
    need(not folder.is_relative_to(root) and not root.is_relative_to(folder),
         "native evidence must be external to genuine C1")
    external_before = tree_capture(folder)
    verified = publisher.verify_existing(root)
    names = tuple(sorted(set(verified["sources"]) | set(verified["outputs"])))
    before = capture(root, names)
    sources_raw, unused = read(folder / "source-map.json")
    need(identity(sources_raw) == result["source_map_identity"], "original source map identity differs")
    sources = exact_json(sources_raw)
    publisher.source_map(sources)
    need(sources == verified["sources"]
         and tuple(sorted(sources)) == publisher.source_names(root)
         and type(result["source_count"]) is int and result["source_count"] == len(sources),
         "actual complete C1 production inputs differ")
    groups, tools = {}, {}
    for group, unused_module, stem, validator_name in publisher.prior.GROUPS:
        validator = publisher.prior.validator_module(validator_name)
        manifest_name = stem + "_selfhost.manifest.json"
        public_path = folder / "publication" / manifest_name
        public_raw, unused = read(public_path)
        public = exact_json(public_raw)
        hex_path = folder / "publication" / (stem + "_selfhost.hex")
        archive_hex, unused = read(hex_path)
        archive, members = publisher.prior.validate(group, validator, public, archive_hex, sources)
        row = result["archives"][group]
        need(type(row) is dict and set(row) == {"archive", "member_count", "private_raw_manifest",
             "public_manifest", "verified_relative_receipts", "retained_archive_byte_equal"}
             and type(row["member_count"]) is int and row["member_count"] == len(members) == MEMBERS[group]
             and row["archive"] == identity(archive) and row["public_manifest"] == identity(public_raw)
             and row["retained_archive_byte_equal"] is True,
             "complete actual archive identity or member roster differs: " + group)
        private_folder = folder / group
        private_path = private_folder / manifest_name
        private_raw, unused = read(private_path)
        need(identity(private_raw) == row["private_raw_manifest"], "private producer receipt differs")
        private = exact_json(private_raw)
        need(publisher.prior.validate(group, validator, private, archive_hex, sources) == (archive, members),
             "private native archive validation differs")
        projected, locators = publisher.prior.public_manifest(private, private_folder, allow_system_tools=group == "path")
        need(projected == public, "native locator projection changed a non-locator field")
        verify_locator_observations(locators, row["verified_relative_receipts"])
        archive_path = private_folder / ("libtrnm_" + stem + "_hia.a")
        need(read(archive_path)[0] == archive
             and read(root / publisher.prior.NATIVE / (stem + "_selfhost.hex"))[0] == archive_hex,
             "fresh complete native bytes differ from genuine C1")
        binding_path = folder / "publication" / (stem + "_binding.rs")
        need(read(binding_path)[0] == publisher.render(group, validator, public_raw, sources),
             "fresh original C1 typed binding differs")
        for item in private.get("tools", {}).values():
            if type(item) is dict and type(item.get("path")) is str and item["path"].startswith("/"):
                raw, observed = read(Path(item["path"]))
                need(identity(raw) == {key: item[key] for key in ("bytes", "sha256")}, "native tool bytes differ")
                tools[item["path"]] = observed
        groups[group] = {
            "archive": {"path": str(archive_path), **identity(archive)},
            "archive_hex": {"path": str(hex_path), **identity(archive_hex)},
            "private_manifest": {"path": str(private_path), **identity(private_raw)},
            "public_manifest": {"path": str(public_path), **identity(public_raw)},
            "member_count": len(members),
        }
    for name, expected in result["generated"].items():
        need(identity(read(folder / "publication" / Path(name).name)[0]) == expected,
             "complete original emitted publication differs: " + name)
    need(capture(root, names) == before and tree_capture(folder) == external_before
         and reference(result_ref) == (result_raw, result_state),
         "native or genuine C1 physical interval changed")
    need(all(read(Path(name))[1] == row for name, row in tools.items()), "native tool interval changed")
    genuine_root(root)
    return {"schema": SCHEMA, "status": "PASS_GENUINE_C1_NATIVE_RECEIPTS",
            "baseline_root": str(root), "baseline_commit": BASELINE_COMMIT, "baseline_tree": BASELINE_TREE,
            "result": result_ref, "sources": sources,
            "source_map": {"path": str(folder / "source-map.json"), **identity(sources_raw)},
            "groups": groups, "baseline_interval": before, "external_interval": external_before,
            "tools_interval": tools, "native_archive_count": 6, "native_member_count": 49,
            "native_execution_repeated": False, "current_product_execution_claimed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--result-bytes", type=int, required=True)
    parser.add_argument("--result-sha256", required=True)
    args = parser.parse_args()
    value = verify(args.baseline_root, {"path": str(args.result), "bytes": args.result_bytes,
                                       "sha256": args.result_sha256})
    print(json.dumps(value, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
