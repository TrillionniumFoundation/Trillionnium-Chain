"""Independently reproduce the actual Cargo V39 archive from admitted source.

This reader proves the bytes used by the consumer. Executing the consumer and
closing its source, registry and PQ intervals are separate caller requirements.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import build_static as build
from hia.platform.generation_bulk_consumer_v37 import build_static as retained_build
from hia.platform.generation_bulk_consumer_v37 import readback as retained_reader
from hia.platform.generation_witness_constructor_v17 import link_readback

PROFILE = "hia/platform/generation_streaming_verify_v39"
ARCHIVE = "libtrnm_generation_verify_v39.a"
RECEIPT = "v39-native-build.json"
SCHEMA = "trnm.hia.generation-verify-archive-readback.v39"


def need(value, message):
    if not value:
        raise ValueError(message)


def exact(observed, expected, message):
    need(observed == expected, message)


def identity(path):
    return retained_build.identity(Path(path))


def ordinary(path):
    return retained_build.ordinary(Path(path))


def unique(pairs):
    result = {}
    for name, value in pairs:
        need(name not in result, "Duplicate V39 native receipt field")
        result[name] = value
    return result


def reject(call, name):
    try:
        call()
    except ValueError as error:
        return {"name": name, "rejected": True, "reason": str(error)}
    raise ValueError("An altered V39 native observation was accepted: " + name)


def receipt_matches(actual, replayed, directory):
    expected = copy.deepcopy(replayed)
    expected["compiler_receipt"]["output"] = str(directory / "verify-raw.o")
    expected["normalization_argv"][-2:] = [str(directory / "verify-raw.o"),
                                         str(directory / "verify.o")]
    expected["archive_argv"][-2:] = [str(directory / ARCHIVE), str(directory / "verify.o")]
    exact(actual, expected, "Actual V39 receipt differs from independent source/Core/native emission")


def checked_members(raw, object_bytes):
    members = retained_build.archive_members(raw, [("verify.o", build.PUBLIC)])
    exact(members, [("verify.o", object_bytes)],
          "Actual V39 archive member differs from independently normalized native code")
    return [{"name": name, "bytes": len(value), "sha256": build.sha(value)}
            for name, value in members]


def archive(root, directory, output, backend, compiler=None, compiler_sha256=None):
    root = Path(root).resolve(strict=True)
    directory = Path(directory).resolve(strict=True)
    output = Path(output).resolve()
    need(not output.exists() and not output.is_relative_to(root)
         and not output.is_relative_to(directory) and not directory.is_relative_to(output),
         "V39 independent readback needs a fresh separate output outside the source and Cargo archive")
    output.mkdir(parents=True)
    try:
        return _archive(root, directory, output, backend, compiler, compiler_sha256)
    except BaseException as error:
        (output / "failure.json").write_text(json.dumps({
            "schema": SCHEMA, "status": "FAIL", "backend": backend, "failure": repr(error),
        }, indent=2, sort_keys=True) + "\n")
        raise


def _archive(root, directory, output, backend, compiler, compiler_sha256):
    authority_before = {}
    for module, relative in (
            (build, PROFILE + "/build_static.py"),
            (retained_build, "hia/platform/generation_bulk_consumer_v37/build_static.py"),
            (retained_reader, "hia/platform/generation_bulk_consumer_v37/readback.py"),
            (link_readback, "hia/platform/generation_witness_constructor_v17/link_readback.py")):
        exact(Path(module.__file__).resolve(strict=True), root / relative,
              "V39 archive authority belongs to another actual source tree")
        authority_before[root / relative] = ordinary(root / relative)
    tools, environment = retained_build.tools(), retained_build.environment()
    kwargs, compiler_identity = retained_build.select_compiler(backend, compiler, compiler_sha256)
    report = json.loads(ordinary(directory / RECEIPT), object_pairs_hook=unique)
    for key, value in {
            "schema": "trnm.hia.generation-streaming-verify-static.v39",
            "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "backend": backend,
            "public": build.PUBLIC, "sqlite_objects_in_archive": 0,
            "native_consumer_integrated": False, "original_rust_compared": False,
            "public_node_qualified": False, "producer_closure_qualified": False,
            "production_activation": False}.items():
        exact(report[key], value, "Actual V39 native producer scope differs: " + key)
    captured = dict(authority_before)
    for name in report["source_sha256"]:
        relative = Path(name)
        need(not relative.is_absolute() and relative.as_posix() == name
             and ".." not in relative.parts and "." not in relative.parts,
             "A V39 receipt source path is not canonical inside its admitted tree")
        captured[root / name] = ordinary(root / name)
    for name in report["producer_sha256"]:
        need(isinstance(name, str) and Path(name).name == name and name not in (".", ".."),
             "A V39 receipt producer path is not an immediate profile file")
        path = root / PROFILE / name
        captured[path] = ordinary(path)
    captured[Path(__file__).resolve(strict=True)] = ordinary(Path(__file__).resolve(strict=True))
    artifacts = {directory / name: identity(directory / name)
                 for name in (RECEIPT, "verify-raw.o", "verify.o", ARCHIVE)}
    replay_directory = output / "fresh-source-emission"
    replay_directory.mkdir()
    replayed = build.emit(root, replay_directory, backend, **kwargs)
    receipt_matches(report, replayed, directory)
    for name in ("verify-raw.o", "verify.o", ARCHIVE):
        exact(ordinary(directory / name), ordinary(replay_directory / name),
              "Actual V39 Cargo artifact differs from independent source emission: " + name)
    raw, normalized = ordinary(directory / "verify-raw.o"), ordinary(directory / "verify.o")
    archive_bytes = ordinary(directory / ARCHIVE)
    members = checked_members(archive_bytes, normalized)
    controls = []
    altered = copy.deepcopy(report)
    altered["source_sha256"].pop(next(iter(altered["source_sha256"])))
    controls.append(reject(lambda: receipt_matches(altered, replayed, directory), "omitted_source_input"))
    altered = copy.deepcopy(report)
    altered["compiler_receipt"]["chain_migration"]["core_sha256"] = "0" * 64
    controls.append(reject(lambda: receipt_matches(altered, replayed, directory), "changed_core_receipt"))
    raw_image = link_readback.Image(raw, 1)
    section, offset, _, _ = raw_image.function("f0")
    changed = bytearray(raw)
    changed[raw_image.sections[section][4] + offset] ^= 1
    changed_receipt = copy.deepcopy(report["compiler_receipt"])
    for key in ("artifact_sha256", "object_sha256"):
        changed_receipt[key] = build.sha(bytes(changed))
    controls.append(reject(lambda: retained_reader.native_matches(
        bytes(changed), changed_receipt, ordinary(replay_directory / "verify-raw.o"),
        replayed["compiler_receipt"], directory / "verify-raw.o"),
        "raw_body_and_receipt_hash_rewritten"))
    normalized_image = link_readback.Image(normalized, 1)
    section, offset, _, _ = normalized_image.function(build.PUBLIC)
    changed = bytearray(normalized)
    changed[normalized_image.sections[section][4] + offset] ^= 1
    controls.append(reject(lambda: exact(bytes(changed), ordinary(replay_directory / "verify.o"),
                                        "Changed normalized V39 body with a new claimed digest"),
                           "normalized_body_and_hash_rewritten"))
    changed = bytearray(archive_bytes)
    at = archive_bytes.find(normalized)
    need(at >= 0, "Actual V39 archive member cannot be located")
    changed[at] ^= 1
    controls.append(reject(lambda: checked_members(bytes(changed), normalized), "archive_member_changed"))
    controls.append(reject(lambda: checked_members(archive_bytes + archive_bytes[8:], normalized),
                           "archive_extra_members"))
    controls.append(reject(lambda: checked_members(archive_bytes[:-1], normalized), "archive_truncated"))
    for path, expected in artifacts.items():
        exact(identity(path), expected, "Actual V39 Cargo artifact changed during readback")
    for path, expected in captured.items():
        exact(ordinary(path), expected, "Actual V39 source changed during independent readback")
    exact(retained_build.tools(), tools, "Actual native tools changed during V39 readback")
    exact(retained_build.environment(), environment, "Native selector environment changed during V39 readback")
    if compiler_identity is not None:
        exact(identity(compiler_identity["path"]),
              {key: compiler_identity[key] for key in ("bytes", "sha256")},
              "The actual native compiler changed during V39 readback")
    result = {
        "schema": SCHEMA, "status": "PASS", "backend": backend,
        "receipt": artifacts[directory / RECEIPT], "archive": artifacts[directory / ARCHIVE],
        "archive_members": members,
        "objects": {"verify": {
            "source": build.COMPONENT, "public": build.PUBLIC,
            "raw": artifacts[directory / "verify-raw.o"], "normalized": artifacts[directory / "verify.o"],
            "independent_raw": identity(replay_directory / "verify-raw.o"),
            "independent_normalized": identity(replay_directory / "verify.o"),
            "compiler_receipt": replayed["compiler_receipt"],
        }},
        "tools": tools, "environment": environment, "compiler": compiler_identity,
        "rejected_data_controls": controls, "source_core_and_fresh_raw_objects_replayed": True,
        "normalization_independently_replayed": True,
        "source_tool_and_artifact_intervals_unchanged": True,
        "altered_objects_executed": False, "rust_consumer_execution_claimed": False,
    }
    (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result
