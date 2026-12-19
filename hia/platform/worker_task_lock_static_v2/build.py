"""Compose the existing TaskLock archive without changing any native byte.

The packaging schema is new. The three v1 entries, private genuine-HIA path,
two complete object members, retained File image and linker script are not.
The old raw-main source binding remains frozen; a consumer must bind its own
effective transformed sources independently instead of selecting that profile.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess
import time

from hia.platform.worker_task_lock import static_build as original
from hia.platform.worker_task_lock import contract
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-task-lock-static-owner.v2"
PUBLIC = contract.PUBLIC
GLOBALS = tuple(sorted((*PUBLIC, "wtl_path_hia")))
MEMBERS = ("adapter.o", "path-private.o")
BOUNDARY = ROOT / original.BOUNDARY
MANIFEST_NAME = "task_lock_source.json"
FROZEN_MANIFEST_SHA256 = "ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068"
RUST_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs"
RUST_BOUNDARY_SHA256 = "a656099ae97a6ca8d5b2ac4ef16b1aa4b9fd481a83b7efc2b3c728491bcd103f"
SECTIONS = (".wtl_lock_rx", ".wtl_lock_rw")
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld")}
require = contract.require


def identity(value):
    raw = value if isinstance(value, bytes) else Path(value).read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def frozen_manifest():
    raw = (BOUNDARY / MANIFEST_NAME).read_bytes()
    require(identity(raw)["sha256"] == FROZEN_MANIFEST_SHA256,
            "The original TaskLock static manifest changed")
    result = json.loads(raw)
    require(result["schema"] == original.SCHEMA
            and result["target"] == "x86_64-unknown-linux-gnu"
            and result["exports"] == list(PUBLIC) and result["runtime_imports"] == []
            and set(result["members"]) == set(MEMBERS)
            and result["compiler_sha256"] == contract.COMPILER_SHA256
            and result["genuine_hia_path"] and result["platform_isa_boundary"]
            and not result["whole_worker_native"] and not result["production_activation"],
            "The frozen TaskLock binding no longer declares the complete retained owner")
    require(identity(ROOT / RUST_BOUNDARY)["sha256"] == RUST_BOUNDARY_SHA256,
            "The original safe Rust TaskLock boundary changed")
    require((HERE / "owner_sections.ld").read_bytes() ==
            (BOUNDARY / "task_lock_sections.ld").read_bytes(),
            "TaskLock capsule changed the retained section plan")
    return result


def sources():
    frozen = frozen_manifest()
    actual = original.sources()
    require(actual == frozen["sources"], "The original 109-source TaskLock closure changed")
    names = set(actual) | {RUST_BOUNDARY}
    names.update((BOUNDARY / name).relative_to(ROOT).as_posix() for name in (
        MANIFEST_NAME, "task_lock_binding.rs", "task_lock_selfhost.hex", "task_lock_sections.ld"))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_task_lock_static_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    result = {}
    for name in sorted(names):
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased TaskLock source: " + name)
        result[name] = identity(path)
    return result


def command(directory, argv, *, inputs=(), timeout=120):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    before = sources()
    watched = {str(Path(path).resolve(strict=True)): identity(path) for path in inputs}
    arguments = list(map(str, argv))
    started = time.monotonic()
    code, timed_out, launch_error = None, False, None
    try:
        result = subprocess.run(arguments, cwd=ROOT, capture_output=True, timeout=timeout)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, timed_out = error.stdout or b"", error.stderr or b"", True
    except OSError as error:
        stdout, stderr, launch_error = b"", b"", repr(error)
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = sources()
    observed = {name: identity(name) for name in watched}
    save(directory / "command.json", {
        "argv": arguments, "cwd": str(ROOT), "exit_code": code, "timed_out": timed_out,
        "launch_error": launch_error, "seconds": time.monotonic() - started,
        "timeout_seconds": timeout, "source_before": before, "source_after": after,
        "source_unchanged": before == after, "inputs_before": watched, "inputs_after": observed,
        "stdout": identity(stdout), "stderr": identity(stderr),
    })
    require(before == after and watched == observed, "TaskLock command changed source or inputs")
    require(code == 0 and not timed_out and not launch_error and not stderr,
            "Actual TaskLock static command failed: " + str(directory))
    return stdout


def object_contract(objects):
    definitions, undefined, rows = Counter(), set(), {}
    for name in MEMBERS:
        raw = Path(objects[name]).read_bytes()
        header, sections, symbols, _ = elf(raw)
        require(header[1] == 1 and header[2] == 62, "TaskLock member must be x86-64 ET_REL")
        table = symbols(".symtab")
        require(not any(row["info"] >> 4 == 2 for row in table), "TaskLock gained a weak symbol")
        defined = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        definitions.update(defined)
        undefined.update(imports)
        allocated = {label: row for label, row in sections.items() if row["bytes"] and row["flags"] & 2}
        expected = {".text", *SECTIONS} if name == "adapter.o" else {".text"}
        require(set(allocated) == expected and allocated[".text"]["flags"] == 6,
                "TaskLock member allocated section roster changed: " + name)
        relocations = []
        for label, row in sections.items():
            if row["type"] not in (4, 9) or not row["bytes"]:
                continue
            require(name == "adapter.o" and label == ".rela.text" and row["type"] == 4
                    and row["entry_bytes"] == 24 and row["bytes"] % 24 == 0
                    and row["link"] == sections[".symtab"]["index"],
                    "TaskLock acquired an unadmitted relocation section")
            target = struct.unpack_from("<I", raw, header[6] + row["index"] * 64 + 44)[0]
            require(target == sections[".text"]["index"], "TaskLock relocation targets non-text storage")
            relocations.extend({"offset": offset, "information": information, "addend": addend}
                               for offset, information, addend in struct.iter_unpack("<QQq", row["data"]))
        rows[name] = {"artifact": identity(raw), "defined_globals": defined, "undefined": imports,
                      "allocated_sections": {label: {"flags": row["flags"], **identity(row["data"])}
                                             for label, row in allocated.items()},
                      "relocations": relocations, "complete_text": identity(sections[".text"]["data"])}
    require(definitions == Counter({name: 1 for name in GLOBALS}) and not undefined - definitions.keys(),
            "Complete TaskLock global/import roster changed")
    return {"members": rows, "defined_globals": sorted(definitions), "public": list(PUBLIC),
            "runtime_imports": [], "weak_bindings": False}


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep TaskLock construction outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": SCHEMA, "status": "FAIL", "source_unchanged": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "original_business_kernel_changed": False, "original_rust_boundary_changed": False,
              "semantic_qualification_by_this_build": False, "production_activation": False,
              "whole_worker_native": False, "retirement_accepted": False}
    try:
        frozen = frozen_manifest()
        legacy = original.package(out / "native")
        require(legacy["status"] == "PASS" and legacy["source_unchanged"],
                "Fresh unchanged TaskLock construction failed")
        for name in (MANIFEST_NAME, "task_lock_binding.rs", "task_lock_selfhost.hex", "task_lock_sections.ld"):
            require((out / "native" / name).read_bytes() == (BOUNDARY / name).read_bytes(),
                    "Fresh unchanged TaskLock publication differs: " + name)
        actual = json.loads((out / "native" / MANIFEST_NAME).read_bytes())
        require(actual == frozen, "Fresh TaskLock manifest differs from the frozen source binding")
        (out / "objects").mkdir()
        (out / "recovered").mkdir()
        objects = {}
        for name in MEMBERS:
            source, target = out / "native/native" / name, out / "objects" / name
            require(identity(source) == frozen["members"][name], "Fresh native TaskLock member changed: " + name)
            shutil.copyfile(source, target)
            objects[name] = target
        profile = object_contract(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "crsD", archive, *objects.values()], inputs=objects.values())
        require(command(out / "commands/members", [TOOLS["ar"], "t", archive], inputs=(archive,))
                == ("\n".join(MEMBERS) + "\n").encode(), "TaskLock archive order differs")
        for name in MEMBERS:
            raw = command(out / "commands" / ("readback-" + name), [TOOLS["ar"], "p", archive, name],
                          inputs=(archive,))
            (out / "recovered" / name).write_bytes(raw)
            require(raw == objects[name].read_bytes(), "Archive changed an actual TaskLock member")
        command(out / "commands/repeat", [TOOLS["ar"], "crsD", out / "owner-repeated.a", *objects.values()],
                inputs=objects.values())
        require(archive.read_bytes() == (out / "owner-repeated.a").read_bytes()
                == (out / "native/libtrnm_worker_task_lock_hia.a").read_bytes()
                == bytes.fromhex((BOUNDARY / "task_lock_selfhost.hex").read_text())
                and identity(archive) == frozen["archive"], "TaskLock archive bytes differ from the frozen original")
        shutil.copyfile(HERE / "owner_sections.ld", out / "owner_sections.ld")
        image = out / "native/native/lock/owner.elf"
        contract.lock_image(image.read_bytes())
        require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "TaskLock packaging tool changed")
        result.update(status="PASS", sources=before, native_sources=frozen["sources"],
                      target="x86_64-unknown-linux-gnu", backend="selfhost", self_hosted=True,
                      compiler_sha256=contract.COMPILER_SHA256, toolchain_revision=frozen["toolchain_revision"],
                      fallback_used=False, archive=identity(archive), member_order=list(MEMBERS),
                      members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=profile["defined_globals"],
                      public=list(PUBLIC), runtime_imports=[], symbol_renames={}, section_renames={},
                      linker_script=identity(out / "owner_sections.ld"), original_manifest=identity(out / "native" / MANIFEST_NAME),
                      original_static_result=identity(out / "native/result.json"),
                      original_native_build=identity(out / "native/native/build.json"),
                      original_rust_boundary={"path": RUST_BOUNDARY, **identity(ROOT / RUST_BOUNDARY)},
                      lock_image=identity(image), tools=tools, archive_reproducible=True,
                      exact_native_object_count=len(MEMBERS), exact_global_count=len(GLOBALS),
                      exact_public_count=len(PUBLIC), file_caches=1, mutable_native_storage_bytes=4096,
                      original_static_archive_unchanged=True, original_static_source_binding_replaced=False,
                      genuine_hia_path_decisions=True, platform_isa_boundary=True,
                      emitted_object_literals_are_business_hia=False, runtime_host_business_proxy=False)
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
    require(result["status"] == "PASS" and result["source_unchanged"], "Static TaskLock construction failed")
    return out / "owner.a", result


def unique(table, name):
    rows = [row for row in table if row["name"] == name and row["section"]]
    require(len(rows) == 1 and rows[0]["info"] >> 4 in (0, 1), "Final TaskLock definition is missing or ambiguous: " + name)
    return rows[0]


def mapped_span(raw, loads, address, size, offset, flags, name):
    owners = [row for row in loads if row[3] <= address and address + size <= row[3] + row[6]]
    require(len(owners) == 1 and owners[0][1] == flags
            and offset == owners[0][2] + address - owners[0][3]
            and offset + size <= owners[0][2] + owners[0][5] <= len(raw),
            "TaskLock allocation is not in one complete file-backed segment: " + name)
    return {"address": address, "bytes": size, "file_offset": offset, "segment_flags": flags}


def complete_text(member, source, sections, linked, raw, loads):
    header, original_sections, original_symbols, _ = elf(source)
    table = original_symbols(".symtab")
    text = original_sections[".text"]
    entries = [row for row in table if row["section"] == text["index"] and row["info"] >> 4 == 1]
    require(entries, "TaskLock member text has no global anchor")
    anchor = min(entries, key=lambda row: (row["value"], row["name"]))
    actual_anchor = unique(linked, anchor["name"])
    destination = next(row for row in sections.values() if row["index"] == actual_anchor["section"])
    base = actual_anchor["value"] - anchor["value"]
    require(destination["flags"] == 6, "Final TaskLock text section permissions changed")
    definitions = {}
    for entry in entries:
        actual = unique(linked, entry["name"])
        require(actual["value"] == base + entry["value"] and actual["bytes"] == entry["bytes"]
                and actual["section"] == destination["index"]
                and actual["info"] & 15 == entry["info"] & 15,
                "Final TaskLock definition extent differs: " + entry["name"])
        definitions[entry["name"]] = {"address": actual["value"], "bytes": actual["bytes"]}
    expected, resolutions, occupied = bytearray(text["data"]), [], set()
    by_index = {row["index"]: name for name, row in original_sections.items()}
    for section in original_sections.values():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(section["type"] == 4 and section["entry_bytes"] == 24
                and struct.unpack_from("<I", source, header[6] + section["index"] * 64 + 44)[0] == text["index"],
                "TaskLock relocation section target changed")
        for offset, information, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = information >> 32, information & 0xffffffff
            span = set(range(offset, offset + 4))
            require(kind in (2, 4) and index < len(table) and 0 < offset
                    and offset + 4 <= len(expected) and not span & occupied
                    and expected[offset:offset + 4] == bytes(4)
                    and expected[offset - 1] in (0xe8, 0xe9),
                    "TaskLock gained an unadmitted native relocation")
            occupied.update(span)
            reference = table[index]
            if reference["section"] == text["index"]:
                target = base + reference["value"]
            elif reference["section"]:
                section_name = by_index.get(reference["section"])
                require(section_name == ".wtl_lock_rx", "TaskLock branch target is outside the retained lock image")
                target = sections[section_name]["address"] + reference["value"]
            else:
                require(reference["name"] == "wtl_path_hia" and kind == 4 and addend == -4,
                        "TaskLock gained an external runtime branch")
                target = unique(linked, reference["name"])["value"]
            relative = target + addend - (base + offset)
            require(-(1 << 31) <= relative < 1 << 31, "TaskLock rel32 cannot represent the actual placement")
            struct.pack_into("<i", expected, offset, relative)
            resolutions.append({"offset": offset, "symbol": reference["name"], "kind": kind,
                                "addend": addend, "target": target})
    at = base - destination["address"]
    require(0 <= at and at + len(expected) <= destination["bytes"]
            and destination["data"][at:at + len(expected)] == expected,
            "Complete final TaskLock instructions differ: " + member)
    placement = mapped_span(raw, loads, base, len(expected), destination["offset"] + at, 5, member)
    return {"original_text": identity(text["data"]), "linked_text": identity(bytes(expected)),
            "definitions": definitions, "relocations": resolutions, "placement": placement,
            "all_instruction_bytes_compared": True}


def inspect_consumer(path, directory, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    """Inspect the complete final owner; never rewrite the native directory."""
    directory = Path(directory)
    frozen = frozen_manifest()
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS" and manifest["source_unchanged"]
            and manifest["member_order"] == list(MEMBERS) and manifest["members"] == frozen["members"]
            and manifest["defined_globals"] == list(GLOBALS) and manifest["public"] == list(PUBLIC)
            and manifest["runtime_imports"] == [] and manifest["native_sources"] == frozen["sources"]
            and manifest["original_static_archive_unchanged"]
            and manifest["symbol_renames"] == manifest["section_renames"] == {},
            "TaskLock static manifest is not the complete frozen native construction")
    for name, expected in {
        "owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
        "native/" + MANIFEST_NAME: manifest["original_manifest"],
        "native/result.json": manifest["original_static_result"],
        "native/native/build.json": manifest["original_native_build"],
        "native/native/lock/owner.elf": manifest["lock_image"],
    }.items():
        require(identity(directory / name) == expected, "TaskLock source-bound artifact changed: " + name)
    require(manifest["archive"] == frozen["archive"]
            and (directory / "native" / MANIFEST_NAME).read_bytes() == (BOUNDARY / MANIFEST_NAME).read_bytes()
            and (directory / "owner_sections.ld").read_bytes() == (HERE / "owner_sections.ld").read_bytes(),
            "TaskLock capsule no longer retains the original archive/script binding")
    objects = {name: directory / "objects" / name for name in MEMBERS}
    for name, target in objects.items():
        require(identity(target) == manifest["members"][name]
                and target.read_bytes() == (directory / "recovered" / name).read_bytes()
                == (directory / "native/native" / name).read_bytes(), "TaskLock complete member changed: " + name)
    profile = object_contract(objects)
    require(profile == manifest["native_components"], "TaskLock object profile changed")
    image = (directory / "native/native/lock/owner.elf").read_bytes()
    contract.lock_image(image)
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56 and header[10] > 0,
            "TaskLock consumer must be an ordinary Linux x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56) for index in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6] and row[2] + row[5] <= len(raw) for row in loads)
            and [row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and len([row for row in programs if row[0] == 0x6474e552 and row[6]]) == 1,
            "TaskLock consumer mapping, non-executable stack or RELRO differs")
    require({name for name in sections if name.startswith(".wtl_")} == set(SECTIONS),
            "TaskLock acquired an undeclared native section")
    rx, rw = (sections[name] for name in SECTIONS)
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (16384, 4096, 6, 3)
            and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + rx["bytes"]
            and rx["data"] + rw["data"] == image,
            "Final TaskLock lock/File image or cache-relative layout changed")
    placements = {name: mapped_span(raw, loads, row["address"], row["bytes"], row["offset"], flags, name)
                  for name, row, flags in ((SECTIONS[0], rx, 5), (SECTIONS[1], rw, 6))}
    for name, row in sections.items():
        if name in SECTIONS or not row["bytes"] or not row["flags"] & 2:
            continue
        require(all(row["address"] + row["bytes"] <= owned["address"]
                    or owned["address"] + owned["bytes"] <= row["address"] for owned in (rx, rw)),
                "TaskLock image/cache aliases another allocated section: " + name)
    linked = symbols(".symtab")
    for name in GLOBALS:
        unique(linked, name)
    require({row["name"] for row in linked if row["name"].startswith("trnm_worker_task_lock_")
             and row["section"]} == set(PUBLIC), "TaskLock public surface changed in the final image")
    require(".dynsym" in sections and not any(row["name"] in GLOBALS for row in symbols(".dynsym")),
            "Static TaskLock crossed a dynamic linking boundary")
    native_text = {name: complete_text(name, target.read_bytes(), sections, linked, raw, loads)
                   for name, target in objects.items()}
    ranges = [(row["address"], row["address"] + row["bytes"]) for row in placements.values()]
    ranges += [(row["placement"]["address"], row["placement"]["address"] + row["placement"]["bytes"])
               for row in native_text.values()]
    ordered = sorted(ranges)
    require(all(left[1] <= right[0] for left, right in zip(ordered, ordered[1:])),
            "TaskLock complete code/image/cache ownership overlaps")
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0, "Unknown final dynamic relocation")
        require(not any(any(start <= address < end for start, end in ranges)
                        for address, _, _ in struct.iter_unpack("<QQq", section["data"])),
                "A dynamic relocation changes source-owned TaskLock storage")
    dynamic = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamic if tag == 1]
    runpaths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamic if tag in (15, 29)]
    require(sorted(needed) == sorted(expected_needed) and runpaths == list(expected_runpaths)
            and not any(tag == 22 or tag == 30 and value & 4 for tag, value in dynamic),
            "TaskLock consumer dependencies, search paths or text relocations differ")
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1
                for tag, value in dynamic), "TaskLock consumer lacks eager binding")
    legacy = original.inspect_static_consumer(path, directory / "native/native")
    artifact = identity(raw)
    require(legacy["artifact"] == artifact == identity(path), "Final TaskLock executable changed during inspection")
    return {"schema": SCHEMA, "status": "PASS", "artifact": artifact, "public": list(PUBLIC),
            "defined_globals": list(GLOBALS), "runtime_imports": [], "complete_native_objects": len(MEMBERS),
            "native_text": native_text, "owner_sections": placements, "original_inspection": legacy,
            "exactly_one_task_lock_file_cache": True, "mutable_native_storage_bytes": 4096,
            "task_lock_image_and_cache_do_not_alias_other_sections": True,
            "file_caches": 1, "all_complete_native_texts_compared": True,
            "all_constants_and_initial_state_compared": True, "original_static_archive_unchanged": True,
            "native_task_lock_dso_loaded": False, "static_owner_dynamic_symbols": [],
            "dynamic_needed": needed, "runpaths": runpaths, "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "ordinary_worker_runtime_qualified_by_inspection": False,
            "whole_worker_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    archive, result = build(args.output)
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "archive": str(archive),
                      "objects": result["exact_native_object_count"], "defined_globals": result["defined_globals"]},
                     sort_keys=True))
