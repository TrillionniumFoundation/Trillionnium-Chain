"""Verify one exact Task archive layout successor without changing its producer.

The unchanged native Task package owns construction and all four consumer runs.
This proof independently rereads those products and compares both complete ELF
objects. It neither constructs object bytes nor substitutes historical evidence.
"""
from pathlib import Path
from collections import Counter
import argparse
import json
import traceback

from hia.platform.worker_clock_aarch64_v1 import static_build as archive_reader
from hia.platform.worker_task_lock_aarch64_v1 import static_build as owner
from hia.platform.worker_task_lock_aarch64_v1 import static_binding as inspector
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from . import support as s
from . import task as task_driver

SCHEMA = "trnm.worker-task-lock-current-layout-successor.v1"
STATUS = "PASS_EXACT_TASK_LAYOUT_SUCCESSOR"
PREDECESSOR_ARCHIVE = {"bytes": 56964, "sha256": "c5ca4d8cc4faa6af9b736447d3c8e98ae472de24a2012711c7366fd98f5ddbe7"}
PREDECESSOR_MEMBER = {"bytes": 56720, "sha256": "228138d037049c3d06e045e1098d33985cdd4d85ce246bda1664939f4372f222"}
SUCCESSOR_ARCHIVE = {"bytes": 57348, "sha256": "5819322ddeb92e19cd9947e15c7201995106df948c2d72690f8430aa06266cff"}
SUCCESSOR_MEMBER = {"bytes": 57104, "sha256": "a0104e51b10a9ea9f258d2eee5727f2096ca71151159111960b90bfd253e4449"}
PATH = {"bytes": 33856, "sha256": "591c5b039a3968f7b79d72d33cdfb1aeccdbabb5487a23b4a599f15cad47d346"}
LAYOUT = {
    "": (0, 0, 0), ".text": (64, 64, 32316),
    ".rela.text": (54936, 55320, 984), ".wtl_lock_rx": (32384, 32768, 16384),
    ".note.GNU-stack": (48768, 53248, 0), ".data": (48768, 49152, 0),
    ".wtl_lock_rw": (48768, 49152, 4096), ".bss": (52864, 53248, 0),
    ".symtab": (52864, 53248, 1320), ".strtab": (54184, 54568, 745),
    ".shstrtab": (55920, 56304, 91),
}
OBSERVATION = {"status": "PASS", "live_contention": True, "independent_tasks": True,
    "retained_dup_explicit_unlock": True, "owned_fd_closed": True, "stable_inode": True,
    "retained_bytes": True, "repeated_owners": 32, "abi_refusal_unchanged": True}


def sources():
    names = set(owner.sources()) | {
        str(Path(__file__).relative_to(s.ROOT)),
        str(Path(task_driver.__file__).relative_to(s.ROOT)),
        str(Path(s.__file__).relative_to(s.ROOT)),
    }
    names, imported = closure.python_inputs(names)
    result = {}
    for name in sorted(names):
        raw, mode = s.read(s.ROOT / name)
        s.need(name not in imported or raw == imported[name], "Task layout source import interval")
        result[name] = dict(s.identity(raw), mode=mode)
    return result


def _json_value(value):
    return json.loads(s.jb(value))


def _padding(raw, elf):
    header = elf["header"]
    spans = [(0, 64), (header[5], header[5] + header[10] * header[11])]
    spans += [(row[4], row[4] + row[5]) for row in elf["sections"] if row[1] != 8 and row[5]]
    cursor, rows = 0, []
    for start, end in sorted(spans):
        s.need(cursor <= start <= end <= len(raw), "nonoverlapping complete Task ELF file extents")
        gap = raw[cursor:start]
        s.need(not any(gap), "Task ELF contains nonzero undeclared file bytes")
        if gap:
            rows.append({"start": cursor, "end": start, "identity": s.identity(gap)})
        cursor = end
    s.need(cursor == len(raw), "Task ELF terminal extent")
    return rows


def compare_members(previous, current):
    """Independently compare the complete ELF semantics of the fixed byte pair."""
    s.need(s.identity(previous) == PREDECESSOR_MEMBER and s.identity(current) == SUCCESSOR_MEMBER,
           "only the exact recorded Task object successor pair is admitted")
    old, new = map(inspector.elf_parts, (previous, current))
    s.need(previous[:16] == current[:16], "Task ELF identity bytes")
    wanted = (1, 183, 1, 0, 0, 56016, 0, 64, 0, 0, 64, 11, 10)
    s.need(tuple(old["header"]) == wanted and tuple(new["header"]) == wanted[:5] + (56400,) + wanted[6:],
           "only the recorded relocatable ELF section-table offset changes")
    s.need(len(old["names"]) == len(new["names"]) == len(LAYOUT)
           and set(old["names"]) == set(new["names"]) == set(LAYOUT),
           "complete unchanged Task section roster")
    allocated, sections = [], []
    for name, (old_offset, new_offset, extent) in LAYOUT.items():
        oi, ni = old["names"].index(name), new["names"].index(name)
        a, b = old["sections"][oi], new["sections"][ni]
        s.need((a[4], b[4], a[5], b[5]) == (old_offset, new_offset, extent, extent),
               "only the recorded Task section layout is admitted: " + name)
        s.need((a[1:3], a[8:10]) == (b[1:3], b[8:10]),
               "Task section type, flags, alignment or entry size changed: " + name)
        if name == ".note.GNU-stack":
            s.need((a[3], b[3], a[2], a[5]) == (16384, 0, 0, 0),
                   "only the recorded empty nonallocated GNU-stack address changes")
        else:
            s.need(a[3] == b[3], "Task section virtual address changed: " + name)
        s.need(old["names"][a[6]] == new["names"][b[6]], "Task section link association changed")
        if a[1] in (4, 9):
            s.need(old["names"][a[7]] == new["names"][b[7]], "Task relocation section target changed")
        else:
            s.need(a[7] == b[7], "Task section info changed: " + name)
        left = old["section"](oi) if a[1] != 8 else None
        right = new["section"](ni) if b[1] != 8 else None
        if name == ".shstrtab":
            s.need(Counter(left.split(b"\0")) == Counter(right.split(b"\0")),
                   "only complete section-name string order may differ")
        elif name != ".symtab":
            s.need(left == right, "Task section bytes changed: " + name)
        if a[2] & 2 and extent:
            s.need(name in (".text", ".wtl_lock_rx", ".wtl_lock_rw") and left == right,
                   "unexpected or changed allocated Task contents")
            allocated.append({"name": name, "identity": s.identity(left), "flags": a[2], "alignment": a[8]})
        sections.append({"name": name, "old_index": oi, "new_index": ni,
                         "old_metadata": list(a), "new_metadata": list(b),
                         "file_bytes_equal": left == right})
    s.need(len(allocated) == 3 and len(old["symbols"]) == len(new["symbols"]) == 55,
           "complete Task allocated section and symbol counts")
    symbols = sorted(inspector._symbol_multiset(old).elements())
    s.need(symbols == sorted(inspector._symbol_multiset(new).elements()),
           "all Task symbol bindings, types, visibility, names, values and sizes must match")
    relocations = sorted(inspector._relocation_records(old).elements())
    s.need(len(relocations) == len(old["relocations"]) == len(new["relocations"]) == 41
           and relocations == sorted(inspector._relocation_records(new).elements()),
           "all complete Task relocation semantics must match")
    old_padding, new_padding = _padding(previous, old), _padding(current, new)
    s.need(sum(row["identity"]["bytes"] for row in new_padding)
           - sum(row["identity"]["bytes"] for row in old_padding) == 384,
           "exact recorded zero-padding increase")
    return {"previous_member": PREDECESSOR_MEMBER, "current_member": SUCCESSOR_MEMBER,
        "sections": sections, "allocated_sections": allocated,
        "symbols": [json.loads(row) for row in symbols], "symbol_count": 55,
        "relocations": [json.loads(row) for row in relocations], "relocation_count": 41,
        "previous_zero_padding": old_padding, "current_zero_padding": new_padding,
        "added_zero_padding_bytes": 384, "instructions_changed": False,
        "embedded_journal_changed": False, "extra_allocated_contents": False}


def _qualify(predecessor_manifest_path, predecessor_hex_path, successor_task_result_path):
    native, before = s.native(), sources()
    references = {}

    def read(name, path):
        path = Path(path).absolute()
        raw, mode = s.read(path)
        references[name] = {"path": str(path), "identity": s.identity(raw), "mode": mode}
        return raw

    def document(name, path):
        return json.loads(read(name, path))

    def supplied(name, reference):
        raw = read(name, reference["path"])
        s.need(references[name] == reference, "bound Task input reference changed: " + name)
        return raw

    predecessor_manifest_path = Path(predecessor_manifest_path).absolute()
    predecessor_hex_path = Path(predecessor_hex_path).absolute()
    successor_task_result_path = Path(successor_task_result_path).absolute()
    s.need(not any(path.is_relative_to(s.ROOT) for path in
                   (predecessor_manifest_path, predecessor_hex_path, successor_task_result_path)),
           "immutable external predecessor and original production receipts required")
    old_manifest = document("predecessor_manifest", predecessor_manifest_path)
    old_archive = bytes.fromhex(read("predecessor_hex", predecessor_hex_path).decode("ascii"))
    driver = document("successor_task_result", successor_task_result_path)
    inputs = {name: references[name] for name in
              ("predecessor_manifest", "predecessor_hex", "successor_task_result")}
    s.need(driver["schema"] == "trnm.worker-collector-current-arm-task.v1"
           and driver["status"] == "PASS_CURRENT_NATIVE_TASK_OWNER"
           and driver["native_host"] == native and driver["native_execution_qualified"]
           and driver["source_unchanged"] and driver["whole_worker_qualified"] is False
           and driver["historical_validators_changed"] is False,
           "actual unchanged native Task driver qualification required")
    directory = successor_task_result_path.parent / "native-package"
    package = document("native_package", directory / "result.json")
    s.need(package == driver["native_package"]
           and package["schema"] == "trnm.worker-task-lock-aarch64-static-consumers.v1"
           and package["status"] == "PASS" and package["source_unchanged"]
           and package["original_static_client_unchanged"]
           and package["no_machine_instructions_generated_by_packaging"]
           and package["whole_worker_qualified"] is False and len(package["consumers"]) == 4,
           "complete original four-consumer native Task package required")
    owner_sources = owner.sources()
    s.need(driver["source_count"] == len(owner_sources) and package["sources"] == owner_sources,
           "original Task source interval differs from current exact sources")
    for name, path in (("driver_before", successor_task_result_path.parent / "source-before.json"),
                       ("driver_after", successor_task_result_path.parent / "source-after.json"),
                       ("package_before", directory / "source-before.json"),
                       ("package_after", directory / "source-after.json")):
        s.need(document(name, path) == owner_sources, "complete original Task source capture: " + name)
    current_manifest_raw = read("successor_manifest", directory / "task_lock_source.json")
    current_manifest = json.loads(current_manifest_raw)
    current_archive = read("successor_archive", directory / "libtrnm_worker_task_lock_aarch64.a")
    current_hex = read("successor_hex", directory / "task_lock_direct.hex")
    current_binding = read("successor_binding", directory / "task_lock_binding.rs")
    script = read("successor_linker_script", directory / "task_lock_sections.ld")
    s.need(s.identity(old_archive) == old_manifest["archive"] == PREDECESSOR_ARCHIVE
           and s.identity(current_archive) == current_manifest["archive"] == package["archive"] == SUCCESSOR_ARCHIVE
           and bytes.fromhex(current_hex.decode("ascii")) == current_archive,
           "only the exact recorded Task archive successor pair is admitted")
    s.need(package["binding"] == s.identity(current_manifest_raw)
           and current_manifest["sources"] == owner_sources
           and current_binding == owner.rust_binding(current_manifest, current_manifest_raw),
           "unchanged Task producer manifest and typed binding")
    s.need(s.identity(script) == {key: current_manifest["linker_script"][key] for key in ("bytes", "sha256")},
           "complete source-owned Task linker script")
    variable = {"archive", "members", "sources", "qualified_path_evidence"}
    s.need(set(old_manifest) == set(current_manifest)
           and {key: value for key, value in old_manifest.items() if key not in variable}
               == {key: value for key, value in current_manifest.items() if key not in variable},
           "Task ABI, contract, platform inputs or qualification scope changed")
    old_members, current_members = map(archive_reader.archive_members, (old_archive, current_archive))
    s.need(list(old_members) == list(current_members) == [owner.MEMBER]
           and old_manifest["members"] == {owner.MEMBER: PREDECESSOR_MEMBER}
           and current_manifest["members"] == {owner.MEMBER: SUCCESSOR_MEMBER},
           "exact single Task archive member roster")
    current_member = read("successor_member", directory / owner.MEMBER)
    s.need(current_member == current_members[owner.MEMBER], "genuinely packaged complete Task member")
    comparison = compare_members(old_members[owner.MEMBER], current_member)

    platform = supplied("platform_input", driver["platform"])
    journal = supplied("journal_input", driver["journal"])
    path_directory = successor_task_result_path.parent / "actual-path"
    path = read("actual_path_object", path_directory / "program.o")
    s.need(s.identity(platform) == task_driver.PLATFORM == old_manifest["qualified_platform_object"]
           and s.identity(journal) == task_driver.JOURNAL == old_manifest["qualified_journal_image"]
           and s.identity(path) == PATH == old_manifest["qualified_path_object"],
           "all three original full input pins must remain identical")
    s.need(read("packaged_platform", directory / "adapter.o") == platform
           and read("packaged_path", directory / "path-original.o") == path,
           "unchanged exact platform and genuine path inputs reached native packaging")
    private_path = read("private_path", directory / "path-private.o")
    path_proof = _json_value(owner.wide_path_binding.verify(path,
        read("path_receipt", path_directory / "receipt.json"),
        read("path_core", path_directory / "core.json"),
        read("bounded_path", path_directory / "bounded-program.o"),
        read("bounded_receipt", path_directory / "bounded-receipt.json")))
    s.need(path_proof == driver["path_binding"] == package["path_entry_evidence"]
           == current_manifest["qualified_path_evidence"], "unchanged complete genuine Task path proof")
    strict_objects = {}
    for name, raw in (("predecessor", old_members[owner.MEMBER]), ("successor", current_member)):
        strict_objects[name] = _json_value(inspector.inspect_merged_object(
            raw, platform, path, private_path, journal, localized=True))
        s.need(strict_objects[name]["relocation_count"] == 41
               and strict_objects[name]["text_bytes"] == 32316
               and strict_objects[name]["runtime_imports"] == [], "complete unchanged Task object inspector")
    merged = read("merged_global_object", directory / "merged-global.o")
    s.need(_json_value(inspector.inspect_merged_object(merged, platform, path, private_path, journal, localized=False))
           == package["merged_object"]
           and _json_value(inspector.inspect_localization(merged, current_member)) == package["localization"]
           and strict_objects["successor"] == package["local_object"],
           "every unchanged original merged/localized-object assertion must remain bound")
    s.need(read("repeated_archive", directory / "repeat.a") == current_archive,
           "original deterministic Task archive repeat differs")
    tools = {}
    s.need(set(package["tools"]) == {"ld", "objcopy", "ar", "cc", "c++"},
           "exact unchanged original native Task tool roster")
    for name, tool in package["tools"].items():
        raw = read("tool-" + name, tool["path"])
        s.need(s.identity(raw) == {key: tool[key] for key in ("bytes", "sha256")},
               "actual original Task tool bytes changed: " + name)
        tools[name] = references["tool-" + name]
    commands, consumers = _consumers(package, directory, read, references,
                                    platform, path, private_path, journal)
    after = sources()
    s.need(before == after, "complete Task layout proof source interval changed")
    s.need(all(s.ref(Path(row["path"])) == row for row in references.values()),
           "complete Task proof input, stream, tool or executable interval changed")
    return _json_value({"schema": SCHEMA, "status": STATUS, "native_host": native,
        "inputs": inputs, "references": references, "source_before": before, "source_after": after,
        "source_interval_unchanged": True, "predecessor_archive": PREDECESSOR_ARCHIVE,
        "successor_archive": SUCCESSOR_ARCHIVE, "predecessor_member": PREDECESSOR_MEMBER,
        "successor_member": SUCCESSOR_MEMBER, "comparison": comparison,
        "original_input_pins": {"platform": task_driver.PLATFORM, "path": PATH, "journal": task_driver.JOURNAL},
        "strict_original_object_inspections": strict_objects, "original_path_proof": path_proof,
        "original_package_source_map": owner_sources, "original_tools": tools,
        "original_commands": commands, "original_consumers": consumers,
        "original_consumer_executions_verified": 4, "consumer_executions_performed_by_this_helper": 0,
        "native_package_unchanged": True, "historical_validators_changed": False,
        "original_archive_bytes_preserved": False, "object_instructions_changed": False,
        "archive_bytes_generated_by_this_helper": False, "whole_worker_qualified": False})


def _consumers(package, directory, read, references, platform, path, private_path, journal):
    tools = {name: row["path"] for name, row in package["tools"].items()}
    archive = str(directory / "libtrnm_worker_task_lock_aarch64.a")
    names = ["private-path-rename", "ordinary-relocatable-composition", "localize-private-helpers",
             "archive", "archive-list", "archive-readback", "archive-repeat"]
    roster = (("c11", "-O0"), ("c11", "-O2"), ("c++17", "-O0"), ("c++17", "-O2"))
    for standard, optimization in roster:
        name = standard.replace("+", "p") + optimization
        names.extend((name + "-compile", name + "-execute"))
    commands = package["commands"]
    s.need([row["name"] for row in commands] == names, "exact complete original Task command roster")
    actual_streams = {}
    for row in commands:
        name = row["name"]
        s.need(row["exit_code"] == 0 and row["timed_out"] is False
               and row["timeout_seconds"] == 90 and row["cwd"] == str(directory),
               "actual original native Task command outcome: " + name)
        streams = {}
        for kind in ("stdout", "stderr"):
            reference = row[kind]
            raw = read(name + "-" + kind, reference["path"])
            s.need(s.identity(raw) == {key: reference[key] for key in ("bytes", "sha256")},
                   "complete original Task command stream changed")
            streams[kind] = raw
        s.need(not streams["stderr"], "original native Task command stderr")
        actual_streams[name] = streams["stdout"]
    expected = [
        [tools["objcopy"], "--redefine-sym", "f0=wtl_path_hia", "--redefine-sym", "abort=wtl_abort",
         "--redefine-sym", "memcpy=wtl_memcpy", str(directory / "path-original.o"), str(directory / "path-private.o")],
        [tools["ld"], "-m", "aarch64linux", "-r", "--build-id=none", str(directory / "adapter.o"),
         str(directory / "path-private.o"), "-o", str(directory / "merged-global.o")],
        [tools["objcopy"], *[part for name in inspector.PRIVATE for part in ("--localize-symbol", name)],
         str(directory / "merged-global.o"), str(directory / owner.MEMBER)],
        [tools["ar"], "crsD", archive, owner.MEMBER], [tools["ar"], "t", archive],
        [tools["ar"], "p", archive, owner.MEMBER],
        [tools["ar"], "crsD", str(directory / "repeat.a"), owner.MEMBER],
    ]
    s.need([row["argv"] for row in commands[:7]] == expected, "unchanged original Task packaging argv")
    for name in names[:7]:
        wanted = ((owner.MEMBER + "\n").encode() if name == "archive-list" else
                  read("archive_member_stdout_expected", directory / owner.MEMBER)
                  if name == "archive-readback" else b"")
        s.need(actual_streams[name] == wanted, "complete original Task packaging stdout: " + name)
    consumers = []
    source_name = "hia/platform/worker_task_lock/qualification/reuse_client.c"
    for index, (standard, optimization) in enumerate(roster):
        name = standard.replace("+", "p") + optimization
        record = package["consumers"][index]
        s.need((record["standard"], record["optimization"]) == (standard, optimization),
               "complete C11/C++17 O0/O2 original Task consumer roster")
        compile_row, execute_row = commands[7 + 2 * index:9 + 2 * index]
        argv = compile_row["argv"]
        s.need(len(argv) == 15, "exact original Task consumer compilation extent")
        source = Path(argv[8])
        s.need(str(source).endswith("/" + source_name), "exact original complete Task consumer source")
        raw_source = read("consumer-source-" + name, source)
        pin = package["sources"][source_name]
        s.need(s.identity(raw_source) == {key: pin[key] for key in ("bytes", "sha256")}
               and ("mode" not in pin or references["consumer-source-" + name]["mode"] == pin["mode"]),
               "actual complete original Task consumer bytes or mode changed")
        binary = directory / (name + "-static")
        compiler = tools["cc" if standard == "c11" else "c++"]
        wanted = [compiler, "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                  "-DTRNM_STATIC_TASK_LOCK", str(source), archive,
                  "-Wl,-T," + str(directory / "task_lock_sections.ld"), *owner.LINK_OPTIONS, "-o", str(binary)]
        s.need(argv == wanted and not actual_streams[name + "-compile"]
               and execute_row["argv"] == [str(binary), str(directory / (name + "-fs"))],
               "unchanged complete original Task compile/execute commands")
        raw = read("consumer-" + name, binary)
        inspected = _json_value(inspector.inspect_static_consumer(binary, platform, path, private_path, journal))
        observed = json.loads(actual_streams[name + "-execute"])
        s.need(inspected == record["inspection"] and inspected["artifact"] == s.identity(raw)
               and observed == record["observation"] == OBSERVATION,
               "actual original complete Task consumer inspection and execution proof")
        consumers.append({"name": name, "artifact": references["consumer-" + name],
                          "inspection": inspected, "observation": observed,
                          "compile": compile_row, "execution": execute_row})
    return commands, consumers


def build(output, predecessor_manifest_path, predecessor_hex_path, successor_task_result_path):
    output = Path(output).absolute()
    s.need(output.resolve() == output and not output.exists() and not output.is_relative_to(s.ROOT),
           "fresh external Task layout proof output required")
    output.mkdir(parents=True, mode=0o700)
    result = {"schema": SCHEMA, "status": "FAIL", "whole_worker_qualified": False}
    try:
        result = _qualify(predecessor_manifest_path, predecessor_hex_path, successor_task_result_path)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        s.save(output / "result.json", result)


def verify(report_path):
    report_path = Path(report_path).absolute()
    before = s.ref(report_path)
    report = json.loads(s.read(report_path)[0])
    s.need(report["schema"] == SCHEMA and report["status"] == STATUS, "complete Task layout successor proof")
    inputs = report["inputs"]
    observed = _qualify(inputs["predecessor_manifest"]["path"], inputs["predecessor_hex"]["path"],
                        inputs["successor_task_result"]["path"])
    s.need(report == observed and s.ref(report_path) == before, "complete independent Task proof readback differs")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--predecessor-manifest", type=Path)
    parser.add_argument("--predecessor-hex", type=Path)
    parser.add_argument("--successor-task-result", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify is not None:
        s.need(not any((args.output, args.predecessor_manifest, args.predecessor_hex, args.successor_task_result)),
               "Task proof verification is a separate operation")
        value = verify(args.verify)
    else:
        s.need(all((args.output, args.predecessor_manifest, args.predecessor_hex, args.successor_task_result)),
               "all actual predecessor and original native Task inputs are required")
        value = build(args.output, args.predecessor_manifest, args.predecessor_hex, args.successor_task_result)
    print(json.dumps({"schema": value["schema"], "status": value["status"],
                      "original_consumer_executions_verified": value["original_consumer_executions_verified"]}))
