"""Exact static packaging and final ELF binding of the complete CAS owner."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct

from hia.platform.worker_journal_replace_v2 import build as native
from hia.platform.worker_journal_replace_v2 import contract
from hia.platform.worker_journal_ingress_snapshot_static_v1 import build as ingress_static
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = native.identity, native.save
command, unique = ingress_static.command, ingress_static.unique
SCHEMA = "trnm.worker-journal-replace-static.v2"
PUBLIC = contract.PUBLIC
RENAMES = {
    "_start": "wjr2_unused_start",
    "wjr_writer_unused_start": "wjr2_writer_unused_start",
    "trnm_worker_journal_atomic_write_v1": "wjr2_atomic_write",
    "wjr_encode": "wjr2_encode", "wjr_digest": "wjr2_digest",
    "wjr_lock_image": "wjr2_lock_image", "wjr_reader_image": "wjr2_reader_image",
    "wjr_reader_state": "wjr2_reader_state",
    "wjw_file_image": "wjr2_file_image", "wjw_file_state": "wjr2_file_state",
}
SECTION_RENAMES = {
    ".wjl_rx": ".wjr2_lock_rx", ".wjf_rx": ".wjr2_file_rx", ".wjf_rw": ".wjr2_file_rw",
    ".wjr_read_rx": ".wjr2_read_rx", ".wjr_read_rw": ".wjr2_read_rw",
    ".rodata": ".wjr2_rodata", ".data": ".wjr2_data",
}
MEMBERS = (("replace-v2.o", "owner.o"), ("writer-v2.o", "writer-owned.o"),
           ("encode-v2.o", "encode-owned.o"), ("digest-v2.o", "digest-owned.o"))
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld", "objcopy")}


def sources():
    names = set(native.sources()) | set(ingress_static.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_replace_static_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def compare_renamed_object(before, after):
    """Permit only the explicit symbol/section spelling changes, including RELA."""
    h0, s0, symbols0, _ = elf(before)
    h1, s1, symbols1, _ = elf(after)
    contract.require(h0[1] == h1[1] == 1
                     and {SECTION_RENAMES.get(name, name) for name in s0} == set(s1),
                     "Replacement namespace changed the ELF type or section roster")
    original_symbols = symbols0(".symtab")
    expected_symbols = [{**row, "name": RENAMES.get(row["name"], row["name"])}
                        for row in original_symbols]
    contract.require(symbols1(".symtab") == expected_symbols,
                     "Replacement namespace changed another symbol, size, binding or offset")
    index0 = {row["index"]: SECTION_RENAMES.get(name, name) for name, row in s0.items()}
    index1 = {row["index"]: name for name, row in s1.items()}
    for name, old in s0.items():
        new = s1[SECTION_RENAMES.get(name, name)]
        contract.require(all(old[field] == new[field] for field in
                         ("type", "flags", "address", "alignment", "entry_bytes")),
                         "Replacement namespace changed section properties: " + name)
        contract.require(index0.get(old["link"]) == index1.get(new["link"]),
                         "Replacement namespace changed the linked section: " + name)
        info0 = struct.unpack_from("<I", before, h0[6] + old["index"] * 64 + 44)[0]
        info1 = struct.unpack_from("<I", after, h1[6] + new["index"] * 64 + 44)[0]
        contract.require((index0.get(info0) == index1.get(info1)) if old["type"] in (4, 9)
                         else info0 == info1,
                         "Replacement namespace changed section auxiliary identity: " + name)
        if name not in (".symtab", ".strtab", ".shstrtab"):
            contract.require(old["data"] == new["data"],
                             "Replacement namespace changed instruction, constant or relocation bytes: " + name)
    return {"original_sha256": contract.digest(before), "renamed_sha256": contract.digest(after),
            "symbols": {row["name"]: RENAMES[row["name"]] for row in original_symbols
                        if row["name"] in RENAMES},
            "sections": {name: SECTION_RENAMES[name] for name in s0 if name in SECTION_RENAMES},
            "all_instruction_constant_relocation_bytes_unchanged": True}


def object_contract(objects):
    definitions, undefined, rows = Counter(), set(), {}
    for name, path in objects.items():
        header, sections, symbols, _ = elf(path.read_bytes())
        contract.require(header[1] == 1, "Replacement static member must be ET_REL")
        table = symbols(".symtab")
        contract.require(not any(row["info"] >> 4 == 2 for row in table),
                         "Replacement member has an unadmitted weak binding")
        defined = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        definitions.update(defined)
        undefined.update(imports)
        rows[name] = {"artifact": identity(path), "defined_globals": defined, "undefined": imports}
        contract.require(not set(sections) & set(SECTION_RENAMES),
                         "Replacement source section namespace leaked")
    contract.require(all(count == 1 for count in definitions.values())
                     and set(definitions) == set(PUBLIC) | set(RENAMES.values()),
                     "Actual replacement native global roster differs")
    runtime = sorted(undefined - definitions.keys())
    contract.require(set(runtime) == contract.writer_contract.IMPORTS,
                     "Actual replacement runtime import roster differs")
    contract.require(not (set(definitions) | undefined) & set(RENAMES),
                     "Original replacement namespace leaked")
    return {"members": rows, "defined_globals": sorted(definitions),
            "runtime_imports": runtime, "public": list(PUBLIC), "weak_bindings": False}


def build(output):
    out = Path(output).resolve()
    contract.require(not out.is_relative_to(ROOT), "Keep static products outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": SCHEMA, "status": "FAIL", "ordinary_worker_selected": False,
              "semantic_qualification_by_this_build": False, "retirement_accepted": False,
              "whole_worker_native": False, "production_activation": False}
    try:
        executable, dependency = native.build(out / "native")
        contract.require(dependency["status"] == "PASS" and dependency["source_unchanged"],
                         "Fresh whole replacement construction failed")
        directory = out / "objects"
        directory.mkdir()
        objects, renamings = {}, {}
        for member, relative in MEMBERS:
            source, target = out / "native" / relative, directory / member
            raw = source.read_bytes()
            _, sections, symbols, _ = elf(raw)
            names = {row["name"] for row in symbols(".symtab")}
            argv = [TOOLS["objcopy"]]
            for old, new in RENAMES.items():
                if old in names:
                    contract.require(new not in names, "Ambiguous replacement global rename")
                    argv += ["--redefine-sym", old + "=" + new]
            for old, new in SECTION_RENAMES.items():
                if old in sections:
                    contract.require(new not in sections, "Ambiguous replacement section rename")
                    argv += ["--rename-section", old + "=" + new]
            command(out / "commands" / ("namespace-" + member), [*argv, source, target])
            renamings[member] = compare_renamed_object(raw, target.read_bytes())
            objects[member] = target
        profile = object_contract(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "rcD", archive, *objects.values()])
        roster = command(out / "commands/archive-roster", [TOOLS["ar"], "t", archive])
        contract.require(roster == ("\n".join(objects) + "\n").encode(), "Archive member order differs")
        (out / "recovered").mkdir()
        for member, path in objects.items():
            raw = command(out / "commands" / ("extract-" + member),
                          [TOOLS["ar"], "p", archive, member])
            (out / "recovered" / member).write_bytes(raw)
            contract.require(raw == path.read_bytes(), "Archive changed actual native member")
        repeated = out / "owner-repeated.a"
        command(out / "commands/archive-repeat", [TOOLS["ar"], "rcD", repeated, *objects.values()])
        contract.require(repeated.read_bytes() == archive.read_bytes(), "Archive is not deterministic")
        shutil.copyfile(HERE / "owner_sections.ld", out / "owner_sections.ld")
        contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()),
                         "Static construction tool changed")
        result.update(status="PASS", sources=before, native_sources=dependency["source_inputs"],
                      target="x86_64-unknown-linux-gnu", backend="selfhost", self_hosted=True,
                      compiler_sha256=contract.COMPILER_SHA256, fallback_used=False,
                      archive=identity(archive), member_order=list(objects),
                      members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=profile["defined_globals"],
                      public=list(PUBLIC), runtime_imports=profile["runtime_imports"],
                      symbol_renames=RENAMES, section_renames=SECTION_RENAMES, renamings=renamings,
                      reader_image=identity(out / "native/reader-image.elf"),
                      lock_image=identity(out / "native/base-v1/lock/owner.elf"),
                      linker_script=identity(out / "owner_sections.ld"),
                      native_build=identity(out / "native/build.json"),
                      normal_artifact=identity(executable), tools=tools, archive_reproducible=True,
                      exact_native_object_count=len(objects),
                      exact_global_count=len(profile["defined_globals"]),
                      exact_public_count=len(PUBLIC), runtime_host_business_proxy=False,
                      current_journal_typed_decoding=False, same_read_failed_utf8_owner=True,
                      platform_isa_boundary=True, emitted_object_literals_are_business_hia=False)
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
                     "Replacement source-bound static construction failed")
    return out / "owner.a", result


def plt_target(sections, symbols, name, loads, relro):
    """Resolve final GNU/LLD PLT calls through their actual eager GOT binding."""
    dynamic = symbols(".dynsym")
    destinations = []
    for section in sections.values():
        if section["type"] != 4 or section["entry_bytes"] != 24:
            continue
        for address, info, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = info >> 32, info & 0xffffffff
            if kind in (6, 7) and index < len(dynamic) and dynamic[index]["name"] == name:
                contract.require(addend == 0 and relro[3] <= address
                                 and address + 8 <= relro[3] + relro[6],
                                 "Replacement platform call is not an eager RELRO binding")
                destinations.append(address)
    contract.require(destinations, "Replacement platform import lacks a GOT relocation: " + name)
    matches = []
    for label, step in ((".plt", 16), (".plt.sec", 16), (".plt.got", 8)):
        section = sections.get(label)
        if section is None:
            continue
        contract.require(section["flags"] == 6 and section["entry_bytes"] in (0, step)
                         and section["bytes"] % step == 0, "Unsupported replacement PLT layout")
        for at in range(0, section["bytes"], step):
            entry = section["data"][at:at + step]
            prefix = 4 if entry[:4] == b"\xf3\x0f\x1e\xfa" else 0
            if entry[prefix:prefix + 2] != b"\xff\x25":
                continue
            displacement, = struct.unpack_from("<i", entry, prefix + 2)
            target = section["address"] + at + prefix + 6 + displacement
            if target in destinations:
                matches.append(section["address"] + at)
    contract.require(len(matches) == 1, "Platform import has no unique actual PLT entry: " + name)
    contract.require(any(row[1] == 5 and row[3] <= matches[0] < row[3] + row[6] for row in loads),
                     "Platform PLT target is not read/execute")
    return matches[0]


def complete_text(member, original, sections, linked, symbols, globals_, imports, loads, relro):
    _, original_sections, original_symbols, _ = elf(original)
    table = original_symbols(".symtab")
    text = original_sections[".text"]
    entries = [row for row in table if row["section"] == text["index"] and row["info"] >> 4 == 1]
    contract.require(entries, "Replacement member text has no actual global anchor")
    anchor = min(entries, key=lambda row: (row["value"], row["name"]))
    selected = unique(linked, anchor["name"])
    destination = next(row for row in sections.values() if row["index"] == selected["section"])
    base = selected["value"] - anchor["value"]
    contract.require(destination["flags"] == 6, "Replacement complete text is not read/execute")
    definitions = {}
    for entry in entries:
        actual = unique(linked, entry["name"])
        contract.require(actual["value"] == base + entry["value"]
                         and actual["bytes"] == entry["bytes"]
                         and actual["section"] == destination["index"]
                         and actual["info"] & 15 == entry["info"] & 15
                         and actual["info"] >> 4 in (0, 1),
                         "Replacement final native symbol extent differs: " + entry["name"])
        definitions[entry["name"]] = {"address": actual["value"], "bytes": actual["bytes"]}
    expected = bytearray(text["data"])
    by_index = {row["index"]: name for name, row in original_sections.items()}
    occupied, resolutions = set(), []
    for section_name, section in original_sections.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        contract.require(section_name == ".rela.text" and section["type"] == 4
                         and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                         "Replacement native member has an unadmitted relocation section")
        for offset, information, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = information >> 32, information & 0xffffffff
            span = set(range(offset, offset + 4))
            contract.require(kind in (2, 4) and index < len(table)
                             and offset + 4 <= len(expected) and not span & occupied
                             and expected[offset:offset + 4] == bytes(4),
                             "Replacement native static relocation differs")
            occupied.update(span)
            reference = table[index]
            if reference["section"] == text["index"]:
                target = base + reference["value"]
            elif reference["section"]:
                name = by_index.get(reference["section"])
                contract.require(name in SECTION_RENAMES.values(),
                                 "Replacement relocation references an unadmitted section")
                target = sections[name]["address"] + reference["value"]
            elif reference["name"] in imports:
                contract.require(kind == 4 and addend == -4, "Platform import is not an exact PLT branch")
                target = plt_target(sections, symbols, reference["name"], loads, relro)
            else:
                contract.require(reference["name"] in globals_,
                                 "Replacement relocation references an undeclared global")
                target = unique(linked, reference["name"])["value"]
            if kind == 4:
                contract.require(offset >= 1 and expected[offset - 1] in (0xe8, 0xe9) and addend == -4,
                                 "PLT32 native relocation is not a reviewed branch")
            relative = target + addend - (base + offset)
            contract.require(-(1 << 31) <= relative < 1 << 31, "Replacement native rel32 overflow")
            struct.pack_into("<i", expected, offset, relative)
            resolutions.append({"offset": offset, "symbol": reference["name"], "kind": kind,
                                "addend": addend, "target": target})
    at = base - destination["address"]
    contract.require(0 <= at and at + len(expected) <= destination["bytes"]
                     and destination["data"][at:at + len(expected)] == expected,
                     "Complete linked replacement instructions differ: " + member)
    allocated = {}
    for name, section in original_sections.items():
        if not section["bytes"] or not section["flags"] & 2 or name == ".text":
            continue
        contract.require(name in SECTION_RENAMES.values() and name in sections,
                         "Replacement has an unadmitted non-text allocation")
        target = sections[name]
        contract.require(section["data"] == target["data"] and section["bytes"] == target["bytes"]
                         and section["flags"] == target["flags"],
                         "Replacement constants/state/image bytes differ: " + name)
        permissions = 5 if section["flags"] & 4 else 6 if section["flags"] & 1 else 4
        owners = [row for row in loads if row[3] <= target["address"]
                  and target["address"] + target["bytes"] <= row[3] + row[6]]
        contract.require(len(owners) == 1 and owners[0][1] == permissions
                         and target["offset"] - owners[0][2] == target["address"] - owners[0][3],
                         "Replacement allocated section permissions differ: " + name)
        allocated[name] = {"bytes": target["bytes"], "sha256": contract.digest(target["data"]),
                           "address": target["address"], "flags": target["flags"]}
    return {"bytes": len(expected), "original_text_sha256": contract.digest(text["data"]),
            "linked_text_sha256": contract.digest(expected), "definitions": definitions,
            "relocations": resolutions, "allocated_sections": allocated,
            "all_instruction_bytes_compared": True, "all_constants_and_initial_state_compared": True}


def inspect_consumer(path, native_dir, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    directory = Path(native_dir)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    contract.require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
                     and manifest["source_unchanged"]
                     and manifest["member_order"] == [name for name, _ in MEMBERS]
                     and set(manifest["members"]) == set(dict(MEMBERS))
                     and manifest["public"] == list(PUBLIC)
                     and manifest["symbol_renames"] == RENAMES
                     and manifest["section_renames"] == SECTION_RENAMES,
                     "Replacement static manifest or namespace differs")
    for name, expected in {
        "owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
        "native/reader-image.elf": manifest["reader_image"],
        "native/base-v1/lock/owner.elf": manifest["lock_image"],
        "native/build.json": manifest["native_build"],
    }.items():
        contract.require(identity(directory / name) == expected, "Qualified replacement artifact changed: " + name)
    objects = {member: directory / "objects" / member for member, _ in MEMBERS}
    for member, expected in manifest["members"].items():
        contract.require(identity(objects[member]) == expected, "Replacement static member changed: " + member)
    profile = object_contract(objects)
    contract.require(profile == manifest["native_components"]
                     and manifest["defined_globals"] == profile["defined_globals"]
                     and manifest["runtime_imports"] == profile["runtime_imports"],
                     "Actual member roster differs from manifest")
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    contract.require(header[1] == 3 and header[9] == 56 and header[10] > 0,
                     "Ordinary replacement static consumer must be an ELF PIE")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56) for index in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    relros = [row for row in segments if row[0] == 0x6474e552 and row[1] == 4]
    contract.require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                                  and row[2] + row[5] <= len(raw) for row in loads)
                     and [row[1] for row in segments if row[0] == 0x6474e551] == [6]
                     and len(relros) == 1, "Replacement PIE mapping, stack or RELRO differs")
    reader = (directory / "native/reader-image.elf").read_bytes()
    lock = (directory / "native/base-v1/lock/owner.elf").read_bytes()
    contract.images(reader, lock)
    groups = (((".wjr2_lock_rx", 8192, 6), (".wjr2_file_rx", 8192, 6), (".wjr2_file_rw", 4096, 3)),
              ((".wjr2_read_rx", 49152, 6), (".wjr2_read_rw", 4096, 3)))
    images = []
    placements = {}
    for group in groups:
        combined, start, offset = b"", None, 0
        for name, size, flags in group:
            section = sections[name]
            if start is None:
                start = section["address"]
            contract.require(start % 4096 == 0 and section["address"] == start + offset
                             and section["bytes"] == size and section["flags"] == flags,
                             "Replacement linked owner relative layout differs")
            combined += section["data"]
            offset += size
            placements[name] = {"address": section["address"], "bytes": size, "flags": flags}
        images.append(combined)
    contract.require(images == [lock, reader], "Replacement exact embedded owner bytes changed")
    linked = symbols(".symtab")
    for name in profile["defined_globals"]:
        unique(linked, name)
    contract.require(not any(row["name"] in profile["defined_globals"] for row in symbols(".dynsym")),
                     "Replacement native owner crossed a dynamic symbol boundary")
    dynamic = list(struct.iter_unpack("<QQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamic if tag == 1]
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamic if tag in (15, 29)]
    contract.require(tuple(needed) == tuple(expected_needed) and tuple(paths) == tuple(expected_runpaths)
                     and not any(tag == 22 for tag, _ in dynamic),
                     "Replacement dependency, search path or text relocation differs")
    contract.require(any(tag == 30 and value & 8 for tag, value in dynamic)
                     and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamic),
                     "Replacement executable requires eager binding")
    observations = {member: complete_text(member, objects[member].read_bytes(), sections, linked, symbols,
                                          profile["defined_globals"], profile["runtime_imports"], loads, relros[0])
                    for member in objects}
    return {"artifact": identity(path), "native_text": observations, "public": list(PUBLIC),
            "defined_globals": profile["defined_globals"], "runtime_imports": profile["runtime_imports"],
            "reader_image": manifest["reader_image"], "lock_image": manifest["lock_image"],
            "owner_sections": placements, "separate_reader_and_lock_writer_file_caches": True,
            "needed": needed, "runpaths": paths, "native_replace_dso_loaded": False,
            "static_owner_dynamic_symbols": [], "all_complete_native_texts_compared": True,
            "all_constants_and_initial_state_compared": True, "rwx": False,
            "executable_stack": False, "relro": True, "bind_now": True,
            "whole_executable_static": False, "ordinary_worker_runtime_qualified_by_inspection": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    archive, receipt = build(args.output)
    print(json.dumps({"schema": SCHEMA, "status": receipt["status"], "archive": str(archive),
                      **identity(archive)}, sort_keys=True))
