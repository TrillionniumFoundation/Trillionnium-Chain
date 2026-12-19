"""Bind the actual six snapshot-v3 objects to one ordinary static consumer.

The existing v3 builder still constructs every object from its frozen inputs.
This additive package changes only five internal symbols and two section names.
It checks the complete resulting objects and the complete relocated native text
in each final executable. The original v3 source and public ABI are unchanged.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess

from hia.platform.worker_journal_ack_append.static_build import plt_target
from hia.platform.worker_journal_ingress_snapshot_v3 import build as original
from hia.platform.worker_journal_ingress_snapshot_v3 import contract
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = original.identity, original.save
SCHEMA = "trnm.worker-ingress-snapshot-static.v1"
PUBLIC = contract.PUBLIC
RENAMES = {"wjt_" + name: "wis3_" + name
           for name in ("plan", "ack", "ingress", "digest", "capture")}
SECTION_RENAMES = {".wjt_read_rx": ".wis3_read_rx", ".wjt_read_rw": ".wis3_read_rw"}
MEMBERS = (("snapshot-v3.o", "owner.o"),) + tuple(
    ("wis3-" + name + ".o", "wjt_" + name + ".o")
    for name in ("plan", "ack", "ingress", "digest", "capture"))
GLOBALS = tuple(sorted((*PUBLIC, *RENAMES.values())))
IMPORTS = ("abort",)
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True)
         for name in ("ar", "ld", "objcopy")}


def sources():
    names = set(original.sources())
    names.update(("hia/platform/worker_journal_ack_append/static_build.py",
                  "hia/platform/worker_journal_write/contract.py"))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_ingress_snapshot_static_v1.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def command(directory, argv):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    tool = Path(argv[0]).resolve(strict=True)
    before = identity(tool)
    try:
        completed = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=60,
                                   env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C"})
        code, stdout, stderr, timeout = completed.returncode, completed.stdout, completed.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timeout = None, error.stdout or b"", error.stderr or b"", True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": argv, "cwd": str(ROOT), "exit_code": code, "timed_out": timeout,
               "timeout_seconds": 60, "tool_before": before, "tool_after": identity(tool),
               "stdout": identity(directory / "stdout.raw"),
               "stderr": identity(directory / "stderr.raw"), "locale": "C"}
    save(directory / "command.json", receipt)
    contract.require(before == receipt["tool_after"], "Ingress static packaging tool changed")
    contract.require(code == 0 and not timeout and not stderr,
                     "Ingress static packaging failed: " + stderr.decode(errors="replace"))
    return stdout


def compare_renamed_object(before, after):
    """Permit only the explicit symbol/section spelling changes, including RELA."""
    h0, s0, symbols0, _ = elf(before)
    h1, s1, symbols1, _ = elf(after)
    contract.require(h0[1] == h1[1] == 1
                     and {SECTION_RENAMES.get(name, name) for name in s0} == set(s1),
                     "Ingress namespace changed the ELF type or section roster")
    original_symbols = symbols0(".symtab")
    expected_symbols = [{**row, "name": RENAMES.get(row["name"], row["name"])}
                        for row in original_symbols]
    contract.require(symbols1(".symtab") == expected_symbols,
                     "Ingress namespace changed another symbol, size, binding or offset")
    index0 = {row["index"]: SECTION_RENAMES.get(name, name) for name, row in s0.items()}
    index1 = {row["index"]: name for name, row in s1.items()}
    for name, old in s0.items():
        new = s1[SECTION_RENAMES.get(name, name)]
        contract.require(all(old[field] == new[field] for field in
                         ("type", "flags", "address", "alignment", "entry_bytes")),
                         "Ingress namespace changed section properties: " + name)
        contract.require(index0.get(old["link"]) == index1.get(new["link"]),
                         "Ingress namespace changed the linked section: " + name)
        info0 = struct.unpack_from("<I", before, h0[6] + old["index"] * 64 + 44)[0]
        info1 = struct.unpack_from("<I", after, h1[6] + new["index"] * 64 + 44)[0]
        contract.require((index0.get(info0) == index1.get(info1)) if old["type"] in (4, 9)
                         else info0 == info1,
                         "Ingress namespace changed section auxiliary identity: " + name)
        if name not in (".symtab", ".strtab", ".shstrtab"):
            contract.require(old["data"] == new["data"],
                             "Ingress namespace changed instruction, constant or relocation bytes: " + name)
    return {"original_sha256": contract.digest(before), "renamed_sha256": contract.digest(after),
            "symbols": {row["name"]: RENAMES[row["name"]] for row in original_symbols
                        if row["name"] in RENAMES},
            "sections": {name: SECTION_RENAMES[name] for name in s0 if name in SECTION_RENAMES},
            "all_instruction_constant_relocation_bytes_unchanged": True}


def object_contract(objects):
    definitions, undefined, rows = Counter(), set(), {}
    for name, path in objects.items():
        header, _, symbols, _ = elf(path.read_bytes())
        contract.require(header[1] == 1, "Ingress static member must be ET_REL")
        table = symbols(".symtab")
        contract.require(not any(row["info"] >> 4 == 2 for row in table),
                         "Ingress static member has an unadmitted weak symbol")
        defined = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        definitions.update(defined)
        undefined.update(imports)
        rows[name] = {"artifact": identity(path), "defined_globals": defined, "undefined": imports}
    contract.require(tuple(sorted(definitions)) == GLOBALS
                     and all(count == 1 for count in definitions.values()),
                     "Ingress static complete native global roster differs")
    contract.require(tuple(sorted(undefined - definitions.keys())) == IMPORTS,
                     "Ingress static runtime import roster differs")
    contract.require(not (set(definitions) | undefined) & set(RENAMES),
                     "Original typed-reader symbol namespace leaked")
    return {"members": rows, "defined_globals": list(GLOBALS), "runtime_imports": list(IMPORTS),
            "public": list(PUBLIC), "weak_bindings": False}


def build(output):
    out = Path(output).resolve()
    contract.require(not out.is_relative_to(ROOT), "Keep ingress static products outside the source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    frozen_v2 = original.frozen_v2()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": SCHEMA, "status": "FAIL", "ordinary_worker_selected": False,
              "semantic_qualification_by_this_build": False, "retirement_accepted": False,
              "whole_worker_native": False, "production_activation": False}
    try:
        dynamic, dependency = original.build(out / "native")
        contract.require(dependency["status"] == "PASS" and dependency["source_unchanged"]
                         and dependency["frozen_v2"] == frozen_v2,
                         "Unchanged v3 native construction was not accepted")
        objects_dir = out / "objects"
        objects_dir.mkdir()
        objects, renamings = {}, {}
        for member, relative in MEMBERS:
            source, target = out / "native" / relative, objects_dir / member
            raw = source.read_bytes()
            _, sections, symbols, _ = elf(raw)
            names = {row["name"] for row in symbols(".symtab")}
            argv = [TOOLS["objcopy"]]
            for old, new in RENAMES.items():
                if old in names:
                    contract.require(new not in names, "Ambiguous ingress component rename")
                    argv += ["--redefine-sym", old + "=" + new]
            for old, new in SECTION_RENAMES.items():
                if old in sections:
                    contract.require(new not in sections, "Ambiguous ingress section rename")
                    argv += ["--rename-section", old + "=" + new]
            command(out / "commands" / ("namespace-" + member), [*argv, source, target])
            renamings[member] = compare_renamed_object(raw, target.read_bytes())
            objects[member] = target
        profile = object_contract(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "rcD", archive, *objects.values()])
        roster = command(out / "commands/archive-roster", [TOOLS["ar"], "t", archive])
        contract.require(roster == ("\n".join(objects) + "\n").encode(),
                         "Ingress static archive member order differs")
        recovered = out / "recovered"
        recovered.mkdir()
        for member, path in objects.items():
            raw = command(out / "commands" / ("extract-" + member), [TOOLS["ar"], "p", archive, member])
            (recovered / member).write_bytes(raw)
            contract.require(raw == path.read_bytes(), "Ingress static archive changed a member")
        repeated = out / "owner-repeated.a"
        command(out / "commands/archive-repeat", [TOOLS["ar"], "rcD", repeated, *objects.values()])
        contract.require(repeated.read_bytes() == archive.read_bytes(), "Ingress archive is not deterministic")
        shutil.copyfile(HERE / "owner_sections.ld", out / "owner_sections.ld")
        contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items())
                         and original.frozen_v2() == frozen_v2,
                         "Ingress packaging tool or frozen v2 source changed")
        result.update(status="PASS", sources=before, v3_sources=dependency["source_inputs"],
                      target="x86_64-unknown-linux-gnu", backend="selfhost", self_hosted=True,
                      compiler_sha256=contract.COMPILER_SHA256, fallback_used=False,
                      archive=identity(archive), member_order=list(objects),
                      members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=list(GLOBALS), public=list(PUBLIC),
                      runtime_imports=list(IMPORTS), symbol_renames=RENAMES, section_renames=SECTION_RENAMES,
                      renamings=renamings, reader_image=identity(out / "native/reader-image.elf"),
                      linker_script=identity(out / "owner_sections.ld"),
                      original_dynamic_artifact=identity(dynamic), original_build=identity(out / "native/build.json"),
                      tools=tools, archive_reproducible=True, exact_native_object_count=6,
                      genuine_hia_component_count=5, embedded_genuine_hia_validator_retained=True,
                      runtime_host_business_proxy=False, platform_isa_boundary=True,
                      emitted_object_literals_are_business_hia=False,
                      unchanged_v2_combined_deadline_closed=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "static-owner.json", result)
        save(out / "build.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"],
                     "Ingress static source-bound construction failed")
    return out / "owner.a", result


def unique(rows, name):
    entries = [row for row in rows if row["name"] == name and row["section"]]
    contract.require(len(entries) == 1, "Ingress native symbol is not unique: " + name)
    return entries[0]


def _complete_text(member, object_raw, sections, linked, symbols):
    _, original_sections, original_symbols, _ = elf(object_raw)
    table = original_symbols(".symtab")
    text = original_sections[".text"]
    globals_ = [row for row in table if row["section"] == text["index"] and row["info"] >> 4 == 1]
    contract.require(bool(globals_), "Ingress native text has no global anchor")
    anchor = min(globals_, key=lambda row: (row["value"], row["name"]))
    destination_symbol = unique(linked, anchor["name"])
    destination = next(row for row in sections.values() if row["index"] == destination_symbol["section"])
    base = destination_symbol["value"] - anchor["value"]
    contract.require(destination["flags"] == 6, "Ingress native text is not read/execute")
    definitions = {}
    for entry in globals_:
        actual = unique(linked, entry["name"])
        contract.require(actual["value"] == base + entry["value"]
                         and actual["bytes"] == entry["bytes"]
                         and actual["section"] == destination["index"]
                         and actual["info"] & 15 == entry["info"] & 15
                         and actual["info"] >> 4 in (0, 1),
                         "Final ingress native symbol offset or size differs: " + entry["name"])
        definitions[entry["name"]] = {"address": actual["value"], "bytes": actual["bytes"]}
    expected = bytearray(text["data"])
    relocations, occupied = [], set()
    by_index = {row["index"]: name for name, row in original_sections.items()}
    for section_name, section in original_sections.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        contract.require(section_name == ".rela.text" and section["type"] == 4
                         and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                         "Unexpected ingress native relocation section")
        for offset, information, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = information >> 32, information & 0xffffffff
            span = set(range(offset, offset + 4))
            contract.require(kind in (2, 4) and index < len(table)
                             and offset + 4 <= len(expected) and not span & occupied
                             and expected[offset:offset + 4] == bytes(4),
                             "Unexpected ingress native static relocation")
            occupied.update(span)
            reference = table[index]
            if reference["section"] == text["index"]:
                target = base + reference["value"]
            elif reference["section"]:
                name = by_index.get(reference["section"])
                contract.require(name in SECTION_RENAMES.values(),
                                 "Ingress relocation references an unadmitted native section")
                target = sections[name]["address"] + reference["value"]
            elif reference["name"] in IMPORTS:
                contract.require(kind == 4 and addend == -4,
                                 "Ingress host import is not an exact PLT call")
                target = plt_target(sections, symbols, reference["name"])
            else:
                contract.require(reference["name"] in RENAMES.values(),
                                 "Ingress text references an undeclared native entry")
                target = unique(linked, reference["name"])["value"]
            if kind == 4:
                contract.require(offset >= 1 and expected[offset - 1] in (0xe8, 0xe9) and addend == -4,
                                 "Ingress PLT32 relocation is not an exact relative branch")
            relative = target + addend - (base + offset)
            contract.require(-(1 << 31) <= relative < 1 << 31, "Ingress native relocation exceeds rel32")
            struct.pack_into("<i", expected, offset, relative)
            relocations.append({"offset": offset, "symbol": reference["name"], "kind": kind,
                                "addend": addend, "target": target})
    at = base - destination["address"]
    contract.require(0 <= at and at + len(expected) <= destination["bytes"]
                     and destination["data"][at:at + len(expected)] == expected,
                     "Complete final ingress native text differs: " + member)
    return {"bytes": len(expected), "original_text_sha256": contract.digest(text["data"]),
            "linked_text_sha256": contract.digest(expected), "definitions": definitions,
            "relocations": relocations, "all_instruction_bytes_compared": True}


def inspect_consumer(path, directory, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    directory = Path(directory)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    contract.require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
                     and manifest["source_unchanged"]
                     and manifest["member_order"] == [name for name, _ in MEMBERS]
                     and set(manifest["members"]) == set(dict(MEMBERS))
                     and manifest["public"] == list(PUBLIC)
                     and manifest["defined_globals"] == list(GLOBALS)
                     and manifest["runtime_imports"] == list(IMPORTS)
                     and manifest["symbol_renames"] == RENAMES
                     and manifest["section_renames"] == SECTION_RENAMES,
                     "Ingress static manifest or exact namespace roster differs")
    for name, expected in {"owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
                           "native/reader-image.elf": manifest["reader_image"]}.items():
        contract.require(identity(directory / name) == expected, "Qualified ingress artifact changed: " + name)
    for member, expected in manifest["members"].items():
        contract.require(identity(directory / "objects" / member) == expected,
                         "Qualified ingress object changed: " + member)
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    contract.require(header[1] == 3 and header[9] == 56 and header[10] > 0,
                     "Ordinary ingress static consumer must be an ELF PIE")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    contract.require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                                  and row[2] + row[5] <= len(raw) for row in loads),
                     "Ingress executable has invalid or writable executable mappings")
    contract.require([row[1] for row in segments if row[0] == 0x6474e551] == [6]
                     and len([row for row in segments if row[0] == 0x6474e552 and row[1] == 4]) == 1,
                     "Ingress executable requires a non-executable stack and GNU RELRO")
    rx, rw = sections[".wis3_read_rx"], sections[".wis3_read_rw"]
    image = (directory / "native/reader-image.elf").read_bytes()
    contract.reader(image)
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (49152, 4096, 6, 3)
                     and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 49152
                     and rx["data"] + rw["data"] == image,
                     "Ingress static reader image or single-cache layout differs")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        contract.require(len(owners) == 1 and owners[0][1] == flags
                         and section["offset"] - owners[0][2] == section["address"] - owners[0][3],
                         "Ingress reader section has incorrect mapping permissions")
    linked = symbols(".symtab")
    for name in GLOBALS:
        unique(linked, name)
    contract.require(not any(row["name"] in GLOBALS for row in symbols(".dynsym")),
                     "Ingress native owner crossed a dynamic symbol boundary")
    dynamics = list(struct.iter_unpack("<QQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag == 1]
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag in (15, 29)]
    contract.require(tuple(needed) == tuple(expected_needed) and tuple(paths) == tuple(expected_runpaths)
                     and not any(tag == 22 for tag, _ in dynamics),
                     "Ingress executable dependency, runtime search path or text relocation differs")
    contract.require(any(tag == 30 and value & 8 for tag, value in dynamics)
                     and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamics),
                     "Ingress executable requires eager platform binding")
    observations = {member: _complete_text(member, (directory / "objects" / member).read_bytes(),
                                          sections, linked, symbols) for member, _ in MEMBERS}
    return {"artifact": identity(path), "native_text": observations, "public": list(PUBLIC),
            "defined_globals": list(GLOBALS), "runtime_imports": list(IMPORTS),
            "reader_image": identity(directory / "native/reader-image.elf"),
            "reader_rx_address": rx["address"], "reader_rw_address": rw["address"],
            "exactly_one_ingress_reader_cache": True, "needed": needed, "runpaths": paths,
            "native_ingress_dso_loaded": False, "static_owner_dynamic_symbols": [],
            "all_six_complete_native_texts_compared": True, "rwx": False,
            "executable_stack": False, "relro": True, "bind_now": True,
            "whole_executable_static": False, "ordinary_worker_runtime_qualified_by_inspection": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    archive, receipt = build(args.output)
    print(json.dumps({"schema": SCHEMA, "status": receipt["status"],
                      "archive": str(archive), **identity(archive)}, sort_keys=True))
