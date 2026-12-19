"""Exact static archive and final PIE ownership for complete Ack lookup lookup v2."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess
import time

from hia.platform.worker_journal_ack_lookup_v2 import build as native, contract, inspection
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-journal-ack-lookup-static.v2"
MEMBERS, GLOBALS, PUBLIC = contract.MEMBERS, contract.GLOBALS, contract.PUBLIC
RUNTIME_IMPORTS, SECTIONS = contract.RUNTIME_IMPORTS, contract.SECTIONS
identity, save, require = native.identity, native.save, contract.require
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld")}


def sources():
    names = set(native.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_ack_lookup_static_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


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
            and before == after and watched == actual, "Ack lookup static command failed: " + str(directory))
    return stdout



def partial_link(directory, components):
    directory.mkdir(parents=True, exist_ok=False)
    definitions, imports, count, archives = set(), set(), 0, []
    for role, (archive, manifest) in components.items():
        require(identity(archive) == manifest["archive"]
                and not definitions.intersection(manifest["defined_globals"]), "Native ownership collides: " + role)
        definitions.update(manifest["defined_globals"])
        imports.update(manifest["runtime_imports"])
        count += len(manifest["members"])
        archives.append(archive)
    target = directory / "complete.o"
    command(directory / "command", [TOOLS["ld"], "-r", "--whole-archive", *archives,
                                    "--no-whole-archive", "-o", target], inputs=archives)
    header, _, symbols, _ = elf(target.read_bytes())
    table = symbols(".symtab")
    actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
    unresolved = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    require(header[1] == 1 and header[2] == 62 and actual == Counter({name: 1 for name in definitions})
            and not any(row["info"] >> 4 == 2 for row in table) and unresolved == sorted(imports - definitions),
            "Actual complete lookup composition definition/import roster differs")
    return {"artifact": identity(target), "native_object_count": count, "defined_globals": sorted(definitions),
            "runtime_imports": unresolved, "roles": list(components), "all_namespaces_disjoint": True,
            "resolved_native_dependencies": sorted(imports.intersection(definitions))}



def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep Ack lookup static products outside source")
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
                "Actual complete Ack lookup construction failed")
        (out / "objects").mkdir()
        (out / "recovered").mkdir()
        objects = {}
        for name in MEMBERS:
            source, target = out / "native" / name, out / "objects" / name
            require(identity(source) == construction["members"][name], "Actual Ack lookup member changed")
            shutil.copyfile(source, target)
            objects[name] = target
        profile = native.object_roster(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "crsD", archive, *objects.values()], inputs=objects.values())
        require(command(out / "commands/member-list", [TOOLS["ar"], "t", archive], inputs=(archive,))
                == ("\n".join(MEMBERS) + "\n").encode(), "Complete Ack lookup archive member order differs")
        for name in MEMBERS:
            actual = command(out / "commands" / ("readback-" + name), [TOOLS["ar"], "p", archive, name], inputs=(archive,))
            (out / "recovered" / name).write_bytes(actual)
            require(actual == objects[name].read_bytes(), "Ack lookup archive changed an actual native object")
        command(out / "commands/repeat", [TOOLS["ar"], "crsD", out / "owner-repeated.a", *objects.values()], inputs=objects.values())
        require(archive.read_bytes() == (out / "owner-repeated.a").read_bytes(), "Ack lookup archive is not deterministic")
        shutil.copy2(native.HERE / "owner_sections.ld", out / "owner_sections.ld")
        require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "Ack lookup archive tool changed")
        result.update(status="PASS", sources=before, target="x86_64-unknown-linux-gnu", backend="selfhost",
                      compiler_sha256=contract.failed_reader.COMPILER_SHA256,
                      self_hosted=True, fallback_used=False, archive=identity(archive), member_order=list(MEMBERS),
                      members={name: identity(path) for name, path in objects.items()}, native_components=profile,
                      defined_globals=profile["defined_globals"], public=profile["public"], runtime_imports=profile["runtime_imports"],
                      linker_script=identity(out / "owner_sections.ld"), native_build=identity(out / "native/build.json"),
                      reader_image=identity(out / "native/reader-image.elf"), tools=tools,
                      exact_native_object_count=len(objects), exact_global_count=len(profile["defined_globals"]),
                      file_caches=1, mutable_native_storage_bytes=4096, archive_reproducible=True,
                      actual_native_members_unchanged=True, fresh_private_symbol_namespace=True,
                      same_read_utf8_and_typed_json_owners=True, platform_isa_boundary=True,
                      complete_typed_before_accepted_projection=True, direct_lookup_reads_file_again=True,
                      successful_business_wires_unchanged=True, runtime_host_business_proxy=False,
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



def inspect_consumer(path, native_dir, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    directory = Path(native_dir)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS" and manifest["source_unchanged"]
            and manifest["member_order"] == list(MEMBERS) and set(manifest["members"]) == set(MEMBERS)
            and manifest["public"] == list(PUBLIC), "Ack lookup static manifest is not the complete native owner")
    require(json.loads((directory / "source-before.json").read_bytes())
            == json.loads((directory / "source-after.json").read_bytes()) == manifest["sources"],
            "Lookup construction did not retain one unchanged source domain")
    for name, expected in {"owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
                           "native/build.json": manifest["native_build"],
                           "native/reader-image.elf": manifest["reader_image"]}.items():
        require(identity(directory / name) == expected, "Qualified Ack artifact changed: " + name)
    require((directory / "owner_sections.ld").read_bytes() == (native.HERE / "owner_sections.ld").read_bytes(),
            "Actual Ack lookup linker script differs from its source-owned section contract")
    objects = {name: directory / "objects" / name for name in MEMBERS}
    for name, target in objects.items():
        require(identity(target) == manifest["members"][name]
                and target.read_bytes() == (directory / "recovered" / name).read_bytes()
                == (directory / "native" / name).read_bytes(), "Actual Ack lookup member/readback changed: " + name)
    profile = native.object_roster(objects)
    require(profile == manifest["native_components"] and manifest["defined_globals"] == profile["defined_globals"]
            and manifest["runtime_imports"] == profile["runtime_imports"], "Actual Ack lookup member ownership differs")
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56 and header[10] > 0, "Ack consumer must be an x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    relros = [row for row in programs if row[0] == 0x6474e552 and row[6] > 0 and row[1] == 4]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6] and row[2] + row[5] <= len(raw) for row in loads)
            and [row[1] for row in programs if row[0] == 0x6474e551] == [6] and len(relros) == 1,
            "Ack consumer loads, non-executable stack or RELRO differ")
    image = (directory / "native/reader-image.elf").read_bytes()
    owner_inspection = contract.inspect_linked(raw, image)
    require({name for name in sections if name.startswith(".wjlk2_")} == set(SECTIONS), "Ack has an undeclared native section")
    placements = {name: inspection.mapped(raw, loads, sections[name]["address"], sections[name]["bytes"],
                              sections[name]["offset"], flags, name) for name, flags in zip(SECTIONS, (5, 6), strict=True)}
    for name, section in sections.items():
        if name in SECTIONS or not section["bytes"] or not section["flags"] & 2:
            continue
        require(all(section["address"] + section["bytes"] <= row["address"] or row["address"] + row["bytes"] <= section["address"]
                    for row in placements.values()), "Ack reader/cache overlaps another allocated section")
    linked = symbols(".symtab")
    for name in profile["defined_globals"]:
        inspection.unique(linked, name)
    image_symbol = inspection.unique(linked, "wjlk2_reader_image")
    require(image_symbol["value"] == sections[SECTIONS[0]]["address"]
            and image_symbol["section"] == sections[SECTIONS[0]]["index"], "Lookup image symbol moved")
    require(not any(row["name"] in profile["defined_globals"] for row in symbols(".dynsym")), "Static Ack crossed a dynamic symbol boundary")
    dynamics = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag == 1]
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag in (15, 29)]
    require(sorted(needed) == sorted(expected_needed) and paths == list(expected_runpaths)
            and not any(tag == 22 or tag == 30 and value & 4 for tag, value in dynamics)
            and any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1 for tag, value in dynamics),
            "Ack consumer dependency, runpath, text relocation or eager binding differs")
    texts = {name: inspection.complete_text(name, target.read_bytes(), raw, sections, linked, symbols,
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
            "reader_inspection": owner_inspection, "exactly_one_ack_lookup_file_cache": True,
            "ack_lookup_image_and_cache_do_not_alias_other_sections": True, "file_caches": 1,
            "mutable_native_storage_bytes": 4096, "all_complete_native_texts_compared": True,
            "all_constants_and_initial_state_compared": True, "native_lookup_dso_loaded": False,
            "dynamic_needed": needed, "runpaths": paths, "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "ordinary_worker_runtime_qualified_by_inspection": False}



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    path, manifest = build(parser.parse_args().output)
    print(json.dumps({"status": manifest["status"], "archive": str(path), **identity(path)}))
