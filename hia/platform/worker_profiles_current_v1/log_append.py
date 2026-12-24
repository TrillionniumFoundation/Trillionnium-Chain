"""Qualify a genuine two-object Log archive sharing the frozen Ack append owner.

The existing native builders still emit all objects. This producer packages
only Log's adapter and renamed encoder; its sole unresolved native import is
provided by the unchanged six-object Ack archive. No second reader/cache or
standalone entry is included in the thin archive.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import time
import traceback

from hia.platform.worker_journal_log_append import build as native_build
from hia.platform.worker_profiles_current_v1 import common
from hia.platform.worker_journal_log_append.build import HERE, ROOT, identity, require, save
from hia.platform.worker_journal_log_append.contract import PUBLIC
from hia.platform.worker_profiles_current_v1 import ack_append as ack_static
from hia.platform.worker_journal_write.contract import COMPILER_SHA256, elf

SCHEMA = "trnm.worker-log-append-static-binding.v1"
BOUNDARY = common.CURRENT_REL
# Historical exact Ack manifest pin remains enforced by the unchanged historical producer.
MEMBERS = (("log-adapter.o", "adapter.o"), ("log-encoder.o", "encoder.o"))
TEXT_ENTRIES = {"log-adapter.o": "trnm_worker_journal_log_append_event_v1",
                "log-encoder.o": "wjla_encode_hia"}
REQUIRED_IMPORTS = ("trnm_worker_journal_append_v1",)
DEFINITIONS = {*PUBLIC, "wjla_encode_hia"}
NORMAL_SUMMARY = {
    "kind": "summary", "status": "PASS", "log_operations": 17, "ack_operations": 5,
    "initial_refusals": 2, "complete_file_bytes": True, "input_preserved": True,
    "result_canaries": True, "live_lock_released": True, "mixed_recovery": True,
    "one_linked_append_owner": True, "no_runtime_observer": True,
}


def sources():
    result = dict(native_build.sources())
    for name, value in ack_static.sources().items():
        require(name not in result or result[name] == value,
                "Log and shared Ack source identities disagree: " + name)
        result[name] = value
    return common.source_union(result)


def command(argv, directory, *, inputs=(), cwd=ROOT, timeout=60):
    """Keep raw streams, failed outcomes and source/artifact intervals."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    arguments = list(map(str, argv))
    watched = {str(Path(path).resolve(strict=True)): identity(path) for path in inputs}
    before = sources()
    save(directory / "source-before.json", before)
    started = time.monotonic()
    try:
        result = subprocess.run(arguments, cwd=cwd, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
        launch_error = None
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        launch_error = None
    except OSError as error:
        stdout, stderr, code, timed_out = b"", b"", None, False
        launch_error = repr(error)
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = sources()
    save(directory / "source-after.json", after)
    artifact_after = {name: identity(name) for name in watched}
    receipt = {
        "argv": arguments, "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
        "launch_error": launch_error, "timeout_seconds": timeout,
        "seconds": time.monotonic() - started, "inputs_before": watched,
        "inputs_after": artifact_after, "source_unchanged": before == after,
        "stdout": identity(directory / "stdout.raw"),
        "stderr": identity(directory / "stderr.raw"),
    }
    save(directory / "command.json", receipt)
    require(before == after and watched == artifact_after, "Static Log command changed source or inputs")
    require(code == 0 and not timed_out and not stderr,
            "Actual static Log command failed: " + str(directory))
    return stdout


def inspect_thin_objects(objects):
    """Admit precisely two relocatable members and their one owner import."""
    require(tuple(objects) == tuple(name for name, _ in MEMBERS), "Thin Log object roster differs")
    definitions, imports = set(), set()
    for member, path in objects.items():
        header, sections, symbols, _ = elf(Path(path).read_bytes())
        require(header[1] == 1, "Thin Log member is not ET_REL: " + member)
        require(not any(name.startswith(".wja_read_") for name in sections),
                "Thin Log member duplicates the shared reader/cache")
        for name, section in sections.items():
            if section["flags"] & 2 and section["bytes"]:
                require(name == ".text" and section["flags"] == 6,
                        "Thin Log member adds undeclared allocated storage: " + name)
        for row in symbols(".symtab"):
            if not row["name"]:
                continue
            if not row["section"]:
                imports.add(row["name"])
            elif row["info"] >> 4 == 1:
                require(row["name"] not in definitions, "Duplicate thin Log global definition")
                definitions.add(row["name"])
    require(definitions == DEFINITIONS and imports - definitions == set(REQUIRED_IMPORTS)
            and "_start" not in definitions, "Thin Log native symbol closure differs")
    return {"defined_globals": sorted(definitions), "required_imports": sorted(imports - definitions),
            "single_shared_append_required": True, "reader_or_cache_storage": False,
            "standalone_start": False}


def inspect_thin_text(product, objects):
    """Reapply and read back every complete Log text byte and relocation."""
    _, linked_sections, linked_symbols, _ = elf(product)
    table = linked_symbols(".symtab")
    text = linked_sections[".text"]
    all_definitions = DEFINITIONS | ack_static.DEFINITIONS
    for name in all_definitions:
        ack_static.unique_symbol(table, name)
    observations = {}
    for member, source in objects.items():
        _, original, original_symbols, _ = elf(Path(source).read_bytes())
        symbols = original_symbols(".symtab")
        entry = TEXT_ENTRIES[member]
        base = (ack_static.unique_symbol(table, entry)["value"]
                - ack_static.unique_symbol(symbols, entry)["value"])
        expected = bytearray(original[".text"]["data"])
        relocations = []
        for section in original.values():
            if section["type"] not in (4, 9):
                continue
            require(section["type"] == 4 and section["entry_bytes"] == 24
                    and section is original.get(".rela.text"),
                    "Unexpected thin Log relocation section")
            for at in range(0, section["bytes"], 24):
                offset, info, addend = struct.unpack_from("<QQq", section["data"], at)
                index, kind = info >> 32, info & 0xffffffff
                require(index < len(symbols) and kind in (2, 4) and offset + 4 <= len(expected),
                        "Unexpected thin Log relocation shape")
                name = symbols[index]["name"]
                require(name in all_definitions, "Undeclared thin Log native import: " + name)
                target = ack_static.unique_symbol(table, name)["value"]
                relative = target + addend - (base + offset)
                require(-(1 << 31) <= relative < 1 << 31, "Final Log relocation exceeds rel32")
                struct.pack_into("<i", expected, offset, relative)
                relocations.append({"offset": offset, "type": kind, "symbol": name,
                                    "addend": addend, "target_address": target, "relative": relative})
        at = base - text["address"]
        require(0 <= at and at + len(expected) <= text["bytes"]
                and text["data"][at:at + len(expected)] == expected,
                "Final consumer changed genuine Log instructions: " + member)
        observations[member] = {"text_bytes": len(expected),
                                "text_sha256": hashlib.sha256(expected).hexdigest(),
                                "relocations": relocations, "all_bytes_read_back": True}
    require(not observations["log-encoder.o"]["relocations"], "Genuine Log encoder acquired an import")
    require(any(row["symbol"] == REQUIRED_IMPORTS[0]
                for row in observations["log-adapter.o"]["relocations"]),
            "Log adapter no longer calls the shared native append owner")
    return observations


def inspect_consumer(path, ack_native, ack_objects, log_objects):
    ack = ack_static.inspect_consumer(path, ack_native, ack_objects)
    raw = Path(path).read_bytes()
    _, _, symbols, _ = elf(raw)
    native_names = DEFINITIONS | ack_static.DEFINITIONS
    require(not any(row["name"] in native_names and not row["section"]
                    for row in symbols(".dynsym")), "Static Log operation remained a dynamic import")
    thin = inspect_thin_objects(log_objects)
    return {"artifact": identity(path), "ack": ack, "thin_object_contract": thin,
            "log_text": inspect_thin_text(raw, log_objects),
            "one_append_reader_cache": True, "complete_native_objects": 8,
            "runtime_host_business_proxy": False, "rwx": False, "executable_stack": False}


def rust_binding(manifest, raw):
    """Project the real manifest into dependency-free typed build constants."""
    def quoted(value):
        require(isinstance(value, str) and value.isascii(), "Non-ASCII Log build binding constant")
        return json.dumps(value)

    ack = manifest["shared_ack"]
    script = manifest["shared_linker_script"]
    strings = {
        "PUBLICATION_NAMESPACE": manifest["publication_namespace"],
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "TOOLCHAIN_REVISION": manifest["toolchain_revision"], "COMPILER_SHA256": manifest["compiler_sha256"],
        "MANIFEST_SHA256": hashlib.sha256(raw).hexdigest(), "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ACK_MANIFEST_SHA256": ack["manifest"]["sha256"],
        "ACK_ARCHIVE_SHA256": ack["archive"]["sha256"],
        "SHARED_SCRIPT_PATH": script["path"], "SHARED_SCRIPT_SHA256": script["sha256"],
    }
    lines = ["// Generated from actually qualified thin Log and shared Ack objects; do not edit.",
             "// The existing Ack owner supplies the only append reader/cache and linker layout."]
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quoted(value)};"])
    for name, value in (("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
                        ("ACK_ARCHIVE_BYTES", ack["archive"]["bytes"]),
                        ("SHARED_SCRIPT_BYTES", script["bytes"])):
        require(type(value) is int and value >= 0, "Invalid Log binding extent")
        lines.append(f"pub const {name}: usize = {value};")
    for name, values in (("EXPORTS", manifest["exports"]),
                         ("REQUIRED_IMPORTS", manifest["required_imports"])):
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &[&str] = &["])
        lines.extend("    " + quoted(value) + "," for value in values)
        lines.append("];")
    lines.extend(["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, &str)] = &["])
    for name, value in sorted(manifest["sources"].items()):
        lines.append(f"    ({quoted(name)}, {value['bytes']}, {quoted(value['sha256'])}),")
    lines.append("];")
    return ("\n".join(lines) + "\n").encode()


def capture_files(directory, destination):
    destination.mkdir(parents=True, exist_ok=False)
    rows = {}
    for index, path in enumerate(sorted(directory.iterdir(), key=lambda p: os.fsencode(p.name))):
        metadata = path.lstat()
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1,
                "Unexpected live object in bounded static Log fixture")
        target = destination / (str(index) + ".raw")
        shutil.copyfile(path, target)
        require(identity(path) == identity(target), "Complete static Log file capture changed")
        rows[os.fsencode(path.name).hex()] = {"mode": stat.S_IMODE(metadata.st_mode),
                                            "uid": metadata.st_uid, "nlink": metadata.st_nlink,
                                            "capture": target.name, **identity(target)}
    save(destination / "files.json", rows)
    return rows


def verify_ack_binding(output):
    """Verify the complete freshly rebuilt current Ack dependency, preserving history separately."""
    common.history()
    output = Path(output)
    manifest = common.verify_generated("ack_append", output)
    names = common.PUBLICATION["ack_append"]
    values = {name: identity(output / name) for name in names}
    result = json.loads((output / "result.json").read_bytes())
    require(result["status"] == "PASS" and len(result["consumers"]) == 4
            and result["source_unchanged"]
            and result["binding"] == values["ack_append_source.json"]
            and result["archive"] == manifest["archive"],
            "Current shared Ack did not complete all original static consumers")
    require(manifest["archive"] == identity(output / "libtrnm_worker_ack_append_hia.a"),
            "Fresh shared Ack archive differs")
    require((output / "ack_append_sections.ld").read_bytes()
            == (ROOT / "hia/platform/worker_journal_append/owner_sections.ld").read_bytes(),
            "Current shared Ack layout changed")
    common.unchanged_archive("ack_append", output / "libtrnm_worker_ack_append_hia.a")
    return manifest, values


def package(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Static qualification output must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    require(not any(os.environ.get(name) for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")),
            "Static Log qualification requires an uninjected runtime")
    consumers, stage = [], "shared-Ack-rebuild"
    try:
        ack_result = ack_static.package(output / "ack")
        require(ack_result["status"] == "PASS" and len(ack_result["consumers"]) == 4,
                "All retained old-v1 Ack consumers are required")
        ack_manifest, ack_bindings = verify_ack_binding(output / "ack")
        stage = "native-Log-build"
        library, proof = native_build.build(output / "native")
        native = library.parent
        require(proof["source_inputs"] == native_build.sources(), "Native Log sources changed")
        ack_native = output / "ack/native"
        require((native / "append/owner.o").read_bytes() == (ack_native / "append/owner.o").read_bytes(),
                "Log ordinary append and shared Ack projection have different original owners")
        require((native / "append/reader/owner.elf").read_bytes()
                == (ack_native / "append/reader/owner.elf").read_bytes(), "Log and Ack readers differ")
        object_directory = output / "objects"
        object_directory.mkdir()
        objects = {}
        for name, relative in MEMBERS:
            path = object_directory / name
            shutil.copyfile(native / relative, path)
            require(path.read_bytes() == (native / relative).read_bytes(), "Thin native object copy changed")
            objects[name] = path
        object_contract = inspect_thin_objects(objects)
        archive = output / "libtrnm_worker_log_append_hia.a"
        ar = Path("/usr/bin/ar").resolve(strict=True)
        stage = "thin-archive"
        names = list(objects)
        inputs = [ar, *objects.values()]
        require(not command([ar, "crsD", archive, *names], output / "archive-build",
                            inputs=inputs, cwd=object_directory), "Archive creation emitted stdout")
        require(command([ar, "t", archive], output / "archive-list", inputs=[ar, archive])
                == ("\n".join(names) + "\n").encode(), "Thin archive member roster differs")
        for name, path in objects.items():
            require(command([ar, "p", archive, name], output / (name + "-readback"), inputs=[ar, archive])
                    == path.read_bytes(), "Thin archive changed native object: " + name)
        repeat = output / "repeat.a"
        require(not command([ar, "crsD", repeat, *names], output / "archive-repeat",
                            inputs=inputs, cwd=object_directory) and repeat.read_bytes() == archive.read_bytes(),
                "Thin Log archive is not deterministic")
        ack_archive = output / "ack/libtrnm_worker_ack_append_hia.a"
        script = output / "ack/ack_append_sections.ld"
        ack_objects = {name: output / "ack/objects" / name for name, _ in ack_static.MEMBERS}
        for compiler_name, standard, language in (("gcc", "c11", "c"), ("g++", "c++17", "c++")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_identity = identity(compiler)
            command([compiler, "--version"], output / (compiler_name + "-version"), inputs=[compiler])
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                stage = name
                binary = output / (name + "-static")
                binding_inputs = [compiler, HERE / "static_consumer.c", HERE / "worker_journal_log_append.h",
                                  ack_static.HERE / "worker_journal_ack_append.h", archive, ack_archive, script]
                argv = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-fPIE", "-pie", "-x", language, HERE / "static_consumer.c", "-x", "none",
                        archive, ack_archive, "-Wl,-T," + str(script),
                        "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", binary]
                require(not command(argv, output / (name + "-compile"), inputs=binding_inputs),
                        "Static mixed compilation emitted stdout")
                inspection = inspect_consumer(binary, ack_native, ack_objects, objects)
                directory = output / (name + "-execute")
                directory.mkdir()
                filesystem = directory / "fs"
                filesystem.mkdir()
                old_files = capture_files(filesystem, directory / "files-before")
                try:
                    raw = command([binary, filesystem], directory / "process", inputs=[binary, *binding_inputs])
                finally:
                    new_files = capture_files(filesystem, directory / "files-after")
                rows = [json.loads(line) for line in raw.splitlines()]
                require(len(rows) == 23 and rows[-1] == NORMAL_SUMMARY
                        and all(row.get("kind") == "operation" and row["input_preserved"]
                                and row["result_canaries"] and len(row["result"]) in (12, 20)
                                for row in rows[:-1])
                        and len({row["case"] for row in rows[:-1]}) == 22,
                        "Static mixed consumer operation roster differs")
                require(sum(len(row["result"]) == 12 for row in rows[:-1]) == 17
                        and sum(len(row["result"]) == 20 for row in rows[:-1]) == 5
                        and not old_files and len(new_files) == 2,
                        "Static mixed consumer omitted complete operation or filesystem observations")
                require(identity(binary) == inspection["artifact"], "Static consumer changed during execution")
                consumers.append({"standard": standard, "optimization": optimization,
                                  "compiler": {"path": str(compiler), **compiler_identity},
                                  "inspection": inspection, "observation": rows[-1],
                                  "retained_files": new_files})
                save(output / "completed-consumers.json", consumers)
            require(identity(compiler) == compiler_identity, "Static C/C++ compiler changed")
        after = sources()
        save(output / "source-after.json", after)
        require(before == after, "Static Log source changed during qualification")
        verify_ack_binding(output / "ack")
        legacy_archive = common.unchanged_archive("log_append", archive)
        pin = json.loads((ROOT / "hia/toolchain.lock.json").read_bytes())
        manifest = {
            "schema": SCHEMA, "publication_namespace": common.NAMESPACE,
            "retained_history": legacy_archive, "target": "x86_64-unknown-linux-gnu",
            "toolchain_revision": pin["revision"], "compiler_sha256": COMPILER_SHA256,
            "archive": identity(archive), "members": {name: identity(path) for name, path in objects.items()},
            "sources": before, "exports": list(PUBLIC), **object_contract,
            "shared_ack": {"manifest": ack_bindings["ack_append_source.json"],
                           "archive": ack_manifest["archive"], "binding_files": ack_bindings,
                           "members": ack_manifest["members"], "source_inputs": len(ack_manifest["sources"])},
            "shared_linker_script": {"path": BOUNDARY + "/ack_append_sections.ld", **identity(script)},
            "genuine_hia_serialization": True, "genuine_hia_journal_admission": True,
            "platform_isa_boundary": True, "one_append_reader_cache": True,
            "runtime_host_business_proxy": False, "panic_unwind_equivalence": False,
            "whole_worker_native": False, "production_activation": False,
        }
        save(output / "log_append_source.json", manifest)
        (output / "log_append_binding.rs").write_bytes(
            rust_binding(manifest, (output / "log_append_source.json").read_bytes()))
        encoded = archive.read_bytes().hex()
        (output / "log_append_selfhost.hex").write_text(
            "\n".join(encoded[i:i + 96] for i in range(0, len(encoded), 96)) + "\n")
        result = {
            "schema": "trnm.worker-log-append-static-consumers.v1", "status": "PASS",
            "binding": identity(output / "log_append_source.json"), "archive": identity(archive),
            "shared_ack_manifest": ack_bindings["ack_append_source.json"],
            "shared_ack_archive": ack_manifest["archive"], "native_owner": proof["artifact"],
            "retained_ack_consumers": len(ack_result["consumers"]), "consumers": consumers,
            "source_unchanged": True, "original_rust_comparison": False,
            "panic_unwind_equivalence": False, "whole_worker_native": False, "production_activation": False,
        }
        save(output / "result.json", result)
        return result
    except Exception as error:
        after = sources()
        save(output / "source-after.json", after)
        (output / "failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", {"schema": "trnm.worker-log-append-static-consumers.v1", "status": "FAIL",
                                     "stage": stage, "error": repr(error), "completed_consumers": consumers,
                                     "source_unchanged": before == after})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = package(args.output)
    print(json.dumps({"status": result["status"], "archive": result["archive"],
                      "consumers": len(result["consumers"]), "output": str(args.output.resolve())}, sort_keys=True))
