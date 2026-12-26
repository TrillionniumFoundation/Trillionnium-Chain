"""Publish the retained x64 TaskLock with its complete current Cargo inputs.

This versioned entry point executes the unchanged v5 TaskLock producer and its
complete validators. It adds the already published AArch64 selector inputs to
the real source map, because both build scripts compile those modules even when
the x64 selfhost profile is selected. Every manifest path names physical bytes;
there is no historical source view or replacement of a retained producer.

The AArch64 metadata is checked against its own complete source collector,
typed projection, archive and linker script. It is an input here, never an
output of this entry point. The v5 current TaskLock outputs cannot become
source inputs. The only temporary Python binding is the retained producer's
source collector; it is restored on success and on every exception.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path, PurePosixPath

from hia.platform.worker_profiles_successor_v5 import common
from hia.platform.worker_profiles_successor_v5 import task_lock as retained
from hia.platform.worker_task_lock_aarch64_v1 import static_build as arm

ROOT = arm.ROOT
ENTRYPOINT = "hia/platform/worker_task_lock_x64_compat_v1/publication.py"
ORIGINAL_SOURCES = retained.sources
LOADED_SOURCE = Path(__file__).read_bytes()
SCHEMA = "trnm.worker-task-lock-x64-explicit-cargo-inputs.v1"
ARM_FILES = tuple(arm.NATIVE + "/" + name for name in (
    "task_lock_source.json", "task_lock_binding.rs",
    "task_lock_direct.hex", "task_lock_sections.ld",
))
TASK_CALLER = "trillionnium/crates/trnm-worker-agent/src/native_task_lock.rs"


def require(value, message):
    common.require(value, message)


def unique(pairs):
    answer = {}
    for key, value in pairs:
        require(key not in answer, "duplicate AArch64 metadata field")
        answer[key] = value
    return answer


def source(name):
    pure = PurePosixPath(name)
    require(isinstance(name, str) and pure.as_posix() == name
            and not pure.is_absolute() and ".." not in pure.parts
            and all(part not in ("", ".") for part in name.split("/"))
            and not any(char in name for char in "\\\r\n\0"),
            "noncanonical TaskLock input path")
    require(not name.startswith(common.CURRENT_REL + "/"),
            "current x64 publication output cannot be a source input")
    return common.read(ROOT / name)


def validate_arm_inputs(raws, source_map):
    """Validate the complete physical selector input set without executing ARM."""
    require(set(raws) == set(ARM_FILES), "exact four AArch64 metadata inputs required")
    manifest = json.loads(raws[ARM_FILES[0]], object_pairs_hook=unique)
    require(manifest["schema"] == arm.SCHEMA
            and manifest["target"] == arm.TARGET
            and manifest["profile"] == arm.PROFILE
            and manifest["toolchain_revision"] == arm.TOOLCHAIN_REVISION
            and manifest["direct_entry_sha256"] == arm.DIRECT_ENTRY_SHA256
            and manifest["kernel_page_bytes"] == arm.contract.KERNEL_PAGE_BYTES,
            "AArch64 static selector contract differs")
    require(manifest["sources"] == source_map == arm.sources() and source_map,
            "complete AArch64 physical source map differs")
    require(manifest["exports"] == list(arm.contract.PUBLIC)
            and manifest["runtime_imports"] == []
            and manifest["whole_worker_native"] is False
            and manifest["production_activation"] is False,
            "AArch64 selector ownership or scope differs")
    require(raws[ARM_FILES[1]] == arm.rust_binding(manifest, raws[ARM_FILES[0]]),
            "complete AArch64 typed projection differs")
    encoded = raws[ARM_FILES[2]]
    require(encoded and all(byte in b"0123456789abcdef\n" for byte in encoded),
            "AArch64 archive hex is not canonical")
    archive = bytes.fromhex(encoded.decode("ascii"))
    require(archive.startswith(b"!<arch>\n")
            and common.identity(archive) == manifest["archive"],
            "complete AArch64 archive differs")
    script = raws[ARM_FILES[3]]
    require(manifest["linker_script"] == {
                "path": ARM_FILES[3], **common.identity(script)}
            and script == source("hia/platform/worker_task_lock_aarch64_v1/owner_sections.ld"),
            "complete AArch64 source-owned linker script differs")
    for name, pin in source_map.items():
        require(common.identity(source(name)) == pin,
                "AArch64 source no longer matches its collector: " + name)
    return manifest


def arm_inputs():
    source_map = arm.sources()
    raws = {name: source(name) for name in ARM_FILES}
    manifest = validate_arm_inputs(raws, source_map)
    values = dict(source_map)
    for name, raw in raws.items():
        pin = common.identity(raw)
        require(name not in values, "AArch64 output occurs in its own source domain")
        values[name] = pin
    values[TASK_CALLER] = common.identity(source(TASK_CALLER))
    return dict(sorted(values.items())), manifest


def sources():
    require(Path(__file__).resolve() == ROOT / ENTRYPOINT
            and source(ENTRYPOINT) == LOADED_SOURCE,
            "executing compatibility entry point differs from physical source")
    require(retained.sources in (ORIGINAL_SOURCES, sources),
            "retained TaskLock source collector was replaced")
    original = ORIGINAL_SOURCES()
    additional, _ = arm_inputs()
    additional[ENTRYPOINT] = common.identity(LOADED_SOURCE)
    answer = dict(original)
    for name, pin in additional.items():
        require(name not in answer or answer[name] == pin,
                "original and additional physical source identities disagree: " + name)
        answer[name] = pin
    require(original and len(answer) <= 10000,
            "complete bounded TaskLock input roster required")
    for name, pin in answer.items():
        require(common.identity(source(name)) == pin,
                "complete TaskLock physical source identity differs: " + name)
    return dict(sorted(answer.items()))


@contextmanager
def explicit_sources():
    require(retained.sources is ORIGINAL_SOURCES,
            "retained TaskLock source scope must be exclusive")
    expected = sources()
    retained.sources = sources
    try:
        yield expected
    finally:
        retained.sources = ORIGINAL_SOURCES
        require(retained.sources is ORIGINAL_SOURCES,
                "retained TaskLock source collector was not restored")


def package(output):
    output = Path(output).resolve()
    original_before = ORIGINAL_SOURCES()
    arm_before, _ = arm_inputs()
    carrier = ROOT / common.CURRENT_REL
    retained_files = {
        name: common.read(carrier / name)
        for name in common.PUBLICATION["task_lock"]
    }
    old_archive = bytes.fromhex(retained_files["task_lock_selfhost.hex"].decode("ascii"))
    with explicit_sources() as before:
        result = retained.package(output)
        manifest = common.verify_generated("task_lock", output)
        require(result["status"] == "PASS" and result["source_unchanged"]
                and manifest["sources"] == before == sources(),
                "original TaskLock producer or complete current source validation differs")
        require(common.read(output / "libtrnm_worker_task_lock_hia.a") == old_archive
                and common.read(output / "task_lock_selfhost.hex")
                    == retained_files["task_lock_selfhost.hex"]
                and common.read(output / "task_lock_sections.ld")
                    == retained_files["task_lock_sections.ld"],
                "actual retained TaskLock archive or linker script changed")
    require(retained.sources is ORIGINAL_SOURCES
            and ORIGINAL_SOURCES() == original_before
            and arm_inputs()[0] == arm_before
            and {name: common.read(carrier / name) for name in retained_files} == retained_files,
            "original producer, source inputs or retained publications changed")
    proof = {
        "schema": SCHEMA,
        "status": "ORIGINAL_TASK_PRODUCER_AND_EXPLICIT_CARGO_SOURCES_PASSED",
        "original_producer": "hia/platform/worker_profiles_successor_v5/task_lock.py",
        "original_result": common.identity(common.read(output / "result.json")),
        "original_source_count": len(original_before),
        "complete_source_count": len(before),
        "additional_sources": {name: before[name] for name in before if name not in original_before},
        "manifest": common.identity(common.read(output / "task_lock_source.json")),
        "archive": common.identity(old_archive),
        "all_original_source_inputs_retained": True,
        "all_source_paths_are_physical": True,
        "original_producer_restored": True,
        "original_archive_and_script_unchanged": True,
        "original_publication_files_unchanged": True,
        "original_static_consumers_executed": True,
        "arm_product_executed": False,
        "whole_worker_qualified": False,
        "production_activation": False,
    }
    common.save(output / "explicit-cargo-inputs.json", proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output), sort_keys=True))
