"""Fresh native ARM old/new two-MiB linker-distance qualification.

This executes the unchanged complete C consumer and reuses the complete
historical six-object ELF inspector. It neither replaces missing historical
reports nor changes any original validator or instruction object.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import struct
import traceback

from hia.platform.worker_journal_ack_append_aarch64_v1 import (
    qualified_linker_layout as layout,
    static_binding as binding,
    static_build as owner,
)
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from . import support as s

HERE = "hia/platform/worker_collector_aarch64_v1/distance.py"
CONSUMER = "hia/platform/worker_journal_ack_append/static_consumer.c"
HEADER = "hia/platform/worker_journal_ack_append/worker_journal_ack_append.h"
CONSUMER_SHA256 = "69a01bbf4064d4f58107a272969ede27b5c7d01d6775a16c2e839feb6439a30f"
HEADER_SHA256 = "7efbab574aa2b0990afb5e73e3886cb0947dfc09ae48c54235e72911beb5ef83"
PADDING_BYTES = 2 * 1024 * 1024
PADDING_SYMBOL = "trnm_ack_layout_distance_padding"
PADDING_SOURCE = b""".section .rodata.trnm_ack_layout_distance,"a",%progbits
.balign 4096
.global trnm_ack_layout_distance_padding
.type trnm_ack_layout_distance_padding, %object
trnm_ack_layout_distance_padding:
.zero 2097152
.size trnm_ack_layout_distance_padding, .-trnm_ack_layout_distance_padding
.section .note.GNU-stack,"",%progbits
"""
EXPECTED_CONSUMER = {
    "status": "PASS", "real_clock_ack_operations": 4,
    "complete_file_bytes": True, "input_preserved": True,
    "result_canaries": True, "all_option_states": True,
    "live_lock_released": True, "invalid_history_preserved": True,
    "abi_refusal_unchanged": True, "no_runtime_observer": True,
}


def sources():
    """Bind the existing owner closure and all transitive Python inspectors."""
    s.need(owner.ROOT == closure.ROOT == s.ROOT, "one actual source checkout")
    names = set(owner.sources()) | {
        HERE, "hia/platform/worker_collector_aarch64_v1/support.py",
        CONSUMER, HEADER,
    }
    names, imported = closure.python_inputs(names)
    captured = {name: s.read(s.ROOT / name) for name in sorted(names)}
    s.need(all(captured[name][0] == raw for name, raw in imported.items()),
           "distance inspector source changed while captured")
    s.need(s.identity(captured[CONSUMER][0])["sha256"] == CONSUMER_SHA256
           and s.identity(captured[HEADER][0])["sha256"] == HEADER_SHA256,
           "complete unchanged original static consumer and public header")
    layout.qualified_script(captured[layout.SCRIPT_NAME][0])
    return {name: {**s.identity(raw), "mode": mode}
            for name, (raw, mode) in captured.items()}


def native_tool(path):
    path = Path(path).resolve(strict=True)
    raw, unused = s.read(path)
    s.need(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01"
           and struct.unpack_from("<HHI", raw, 16) in ((2, 183, 1), (3, 183, 1)),
           "actual native AArch64 executable tool: " + str(path))
    return path


def padding_object(path):
    raw, unused = s.read(path)
    parts = binding.elf.elf_parts(raw)
    s.need(parts["header"][:3] == (1, 183, 1) and not parts["relocations"],
           "actual independent ARM read-only padding object")
    symbol = binding.elf.unique_symbol(parts, PADDING_SYMBOL)
    section = parts["sections"][symbol["index"]]
    s.need(symbol["bind"] == 1 and symbol["type"] == 1 and symbol["other"] == 0
           and symbol["value"] == 0 and symbol["size"] == PADDING_BYTES
           and section[1] == 1 and section[2] == 2 and section[5] == PADDING_BYTES
           and section[8] == 4096 and parts["section"](symbol["index"]) == bytes(PADDING_BYTES),
           "complete two-MiB object bytes and read-only section")
    s.need({parts["names"][i] for i, sec in enumerate(parts["sections"])
            if sec[2] & 2 and sec[5]} == {parts["names"][symbol["index"]]},
           "padding object has no other allocated payload")
    return {"artifact": s.ref(path), "symbol": symbol,
            "section": parts["names"][symbol["index"]], "actual_bytes": PADDING_BYTES}


def linked_padding(path):
    raw, unused = s.read(path)
    parts = binding.elf.elf_parts(raw)
    symbol = binding.elf.unique_symbol(parts, PADDING_SYMBOL)
    section = parts["sections"][symbol["index"]]
    s.need(symbol["bind"] == 1 and symbol["type"] == 1 and symbol["other"] == 0
           and symbol["size"] == PADDING_BYTES and symbol["value"] % 4096 == 0
           and section[1] == 1 and section[2] == 2,
           "complete actual two-MiB read-only linked symbol")
    address = symbol["value"]
    s.need(section[3] <= address and address + PADDING_BYTES <= section[3] + section[5]
           and binding.elf.virtual(raw, parts, address, PADDING_BYTES) == bytes(PADDING_BYTES),
           "all actual padding bytes occur in the final file-backed image")
    header = parts["header"]
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[4] + i * 56)
                for i in range(header[9])]
    loads = [row for row in programs if row[0] == 1 and row[3] <= address
             and address + PADDING_BYTES <= row[3] + row[5]]
    s.need(len(loads) == 1 and loads[0][1] == 4,
           "one exact read-only non-executable padding LOAD")
    unused, text = binding.section(parts, ".text")
    unused, append = binding.section(parts, ".wja_append_rx")
    s.need(text[3] + text[5] <= address and address + PADDING_BYTES <= append[3],
           "actual two-MiB payload separates ordinary text from the near-Reader append section")
    return {"symbol": symbol, "section": parts["names"][symbol["index"]],
            "load": list(loads[0]), "actual_bytes": PADDING_BYTES,
            "full_file_backed_bytes_equal": True}


def build(output, objects, image, archive):
    """Qualify fixed emitted objects with genuine old refusal and new execution.

    objects maps all six static_binding.ROLES names to their absolute paths.
    image and archive are paths to the actual unchanged emitted Reader/archive.
    The ordinary original C consumer needs no Rust runtime or clock fixture.
    """
    observed = s.native()
    for name in ("GCC_EXEC_PREFIX", "COMPILER_PATH", "LIBRARY_PATH", "CPATH",
                 "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "OBJC_INCLUDE_PATH"):
        s.need(not os.environ.get(name), "unbound native compiler input: " + name)
    output = Path(output).absolute()
    s.need(output.resolve() == output and not output.exists()
           and not output.is_symlink() and not output.is_relative_to(s.ROOT),
           "fresh external distance qualification output")
    output.mkdir(parents=True, mode=0o700)
    command = s.Commands(output)
    result = {
        "schema": "trnm.worker-collector-current-arm-distance.v1", "status": "FAIL",
        "native_host": observed, "commands": command.rows,
        "old_linker_adr_failure_observed": False,
        "native_complete_consumer_executed": False,
        "historical_validators_changed": False,
        "historical_reports_substituted": False,
        "instruction_objects_changed": False,
        "cargo_qualified": False, "whole_worker_qualified": False,
        "production_activation": False,
    }
    before = None
    try:
        before = sources()
        result["source_before"] = s.save(output / "source-before.json", before)
        s.need(set(objects) == set(binding.ROLES) == set(owner.MEMBERS),
               "exact complete original six-object role roster")
        paths = {role: Path(path).absolute() for role, path in objects.items()}
        object_rows = {role: s.ref(paths[role]) for role in owner.MEMBERS}
        s.need({role: row["identity"] for role, row in object_rows.items()} == owner.EXPECTED_OBJECTS,
               "all six complete original emitted object identities")
        image, archive = Path(image).absolute(), Path(archive).absolute()
        image_raw = s.read(image)[0]
        binding.reader.inspect_image(image_raw)
        archive_row, image_row = s.ref(archive), s.ref(image)
        s.need(archive_row["identity"] == owner.EXPECTED_ARCHIVE,
               "complete unchanged original six-object archive")
        gcc = native_tool("/usr/bin/gcc")
        ar = native_tool("/usr/bin/ar")
        objdump = native_tool("/usr/bin/objdump")
        tools = {name: s.ref(path) for name, path in (("gcc", gcc), ("ar", ar), ("objdump", objdump))}
        target = command.ok("compiler-native-target", [gcc, "-dumpmachine"])
        s.need(target.strip() in (b"aarch64-linux-gnu", b"aarch64-unknown-linux-gnu"),
               "actual native GNU ARM compiler target")
        members = command.ok("unchanged-archive-members", [ar, "t", archive])
        s.need(members == ("\n".join(role + ".o" for role in owner.MEMBERS) + "\n").encode(),
               "exact original six-member archive order")
        for role in owner.MEMBERS:
            raw = command.ok("unchanged-archive-member-" + role, [ar, "p", archive, role + ".o"])
            s.need(raw == s.read(paths[role])[0], "complete unchanged actual archive member: " + role)
        current = s.read(s.ROOT / layout.SCRIPT_NAME)[0]
        original = layout.qualified_script(current)
        old_script, new_script = output / "original-owner-sections.ld", output / "current-owner-sections.ld"
        old_row, new_row = s.put(old_script, original), s.put(new_script, current)
        padding_source, padding = output / "distance-padding.S", output / "distance-padding.o"
        padding_source_row = s.put(padding_source, PADDING_SOURCE)
        command.ok("compile-real-two-mib-padding", [gcc, "-x", "assembler", "-c", padding_source, "-o", padding])
        pad_object = padding_object(padding)
        consumer_object = output / "complete-original-consumer.o"
        # The retained consumer ABI has no compiler-added stack-guard import.
        # Select it explicitly because Ubuntu GCC enables stack protection.
        command.ok("compile-complete-original-consumer", [gcc, "-std=c11", "-O2", "-Wall", "-Wextra",
                   "-Werror", "-fPIE", "-fno-stack-protector", "-I", (s.ROOT / HEADER).parent, "-c", s.ROOT / CONSUMER,
                   "-o", consumer_object])
        consumer_row = s.ref(consumer_object)
        old_binary, new_binary = output / "old-distance-consumer", output / "new-distance-consumer"
        common = [gcc, "-pie", consumer_object, padding, archive, *owner.LINK_OPTIONS]
        old_argv = [*common, "-Wl,-T," + str(old_script), "-o", old_binary]
        new_argv = [*common, "-Wl,-T," + str(new_script), "-o", new_binary]
        failed = command("old-layout-actual-adr-range-refusal", old_argv)
        s.need(failed.returncode == 1 and not failed.stdout and not old_binary.exists()
               and b"R_AARCH64_ADR_PREL_LO21" in failed.stderr
               and b".wja_read_rw" in failed.stderr
               and b"relocation truncated to fit" in failed.stderr
               and b".text+0xa88" in failed.stderr,
               "actual old append ADR relocation range failure required")
        result["old_linker_adr_failure_observed"] = True
        command.ok("new-layout-complete-original-consumer-link", new_argv)
        inspection = binding.inspect_static(new_binary, object_rows, image_raw,
                                            command=command, fixture=None)
        geometry = layout.bind_append_reader_layout(new_binary)
        inspection["separately_bound_append_reader_layout"] = geometry
        inspection_row = s.save(output / "complete-static-inspection.json", inspection)
        padding_final = linked_padding(new_binary)
        run_directory = output / "actual-owned-files"
        run_directory.mkdir(mode=0o700)
        raw = command.ok("new-layout-complete-original-consumer-execution", [new_binary, run_directory],
                         cwd=run_directory, timeout=60)
        consumed = json.loads(raw)
        s.need(consumed == EXPECTED_CONSUMER, "complete unchanged original consumer observation")
        s.need(sorted(path.name for path in run_directory.iterdir()) == ["acks.jsonl", "broken.jsonl"],
               "complete original consumer owned file roster")
        s.need(s.read(run_directory / "broken.jsonl")[0] == b"{\n",
               "actual malformed history remains unchanged")
        actual_files = {name: s.ref(run_directory / name) for name in ("acks.jsonl", "broken.jsonl")}
        s.need(s.ref(new_binary) == inspection["artifact"], "executed complete inspected ELF changed")
        s.need({role: s.ref(paths[role]) for role in owner.MEMBERS} == object_rows
               and s.ref(archive) == archive_row and s.ref(image) == image_row
               and s.ref(consumer_object) == consumer_row
               and s.ref(padding) == pad_object["artifact"]
               and s.ref(padding_source) == padding_source_row
               and s.ref(old_script) == old_row and s.ref(new_script) == new_row,
               "same complete actual inputs throughout old/new links and execution")
        s.need(all(s.ref(row["path"]) == row for row in tools.values()), "actual native tools changed")
        expected_commands = [
            "compiler-native-target", "unchanged-archive-members",
            *("unchanged-archive-member-" + role for role in owner.MEMBERS),
            "compile-real-two-mib-padding", "compile-complete-original-consumer",
            "old-layout-actual-adr-range-refusal", "new-layout-complete-original-consumer-link",
            new_binary.name + "-actual-static-platform-plt",
            "new-layout-complete-original-consumer-execution",
        ]
        s.need([row["name"] for row in command.rows] == expected_commands
               and all(row["exit_code"] == (1 if row["name"] == "old-layout-actual-adr-range-refusal" else 0)
                       and row["timed_out"] is False and row["launch_error"] is None
                       for row in command.rows),
               "complete actual old/new command roster and outcomes")
        for row in command.rows:
            binding.fixed(row["stdout"])
            binding.fixed(row["stderr"])
        after = sources()
        result["source_after"] = s.save(output / "source-after.json", after)
        s.need(after == before, "complete current source interval changed")
        result.update(
            status="PASS_CURRENT_NATIVE_TWO_MIB_OLD_REFUSAL_NEW_COMPLETE_CONSUMER",
            source_count=len(before), source_interval_unchanged=True,
            command_count=len(expected_commands), complete_command_outcomes_checked=True,
            tools=tools, actual_objects=object_rows, actual_archive=archive_row,
            embedded_reader=image_row, old_script=old_row, new_script=new_row,
            actual_padding_source=padding_source_row, actual_padding_object=pad_object,
            actual_padding_symbol=padding_final["symbol"], actual_padding_load=padding_final["load"],
            actual_padding_bytes=PADDING_BYTES, linked_padding=padding_final,
            complete_static_inspection=inspection_row, actual_binary=s.ref(new_binary),
            actual_append_reader_layout=geometry, original_consumer_source=before[CONSUMER],
            original_consumer_object=consumer_row, complete_consumer_result=consumed,
            actual_owned_files=actual_files, native_complete_consumer_executed=True,
            all_original_six_objects_and_archive_unchanged=True,
        )
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        if "source_after" not in result and before is not None:
            try:
                after = sources()
                result["source_after"] = s.save(output / "source-after.json", after)
                result["source_interval_unchanged"] = after == before
            except BaseException:
                result["source_after_error"] = traceback.format_exc()
        s.save(output / "result.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-inputs", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--objects", type=Path,
                        help="JSON object with exactly six role-to-absolute-path entries")
    parser.add_argument("--image", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.check_inputs:
        s.need(not any((args.output, args.objects, args.image, args.archive)),
               "static source admission and native qualification are separate")
        captured = sources()
        print(json.dumps({"status": "STATIC_INPUTS_ONLY", "source_count": len(captured),
                          "native_executed": False, "whole_worker_qualified": False}, sort_keys=True))
        return
    s.need(all((args.output, args.objects, args.image, args.archive)),
           "actual output, six-object map, Reader image and archive are required")
    objects = json.loads(s.read(args.objects.absolute())[0])
    s.need(isinstance(objects, dict) and all(isinstance(value, str) for value in objects.values()),
           "six-object map must contain only role-to-path strings")
    result = build(args.output, objects, args.image, args.archive)
    print(json.dumps({"status": result["status"], "output": str(args.output),
                      "whole_worker_qualified": False}, sort_keys=True))


if __name__ == "__main__":
    main()
