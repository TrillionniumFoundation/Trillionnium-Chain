"""Bind eight unchanged Worker owners and two pure persisted-Ack HIA kernels."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import struct

from hia.platform.worker_journal_ingress_snapshot_static_v1 import build as ingress
from hia.platform.worker_private_submission_static_v6 import build as private
from hia.platform.worker_journal_replace_static_v2 import build as replacement
from hia.platform.worker_ingress_flush_update_static_v1 import build as flush
from hia.platform.worker_task_lock_static_v2 import build as task_lock
from hia.platform.worker_journal_ack_append_static_v2 import build as ack
from hia.platform.worker_journal_log_append_static_v2 import build as log
from hia.platform.worker_journal_ack_lookup_static_v2 import build as lookup
from hia.platform.worker_journal_ingress_snapshot_v3.contract import require
from hia.platform.worker_journal_write.contract import elf
from hia.tools.generate_worker_persisted_ack_values_v2 import DONORS, generate
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
class _Persisted:
    sources = staticmethod(lambda: persisted_sources())
    build = staticmethod(lambda output: build_persisted(output))
    inspect_consumer = staticmethod(lambda *args, **kwargs: inspect_persisted_consumer(*args, **kwargs))


persisted = _Persisted()
COMPONENTS = {"private": private, "ingress": ingress, "replace": replacement,
              "flush": flush, "task_lock": task_lock, "ack": ack, "log": log, "ack_lookup": lookup,
              "persisted": persisted}
FLUSH_GLOBALS = ["trnm_worker_ingress_flush_update_hia_v1"]
TASK_LOCK_PUBLIC = ["trnm_worker_task_lock_acquire_v1", "trnm_worker_task_lock_release_v1",
                    "trnm_worker_task_lock_snapshot_v1"]
TASK_LOCK_GLOBALS = TASK_LOCK_PUBLIC + ["wtl_path_hia"]
ACK_PUBLIC = ['trnm_worker_journal_append_ack_borrowed_v2', 'trnm_worker_journal_append_ack_v2', 'trnm_worker_journal_append_diagnostic_context_v2', 'trnm_worker_journal_append_diagnostic_release_v2', 'trnm_worker_journal_append_diagnostic_view_v2', 'trnm_worker_journal_append_v2']
ACK_GLOBALS = ['trnm_worker_journal_append_ack_borrowed_v2', 'trnm_worker_journal_append_ack_v2', 'trnm_worker_journal_append_diagnostic_context_v2', 'trnm_worker_journal_append_diagnostic_release_v2', 'trnm_worker_journal_append_diagnostic_view_v2', 'trnm_worker_journal_append_v2', 'wja2_policy_hia', 'wja2_reader_image', 'wja2_reader_state', 'wjaa2_encode_hia', 'wjaa2_millis_hia', 'wjaa2_now_ms']
ACK_IMPORTS = ['__errno_location', 'clock_gettime']
LOG_PUBLIC = ["trnm_worker_journal_append_log_borrowed_v2",
              "trnm_worker_journal_log_append_event_v2",
              "trnm_worker_journal_log_append_progress_v2"]
LOG_GLOBALS = sorted(LOG_PUBLIC + ["wjla2_encode_hia"])
LOG_IMPORTS = ["trnm_worker_journal_append_v2"]
LOOKUP_MEMBERS = tuple(lookup.MEMBERS)
LOOKUP_GLOBALS = list(lookup.GLOBALS)
LOOKUP_PUBLIC = list(lookup.PUBLIC)
LOOKUP_IMPORTS = list(lookup.RUNTIME_IMPORTS)
PERSISTED_MEMBERS = ("measure.o", "select.o")
PERSISTED_GLOBALS = ["trnm_worker_persisted_ack_measure_hia_v2",
                     "trnm_worker_persisted_ack_select_hia_v2"]
PERSISTED_PUBLIC = list(PERSISTED_GLOBALS)
PERSISTED_IMPORTS = []
PERSISTED_SECTIONS = {"measure": ".wpa2_measure_rx", "select": ".wpa2_select_rx"}
PERSISTED_COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PERSISTED_TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
PERSISTED_SCHEMA = "trnm.worker-persisted-ack-values-static-owner.v2"
NATIVE_OBJECTS = 42 + len(LOOKUP_MEMBERS)
NATIVE_GLOBALS = 97 + len(LOOKUP_GLOBALS)
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-native-composition.v9"
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")
identity, save = ingress.identity, ingress.save


def persisted_identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def persisted_script():
    rows = ["SECTIONS", "{"]
    for section in PERSISTED_SECTIONS.values():
        rows += ["  " + section + " : ALIGN(16)", "  {",
                 "    KEEP(*(" + section + "))", "  }"]
    return ("\n".join(rows + ["}", "INSERT AFTER .text;", ""])).encode()


def persisted_sources():
    require(HIA_ROOT == ROOT / "hia", "Persisted build imported another source domain")
    names = {"hia/" + name for name in DONORS}
    names.update(("hia/toolchain.lock.json", "hia/components.json", "hia/tools/toolchain.py",
                  "hia/tools/generate_worker_persisted_ack_values_v2.py",
                  "hia/platform/worker_journal_write/contract.py",
                  "hia/platform/worker_journal_file/contract.py",
                  "hia/platform/worker_journal_ingress_snapshot_static_v1/build.py"))
    for component in (HERE, ROOT / "hia/platform/worker_persisted_ack_values_v2"):
        names.update(path.relative_to(ROOT).as_posix() for path in component.rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    generated = generate(HIA_ROOT)
    for role in ("normalize", "measure", "select"):
        name = "hia/src/worker_agent/persisted_ack_" + role + "_v2.hepta"
        source = ROOT / name
        require(source.read_bytes() == generated[source.name].encode(),
                "Persisted source differs from its bound generator: " + role)
        names.add(name)
    result = {}
    for name in sorted(names):
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased persisted source: " + name)
        result[name] = identity(path)
    return result


def persisted_command(directory, argv, *, inputs=()):
    watched = {str(Path(path).resolve(strict=True)): identity(path) for path in inputs}
    result = ingress.command(directory, argv)
    require(all(identity(path) == expected for path, expected in watched.items()),
            "Persisted packaging changed an input")
    save(Path(directory) / "inputs.json", watched)
    return result


def compare_persisted_object(before, after, role):
    """Bind ordinary static namespacing without changing any instruction bytes."""
    symbol = PERSISTED_GLOBALS[list(PERSISTED_SECTIONS).index(role)]
    section = PERSISTED_SECTIONS[role]
    h0, s0, symbols0, _ = elf(before)
    h1, s1, symbols1, _ = elf(after)
    renamed = lambda name: section if name == ".text" else name
    require(h0[1] == h1[1] == 1 and h0[2] == h1[2] == 62
            and {renamed(name) for name in s0} == set(s1),
            "Persisted namespacing changed ELF kind or section roster")
    expected = [{**row, "name": symbol if row["name"] == "f0" else row["name"]}
                for row in symbols0(".symtab")]
    require(symbols1(".symtab") == expected,
            "Persisted namespacing changed another symbol, binding, size or offset")
    indexes0 = {row["index"]: renamed(name) for name, row in s0.items()}
    indexes1 = {row["index"]: name for name, row in s1.items()}
    for name, left in s0.items():
        right = s1[renamed(name)]
        require(all(left[key] == right[key] for key in
                    ("type", "flags", "address", "alignment", "entry_bytes")),
                "Persisted namespacing changed section properties: " + name)
        require(indexes0.get(left["link"]) == indexes1.get(right["link"]),
                "Persisted namespacing changed a linked section: " + name)
        info0 = struct.unpack_from("<I", before, h0[6] + left["index"] * 64 + 44)[0]
        info1 = struct.unpack_from("<I", after, h1[6] + right["index"] * 64 + 44)[0]
        require((indexes0.get(info0) == indexes1.get(info1)) if left["type"] in (4, 9)
                else info0 == info1, "Persisted namespacing changed section auxiliary data")
        if name not in (".symtab", ".strtab", ".shstrtab"):
            require(left["data"] == right["data"],
                    "Persisted namespacing changed instruction, constant or relocation bytes")
    return {"original": persisted_identity(before), "artifact": persisted_identity(after),
            "symbol_renames": {"f0": symbol}, "section_renames": {".text": section},
            "all_instruction_constant_relocation_bytes_unchanged": True}


def persisted_object_contract(raw, role):
    symbol = PERSISTED_GLOBALS[list(PERSISTED_SECTIONS).index(role)]
    section = PERSISTED_SECTIONS[role]
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1 and header[2] == 62 and header[5] == 0 and header[10] == 0,
            "Persisted member must be an x86-64 relocatable object")
    rows = symbols(".symtab")
    definitions = Counter(row["name"] for row in rows if row["section"] and row["info"] >> 4 == 1)
    imports = sorted({row["name"] for row in rows if row["name"] and not row["section"]})
    require(definitions == Counter({symbol: 1}) and not imports
            and not any(row["info"] >> 4 == 2 for row in rows),
            "Persisted member global/import roster differs")
    require(not any(row["bytes"] for row in sections.values() if row["type"] in (4, 9)),
            "Persisted member gained relocations")
    allocated = {name: row for name, row in sections.items() if row["bytes"] and row["flags"] & 2}
    require(set(allocated) == {section} and allocated[section]["flags"] == 6,
            "Persisted member gained undeclared code, constants or state")
    code = allocated[section]
    entries = [row for row in rows if row["name"] == symbol]
    require(len(entries) == 1 and entries[0]["section"] == code["index"]
            and 0 <= entries[0]["value"] < code["bytes"],
            "Persisted member entry is outside its complete code")
    return {"defined_globals": [symbol], "public": [symbol], "runtime_imports": [],
            "complete_text": persisted_identity(code["data"]), "entry_offset": entries[0]["value"],
            "allocated_sections": [section], "relocations": 0,
            "mutable_native_storage_bytes": 0, "weak_bindings": False}


def build_persisted(output):
    """Build only the two selected pure kernels with the real pinned compiler."""
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep persisted construction outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = persisted_sources()
    save(out / "source-before.json", before)
    result = {"schema": PERSISTED_SCHEMA, "status": "FAIL", "source_unchanged": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "original_panic_equivalence": False, "semantic_qualification_by_this_build": False,
              "whole_worker_native": False, "production_activation": False}
    tools = {name: identity(ingress.TOOLS[name]) for name in ("ar", "objcopy")}
    try:
        _, pin = pinned_toolchain()
        require(pin["revision"] == PERSISTED_TOOLCHAIN
                and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == PERSISTED_COMPILER,
                "Persisted compiler/toolchain selection differs")
        (out / "native").mkdir()
        (out / "objects").mkdir()
        objects, original_objects, proofs, profiles = {}, {}, {}, {}
        for member, role, symbol in zip(PERSISTED_MEMBERS, PERSISTED_SECTIONS,
                                       PERSISTED_GLOBALS, strict=True):
            source = HIA_ROOT / "src/worker_agent" / ("persisted_ack_" + role + "_v2.hepta")
            original = out / "native" / member
            receipt, core = build_native(source, original, byte_exports=("f0",),
                kind="object", backend="selfhost", compiler=os.environ.get("HIA_NATIVE_COMPILER"),
                compiler_sha256=PERSISTED_COMPILER)
            require(receipt["ok"] and receipt["compiler_sha256"] == PERSISTED_COMPILER
                    and receipt["kind"] == "object" and receipt["exports"] == ["f0"]
                    and receipt["claims"]["self_hosted"] and not receipt["claims"]["fallback_used"]
                    and not receipt["claims"]["python_emitter_used"]
                    and receipt["chain_migration"]["toolchain_revision"] == PERSISTED_TOOLCHAIN
                    and receipt["chain_migration"]["source_sha256"] == identity(source)["sha256"]
                    and receipt["artifact_sha256"] == identity(original)["sha256"],
                    "Persisted object was not emitted by the bound Selfhost compiler")
            save(out / "native" / (role + "-build.json"), receipt)
            save(out / "native" / (role + "-core.json"), core)
            target = out / "objects" / member
            original_raw = original.read_bytes()
            persisted_command(out / "commands" / ("namespace-" + role),
                [ingress.TOOLS["objcopy"], "--redefine-sym", "f0=" + symbol,
                 "--rename-section", ".text=" + PERSISTED_SECTIONS[role], original, target],
                inputs=(original,))
            proofs[member] = compare_persisted_object(original_raw, target.read_bytes(), role)
            profiles[member] = persisted_object_contract(target.read_bytes(), role)
            original_objects[member] = {
                "artifact": identity(original),
                "build": identity(out / "native" / (role + "-build.json")),
                "core": identity(out / "native" / (role + "-core.json")),
            }
            objects[member] = target
        archive = out / "owner.a"
        persisted_command(out / "commands/archive", [ingress.TOOLS["ar"], "rcD", archive,
            *objects.values()], inputs=tuple(objects.values()))
        require(persisted_command(out / "commands/members", [ingress.TOOLS["ar"], "t", archive],
            inputs=(archive,)) == ("\n".join(PERSISTED_MEMBERS) + "\n").encode(),
            "Persisted archive member order differs")
        (out / "recovered").mkdir()
        for member, original in objects.items():
            raw = persisted_command(out / "commands" / ("extract-" + member),
                [ingress.TOOLS["ar"], "p", archive, member], inputs=(archive, original))
            (out / "recovered" / member).write_bytes(raw)
            require(raw == original.read_bytes(), "Persisted archive changed a complete member")
        repeated = out / "owner-repeated.a"
        persisted_command(out / "commands/repeat", [ingress.TOOLS["ar"], "rcD", repeated,
            *objects.values()], inputs=tuple(objects.values()))
        require(repeated.read_bytes() == archive.read_bytes(), "Persisted archive is not deterministic")
        (out / "owner_sections.ld").write_bytes(persisted_script())
        require(all(identity(ingress.TOOLS[name]) == expected for name, expected in tools.items()),
                "Persisted packaging tool changed")
        result.update(status="PASS", sources=before, target="x86_64-unknown-linux-gnu",
            backend="selfhost", self_hosted=True, compiler_sha256=PERSISTED_COMPILER,
            toolchain_commit=PERSISTED_TOOLCHAIN, fallback_used=False,
            archive=identity(archive), members={name: identity(path) for name, path in objects.items()},
            member_order=list(PERSISTED_MEMBERS), defined_globals=list(PERSISTED_GLOBALS),
            public=list(PERSISTED_PUBLIC), runtime_imports=[], native_components=profiles,
            original_objects=original_objects, renamings=proofs,
            linker_script=identity(out / "owner_sections.ld"), tools=tools,
            exact_native_object_count=2, exact_global_count=2, archive_reproducible=True,
            file_caches=0, mutable_native_storage_bytes=0, runtime_host_business_proxy=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = persisted_sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "static-owner.json", result)
        save(out / "build.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"],
            "Persisted static construction was not accepted")
    return out / "owner.a", result


def inspect_persisted_consumer(path, directory, *, expected_needed=RUST_NEEDED, expected_runpaths=()):
    """Compare both complete pure native texts in the same ordinary Worker ELF."""
    directory = Path(directory)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == PERSISTED_SCHEMA and manifest["status"] == "PASS"
            and manifest["source_unchanged"] and manifest["sources"] == persisted_sources()
            and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["backend"] == "selfhost" and manifest["self_hosted"]
            and not manifest["fallback_used"] and manifest["compiler_sha256"] == PERSISTED_COMPILER
            and manifest["toolchain_commit"] == PERSISTED_TOOLCHAIN
            and manifest["member_order"] == list(PERSISTED_MEMBERS)
            and set(manifest["members"]) == set(PERSISTED_MEMBERS)
            and manifest["defined_globals"] == PERSISTED_GLOBALS
            and manifest["public"] == PERSISTED_PUBLIC and manifest["runtime_imports"] == [],
            "Persisted static manifest or exact source roster differs")
    require(identity(directory / "owner.a") == manifest["archive"]
            and identity(directory / "owner_sections.ld") == manifest["linker_script"]
            and (directory / "owner_sections.ld").read_bytes() == persisted_script(),
            "Persisted archive or linker script changed")
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56
            and header[5] + header[10] * 56 <= len(raw),
            "Persisted consumer must be a complete x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56)
                for index in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[2] + row[5] <= len(raw)
                         and row[5] <= row[6] for row in loads),
            "Persisted consumer has invalid load permissions or extents")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and any(row[0] == 0x6474e552 and row[6] for row in programs),
            "Persisted consumer requires a non-executable stack and GNU RELRO")
    require({name for name in sections if name.startswith(".wpa2_")}
            == set(PERSISTED_SECTIONS.values()), "Persisted linked section roster differs")
    table = symbols(".symtab")
    observed, intervals = {}, []
    for member, role, symbol in zip(PERSISTED_MEMBERS, PERSISTED_SECTIONS,
                                   PERSISTED_GLOBALS, strict=True):
        original = (directory / "native" / member).read_bytes()
        placed = (directory / "objects" / member).read_bytes()
        evidence = manifest["original_objects"][member]
        require(persisted_identity(original) == evidence["artifact"]
                and identity(directory / "native" / (role + "-build.json")) == evidence["build"]
                and identity(directory / "native" / (role + "-core.json")) == evidence["core"]
                and persisted_identity(placed) == manifest["members"][member]
                and (directory / "recovered" / member).read_bytes() == placed,
                "Persisted original, archive member or evidence changed: " + role)
        require(compare_persisted_object(original, placed, role) == manifest["renamings"][member],
                "Persisted static namespacing proof changed: " + role)
        profile = persisted_object_contract(placed, role)
        require(profile == manifest["native_components"][member],
                "Persisted complete object profile changed: " + role)
        code = sections[PERSISTED_SECTIONS[role]]
        require(code["flags"] == 6 and persisted_identity(code["data"]) == profile["complete_text"],
                "Persisted final complete instruction bytes differ: " + role)
        owners = [row for row in loads if row[3] <= code["address"]
                  and code["address"] + code["bytes"] <= row[3] + row[6]]
        require(len(owners) == 1 and owners[0][1] == 5
                and code["offset"] == owners[0][2] + code["address"] - owners[0][3]
                and code["offset"] + code["bytes"] <= owners[0][2] + owners[0][5],
                "Persisted complete text is not in one read-execute file segment")
        entries = [row for row in table if row["name"] == symbol]
        require(len(entries) == 1 and entries[0]["section"] == code["index"]
                and entries[0]["info"] >> 4 == 1
                and entries[0]["value"] == code["address"] + profile["entry_offset"],
                "Persisted final entry binding or address differs: " + role)
        globals_ = [row["name"] for row in table if row["section"] == code["index"]
                    and row["info"] >> 4 in (1, 2)]
        require(globals_ == [symbol], "Persisted final section gained a global or weak symbol")
        intervals.append((code["address"], code["address"] + code["bytes"]))
        observed[role] = {"complete_text": profile["complete_text"], "text_address": code["address"],
                          "section": PERSISTED_SECTIONS[role], "symbol": symbol}
    intervals.sort()
    require(all(left[1] <= right[0] for left, right in zip(intervals, intervals[1:])),
            "Persisted native text sections overlap")
    require(".dynsym" in sections
            and not any(row["name"] in PERSISTED_GLOBALS for row in symbols(".dynsym")),
            "Persisted static entries crossed a dynamic linking boundary")
    dynamic = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    strings = sections[".dynstr"]["data"]

    def dynamic_name(offset):
        require(offset < len(strings) and b"\0" in strings[offset:], "Invalid dynamic string extent")
        return strings[offset:strings.index(b"\0", offset)].decode("utf-8")

    needed = [dynamic_name(value) for tag, value in dynamic if tag == 1]
    runpaths = [dynamic_name(value) for tag, value in dynamic if tag in (15, 29)]
    require(sorted(needed) == sorted(expected_needed) and runpaths == list(expected_runpaths),
            "Persisted final platform dependencies or search paths differ")
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1
                for tag, value in dynamic), "Persisted final image lacks eager binding")
    artifact = persisted_identity(raw)
    require(identity(path) == artifact, "Persisted final executable changed during inspection")
    return {"schema": PERSISTED_SCHEMA, "status": "PASS", "artifact": artifact,
            "defined_globals": list(PERSISTED_GLOBALS), "public": list(PERSISTED_PUBLIC),
            "runtime_imports": [], "complete_native_objects": 2, "native_text": observed,
            "all_complete_native_texts_compared": True, "file_caches": 0,
            "mutable_native_storage_bytes": 0, "dynamic_needed": needed, "runpaths": runpaths,
            "rwx": False, "executable_stack": False, "relro": True, "bind_now": True,
            "ordinary_worker_runtime_qualified_by_inspection": False,
            "whole_worker_native": False, "production_activation": False}


def sources():
    names = set().union(*(component.sources() for component in COMPONENTS.values()))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    names.update(path.relative_to(ROOT).as_posix()
                 for path in (ROOT / "hia/platform/worker_journal_ack_records_v1").rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    return {name: identity(ROOT / name) for name in sorted(names)}


def component_record(directory, manifest):
    return {"directory": str(directory),
            **{key: {"path": str(directory / name), **identity(directory / name)}
               for key, name in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                                 ("manifest", "static-owner.json"))},
            **{key: manifest[key] for key in ("defined_globals", "public", "runtime_imports")}}


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep composed construction outside the source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    result = {"schema": SCHEMA, "status": "FAIL", "production_activation": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "whole_worker_native": False, "retirement_accepted": False,
              "original_private_binding_replaced": False, "original_ingress_v3_changed": False,
              "original_replace_v1_changed": False, "original_flush_business_source_changed": False,
              "original_task_lock_business_source_changed": False,
              "original_ack_business_source_changed": False, "original_log_business_source_changed": False,
              "original_ack_lookup_business_source_changed": False}
    try:
        archives, manifests = {}, {}
        for role, component in COMPONENTS.items():
            archives[role], manifests[role] = component.build(out / role)
            require(manifests[role]["status"] == "PASS", "Native owner construction failed: " + role)
        definitions, public, imports = set(), set(), set()
        counts = {role: len(manifest["members"]) for role, manifest in manifests.items()}
        for role, manifest in manifests.items():
            names = manifest["defined_globals"]
            require(names and names == sorted(set(names)) and not definitions.intersection(names),
                    "Native owner globals are incomplete or colliding: " + role)
            definitions.update(names)
            public.update(manifest["public"])
            imports.update(manifest["runtime_imports"])
        require(counts["private"] == 19 and counts["ingress"] == 6 and counts["replace"] > 0
                and counts["flush"] == 1 and counts["task_lock"] == 2 and counts["ack"] == 6
                and counts["log"] == 2 and counts["persisted"] == 2
                and manifests["persisted"]["member_order"] == list(PERSISTED_MEMBERS)
                and set(manifests["persisted"]["members"]) == set(PERSISTED_MEMBERS)
                and manifests["persisted"]["defined_globals"] == PERSISTED_GLOBALS
                and manifests["persisted"]["public"] == PERSISTED_PUBLIC
                and manifests["persisted"]["runtime_imports"] == PERSISTED_IMPORTS
                and counts["ack_lookup"] == len(LOOKUP_MEMBERS)
                and manifests["ack_lookup"]["member_order"] == list(LOOKUP_MEMBERS)
                and set(manifests["ack_lookup"]["members"]) == set(LOOKUP_MEMBERS)
                and manifests["ack_lookup"]["defined_globals"] == LOOKUP_GLOBALS
                and manifests["ack_lookup"]["public"] == LOOKUP_PUBLIC
                and manifests["ack_lookup"]["runtime_imports"] == LOOKUP_IMPORTS
                and sum(counts.values()) == NATIVE_OBJECTS and len(definitions) == NATIVE_GLOBALS
                and len(manifests["private"]["defined_globals"]) == 43
                and len(manifests["ingress"]["defined_globals"]) == 17
                and manifests["flush"]["defined_globals"] == FLUSH_GLOBALS
                and manifests["flush"]["public"] == FLUSH_GLOBALS
                and manifests["flush"]["runtime_imports"] == []
                and manifests["task_lock"]["defined_globals"] == TASK_LOCK_GLOBALS
                and manifests["task_lock"]["public"] == TASK_LOCK_PUBLIC
                and manifests["task_lock"]["runtime_imports"] == []
                and manifests["ack"]["defined_globals"] == ACK_GLOBALS
                and manifests["ack"]["public"] == ACK_PUBLIC
                and manifests["ack"]["runtime_imports"] == ACK_IMPORTS
                and manifests["log"]["defined_globals"] == LOG_GLOBALS
                and manifests["log"]["public"] == LOG_PUBLIC
                and manifests["log"]["runtime_imports"] == LOG_IMPORTS
                and manifests["log"]["shared_ack_archive"] == manifests["ack"]["archive"]
                and manifests["log"]["shared_ack_members"] == manifests["ack"]["members"],
                "The exact nine-role composition roster changed")
        providers = {name: role for role, manifest in manifests.items()
                     for name in manifest["defined_globals"]}
        resolved = {role: {name: providers[name] for name in manifest["runtime_imports"]
                           if name in providers}
                    for role, manifest in manifests.items()
                    if set(manifest["runtime_imports"]) & set(providers)}
        require(resolved == {"log": {"trnm_worker_journal_append_v2": "ack"}},
                "The sole inter-owner dependency must resolve to the shared Ack append image")
        ack_path = private.ACK_BOUNDARY / "ack_append_source.json"
        ack = json.loads(ack_path.read_bytes())
        ack_archive = out / "frozen-ack.a"
        ack_archive.write_bytes(bytes.fromhex((private.ACK_BOUNDARY / "ack_append_selfhost.hex").read_text()))
        require(identity(ack_archive) == ack["archive"] and not definitions.intersection(ack["defined_globals"]),
                "The actual retained Ack identity or namespace changed")
        partial = out / "private-ingress-replace-flush-lock-ack2-log2-lookup2-persisted2-frozen-ack.o"
        ingress.command(out / "commands/partial-link", [ingress.TOOLS["ld"], "-r", "--whole-archive",
            *archives.values(), ack_archive, "--no-whole-archive", "-o", partial])
        header, _, symbols, _ = elf(partial.read_bytes())
        require(header[1] == 1, "Actual nine-role partial link did not produce ET_REL")
        table = symbols(".symtab")
        actual = Counter(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        expected = definitions | set(ack["defined_globals"])
        require(set(actual) == expected and all(count == 1 for count in actual.values())
                and not any(row["info"] >> 4 == 2 for row in table),
                "Complete composed strong-global roster changed in the actual partial link")
        undefined = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        require(undefined == sorted((imports | set(ack["runtime_imports"])) - expected),
                "Actual partial-link host imports differ")
        result.update(status="PASS", source_inputs=before,
            **{role + "_directory": str(out / role) for role in COMPONENTS},
            components={role: component_record(out / role, manifest) for role, manifest in manifests.items()},
            defined_globals=sorted(definitions), public=sorted(public), runtime_imports=sorted(imports - definitions),
            resolved_native_dependencies=resolved,
            native_object_count=sum(counts.values()),
            **{role + "_native_object_count": count for role, count in counts.items()},
            partial_link={"artifact": identity(partial), "defined_globals": sorted(actual),
                          "runtime_imports": undefined,
                          "command": identity(out / "commands/partial-link/command.json")},
            frozen_ack={"archive": identity(ack_archive), "manifest": identity(ack_path),
                        "defined_globals": ack["defined_globals"]},
            exact_native_namespaces_disjoint=True, component_archives_remain_separate=True,
            component_section_plans_remain_separate=True, original_private_archive_unchanged=True,
            final_worker_elf_inspected_by_build=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "composition.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"],
            "Complete current native construction was not accepted")
    return result


def inspect_consumer(path, directory, *, expected_needed=RUST_NEEDED, expected_runpaths=()):
    directory = Path(directory)
    manifest = json.loads((directory / "composition.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
            and manifest["source_unchanged"] and set(manifest["components"]) == set(COMPONENTS)
            and manifest["private_native_object_count"] == 19
            and manifest["ingress_native_object_count"] == 6
            and manifest["replace_native_object_count"] > 0
            and manifest["flush_native_object_count"] == 1
            and manifest["task_lock_native_object_count"] == 2
            and manifest["ack_native_object_count"] == 6
            and manifest["log_native_object_count"] == 2
            and manifest["persisted_native_object_count"] == 2
            and manifest["components"]["persisted"]["defined_globals"] == PERSISTED_GLOBALS
            and manifest["components"]["persisted"]["public"] == PERSISTED_PUBLIC
            and manifest["components"]["persisted"]["runtime_imports"] == PERSISTED_IMPORTS
            and manifest["ack_lookup_native_object_count"] == len(LOOKUP_MEMBERS)
            and manifest["native_object_count"] == 38 + manifest["replace_native_object_count"]
                + manifest["ack_lookup_native_object_count"] == NATIVE_OBJECTS
            and len(manifest["defined_globals"]) == NATIVE_GLOBALS
            and manifest["components"]["ack_lookup"]["defined_globals"] == LOOKUP_GLOBALS
            and manifest["components"]["ack_lookup"]["public"] == LOOKUP_PUBLIC
            and manifest["components"]["ack_lookup"]["runtime_imports"] == LOOKUP_IMPORTS
            and manifest["components"]["flush"]["defined_globals"] == FLUSH_GLOBALS
            and manifest["components"]["task_lock"]["defined_globals"] == TASK_LOCK_GLOBALS
            and manifest["components"]["ack"]["defined_globals"] == ACK_GLOBALS
            and manifest["components"]["log"]["defined_globals"] == LOG_GLOBALS
            and manifest["components"]["log"]["runtime_imports"] == LOG_IMPORTS
            and manifest["resolved_native_dependencies"] == {"log": {"trnm_worker_journal_append_v2": "ack"}},
            "Nine-role native manifest is not an accepted exact construction")
    for role in COMPONENTS:
        part = manifest["components"][role]
        require(part["directory"] == manifest[role + "_directory"] == str(directory / role),
                "A composed native directory changed: " + role)
        for key, name in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                          ("manifest", "static-owner.json")):
            require(part[key]["path"] == str(directory / role / name)
                    and identity(directory / role / name)
                    == {field: part[key][field] for field in ("bytes", "sha256")},
                    "A source-bound native artifact changed: " + role + "/" + name)
    require(identity(directory / "private-ingress-replace-flush-lock-ack2-log2-lookup2-persisted2-frozen-ack.o") == manifest["partial_link"]["artifact"]
            and identity(directory / "commands/partial-link/command.json") == manifest["partial_link"]["command"]
            and identity(directory / "frozen-ack.a") == manifest["frozen_ack"]["archive"],
            "The retained actual nine-role link proof changed")
    before = identity(path)
    observations = {}
    for role, component in COMPONENTS.items():
        observations[role] = component.inspect_consumer(path, directory / role,
            expected_needed=expected_needed, expected_runpaths=expected_runpaths)
        require(identity(path) == before == observations[role]["artifact"],
                "The actual final Worker changed during its complete native inspections")
    require(observations["private"]["exactly_one_private_context_and_cache"]
            and observations["ingress"]["exactly_one_ingress_reader_cache"]
            and observations["task_lock"]["exactly_one_task_lock_file_cache"]
            and observations["task_lock"]["original_static_archive_unchanged"]
            and observations["ack"]["exactly_one_ack_append_file_cache"]
            and observations["ack"]["ack_image_and_cache_do_not_alias_other_sections"]
            and observations["ack"]["all_complete_native_texts_compared"]
            and observations["log"]["direct_shared_native_append_reference_verified"]
            and observations["log"]["exactly_one_shared_ack_append_file_cache"]
            and observations["log"]["no_duplicate_append_image_or_cache"]
            and observations["log"]["file_caches"] == 0
            and observations["log"]["mutable_native_storage_bytes"] == 0
            and observations["log"]["shared_ack_inspection"]["native_text"] == observations["ack"]["native_text"]
            and observations["ack_lookup"]["exactly_one_ack_lookup_file_cache"]
            and observations["ack_lookup"]["ack_lookup_image_and_cache_do_not_alias_other_sections"]
            and observations["ack_lookup"]["all_complete_native_texts_compared"]
            and observations["ack_lookup"]["all_constants_and_initial_state_compared"]
            and observations["ack_lookup"]["complete_native_objects"] == len(LOOKUP_MEMBERS)
            and observations["ack_lookup"]["file_caches"] == 1
            and observations["ack_lookup"]["mutable_native_storage_bytes"] == 4096
            and observations["persisted"]["complete_native_objects"] == 2
            and observations["persisted"]["defined_globals"] == PERSISTED_GLOBALS
            and observations["persisted"]["runtime_imports"] == []
            and observations["persisted"]["mutable_native_storage_bytes"] == 0
            and observations["persisted"]["file_caches"] == 0,
            "An actual native owner cache is not uniquely preserved")
    _, _, symbols, _ = elf(Path(path).read_bytes())
    gates = [row for row in symbols(".symtab")
             if row["name"] == "trnm_worker_journal_append_rust_gate_v2" and row["section"]]
    require(len(gates) == 1 and gates[0]["info"] >> 4 == 1,
            "Actual Worker must retain exactly one strong safe Ack/append cache gate")
    lookup_gates = [row for row in symbols(".symtab")
                    if row["name"] == "trnm_worker_journal_ack_lookup_rust_gate_v2" and row["section"]]
    require(len(lookup_gates) == 1 and lookup_gates[0]["info"] >> 4 == 1
            and lookup_gates[0]["value"] != gates[0]["value"],
            "Actual Worker must retain one separate safe Ack lookup cache gate")
    require(identity(path) == before, "Actual Worker changed during the Rust gate inspection")
    return {"schema": SCHEMA, "status": "PASS", "artifact": before, **observations,
            "defined_globals": manifest["defined_globals"], "public": manifest["public"],
            "native_object_count": manifest["native_object_count"],
            "replace_native_object_count": manifest["replace_native_object_count"],
            "flush_native_object_count": manifest["flush_native_object_count"],
            "task_lock_native_object_count": manifest["task_lock_native_object_count"],
            "ack_native_object_count": manifest["ack_native_object_count"],
            "log_native_object_count": manifest["log_native_object_count"],
            "ack_lookup_native_object_count": manifest["ack_lookup_native_object_count"],
            "persisted_native_object_count": manifest["persisted_native_object_count"],
            "resolved_native_dependencies": manifest["resolved_native_dependencies"],
            "one_actual_safe_ack_log_append_gate": True,
            "one_actual_safe_ack_lookup_gate": True,
            "one_actual_safe_ack_append_gate": True,
            "same_final_executable_inspected": True, "ordinary_worker_runtime_qualified_by_inspection": False,
            "private_dso_loaded": False, "ingress_dso_loaded": False, "replace_dso_loaded": False,
            "flush_dso_loaded": False, "task_lock_dso_loaded": False, "ack_dso_loaded": False, "log_dso_loaded": False,
            "ack_lookup_dso_loaded": False, "persisted_dso_loaded": False,
            "whole_worker_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.output)
    print(json.dumps({key: result[key] for key in ("schema", "status", "native_object_count", "source_unchanged")},
                     sort_keys=True))
