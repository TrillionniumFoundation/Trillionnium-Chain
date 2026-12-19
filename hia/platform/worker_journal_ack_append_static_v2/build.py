"""Static ownership and final ELF verification for complete Ack append-v2."""
from pathlib import Path
from collections import Counter
import argparse
import json
import shutil
import struct
import subprocess
import time

from hia.platform.worker_journal_ack_append_v2 import build as native, contract
from hia.platform.worker_journal_ack_append import static_build as frozen_static
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-journal-ack-append-static.v2"
MEMBERS, PUBLIC = native.MEMBERS, contract.PUBLIC
SECTIONS = contract.append.SECTIONS
identity, save, require = native.identity, native.save, contract.require
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld")}
FROZEN_BOUNDARY = ROOT / frozen_static.BOUNDARY
FROZEN_MANIFEST_SHA256 = "027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513"


def sources():
    names = set(native.sources())
    names.update((FROZEN_BOUNDARY / name).relative_to(ROOT).as_posix() for name in (
        "ack_append_source.json", "ack_append_selfhost.hex", "ack_append_binding.rs", "ack_append_sections.ld"))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_ack_append_static_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def frozen_ack():
    path = FROZEN_BOUNDARY / "ack_append_source.json"
    require(identity(path)["sha256"] == FROZEN_MANIFEST_SHA256, "Frozen old Ack static manifest changed")
    manifest = json.loads(path.read_bytes())
    require(manifest["schema"] == frozen_static.SCHEMA
            and manifest["defined_globals"] == sorted(frozen_static.DEFINITIONS)
            and manifest["runtime_imports"] == list(frozen_static.RUNTIME_IMPORTS)
            and {name: identity(ROOT / name) for name in manifest["sources"]} == manifest["sources"],
            "Frozen old Ack source/definition closure changed")
    return manifest


def frozen_ack_probe(out, archive, profile):
    manifest = frozen_ack()
    target = out / "frozen-ack.a"
    target.write_bytes(bytes.fromhex((FROZEN_BOUNDARY / "ack_append_selfhost.hex").read_text()))
    require(identity(target) == manifest["archive"], "Frozen old Ack archive differs")
    order = [name for name, _ in frozen_static.MEMBERS]
    require(command(out / "commands/frozen-ack-roster", [TOOLS["ar"], "t", target], inputs=(target,))
            == ("\n".join(order) + "\n").encode(), "Frozen old Ack archive member order differs")
    defined, undefined = Counter(), set()
    (out / "frozen-ack-objects").mkdir()
    for name in order:
        raw = command(out / "commands" / ("frozen-ack-" + name), [TOOLS["ar"], "p", target, name], inputs=(target,))
        path = out / "frozen-ack-objects" / name
        path.write_bytes(raw)
        require(identity(path) == manifest["members"][name], "Frozen old Ack member differs")
        header, _, symbols, _ = elf(raw)
        require(header[1] == 1, "Frozen old Ack member is not ET_REL")
        table = symbols(".symtab")
        require(not any(row["info"] >> 4 == 2 for row in table), "Frozen old Ack member gained a weak symbol")
        defined.update(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        undefined.update(row["name"] for row in table if row["name"] and not row["section"])
    require(defined == Counter({name: 1 for name in manifest["defined_globals"]})
            and sorted(undefined - defined.keys()) == manifest["runtime_imports"]
            and not set(profile["defined_globals"]).intersection(defined), "New/retained Ack native symbols collide")
    partial = out / "new-and-frozen-ack.o"
    command(out / "commands/frozen-ack-partial-link", [TOOLS["ld"], "-r", "--whole-archive",
            archive, target, "--no-whole-archive", "-o", partial], inputs=(archive, target))
    header, _, symbols, _ = elf(partial.read_bytes())
    table = symbols(".symtab")
    globals_ = set(profile["defined_globals"]) | set(defined)
    actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
    imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    require(header[1] == 1 and actual == Counter({name: 1 for name in globals_})
            and imports == sorted((set(profile["runtime_imports"]) | undefined) - globals_),
            "Actual new/retained Ack partial-link roster differs")
    return {"artifact": identity(partial), "frozen_archive": identity(target), "frozen_manifest_sha256": FROZEN_MANIFEST_SHA256,
            "frozen_members": manifest["members"], "defined_globals": sorted(globals_), "runtime_imports": imports,
            "native_object_count": len(MEMBERS) + len(order), "actual_frozen_compatible_link": True}


def command(directory, argv, *, inputs=(), timeout=180, cwd=ROOT):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    before = sources()
    watched = {str(Path(path).resolve(strict=True)): identity(path) for path in inputs}
    arguments = list(map(str, argv))
    started = time.monotonic()
    code, timed_out, launch_error = None, False, None
    try:
        observed = subprocess.run(arguments, cwd=cwd, capture_output=True, timeout=timeout)
        code, stdout, stderr = observed.returncode, observed.stdout, observed.stderr
    except subprocess.TimeoutExpired as error:
        timed_out, stdout, stderr = True, error.stdout or b"", error.stderr or b""
    except OSError as error:
        launch_error, stdout, stderr = repr(error), b"", b""
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = sources()
    actual = {name: identity(name) for name in watched}
    save(directory / "command.json", {"argv": arguments, "cwd": str(cwd), "exit_code": code,
        "timed_out": timed_out, "launch_error": launch_error, "seconds": time.monotonic() - started,
        "source_before": before, "source_after": after, "source_unchanged": before == after,
        "inputs_before": watched, "inputs_after": actual, "stdout": identity(directory / "stdout.raw"),
        "stderr": identity(directory / "stderr.raw")})
    require(code == 0 and not timed_out and not launch_error and not stderr
            and before == after and watched == actual, "Ack static command failed: " + str(directory))
    return stdout


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep Ack static products outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": SCHEMA, "status": "FAIL", "ordinary_worker_selected": False,
              "semantic_qualification_by_this_build": False, "whole_worker_native": False,
              "production_activation": False, "retirement_accepted": False}
    try:
        _, construction = native.build(out / "native")
        require(construction["status"] == "PASS" and construction["source_unchanged"],
                "Actual complete Ack construction failed")
        (out / "objects").mkdir()
        (out / "recovered").mkdir()
        objects = {}
        for name in MEMBERS:
            source, target = out / "native" / name, out / "objects" / name
            require(identity(source) == construction["members"][name], "Actual Ack member changed")
            shutil.copyfile(source, target)
            objects[name] = target
        profile = native.object_roster(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "crsD", archive, *objects.values()], inputs=objects.values())
        require(command(out / "commands/member-list", [TOOLS["ar"], "t", archive], inputs=(archive,))
                == ("\n".join(MEMBERS) + "\n").encode(), "Complete Ack archive member order differs")
        for name in MEMBERS:
            actual = command(out / "commands" / ("readback-" + name), [TOOLS["ar"], "p", archive, name], inputs=(archive,))
            (out / "recovered" / name).write_bytes(actual)
            require(actual == objects[name].read_bytes(), "Ack archive changed an actual native object")
        command(out / "commands/repeat", [TOOLS["ar"], "crsD", out / "owner-repeated.a", *objects.values()], inputs=objects.values())
        require(archive.read_bytes() == (out / "owner-repeated.a").read_bytes(), "Ack archive is not deterministic")
        shutil.copy2(native.append_build.HERE / "owner_sections.ld", out / "owner_sections.ld")
        frozen_probe = frozen_ack_probe(out, archive, profile)
        require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "Ack archive tool changed")
        result.update(status="PASS", sources=before, target="x86_64-unknown-linux-gnu", backend="selfhost",
                      compiler_sha256=contract.append.failed_reader.COMPILER_SHA256,
                      self_hosted=True, fallback_used=False, archive=identity(archive), member_order=list(MEMBERS),
                      members={name: identity(path) for name, path in objects.items()}, native_components=profile,
                      defined_globals=profile["defined_globals"], public=profile["public"], runtime_imports=profile["runtime_imports"],
                      linker_script=identity(out / "owner_sections.ld"), native_build=identity(out / "native/build.json"),
                      reader_image=identity(out / "native/append/reader-image.elf"), tools=tools,
                      frozen_ack_partial_link=frozen_probe,
                      exact_native_object_count=len(objects), exact_global_count=len(profile["defined_globals"]),
                      file_caches=1, mutable_native_storage_bytes=4096, archive_reproducible=True,
                      actual_native_members_unchanged=True, fresh_private_symbol_namespace=True,
                      same_locked_read_diagnostic_owner=True, platform_isa_boundary=True,
                      genuine_hia_serialization=True, genuine_hia_journal_admission=True,
                      genuine_hia_clock_conversion=True, runtime_host_business_proxy=False,
                      allocator_panic_unwind_equivalence=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if before != after:
            result["status"] = "FAIL"
        save(out / "static-owner.json", result)
        save(out / "build.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"], "Ack source-bound static construction failed")
    return out / "owner.a", result


def unique(table, name):
    rows = [row for row in table if row["name"] == name and row["section"]]
    require(len(rows) == 1 and rows[0]["info"] >> 4 in (0, 1), "Native definition is not unique: " + name)
    return rows[0]


def mapped(raw, loads, address, size, offset, flags, name):
    owners = [row for row in loads if row[3] <= address and address + size <= row[3] + row[6]]
    require(size > 0 and len(owners) == 1 and owners[0][1] == flags
            and offset == owners[0][2] + address - owners[0][3]
            and offset + size <= owners[0][2] + owners[0][5] <= len(raw),
            "Complete native span is not file backed in its required PT_LOAD: " + name)
    return {"address": address, "bytes": size, "offset": offset, "flags": flags}


def plt_target(raw, sections, symbols, name, loads, relro):
    dynamic = symbols(".dynsym")
    destinations = []
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0, "Unknown actual dynamic relocation")
        for address, info, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = info >> 32, info & 0xffffffff
            if kind in (6, 7) and index < len(dynamic) and dynamic[index]["name"] == name:
                require(addend == 0 and relro[3] <= address and address + 8 <= relro[3] + relro[6],
                        "Ack platform import is not an eager RELRO GOT binding")
                destinations.append(address)
    require(destinations, "Ack platform import has no GOT relocation: " + name)
    matches = []
    for label, step in ((".plt", 16), (".plt.sec", 16), (".plt.got", 8)):
        section = sections.get(label)
        if section is None:
            continue
        require(section["flags"] == 6 and section["entry_bytes"] in (0, step) and section["bytes"] % step == 0,
                "Unsupported actual PLT section")
        for at in range(0, section["bytes"], step):
            body = section["data"][at:at + step]
            prefix = 4 if body[:4] == b"\xf3\x0f\x1e\xfa" else 0
            if body[prefix:prefix + 2] != b"\xff\x25":
                continue
            displacement, = struct.unpack_from("<i", body, prefix + 2)
            target = section["address"] + at + prefix + 6 + displacement
            if target in destinations:
                mapped(raw, loads, section["address"] + at, step, section["offset"] + at, 5, name + " PLT")
                matches.append(section["address"] + at)
    require(len(matches) == 1, "Ack platform import has no unique complete PLT entry: " + name)
    return matches[0]


def complete_text(member, original, raw, sections, linked, symbols, globals_, imports, loads, relro):
    header, inputs, input_symbols, _ = elf(original)
    table = input_symbols(".symtab")
    text = inputs[".text"]
    entries = [row for row in table if row["section"] == text["index"] and row["info"] >> 4 == 1]
    require(entries, "Native Ack member has no complete-text anchor")
    anchor = min(entries, key=lambda row: (row["value"], row["name"]))
    selected = unique(linked, anchor["name"])
    destination = next(row for row in sections.values() if row["index"] == selected["section"])
    base = selected["value"] - anchor["value"]
    require(destination["flags"] == 6, "Native Ack text is not read/execute")
    for entry in entries:
        actual = unique(linked, entry["name"])
        require(actual["value"] == base + entry["value"] and actual["bytes"] == entry["bytes"]
                and actual["section"] == destination["index"] and actual["info"] & 15 == entry["info"] & 15,
                "Final native Ack definition extent differs: " + entry["name"])
    expected, resolved, occupied = bytearray(text["data"]), [], set()
    by_index = {row["index"]: name for name, row in inputs.items()}
    for label, section in inputs.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(label == ".rela.text" and section["type"] == 4 and section["entry_bytes"] == 24
                and section["bytes"] % 24 == 0 and section["link"] == inputs[".symtab"]["index"]
                and struct.unpack_from("<I", original, header[6] + section["index"] * 64 + 44)[0] == text["index"],
                "Ack native relocation section has an unadmitted target")
        for offset, info, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = info >> 32, info & 0xffffffff
            span = set(range(offset, offset + 4))
            require(kind in (2, 4) and index < len(table) and offset + 4 <= len(expected)
                    and not span & occupied and expected[offset:offset + 4] == bytes(4), "Unknown native Ack relocation")
            occupied.update(span)
            reference = table[index]
            if reference["section"] == text["index"]:
                target = base + reference["value"]
            elif reference["section"]:
                name = by_index.get(reference["section"])
                require(name in SECTIONS, "Native Ack relocation reaches another owned section")
                target = sections[name]["address"] + reference["value"]
            elif reference["name"] in imports:
                require(kind == 4 and addend == -4, "Ack runtime import is not a reviewed PLT branch")
                target = plt_target(raw, sections, symbols, reference["name"], loads, relro)
            else:
                require(reference["name"] in globals_, "Native Ack references an unadmitted global")
                target = unique(linked, reference["name"])["value"]
            if kind == 4:
                require(offset > 0 and expected[offset - 1] in (0xe8, 0xe9) and addend == -4,
                        "Ack PLT32 relocation is not a complete reviewed branch")
            relative = target + addend - base - offset
            require(-(1 << 31) <= relative < 1 << 31, "Ack rel32 target cannot represent its placement")
            struct.pack_into("<i", expected, offset, relative)
            resolved.append({"offset": offset, "symbol": reference["name"], "kind": kind, "addend": addend, "target": target})
    at = base - destination["address"]
    require(0 <= at and at + len(expected) <= destination["bytes"]
            and destination["data"][at:at + len(expected)] == expected, "Complete final Ack instructions differ: " + member)
    placement = mapped(raw, loads, base, len(expected), destination["offset"] + at, 5, member)
    return {"placement": placement, "original_text_sha256": contract.digest(text["data"]),
            "linked_text_sha256": contract.digest(expected), "relocations": resolved, "all_instruction_bytes_compared": True}


def inspect_consumer(path, native_dir, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    directory = Path(native_dir)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS" and manifest["source_unchanged"]
            and manifest["member_order"] == list(MEMBERS) and set(manifest["members"]) == set(MEMBERS)
            and manifest["public"] == list(PUBLIC), "Ack static manifest is not the complete native owner")
    for name, expected in {"owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
                           "native/build.json": manifest["native_build"],
                           "native/append/reader-image.elf": manifest["reader_image"]}.items():
        require(identity(directory / name) == expected, "Qualified Ack artifact changed: " + name)
    require((directory / "owner_sections.ld").read_bytes() == (native.append_build.HERE / "owner_sections.ld").read_bytes(),
            "Actual Ack linker script differs from its source-owned section contract")
    objects = {name: directory / "objects" / name for name in MEMBERS}
    for name, target in objects.items():
        require(identity(target) == manifest["members"][name]
                and target.read_bytes() == (directory / "recovered" / name).read_bytes()
                == (directory / "native" / name).read_bytes(), "Actual Ack member/readback changed: " + name)
    profile = native.object_roster(objects)
    require(profile == manifest["native_components"] and manifest["defined_globals"] == profile["defined_globals"]
            and manifest["runtime_imports"] == profile["runtime_imports"], "Actual Ack member ownership differs")
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56 and header[10] > 0, "Ack consumer must be an x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    relros = [row for row in programs if row[0] == 0x6474e552 and row[6] > 0 and row[1] == 4]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6] and row[2] + row[5] <= len(raw) for row in loads)
            and [row[1] for row in programs if row[0] == 0x6474e551] == [6] and len(relros) == 1,
            "Ack consumer loads, non-executable stack or RELRO differ")
    image = (directory / "native/append/reader-image.elf").read_bytes()
    owner_inspection = contract.append.inspect_linked(raw, image)
    require({name for name in sections if name.startswith(".wja2_")} == set(SECTIONS), "Ack has an undeclared native section")
    placements = {name: mapped(raw, loads, sections[name]["address"], sections[name]["bytes"],
                              sections[name]["offset"], flags, name) for name, flags in zip(SECTIONS, (5, 6), strict=True)}
    for name, section in sections.items():
        if name in SECTIONS or not section["bytes"] or not section["flags"] & 2:
            continue
        require(all(section["address"] + section["bytes"] <= row["address"] or row["address"] + row["bytes"] <= section["address"]
                    for row in placements.values()), "Ack reader/cache overlaps another allocated section")
    linked = symbols(".symtab")
    for name in profile["defined_globals"]:
        unique(linked, name)
    for name in ("wja2_reader_image", "wja2_reader_state"):
        row = unique(linked, name)
        target = sections[SECTIONS[0 if name.endswith("image") else 1]]
        require(row["value"] == target["address"] and row["section"] == target["index"], "Ack image/cache symbol moved")
    require(not any(row["name"] in profile["defined_globals"] for row in symbols(".dynsym")), "Static Ack crossed a dynamic symbol boundary")
    dynamics = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag == 1]
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag in (15, 29)]
    require(sorted(needed) == sorted(expected_needed) and paths == list(expected_runpaths)
            and not any(tag == 22 or tag == 30 and value & 4 for tag, value in dynamics)
            and any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1 for tag, value in dynamics),
            "Ack consumer dependency, runpath, text relocation or eager binding differs")
    texts = {name: complete_text(name, target.read_bytes(), raw, sections, linked, symbols,
                                profile["defined_globals"], profile["runtime_imports"], loads, relros[0])
             for name, target in objects.items()}
    ranges = [(row["address"], row["address"] + row["bytes"]) for row in placements.values()]
    ranges += [(row["placement"]["address"], row["placement"]["address"] + row["placement"]["bytes"]) for row in texts.values()]
    ordered = sorted(ranges)
    require(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])), "Complete native Ack ownership overlaps")
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0, "Unrecognized final dynamic relocation")
        require(not any(any(start <= address < end for start, end in ranges)
                        for address, _, _ in struct.iter_unpack("<QQq", section["data"])), "Dynamic relocation changes Ack native storage")
    artifact = {"bytes": len(raw), "sha256": contract.digest(raw)}
    require(identity(path) == artifact, "Ack final executable changed during inspection")
    return {"schema": SCHEMA, "status": "PASS", "artifact": artifact, "public": list(PUBLIC),
            "defined_globals": profile["defined_globals"], "runtime_imports": profile["runtime_imports"],
            "complete_native_objects": len(objects), "native_text": texts, "owner_sections": placements,
            "reader_inspection": owner_inspection, "exactly_one_ack_append_file_cache": True,
            "ack_image_and_cache_do_not_alias_other_sections": True, "file_caches": 1,
            "mutable_native_storage_bytes": 4096, "all_complete_native_texts_compared": True,
            "all_constants_and_initial_state_compared": True, "native_ack_dso_loaded": False,
            "dynamic_needed": needed, "runpaths": paths, "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "ordinary_worker_runtime_qualified_by_inspection": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, manifest = build(args.output)
    print(json.dumps({"status": manifest["status"], "archive": str(path), **identity(path)}))
