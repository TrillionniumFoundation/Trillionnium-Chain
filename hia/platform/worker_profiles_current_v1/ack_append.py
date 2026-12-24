"""Package the actual six-object Ack owner for ordinary static consumers.

The native builders still produce every object. GNU ar only places those exact
objects in a deterministic archive. The two clock imports remain explicit;
neither a hosted record encoder nor a clock observer is part of this product.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import time

from hia.platform.worker_journal_ack_append.build import ROOT, HERE, build, identity, require, save, sources as native_sources
from hia.platform.worker_profiles_current_v1 import common
from hia.platform.worker_journal_ack_append.contract import PUBLIC
from hia.platform.worker_journal_ack_append.authoring import generate_append_shared as append_shared
from hia.platform.worker_journal_write.contract import COMPILER_SHA256, elf

SCHEMA = "trnm.worker-ack-append-static-binding.v1"
BOUNDARY = common.CURRENT_REL


def sources():
    return common.source_union(native_sources())
MEMBERS = (
    ("ack-adapter.o", "adapter.o"),
    ("append-shared.o", "append-shared/owner.o"),
    ("append-policy.o", "append/policy.o"),
    ("ack-encoder.o", "encoder.o"),
    ("clock-adapter.o", "clock/adapter.o"),
    ("clock-millis.o", "clock/conversion-renamed.o"),
)
RUNTIME_IMPORTS = ("__errno_location", "clock_gettime")
DEFINITIONS = {
    *PUBLIC, "trnm_worker_journal_append_v1", "trnm_worker_now_ms_v1",
    "wja_reader_image", "wja_reader_state", "f0", "wjaa_encode_hia", "wnow_millis_hia",
}
TEXT_ENTRIES = {
    "ack-adapter.o": "trnm_worker_journal_append_ack_v1",
    "append-shared.o": "trnm_worker_journal_append_v1",
    "append-policy.o": "f0",
    "ack-encoder.o": "wjaa_encode_hia",
    "clock-adapter.o": "trnm_worker_now_ms_v1",
    "clock-millis.o": "wnow_millis_hia",
}


def rust_binding(manifest, raw):
    """Project actual reviewed metadata without changing the Cargo graph."""
    def quoted(value):
        require(isinstance(value, str) and value.isascii(), "Non-ASCII build binding constant")
        return json.dumps(value)

    lines = ["// Generated from the actually qualified static Ack owner; do not edit.",
             "// No JSON parser or new Cargo dependency is needed by the build."]
    strings = {
        "PUBLICATION_NAMESPACE": manifest["publication_namespace"],
        "SCHEMA": manifest["schema"], "TARGET": manifest["target"],
        "TOOLCHAIN_REVISION": manifest["toolchain_revision"],
        "COMPILER_SHA256": manifest["compiler_sha256"],
        "MANIFEST_SHA256": hashlib.sha256(raw).hexdigest(),
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "SCRIPT_PATH": manifest["linker_script"]["path"],
        "SCRIPT_SHA256": manifest["linker_script"]["sha256"],
    }
    for name, value in strings.items():
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &str = {quoted(value)};"])
    for name, value in (("ARCHIVE_BYTES", manifest["archive"]["bytes"]),
                        ("SCRIPT_BYTES", manifest["linker_script"]["bytes"])):
        require(type(value) is int and value >= 0, "Invalid Ack build binding extent")
        lines.append(f"pub const {name}: usize = {value};")
    for name, values in (("EXPORTS", manifest["exports"]),
                         ("RUNTIME_IMPORTS", manifest["runtime_imports"])):
        lines.extend(["#[rustfmt::skip]", f"pub const {name}: &[&str] = &["])
        lines.extend("    " + quoted(value) + "," for value in values)
        lines.append("];")
    lines.extend(["#[rustfmt::skip]", "pub const SOURCES: &[(&str, usize, &str)] = &["])
    for name, value in sorted(manifest["sources"].items()):
        lines.append(f"    ({quoted(name)}, {value['bytes']}, {quoted(value['sha256'])}),")
    lines.append("];")
    return ("\n".join(lines) + "\n").encode()


def command(argv, directory, *, cwd=None, timeout=60):
    """Keep complete command/stream receipts, including failed invocations."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    arguments = list(map(str, argv))
    working = Path(cwd or ROOT)
    started = time.monotonic()
    try:
        result = subprocess.run(arguments, cwd=working, capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        code, timed_out = None, True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    save(directory / "command.json", {
        "argv": arguments, "cwd": str(working), "exit_code": code,
        "timed_out": timed_out, "timeout_seconds": timeout,
        "seconds": time.monotonic() - started,
        "stdout": identity(directory / "stdout.raw"),
        "stderr": identity(directory / "stderr.raw"),
    })
    require(code == 0 and not timed_out and not stderr,
            "Static Ack command failed: " + repr(arguments) + "\n" + stderr.decode(errors="replace"))
    return stdout


def unique_symbol(rows, name):
    selected = [row for row in rows if row["name"] == name and row["section"]]
    require(len(selected) == 1, "Final static Ack symbol is not unique: " + name)
    return selected[0]


def plt_target(sections, symbols, name):
    """Resolve the exact final PLT jump by its GOT relocation, not a guess."""
    dynamic = symbols(".dynsym")
    destinations = []
    for section in sections.values():
        if section["type"] != 4 or section["entry_bytes"] != 24:
            continue
        for at in range(0, section["bytes"], 24):
            address, info, addend = struct.unpack_from("<QQq", section["data"], at)
            index, kind = info >> 32, info & 0xffffffff
            if kind == 7 and index < len(dynamic) and dynamic[index]["name"] == name:
                require(addend == 0, "Clock PLT relocation has an unexpected addend")
                destinations.append(address)
    require(len(destinations) == 1, "Clock import lacks one final PLT relocation: " + name)
    matches = []
    for label in (".plt", ".plt.sec"):
        section = sections.get(label)
        if section is None:
            continue
        # The actual pinned Rust LLD executable records sh_entsize=0 for
        # its ordinary x86-64 16-byte PLT. Validate the instructions and their
        # relocated GOT destination below instead of requiring GNU's metadata.
        require(section["entry_bytes"] in (0, 16) and section["bytes"] % 16 == 0,
                "Unsupported final static Ack PLT layout")
        step = 16
        for at in range(0, section["bytes"], step):
            entry = section["data"][at:at + step]
            # GNU x86-64 PLT, with an optional CET ENDBR64 prefix.
            prefix = 4 if entry[:4] == b"\xf3\x0f\x1e\xfa" else 0
            if entry[prefix:prefix + 2] != b"\xff\x25":
                continue
            displacement, = struct.unpack_from("<i", entry, prefix + 2)
            got = section["address"] + at + prefix + 6 + displacement
            if got == destinations[0]:
                matches.append(section["address"] + at)
    require(len(matches) == 1, "Clock import does not resolve to one actual PLT entry: " + name)
    return matches[0]


def inspect_text(product, objects):
    """Read back all six complete text sections after every actual relocation."""
    _, sections, symbols, _ = elf(product)
    linked = symbols(".symtab")
    text = sections[".text"]
    observations = {}
    for member, source in objects.items():
        _, original, original_symbols, _ = elf(source.read_bytes())
        table = original_symbols(".symtab")
        entry = TEXT_ENTRIES[member]
        base = unique_symbol(linked, entry)["value"] - unique_symbol(table, entry)["value"]
        expected = bytearray(original[".text"]["data"])
        resolutions = []
        for section in original.values():
            if section["type"] not in (4, 9):
                continue
            require(section["type"] == 4 and section["entry_bytes"] == 24
                    and section is original.get(".rela.text"),
                    "Unexpected static Ack object relocation section")
            for at in range(0, section["bytes"], 24):
                offset, info, addend = struct.unpack_from("<QQq", section["data"], at)
                index, kind = info >> 32, info & 0xffffffff
                require(index < len(table) and kind in (2, 4) and offset + 4 <= len(expected),
                        "Unexpected static Ack text relocation")
                name = table[index]["name"]
                require(name, "Anonymous static Ack relocation is not admitted")
                if name in RUNTIME_IMPORTS:
                    require(kind == 4, "Clock import must use a PLT32 call")
                    target = plt_target(sections, symbols, name)
                else:
                    require(name in DEFINITIONS, "Unexpected native object import: " + name)
                    target = unique_symbol(linked, name)["value"]
                relative = target + addend - (base + offset)
                require(-(1 << 31) <= relative < 1 << 31, "Final Ack relocation exceeds rel32")
                struct.pack_into("<i", expected, offset, relative)
                resolutions.append({"offset": offset, "type": kind, "symbol": name,
                                    "addend": addend, "target_address": target, "relative": relative})
        at = base - text["address"]
        require(0 <= at and at + len(expected) <= text["bytes"]
                and text["data"][at:at + len(expected)] == expected,
                "Final static consumer changed native text: " + member)
        observations[member] = {"text_bytes": len(expected),
                                "text_sha256": hashlib.sha256(expected).hexdigest(),
                                "relocations": resolutions, "all_bytes_read_back": True}
    require(len(observations["append-shared.o"]["relocations"]) == 16
            and observations["append-shared.o"]["text_bytes"] == 2681,
            "Retained append transaction prefix or relocation count changed")
    return observations


def inspect_consumer(path, native, objects):
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[9] == 56 and header[10] > 0,
            "Static Ack consumer must be a native ELF PIE")
    require(header[5] + header[10] * 56 <= len(raw), "Final ELF program headers exceed file")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56)
                for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                         and row[2] + row[5] <= len(raw) for row in loads),
            "Final Ack consumer has invalid or writable executable mappings")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6],
            "Final Ack consumer requires a non-executable stack")
    require(len([row for row in programs if row[0] == 0x6474e552 and row[1] == 4]) == 1,
            "Final Ack consumer requires GNU RELRO")
    rx, rw = sections[".wja_read_rx"], sections[".wja_read_rw"]
    reader = (native / "append/reader/owner.elf").read_bytes()
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (49152, 4096, 6, 3)
            and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 49152
            and rx["data"] + rw["data"] == reader,
            "Final Ack reader instructions or shared cache layout changed")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        require(len(owners) == 1 and owners[0][1] == flags
                and section["offset"] - owners[0][2] == section["address"] - owners[0][3],
                "Final Ack reader section does not have its qualified protection")
    table = symbols(".symtab")
    for name in DEFINITIONS:
        unique_symbol(table, name)
    dynamic = sections[".dynamic"]["data"]
    require(len(dynamic) % 16 == 0, "Final Ack dynamic table extent changed")
    entries = [struct.unpack_from("<QQ", dynamic, at) for at in range(0, len(dynamic), 16)]
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in entries if tag == 1]
    require(needed == ["libc.so.6"] and not any(tag in (15, 22, 29) for tag, _ in entries),
            "Ordinary static Ack consumer loaded an undeclared runtime product")
    require(any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            "Final Ack platform imports must bind before first invocation")
    imports = sorted({row["name"] for row in symbols(".dynsym") if row["name"] and not row["section"]})
    require(all(name in imports for name in RUNTIME_IMPORTS)
            and not any(name.startswith("trnm_") or name in DEFINITIONS for name in imports),
            "Native Ack component unexpectedly remained a dynamic import")
    projected = append_shared.verify_linked_projection(raw, (native / "append-shared/owner.o").read_bytes())
    return {"artifact": identity(path), "elf_type": "ET_DYN-PIE", "needed": needed,
            "consumer_runtime_imports": imports, "native_runtime_imports": list(RUNTIME_IMPORTS),
            "text": inspect_text(raw, objects), "append_projection": projected,
            "reader_rx_bytes": rx["bytes"], "reader_rw_bytes": rw["bytes"],
            "reader_image_exact": True, "one_embedded_reader_cache": True,
            "rwx": False, "executable_stack": False, "relro": True}


def package(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Current output must stay outside source")
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    library, proof = build(output / "native")
    native = library.parent
    common.native_domain(before, proof["source_inputs"], native_sources())
    object_directory = output / "objects"
    object_directory.mkdir()
    objects = {}
    definitions, imports = set(), set()
    for member, relative in MEMBERS:
        source = native / relative
        path = object_directory / member
        shutil.copyfile(source, path)
        require(path.read_bytes() == source.read_bytes(), "Static object copy changed")
        objects[member] = path
        header, _, symbols, _ = elf(path.read_bytes())
        require(header[1] == 1, "Static Ack member is not a relocatable ELF object")
        for row in symbols(".symtab"):
            if not row["name"]:
                continue
            if not row["section"]:
                imports.add(row["name"])
            elif row["info"] >> 4 == 1:
                require(row["name"] not in definitions, "Duplicate static native definition")
                definitions.add(row["name"])
    require(definitions == DEFINITIONS and sorted(imports - definitions) == list(RUNTIME_IMPORTS),
            "Static Ack object definitions or exact clock imports changed")
    projection = append_shared.verify_projection((native / "append/owner.o").read_bytes(),
                                                objects["append-shared.o"].read_bytes())
    ar = Path("/usr/bin/ar").resolve(strict=True)
    ar_identity = identity(ar)
    archive = output / "libtrnm_worker_ack_append_hia.a"
    names = list(objects)
    require(not command([ar, "crsD", archive, *names], output / "archive-build", cwd=object_directory),
            "Archive creation produced unexpected output")
    require(command([ar, "t", archive], output / "archive-list") == ("\n".join(names) + "\n").encode(),
            "Static Ack archive member roster changed")
    for name, path in objects.items():
        require(command([ar, "p", archive, name], output / (name + "-readback")) == path.read_bytes(),
                "Static Ack archive changed object bytes: " + name)
    repeat = output / "repeat.a"
    require(not command([ar, "crsD", repeat, *names], output / "archive-repeat", cwd=object_directory)
            and repeat.read_bytes() == archive.read_bytes(), "Static Ack archive is not deterministic")
    require(identity(ar) == ar_identity, "Archive tool changed during execution")
    script = output / "ack_append_sections.ld"
    shutil.copyfile(native / "owner_sections.ld", script)
    records = []
    for compiler_name, standard in (("gcc", "c11"), ("g++", "c++17")):
        compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
        compiler_identity = identity(compiler)
        for optimization in ("-O0", "-O2"):
            name = standard.replace("+", "p") + optimization
            binary = output / (name + "-static")
            argv = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-fPIE", "-pie", HERE / "static_consumer.c", archive,
                    "-Wl,-T," + str(script), "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", binary]
            require(not command(argv, output / (name + "-compile")), "Static C/C++ compile wrote unexpected stdout")
            inspection = inspect_consumer(binary, native, objects)
            directory = output / (name + "-fs")
            directory.mkdir()
            observed = json.loads(command([binary, directory], output / (name + "-execute")))
            require(observed == {
                "status": "PASS", "real_clock_ack_operations": 4, "complete_file_bytes": True,
                "input_preserved": True, "result_canaries": True, "all_option_states": True,
                "live_lock_released": True, "invalid_history_preserved": True,
                "abi_refusal_unchanged": True, "no_runtime_observer": True,
            }, "Static Ack consumer returned incomplete observations")
            require(identity(binary) == inspection["artifact"], "Static Ack executable changed during calls")
            files = {path.name: identity(path) for path in sorted(directory.iterdir()) if path.is_file()}
            records.append({"compiler": {"path": str(compiler), **compiler_identity},
                            "standard": standard, "optimization": optimization,
                            "inspection": inspection, "observation": observed, "retained_files": files})
        require(identity(compiler) == compiler_identity, "Static C/C++ compiler changed")
    after = sources()
    save(output / "source-after.json", after)
    require(before == after, "Static Ack current source changed during qualification")
    common.native_domain(after, proof["source_after"], native_sources())
    legacy_archive = common.unchanged_archive("ack_append", archive)
    pin = json.loads((ROOT / "hia/toolchain.lock.json").read_bytes())
    manifest = {
        "schema": SCHEMA, "publication_namespace": common.NAMESPACE,
        "retained_history": legacy_archive, "target": "x86_64-unknown-linux-gnu",
        "toolchain_revision": pin["revision"], "compiler_sha256": COMPILER_SHA256,
        "archive": identity(archive), "members": {name: identity(path) for name, path in objects.items()},
        "sources": before, "exports": list(PUBLIC), "defined_globals": sorted(definitions),
        "runtime_imports": list(RUNTIME_IMPORTS), "append_projection": projection,
        "linker_script": {"path": BOUNDARY + "/ack_append_sections.ld", **identity(script)},
        "genuine_hia_serialization": True, "genuine_hia_journal_admission": True,
        "genuine_hia_time_conversion": True, "platform_isa_boundary": True,
        "runtime_host_business_proxy": False, "panic_unwind_equivalence": False,
        "whole_worker_native": False, "production_activation": False,
    }
    save(output / "ack_append_source.json", manifest)
    (output / "ack_append_binding.rs").write_bytes(
        rust_binding(manifest, (output / "ack_append_source.json").read_bytes()))
    encoded = archive.read_bytes().hex()
    (output / "ack_append_selfhost.hex").write_text("\n".join(encoded[i:i + 96] for i in range(0, len(encoded), 96)) + "\n")
    result = {"schema": "trnm.worker-ack-append-static-consumers.v1", "status": "PASS",
              "binding": identity(output / "ack_append_source.json"), "archive": identity(archive),
              "native_owner": proof["artifact"], "consumers": records,
              "source_unchanged": True, "original_rust_comparison": False,
              "panic_unwind_equivalence": False, "whole_worker_native": False, "production_activation": False}
    save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = package(args.output)
    print(json.dumps({"status": result["status"], "archive": result["archive"],
                      "consumers": len(result["consumers"]), "output": str(args.output.resolve())}, sort_keys=True))
