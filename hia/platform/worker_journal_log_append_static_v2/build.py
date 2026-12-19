"""Thin Log packaging and exact final-ELF admission with one shared Ack owner."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct

from hia.platform.worker_journal_log_append_v2 import build as native, contract
from hia.platform.worker_journal_ack_append_static_v2 import build as shared
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-journal-log-append-static.v2"
MEMBERS, PUBLIC = native.MEMBERS, contract.PUBLIC
identity, save, require = native.identity, native.save, contract.require
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld")}


def sources():
    names = set(native.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_log_append_static_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def command(directory, argv, *, inputs=(), timeout=180, cwd=ROOT):
    before = sources()
    output = shared.command(directory, argv, inputs=inputs, timeout=timeout, cwd=cwd)
    after = sources()
    save(Path(directory) / "log-source-interval.json", {"before": before, "after": after, "unchanged": before == after})
    require(before == after, "Log static command changed its complete source domain")
    return output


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
            "Actual complete Log composition definition/import roster differs")
    return {"artifact": identity(target), "native_object_count": count, "defined_globals": sorted(definitions),
            "runtime_imports": unresolved, "roles": list(components), "all_namespaces_disjoint": True,
            "shared_append_native_reference_resolved": contract.REQUIRED_NATIVE_IMPORTS[0] not in unresolved}


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep Log static output outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": SCHEMA, "status": "FAIL", "ordinary_worker_selected": False,
              "whole_worker_native": False, "semantic_qualification_by_this_build": False,
              "production_activation": False, "retirement_accepted": False}
    try:
        _, construction = native.build(out / "native")
        require(construction["status"] == "PASS" and construction["source_unchanged"], "Complete Log native construction failed")
        (out / "objects").mkdir()
        (out / "recovered").mkdir()
        objects = {}
        for name in MEMBERS:
            source, target = out / "native" / name, out / "objects" / name
            require(identity(source) == construction["members"][name], "Actual Log member changed")
            shutil.copyfile(source, target)
            objects[name] = target
        profile = native.object_roster(objects)
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "crsD", archive, *objects.values()], inputs=objects.values())
        require(command(out / "commands/member-list", [TOOLS["ar"], "t", archive], inputs=(archive,))
                == ("\n".join(MEMBERS) + "\n").encode(), "Log archive member order differs")
        for name in MEMBERS:
            raw = command(out / "commands" / ("readback-" + name), [TOOLS["ar"], "p", archive, name], inputs=(archive,))
            (out / "recovered" / name).write_bytes(raw)
            require(raw == objects[name].read_bytes(), "Log archive changed actual object bytes")
        command(out / "commands/repeat", [TOOLS["ar"], "crsD", out / "owner-repeated.a", *objects.values()], inputs=objects.values())
        require(archive.read_bytes() == (out / "owner-repeated.a").read_bytes(), "Log static archive is not reproducible")
        shutil.copyfile(HERE / "owner_sections.ld", out / "owner_sections.ld")
        ack_dir = out / "native/shared-ack"
        ack = json.loads((ack_dir / "static-owner.json").read_bytes())
        own = {**profile, "archive": identity(archive), "members": {name: identity(path) for name, path in objects.items()}}
        composed = partial_link(out / "shared-owner-link", {"log": (archive, own), "ack": (ack_dir / "owner.a", ack)})
        legacy = partial_link(out / "retained-ack-link", {"log": (archive, own), "ack": (ack_dir / "owner.a", ack),
            "frozen_ack": (ack_dir / "frozen-ack.a", shared.frozen_ack())})
        require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "Log archive tool changed")
        result.update(status="PASS", sources=before, target="x86_64-unknown-linux-gnu", backend="selfhost",
                      compiler_sha256=contract.append.failed_reader.COMPILER_SHA256,
                      self_hosted=True, fallback_used=False, archive=identity(archive), member_order=list(MEMBERS),
                      members=own["members"], native_components=profile, defined_globals=profile["defined_globals"],
                      public=profile["public"], runtime_imports=profile["runtime_imports"],
                      required_native_imports=profile["required_native_imports"],
                      linker_script=identity(out / "owner_sections.ld"), native_build=identity(out / "native/build.json"), tools=tools,
                      shared_ack_directory="native/shared-ack", shared_ack_manifest=identity(ack_dir / "static-owner.json"),
                      shared_ack_archive=ack["archive"], shared_ack_members=ack["members"], shared_ack_globals=ack["defined_globals"],
                      shared_owner_partial_link=composed, frozen_ack_partial_link=legacy,
                      exact_native_object_count=len(objects), exact_global_count=len(profile["defined_globals"]),
                      file_caches=0, mutable_native_storage_bytes=0, required_shared_file_caches=1,
                      archive_reproducible=True, actual_native_members_unchanged=True,
                      no_duplicate_append_image_or_cache=True, no_log_clock_operation=True,
                      same_locked_read_diagnostic_owner=True, platform_isa_boundary=True,
                      genuine_hia_serialization=True, genuine_hia_journal_admission=True,
                      runtime_host_business_proxy=False, allocator_panic_unwind_equivalence=False)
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
    require(result["status"] == "PASS" and result["source_unchanged"], "Log source-bound static construction failed")
    return out / "owner.a", result


def inspect_consumer(path, native_dir, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    directory = Path(native_dir)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS" and manifest["source_unchanged"]
            and manifest["member_order"] == list(MEMBERS) and set(manifest["members"]) == set(MEMBERS)
            and manifest["public"] == list(PUBLIC), "Log static manifest is not the complete thin extension")
    for name, expected in {"owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
                           "native/build.json": manifest["native_build"],
                           "native/shared-ack/static-owner.json": manifest["shared_ack_manifest"]}.items():
        require(identity(directory / name) == expected, "Qualified Log artifact changed: " + name)
    require((directory / "owner_sections.ld").read_bytes() == (HERE / "owner_sections.ld").read_bytes(),
            "Log empty linker fragment differs from actual source")
    objects = {name: directory / "objects" / name for name in MEMBERS}
    for name, path_ in objects.items():
        require(identity(path_) == manifest["members"][name] and path_.read_bytes()
                == (directory / "recovered" / name).read_bytes() == (directory / "native" / name).read_bytes(),
                "Actual Log native member/readback changed: " + name)
    profile = native.object_roster(objects)
    require(profile == manifest["native_components"] and profile["defined_globals"] == manifest["defined_globals"]
            and profile["runtime_imports"] == manifest["runtime_imports"]
            and profile["required_native_imports"] == manifest["required_native_imports"], "Log member ownership changed")
    ack_dir = directory / "native/shared-ack"
    ack = json.loads((ack_dir / "static-owner.json").read_bytes())
    require(ack["archive"] == manifest["shared_ack_archive"] and ack["members"] == manifest["shared_ack_members"]
            and ack["defined_globals"] == manifest["shared_ack_globals"], "Log required shared owner identity differs")
    ack_inspection = shared.inspect_consumer(path, ack_dir, expected_needed=expected_needed, expected_runpaths=expected_runpaths)
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56 and header[10] > 0, "Log consumer must be an x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56) for index in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    relros = [row for row in programs if row[0] == 0x6474e552 and row[6] and row[1] == 4]
    require(len(relros) == 1 and not any(name.startswith(".wjla2_") for name in sections),
            "Final Log gained extra owned storage or lost RELRO")
    linked = symbols(".symtab")
    globals_ = sorted(set(profile["defined_globals"]) | set(ack["defined_globals"]))
    require(not set(profile["defined_globals"]).intersection(ack["defined_globals"]), "Log and Ack definitions collide")
    for name in globals_:
        shared.unique(linked, name)
    require(not any(row["name"] in profile["defined_globals"] for row in symbols(".dynsym")),
            "Static Log crossed a dynamic symbol boundary")
    texts = {name: shared.complete_text(name, path_.read_bytes(), raw, sections, linked, symbols,
                                       globals_, (), loads, relros[0]) for name, path_ in objects.items()}
    ranges = [(row["placement"]["address"], row["placement"]["address"] + row["placement"]["bytes"])
              for row in [*texts.values(), *ack_inspection["native_text"].values()]]
    ranges += [(row["address"], row["address"] + row["bytes"]) for row in ack_inspection["owner_sections"].values()]
    ordered = sorted(ranges)
    require(all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:])), "Log and complete shared Ack native ownership overlap")
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0, "Unrecognized final dynamic relocation")
        require(not any(any(start <= address < end for start, end in ranges)
                        for address, _, _ in struct.iter_unpack("<QQq", section["data"])),
                "Dynamic relocation changes Log/shared native storage")
    artifact = {"bytes": len(raw), "sha256": contract.digest(raw)}
    require(identity(path) == artifact == ack_inspection["artifact"], "Log and Ack inspected different final executables")
    return {"schema": SCHEMA, "status": "PASS", "artifact": artifact, "public": list(PUBLIC),
            "defined_globals": profile["defined_globals"], "runtime_imports": profile["runtime_imports"],
            "required_native_imports": profile["required_native_imports"], "complete_native_objects": len(objects),
            "native_text": texts, "owner_sections": {}, "shared_ack_inspection": ack_inspection,
            "all_complete_native_texts_compared": True, "all_constants_and_initial_state_compared": True,
            "direct_shared_native_append_reference_verified": True, "exactly_one_shared_ack_append_file_cache": True,
            "no_duplicate_append_image_or_cache": True, "file_caches": 0, "mutable_native_storage_bytes": 0,
            "shared_file_caches": 1, "shared_mutable_native_storage_bytes": 4096,
            "dynamic_needed": ack_inspection["dynamic_needed"], "runpaths": ack_inspection["runpaths"],
            "rwx": False, "executable_stack": False, "relro": True, "bind_now": True,
            "ordinary_worker_runtime_qualified_by_inspection": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, manifest = build(args.output)
    print(json.dumps({"status": manifest["status"], "archive": str(path), **identity(path)}))
