"""Re-emit eighteen x64 carriers through the exact committed Executor inverse."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import traceback

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_source_v1 import publish as original
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
from hia.platform.executor_schedule_native_v1 import publish as scheduler
from . import source_history as history

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/executor_schedule_source_v1/"
SELF = PREFIX + "publish.py"
LOADED = Path(__file__).read_bytes()
V62 = (
    "scripts/ci/hia_exact_ci_graph_v62.py",
    "scripts/ci/test_hia_exact_ci_graph_v62.py",
    "config/pon/hia-current-cargo-graph-v62.json",
    "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz",
    "hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml",
    "hia/qualification/current-cargo-graph-v62/README.md",
    ".github/workflows/hia-current-cargo-graph-v62.yml",
    ".github/workflows/hia-current-cargo-graph-v56.yml",
)
EXTRA = (
    SELF, PREFIX + "source_history.py", history.CONTRACT, PREFIX + "README.md",
    "hia/tests/test_executor_schedule_source_publication.py",
    "hia/platform/node_integrated_source_v4/publish.py",
    "hia/platform/node_integrated_source_v4/README.md",
    "hia/tests/test_node_integrated_publication_v4.py",
    "hia/platform/executor_schedule_arm_source_v1/publish.py",
    "hia/platform/executor_schedule_arm_source_v1/README.md",
    "hia/tests/test_executor_schedule_arm_source_publication.py",
    "hia/tools/check_migration.py",
    "hia/tests/test_migration_external_executor_schedule_witness_paths.py",
    "config/hia-migration-additions-v2.json",
    "config/pon/pq-cross-branch-corpus-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    ".github/workflows/hia-executor-schedule-native-v1.yml",
    *V62,
)
PROOF = "executor_current_source_binding"
INHERITED = ("current_source_binding", "collector_current_source_binding", "proc_current_source_binding")
need, read, identity, put, encoded = original.need, original.read, original.identity, original.put, original.encoded
retained = original.original.retained
PHYSICAL = original.PHYSICAL
WORKER = original.WORKER


def exact_path(name):
    name = checked.relative(name)
    need(not any(ord(char) < 32 or ord(char) == 127 for char in name), "control character in Git source path")
    return name


def git_files(names):
    """Read only genuine committed blobs, with independent Git object and mode checks."""
    names = tuple(sorted(exact_path(name) for name in names))
    need(names and len(names) == len(set(names)), "nonempty unique historical source roster required")
    entries = {}
    for offset in range(0, len(names), 256):
        raw = subprocess.run(["git", "--no-replace-objects", "ls-tree", "-r", "-z", history.PARENT,
                              "--", *names[offset:offset + 256]], cwd=ROOT, check=True,
                             capture_output=True, timeout=60).stdout
        for record in raw.split(b"\0"):
            if not record:
                continue
            fields, path = record.split(b"\t", 1)
            mode, kind, oid = fields.split()
            name = path.decode("utf-8")
            need(name in names and name not in entries and kind == b"blob"
                 and mode in (b"100644", b"100755") and re.fullmatch(rb"[0-9a-f]{40}", oid),
                 "historical source is not one exact ordinary Git blob: " + name)
            entries[name] = (oid, 0o755 if mode == b"100755" else 0o644)
    need(set(entries) == set(names), "true committed historical source roster is incomplete")
    request = b"".join(entries[name][0] + b"\n" for name in names)
    raw = subprocess.run(["git", "--no-replace-objects", "cat-file", "--batch"], input=request,
                         cwd=ROOT, check=True, capture_output=True, timeout=180).stdout
    cursor, answer = 0, {}
    for name in names:
        end = raw.index(b"\n", cursor)
        oid, kind, size = raw[cursor:end].split()
        need(oid == entries[name][0] and kind == b"blob" and size.isdigit(), "Git batch header differs")
        size = int(size)
        need(size <= 16 << 20, "historical source exceeds the bounded ordinary-source domain")
        cursor = end + 1
        payload = raw[cursor:cursor + size]
        need(len(payload) == size and raw[cursor + size:cursor + size + 1] == b"\n"
             and hashlib.sha1(b"blob " + str(size).encode() + b"\0" + payload).hexdigest().encode() == oid,
             "actual historical Git blob identity differs")
        answer[name] = (payload, {**identity(payload), "mode": entries[name][1]})
        cursor += size + 1
    need(cursor == len(raw), "extra historical Git batch bytes")
    return answer


def pin(value):
    need(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 16 << 20
         and isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "canonical bounded whole-file identity required")


def output_names(contract):
    return original.output_names(contract)


def manifest_rows(contract):
    answer = [(profile, retained.CURRENT + row["manifest"], retained.CURRENT + row["binding"])
              for profile, row in sorted(contract["profiles"].items()) if profile != "log_append"]
    row = contract["profiles"]["log_append"]
    answer.append(("log_append", retained.CURRENT + row["manifest"], retained.CURRENT + row["binding"]))
    answer.extend((None, directory + stem + "_manifest.json", directory + stem + "_binding.rs")
                  for directory, stem in original.original.INDEPENDENT)
    need(len(answer) == 13, "eleven profiles and two independent carrier manifests required")
    return tuple(answer)


def parent_snapshot():
    """Obtain the complete prior input names from the immutable V61 Git tree."""
    roster_raw = read(ROOT / retained.ROSTER)[0]
    need(identity(roster_raw)["sha256"] == retained.ROSTER_SHA256, "retained profile roster differs")
    need(git_files((retained.ROSTER,))[retained.ROSTER][0] == roster_raw, "retained roster differs from actual V61")
    contract = history.exact_json(roster_raw)
    need(contract["schema"] == "trnm.worker-dual-architecture-profile-inputs.v1"
         and set(contract["profiles"]) == set(retained.OUTPUTS), "complete retained profile roster differs")
    outputs = git_files(output_names(contract))
    prior_sources = None
    for _, name, _ in manifest_rows(contract):
        value = history.exact_json(outputs[name][0])
        sources = value["sources"]
        need(isinstance(sources, dict) and sources and PROOF not in value, "true V61 predecessor manifest differs")
        for path, expected in sources.items():
            exact_path(path)
            pin(expected)
        if prior_sources is None:
            prior_sources = sources
        need(prior_sources == sources, "thirteen committed complete source unions disagree")
    need(not set(prior_sources).intersection(outputs), "historical source publication binds itself")
    actual = git_files(prior_sources)
    need(all(identity(actual[name][0]) == expected for name, expected in prior_sources.items()),
         "committed prior manifest does not match the genuine V61 source blobs")
    return contract, outputs, actual


def snapshot():
    need(ROOT == original.ROOT == proc.ROOT == scheduler.ROOT == history.ROOT == checked.ROOT,
         "source publishers belong to different physical checkouts")
    transition = history.contract()
    contract, parent, prior = parent_snapshot()
    selected = {"executor": scheduler.verify_existing(), "proc": proc.verify_existing()}
    names = set(prior) | set(EXTRA)
    for publication in selected.values():
        names.update(publication["sources"])
        names.update(publication["outputs"])
    for _, module_name, _ in PHYSICAL:
        producer = importlib.import_module("hia.platform." + module_name + ".static_build")
        names.update(producer.REQUIRED)
    names, imported = retained.python_inputs(names)
    need(not names.intersection(parent), "native publication cannot bind itself")
    captured = {name: read(ROOT / exact_path(name)) for name in sorted(names)}
    need(captured[SELF][0] == LOADED and all(captured[name][0] == raw for name, raw in imported.items()),
         "executing publisher or imported source changed")
    for publication in selected.values():
        need(all(identity(captured[name][0]) == expected
                 for name, expected in {**publication["sources"], **publication["outputs"]}.items()),
             "ordinary callable publication changed during source capture")
    return contract, transition, captured, parent, selected


def unchanged(captured):
    need(all(read(ROOT / name) == value for name, value in captured.items()),
         "physical source bytes or modes changed during native production")


def private_view(output, captured, parent, transition):
    view = output / "prior-source"
    expected = {}
    absent = set(history.absent_paths(transition))
    for name, (raw, row) in sorted({**captured, **parent}.items()):
        if name in absent:
            continue
        payload = history.inverse(name, raw, transition) if name in history.PATHS else raw
        put(view / name, payload, row["mode"])
        expected[name] = (payload, {**row, **identity(payload)})
    history.verify_private(view, transition)
    subprocess.run(["git", "init", "-q", "-b", "feature/chain-hia-native"], cwd=view, check=True)
    subprocess.run(["git", "remote", "add", "origin",
                    "https://github.com/TrillionniumFoundation/Trillionnium-Chain"], cwd=view, check=True)
    objects = Path(subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-path", "objects"],
                                  cwd=ROOT, check=True, capture_output=True, timeout=30).stdout.decode().strip())
    need(objects.resolve(strict=True) == objects and objects.is_dir() and "\n" not in str(objects),
         "canonical actual Git object store required")
    put(view / ".git/objects/info/alternates", (str(objects) + "\n").encode(), 0o600)
    subprocess.run(["git", "--no-replace-objects", "update-ref", "HEAD", history.PARENT], cwd=view, check=True)
    subprocess.run(["git", "--no-replace-objects", "read-tree", history.PARENT], cwd=view, check=True)
    need(all(read(view / name) == value for name, value in expected.items()), "private source readback differs")
    history.verify_private(view, transition)
    put(output / "private-source-map.json", encoded({name: row for name, (_, row) in expected.items()}), 0o600)
    return view, expected


def proof_shape(value):
    """Normalize receipt identities, retaining every historical scope flag and field."""
    if isinstance(value, dict):
        if set(value) in ({"bytes", "sha256"}, {"bytes", "sha256", "path"}):
            pin({key: value[key] for key in ("bytes", "sha256")})
            if "path" in value:
                exact_path(value["path"])
            return {key: value[key] if key == "path" else (0 if key == "bytes" else "0" * 64)
                    for key in value}
        return {key: proof_shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [proof_shape(item) for item in value]
    return value


CLOCK_OWNER_PARENT = {"bytes": 25430, "sha256": "1db8d09c42dbfd64e7edf58e3e63555479dbd87b549bf231547e0b27f3db7d4f"}
CLOCK_OWNER_CANONICAL = {"bytes": 24922, "sha256": "4f6e3d1fc086db7c29d59680e27f98870aaf1d0414c08df61ddae0eac0c7a37a"}
CLOCK_OWNER_RELATIVE = "retained-production/retained-production/produced/clock/owner"
CLOCK_PRODUCERS = {
    "hia/platform/worker_profiles_successor_v6/clock_producer.py":
        {"bytes": 18562, "sha256": "e1f4caa9e527c341a9985a917ad004fa993e056a40c60dda8e1381181983e510"},
    "hia/platform/worker_profiles_successor_v5/clock_owner_v2.py":
        {"bytes": 8303, "sha256": "f2742e0dedf8507fda957315d61b1cd12743427fcf9ebee222a9c0839d4068e9"},
    "hia/platform/worker_profiles_successor_v5/clock_preflight_v2.py":
        {"bytes": 14769, "sha256": "3886039a7413d4f71081b1a14d3c7b76e27dbb348fc9caef0ed2fdb3cf3ac97e"},
}
CLOCK_LINK_PREFIX = ["/usr/bin/ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none","--hash-style=both","-Bsymbolic-functions"]


def clock_owner_record(bundle, manifest, sources):
    """Bind the complete real receipt chain; only six linked locator fields move."""
    need(isinstance(bundle, dict) and set(bundle) == {"owner", "audit", "preflight_sources"}
         and all(isinstance(value, dict) for value in bundle.values()), "complete clock receipt chain required")
    owner, audit, roster = (bundle[key] for key in ("owner", "audit", "preflight_sources"))
    pin(manifest["owner_build"])
    need(identity(encoded(owner)) == manifest["owner_build"], "clock owner receipt identity differs")
    argv = owner.get("link_argv")
    need(isinstance(argv, list) and len(argv) == 22 and all(type(item) is str for item in argv),
         "clock owner exact linker argv required")
    directory = Path(argv[-1]).parent
    need(directory.is_absolute() and directory.as_posix() == str(directory)
         and ".." not in directory.parts and tuple(directory.parts[-3:]) == ("produced", "clock", "owner")
         and not any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in str(directory)),
         "clock owner canonical production directory required")
    expected = CLOCK_LINK_PREFIX + ["--version-script=" + str(directory / "owned.map"),
        str(directory / "adapter.o"), str(directory / "conversion-renamed.o"), "-lc", "-t", "-o",
        str(directory / "owner.so")]
    need(argv == expected, "clock owner exact linker argv differs")
    source_root = str(directory.parents[2] / "source")
    need(roster.get("root") == audit.get("cwd") == source_root,
         "clock audit and source locators differ from the actual owner production")
    source_pin = identity(encoded(roster))
    need(audit.get("source_before") == audit.get("source_after") == source_pin
         and owner["preflight"]["receipt"] == identity(encoded(audit)),
         "clock nested source or audit receipt identity differs")
    need(owner["preflight"]["source"] == roster["source"]
         and owner["preflight"]["packages"] == roster["packages"],
         "clock complete audit source or package roster differs")
    normalized_roster = copy.deepcopy(roster); normalized_roster["root"] = "/__trnm_clock_source__"
    normalized_audit = copy.deepcopy(audit); normalized_audit["cwd"] = "/__trnm_clock_source__"
    normalized_audit["source_before"] = normalized_audit["source_after"] = identity(encoded(normalized_roster))
    normalized = copy.deepcopy(owner)
    normalized["preflight"]["receipt"] = identity(encoded(normalized_audit))
    for index, leaf in ((15, "owned.map"), (16, "adapter.o"), (17, "conversion-renamed.o"), (21, "owner.so")):
        normalized["link_argv"][index] = ("--version-script=" if index == 15 else "") + "/__trnm_clock_owner__/" + leaf
    need(identity(encoded(normalized)) == CLOCK_OWNER_CANONICAL,
         "clock owner source, native output, command or scope differs from the exact historical receipt")
    need(all(sources.get(name) == expected for name, expected in CLOCK_PRODUCERS.items()),
         "clock receipt producer source differs")
    need(all(owner["source"][name] == expected for name, expected in CLOCK_PRODUCERS.items()
             if name in owner["source"]), "clock owner producer is not bound by its receipt")
    objects = {row["object_name"]: row["object"] for row in manifest["objects"]}
    need(len(manifest["objects"]) == 2 and set(objects) == {"adapter.o", "conversion-renamed.o"},
         "clock receipt native object roster differs")
    native_files = {**objects, "conversion.o": owner["genuine_object"], "owner.so": owner["library"],
                    "owned.map": owner["source"]["hia/platform/worker_clock/owned.map"]}
    for expected in native_files.values():
        pin(expected)
    return {"schema": "trnm.executor-clock-owner-receipt.v1", "receipt_path": CLOCK_OWNER_RELATIVE,
            "receipt_bundle": copy.deepcopy(bundle), "producers": copy.deepcopy(CLOCK_PRODUCERS),
            "native_files": native_files}


def read_clock_owner(production, fresh, sources):
    folder = production / CLOCK_OWNER_RELATIVE
    paths = {"owner": "build.json", "audit": "preflight/receipt.json",
             "preflight_sources": "preflight/source-before.json"}
    raw = {key: read(folder / path)[0] for key, path in paths.items()}
    bundle = {key: history.exact_json(value) for key, value in raw.items()}
    need(all(encoded(bundle[key]) == value for key, value in raw.items()), "canonical actual clock receipts required")
    manifest = history.exact_json(fresh[retained.CURRENT + "worker_clock_source.json"])
    record = clock_owner_record(bundle, manifest, sources)
    need(bundle["owner"]["link_argv"][-1] == str(folder / "owner.so")
         and read(folder / "preflight/source-after.json")[0] == raw["preflight_sources"]
         and read(folder / "source-before.json")[0] == read(folder / "source-after.json")[0]
             == encoded(bundle["owner"]["source"]), "actual clock producer source interval differs")
    need(all(identity(read(folder / leaf)[0]) == expected for leaf, expected in record["native_files"].items()),
         "actual clock native output differs from the complete receipt")
    need(all(read(folder / path)[0] == raw[key] for key, path in paths.items()), "clock receipt changed during binding")
    return record


def physical_path(value):
    need(isinstance(value, str) and value and not any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value),
         "canonical physical receipt locator required")
    path = Path(value)
    need(path.is_absolute() and path.as_posix() == value and ".." not in path.parts,
         "canonical absolute physical receipt locator required")
    return path


def physical_pin(value):
    need(isinstance(value, dict) and set(value) == {"path", "bytes", "sha256", "mode"}
         and type(value["mode"]) is int and value["mode"] == 0o644,
         "physical command record must retain its exact regular-file mode")
    pin({key: value[key] for key in ("bytes", "sha256")})
    return physical_path(value["path"])


def physical_shape(value, label, *, current):
    """Normalize linked locators and recompute record hashes; all other fields stay exact."""
    value = copy.deepcopy(value)
    output = physical_path(value["emission"]["output"])
    folder = output.parent
    commands = value["commands"]
    need(isinstance(commands, list) and commands, "complete physical command transcript required")
    source = physical_path(commands[0]["cwd"])
    if current:
        need(tuple(folder.parts[-3:]) == ("retained-production", "physical", label)
             and source == folder.parents[2] / "prior-source",
             "physical output and private-source locators do not describe one production")
    def locator(item):
        path = physical_path(item)
        if path.is_relative_to(folder):
            return str(Path("/__trnm_physical_output__") / path.relative_to(folder))
        if path.is_relative_to(source):
            return str(Path("/__trnm_physical_source__") / path.relative_to(source))
        return item
    for index, row in enumerate(commands):
        need(isinstance(row, dict) and set(row) in (
            {"argv", "cwd", "returncode", "stdout", "stderr", "record"},
            {"argv", "cwd", "returncode", "stdout", "stderr", "stdin", "record"}),
            "complete exact physical command fields required")
        need(type(row["returncode"]) is int and row["returncode"] == 0
             and row["cwd"] == str(source)
             and isinstance(row["argv"], list) and row["argv"]
             and all(type(arg) is str for arg in row["argv"]),
             "physical command failed or source locator differs")
        record = row.pop("record")
        need(physical_pin(record) == folder / f"command-{index:02}.json"
             and {key: record[key] for key in ("bytes", "sha256")} == identity(encoded(row)),
             "physical command full record hash or locator differs")
        for stream in ("stdout", "stderr", "stdin"):
            if stream in row:
                evidence = row[stream]
                need(physical_pin(evidence) == folder / f"command-{index:02}.{stream}.raw",
                     "physical command stream locator differs")
                evidence["path"] = locator(evidence["path"])
        row["argv"] = [locator(arg) if arg.startswith("/") else arg for arg in row["argv"]]
        row["cwd"] = "/__trnm_physical_source__"
        row["record"] = {"path": locator(record["path"]), **identity(encoded(row)), "mode": record["mode"]}
    value["emission"]["output"] = locator(str(output))
    return value


def physical_files(label, files, parent, captured):
    """Bind each actual physical manifest, strict native identity and exact Rust projection."""
    matches = [(module, stem) for candidate, module, stem in PHYSICAL if candidate == label]
    need(len(matches) == 1, "one reviewed physical carrier required")
    module_name, stem = matches[0]
    producer = importlib.import_module("hia.platform." + module_name + ".static_build")
    manifest_name, binding_name, archive_name = (WORKER + stem + suffix
        for suffix in ("_manifest.json", "_binding.rs", "_archive.hex"))
    raw, before_raw = files[manifest_name], parent[manifest_name][0]
    value, before = history.exact_json(raw), history.exact_json(before_raw)
    need(encoded(value) == raw and value["source_map"] == {name: captured[name][1] for name in producer.REQUIRED},
         "physical complete current source bytes or modes differ")
    need(encoded(physical_shape(value, label, current=True))
         == encoded(physical_shape(before, label, current=False)),
         "physical native identity, ABI, command, stream, mode or scope differs")
    need(files[archive_name] == parent[archive_name][0]
         and identity(bytes.fromhex(files[archive_name].decode())) ==
             {key: value["archive"][key] for key in ("bytes", "sha256")},
         "physical immutable native archive differs")
    need(files[binding_name] == original.physical_binding(parent[binding_name][0],
         before, before_raw, value, raw), "physical binding differs outside exact manifest/source constants")
    return value


def read_physical(production, fresh, parent, captured):
    """Read every real producer result, native artifact and complete command stream."""
    reports = {}
    for label, module_name, stem in PHYSICAL:
        value = physical_files(label, fresh, parent, captured)
        folder = production / "physical" / label
        need(Path(value["emission"]["output"]).parent == folder,
             "physical emission does not belong to this actual production")
        names = [WORKER + stem + suffix for suffix in ("_manifest.json", "_binding.rs", "_archive.hex")]
        archive_path = folder / ("libtrnm_" + module_name.removesuffix("_v1") + ".a")
        result_raw = read(folder / "result.json")[0]
        result = history.exact_json(result_raw)
        expected = {
            "schema": value["schema"].replace(".static-build.", ".static-artifacts."),
            "status": "PASS", "source_map": value["source_map"],
            "archive": {"path": str(archive_path), **value["archive"]},
            "objects": {name: {"path": str(folder / name), **row} for name, row in value["objects"].items()},
            "metadata": {name: {"path": str(folder / Path(name).name), **identity(fresh[name]), "mode": 0o644}
                         for name in names},
            **{key: value[key] for key in ("compiler", "emission", "commands", "actual_parent", "whole_worker_qualified")},
        }
        need(encoded(result) == result_raw and encoded(result) == encoded(expected),
             "complete physical producer result differs from its actual manifest")
        evidence = {**result["metadata"], **result["objects"], "archive": result["archive"]}
        for index, row in enumerate(value["commands"]):
            command_raw = encoded({key: item for key, item in row.items() if key != "record"})
            need(read(folder / f"command-{index:02}.json")[0] == command_raw,
                 "actual physical command record bytes differ")
            for stream in ("record", "stdin", "stdout", "stderr"):
                if stream in row:
                    evidence[f"command-{index:02}.{stream}"] = row[stream]
        for item in evidence.values():
            path = Path(item["path"])
            need(path.parent == folder and read(path)[1] == {key: item[key] for key in ("bytes", "sha256", "mode")},
                 "actual physical artifact, command or stream readback differs")
        original_object = Path(value["emission"]["output"])
        need(identity(read(original_object)[0]) == {"bytes": value["emission"]["artifact_bytes"],
             "sha256": value["emission"]["artifact_sha256"]}, "actual original emitted object differs")
        need(all(read(folder / Path(name).name)[0] == fresh[name] for name in names),
             "actual physical publication files differ")
        reports[label] = {"result": identity(result_raw), "manifest": identity(fresh[names[0]]),
            "source_map": value["source_map"], "native_files": {
                "archive": result["archive"], "objects": result["objects"]},
            "commands": {str(index): row["record"] for index, row in enumerate(value["commands"])},
            "producer": {"path": "hia/platform/" + module_name + "/static_build.py",
                         **captured["hia/platform/" + module_name + "/static_build.py"][1]},
            "native_archive_bytes_unchanged": True, "source_projection_used": False}
        need(read(folder / "result.json")[0] == result_raw, "physical result changed during readback")
    return reports


def run_retained(output, argv, *, cwd, environment):
    """Create new native artifacts with the exact committed physical mode policy."""
    argv = list(map(str, argv))
    row = {"argv": argv, "cwd": str(cwd), "native_artifact_umask": 0o022, "timed_out": False}
    started = time.monotonic()
    try:
        result = subprocess.run(argv, cwd=cwd, env=environment, capture_output=True,
                                timeout=7200, umask=0o022)
        row["returncode"] = result.returncode
        streams = {"stdout": result.stdout, "stderr": result.stderr}
    except subprocess.TimeoutExpired as error:
        row.update(returncode=None, timed_out=True)
        streams = {"stdout": error.stdout or b"", "stderr": error.stderr or b""}
    except BaseException as error:
        row.update(returncode=None, launch_error={"type": type(error).__name__, "message": str(error)})
        streams = {"stdout": b"", "stderr": b""}
    row["elapsed_seconds"] = time.monotonic() - started
    for stream, raw in streams.items():
        path = output / ("retained-eighteen." + stream + ".raw")
        put(path, raw, 0o600)
        row[stream] = {"path": str(path), **identity(raw)}
    put(output / "retained-eighteen.command.json", encoded(row), 0o600)
    need(row["returncode"] == 0 and row["timed_out"] is False and "launch_error" not in row,
         "actual original eighteen-carrier producer failed")
    return row


def invariant_manifest(value):
    value = copy.deepcopy(value)
    need(isinstance(value.pop("sources"), dict), "complete source dictionary required")
    value.pop(PROOF, None)
    if "owner_build" in value:
        need(value["schema"] == "trnm.worker-clock-static.v1", "owner receipt on an unrelated native carrier")
        pin(value["owner_build"])
        value["owner_build"] = copy.deepcopy(CLOCK_OWNER_PARENT)
    need(all(name in value for name in INHERITED[1:]), "inherited production proof is missing")
    for name in INHERITED:
        if name in value:
            value[name] = proof_shape(value[name])
    if "shared_ack" in value:
        shared = value["shared_ack"]
        pin(shared["manifest"])
        for expected in shared["binding_files"].values():
            pin(expected)
        need(type(shared["source_inputs"]) is int and shared["source_inputs"] > 0,
             "shared Ack complete source count differs")
        shared["manifest"] = proof_shape(shared["manifest"])
        shared["binding_files"] = proof_shape(shared["binding_files"])
        shared["source_inputs"] = 0
    return value


def proof(sources, transition_pin, production_pin, before_raw, before_sources, owner_record=None):
    value = {
        "schema": "trnm.executor-schedule-current-source.v1",
        "publisher": {"path": SELF, **sources[SELF]},
        "source_parent_commit": history.PARENT, "source_parent_tree": history.PARENT_TREE,
        "inverse_contract": {"path": history.CONTRACT, **transition_pin},
        "historically_absent_cargo_inputs": list(history.ABSENT),
        "actual_prior_view_production_result": production_pin,
        "actual_prior_view_manifest": identity(before_raw),
        "actual_prior_view_source_map": identity(encoded(before_sources)),
        "physical_current_source_map": identity(encoded(sources)),
        "inherited_proofs_describe_prior_view": True,
        "original_producer_guards_changed": False, "native_archive_bytes_unchanged": True,
        "ordinary_worker_execution_claimed": False, "ordinary_executor_execution_claimed": False,
        "aarch64_execution_claimed": False,
    }
    if owner_record is not None:
        value["actual_clock_owner_build"] = copy.deepcopy(owner_record)
    return value


def expected_binding(profile, parent_template, parent_value, parent_raw, value, raw):
    if profile is None:
        return retained.basic_binding(parent_template, parent_value, parent_raw, value, raw)
    return retained.typed_binding(profile, parent_template, parent_value, parent_raw, value, raw)


def check_files(contract, files, sources, parent, captured):
    need(set(files) == set(parent), "complete eighteen-carrier output roster differs")
    for name, (raw, _) in parent.items():
        if name.endswith(("_archive.hex", "_direct.hex", "_sections.ld")):
            need(files[name] == raw, "published native bytes differ from the true V61 parent")
    for profile, name, binding in manifest_rows(contract):
        raw = files[name]
        value = history.exact_json(raw)
        before_raw = parent[name][0]
        before = history.exact_json(before_raw)
        need(value["sources"] == sources, "published complete current source closure differs")
        need(profile != "worker_clock" or before["owner_build"] == CLOCK_OWNER_PARENT,
             "true V61 clock owner receipt authority differs")
        need(encoded(invariant_manifest(value)) == encoded(invariant_manifest(before)),
             "published native identity or historical scope differs: " + name)
        receipt = value[PROOF]
        dynamic = {"actual_prior_view_production_result", "actual_prior_view_manifest", "actual_prior_view_source_map"}
        owner_record = None
        if profile == "worker_clock":
            need(isinstance(receipt, dict) and isinstance(receipt.get("actual_clock_owner_build"), dict)
                 and "receipt_bundle" in receipt["actual_clock_owner_build"], "complete published clock owner proof required")
            candidate = receipt["actual_clock_owner_build"]
            owner_record = clock_owner_record(candidate["receipt_bundle"], value, sources)
            need(candidate == owner_record, "published clock producer or native output proof differs")
        expected = proof(sources, identity(captured[history.CONTRACT][0]), {}, b"", {}, owner_record)
        need(isinstance(receipt, dict) and set(receipt) == set(expected)
             and all(encoded(receipt[key]) == encoded(item) for key, item in expected.items() if key not in dynamic),
             "published exact source-transition binding differs")
        for key in dynamic:
            history.pin(receipt[key])
        need(files[binding] == expected_binding(profile, parent[binding][0], before, before_raw, value, raw),
             "published binding differs outside exact manifest/source fields")
        if profile == "log_append":
            shared = value["shared_ack"]
            need(shared["manifest"] == identity(files[retained.CURRENT + "ack_append_source.json"])
                 and shared["binding_files"] == {leaf: identity(files[retained.CURRENT + leaf])
                                                  for leaf in shared["binding_files"]}
                 and shared["source_inputs"] == len(sources), "current shared Ack relationship differs")
    for label, _, _ in PHYSICAL:
        physical_files(label, files, parent, captured)


def assemble(contract, fresh, sources, parent, captured, production_pin, private, owner_record):
    files = dict(fresh)
    for profile, name, binding in manifest_rows(contract):
        raw = fresh[name]
        before = history.exact_json(raw)
        need(PROOF not in before and set(history.exact_json(parent[name][0])["sources"]) <= set(before["sources"]),
             "actual unchanged producer reduced the complete prior source names")
        need(all(path in private and identity(private[path][0]) == row for path, row in before["sources"].items()),
             "actual original producer did not bind its exact private physical inputs")
        if profile == "worker_clock":
            need(history.exact_json(parent[name][0])["owner_build"] == CLOCK_OWNER_PARENT
                 and clock_owner_record(owner_record["receipt_bundle"], before, sources) == owner_record,
                 "actual clock owner receipt or historical authority differs")
        need(encoded(invariant_manifest(before)) == encoded(invariant_manifest(history.exact_json(parent[name][0]))),
             "actual unchanged producer native identity or scope differs")
        value = copy.deepcopy(before)
        value["sources"] = sources
        value[PROOF] = proof(sources, identity(captured[history.CONTRACT][0]), production_pin, raw, before["sources"],
                             owner_record if profile == "worker_clock" else None)
        if profile == "log_append":
            shared = value["shared_ack"]
            shared["manifest"] = identity(files[retained.CURRENT + "ack_append_source.json"])
            shared["binding_files"] = {leaf: identity(files[retained.CURRENT + leaf]) for leaf in shared["binding_files"]}
            shared["source_inputs"] = len(sources)
        current_raw = encoded(value)
        files[binding] = expected_binding(profile, fresh[binding], before, raw, value, current_raw)
        files[name] = current_raw
    check_files(contract, files, sources, parent, captured)
    return files


def install_files(files, baseline, captured, verify, *, root=ROOT):
    """Keep final verification inside the transaction and finish every safe rollback."""
    need(set(files) == set(baseline), "installation output roster differs")
    staged, installed = {}, []
    def stable():
        need(all(read(root / name) == value for name, value in captured.items()), "installation source interval changed")
    def stage(name, raw, mode, prefix):
        fd, temporary = tempfile.mkstemp(prefix=prefix, dir=(root / name).parent)
        path = Path(temporary)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            path.chmod(mode)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path
    try:
        stable()
        for name, raw in files.items():
            need(read(root / name) == baseline[name], "destination changed before installation: " + name)
            staged[name] = stage(name, raw, baseline[name][1]["mode"], ".executor-publication-")
        stable()
        for name in sorted(files):
            need(read(root / name) == baseline[name], "destination changed during installation: " + name)
            os.replace(staged[name], root / name)
            installed.append(name)
        stable()
        need(all(read(root / name) == (raw, {**identity(raw), "mode": baseline[name][1]["mode"]})
                 for name, raw in files.items()), "installed publication readback differs")
        verified = verify()
        stable()
        return verified
    except BaseException as error:
        conflicts = []
        for name in reversed(installed):
            rollback = None
            try:
                own = (files[name], {**identity(files[name]), "mode": baseline[name][1]["mode"]})
                need(read(root / name) == own, "concurrent destination retained: " + name)
                rollback = stage(name, baseline[name][0], baseline[name][1]["mode"], ".executor-rollback-")
                need(read(root / name) == own, "concurrent destination retained before rollback: " + name)
                os.replace(rollback, root / name)
                need(read(root / name) == baseline[name], "rollback readback differs: " + name)
            except BaseException as conflict:
                conflicts.append({"path": name, "error": str(conflict)})
            finally:
                if rollback is not None:
                    rollback.unlink(missing_ok=True)
        if conflicts:
            error.add_note("All safe rollback destinations were processed; conflicts: " + json.dumps(conflicts, sort_keys=True))
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)


def verify_existing(root=ROOT):
    need(Path(root) == ROOT, "verify the executing physical source checkout")
    contract, transition, captured, parent, selected = snapshot()
    sources = {name: identity(raw) for name, (raw, _) in captured.items()}
    actual = {name: read(ROOT / name) for name in parent}
    need(all(row["mode"] == parent[name][1]["mode"] for name, (_, row) in actual.items()),
         "current native output modes differ from true V61")
    files = {name: raw for name, (raw, _) in actual.items()}
    check_files(contract, files, sources, parent, captured)
    unchanged(captured)
    need(history.contract() == transition and proc.verify_existing() == selected["proc"]
         and scheduler.verify_existing() == selected["executor"], "callable source changed during verification")
    need(all(read(ROOT / name) == value for name, value in actual.items()), "native output changed during verification")
    return {"sources": sources, "source_modes": {name: row["mode"] for name, (_, row) in captured.items()},
            "outputs": {name: identity(raw) for name, raw in files.items()},
            "output_modes": {name: row["mode"] for name, (_, row) in actual.items()},
            "native_archive_count": 18, "ordinary_worker_execution_claimed": False}


def build(output, compiler, toolchain, *, workers=3, install=False):
    output, compiler, toolchain = (Path(value).absolute() for value in (output, compiler, toolchain))
    need(output.resolve() == output and not output.exists() and not output.is_symlink()
         and not output.is_relative_to(ROOT), "fresh canonical external publication output required")
    need(platform.system() == "Linux" and platform.machine() == "x86_64", "genuine Linux x86_64 production required")
    need(type(workers) is int and 1 <= workers <= 4, "one to four native production workers required")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True)
    compiler_raw = read(compiler)[0]
    need(identity(compiler_raw) == proc.COMPILER and os.environ.get("HIA_TOOLCHAIN_ROOT") == str(toolchain),
         "sealed compiler and explicit toolchain required")
    toolchain_pin = proc.toolchain_identity()
    contract, transition, captured, parent, selected = snapshot()
    baseline = {name: read(ROOT / name) for name in parent}
    need(all(row["mode"] == parent[name][1]["mode"] for name, (_, row) in baseline.items()), "native output mode differs")
    for name in parent:
        if name.endswith(("_archive.hex", "_direct.hex", "_sections.ld")):
            need(baseline[name][0] == parent[name][0], "retained native bytes differ from actual V61")
    sources = {name: identity(raw) for name, (raw, _) in captured.items()}
    output.mkdir(parents=True, mode=0o700)
    result = {"schema": "trnm.executor-schedule-current-publication.v1", "status": "FAIL", "installed": False,
              "whole_worker_qualified": False, "ordinary_worker_execution_claimed": False,
              "ordinary_executor_execution_claimed": False, "whole_chain_native": False,
              "production_activation": False, "aarch64_archives_refreshed": False, "node_archives_refreshed": False}
    try:
        put(output / "physical-inputs.json", encoded({name: row for name, (_, row) in captured.items()}), 0o600)
        put(output / "source-map.json", encoded(sources), 0o600)
        for name, (raw, row) in baseline.items():
            put(output / "before-publication" / name, raw, row["mode"])
        view, expected = private_view(output, captured, parent, transition)
        env = dict(os.environ, PYTHONPATH=str(view), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                   HIA_TOOLCHAIN_ROOT=str(toolchain), HIA_NATIVE_COMPILER=str(compiler),
                   HIA_NATIVE_COMPILER_SHA256=proc.COMPILER["sha256"])
        produced = output / "retained-production"
        command = run_retained(output,
            [sys.executable, "-B", "-m", "hia.platform.worker_proc_source_v1.publish", "--output", produced,
             "--compiler", compiler, "--toolchain-root", toolchain, "--workers", str(workers)],
            cwd=view, environment=env)
        need(all(read(view / name) == value for name, value in expected.items()), "actual private source interval changed")
        history.verify_private(view, transition)
        production_raw = read(produced / "result.json")[0]
        production = history.exact_json(production_raw)
        need(production["status"] == "EIGHTEEN_X64_CARRIERS_EMITTED_PROC_CLOSURE_BOUND"
             and production["native_archives_byte_identical"] is True
             and production["source_bytes_and_modes_unchanged"] is True
             and set(production["files"]) == set(parent), "complete genuine retained native production required")
        fresh = {name: read(produced / "publication" / name)[0] for name in parent}
        need(all(identity(raw) == production["files"][name] for name, raw in fresh.items()), "fresh native readback differs")
        owner_record = read_clock_owner(produced, fresh, sources)
        physical_reports = read_physical(produced, fresh, parent, captured)
        files = assemble(contract, fresh, sources, parent, captured, identity(production_raw), expected, owner_record)
        unchanged(captured)
        need(history.contract() == transition and proc.verify_existing() == selected["proc"]
             and scheduler.verify_existing() == selected["executor"] and read(compiler)[0] == compiler_raw
             and proc.toolchain_identity() == toolchain_pin, "source or native toolchain changed")
        need(all(read(ROOT / name) == value for name, value in baseline.items()), "active destination changed during native production")
        for name, raw in files.items():
            put(output / "publication" / name, raw, baseline[name][1]["mode"])
        if install:
            verified = install_files(files, baseline, captured, verify_existing)
            need(verified["sources"] == sources and verified["outputs"] == {name: identity(raw) for name, raw in files.items()},
                 "transactional final current-source verification differs")
        result.update(status="EIGHTEEN_X64_CARRIERS_EMITTED_EXECUTOR_CLOSURE_BOUND", installed=install,
                      source_count=len(sources), source_map_identity=identity(encoded(sources)),
                      files={name: identity(raw) for name, raw in sorted(files.items())},
                      source_bytes_and_modes_unchanged=True, native_archives_byte_identical=True,
                      retained_actual_production=identity(production_raw), command=command,
                      private_inverse_paths=list(history.PATHS), historically_absent_paths=list(history.ABSENT),
                      parent_commit=history.PARENT, parent_tree=history.PARENT_TREE, toolchain=toolchain_pin,
                      native_host={"system": platform.system(), "machine": platform.machine()},
                      actual_emitted_carriers=18, rebound_carriers=13, rebound_physical_carriers=5,
                      physical_native_archives_byte_identical=True, physical_producers=physical_reports)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        put(output / "result.json", encoded(result), 0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--toolchain-root", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, args.toolchain_root, workers=args.workers, install=args.install)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "generated_files": len(result["files"]), "installed": result["installed"]}))


if __name__ == "__main__":
    main()
