"""Package the original pure ingress update as a one-object ARM static library.

The original encoder is emitted and linked only for qualification. Native code
contains no Python, HIA compiler, or host-language implementation of the update.
"""
from pathlib import Path
import argparse
import copy
import importlib
import json
import os
import platform
import stat
import struct
import subprocess
import sys
import time
import traceback
from . import contract as c
from . import elf_binding as binding

ROOT = c.ROOT
SCHEMA = "trnm.ingress-flush-update.aarch64-static.v1"
MEMBER = "ingress-update-v1.o"
LINK_OPTIONS = ("-z", "defs", "-z", "text", "-z", "noexecstack", "-z", "relro",
                "-z", "now", "-z", "max-page-size=4096", "-z", "separate-code",
                "--build-id=none")
QUALIFICATION_INPUTS = (
    "hia/platform/worker_ingress_flush_update/original.py",
    "hia/platform/worker_ingress_flush_update/qualify.py",
    "hia/platform/worker_ingress_flush_update/large.py",
    "hia/platform/worker_ingress_flush_update/cases.py",
    "hia/platform/worker_ingress_flush_update/rust_reference.rs",
    "hia/platform/worker_ingress_flush_update_static_v1/qualification/client.c",
    "hia/platform/worker_ingress_flush_update_static_v1/fixtures.py",
    "hia/platform/worker_ingress_flush_update_static_v1/qualify.py",
    "hia/tests/native_support.py",
    "hia/tests/test_worker_journal_ingress_encode.py",
    "hia/tests/worker_retry_main_original.py",
)


def sources(compiler):
    result, authoring = c.sources(compiler)
    for name in (*binding.dependencies(), *QUALIFICATION_INPUTS):
        path = ROOT / name
        result[name] = {"identity": c.identity(c.read(path)),
                        "mode": stat.S_IMODE(path.stat().st_mode)}
    return dict(sorted(result.items())), authoring


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)
    c.need(c.read(path) == raw, "Complete persisted original artifact")
    return {"path": str(path), "identity": c.identity(raw)}


def save(path, value):
    return put(path, c.jb(value))


def command(directory, argv):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    executable = Path(argv[0]).resolve(strict=True)
    before = c.identity(c.read(executable))
    started = time.monotonic_ns()
    try:
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=60,
                                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C"})
        code, stdout, stderr, timed_out = result.returncode, result.stdout, result.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    record = {"argv": argv, "cwd": str(ROOT), "returncode": code, "timed_out": timed_out,
              "timeout_seconds": 60, "tool": str(executable), "tool_before": before,
              "tool_after": c.identity(c.read(executable)), "started_monotonic_ns": started,
              "finished_monotonic_ns": time.monotonic_ns(),
              "stdout": put(directory / "stdout.raw", stdout),
              "stderr": put(directory / "stderr.raw", stderr)}
    save(directory / "command.json", record)
    c.need(before == record["tool_after"], "Original packaging tool source interval")
    c.need(code == 0 and not timed_out and not stderr, "Actual packaging command failed")
    return stdout, record


def verify_emission(emission, compiler, output, current_sources, authoring, observed):
    def exact(ref):
        path = Path(ref["path"])
        raw = c.read(path)
        c.need(c.identity(raw) == ref["identity"], "Complete fixed actual emission input")
        observed[str(path)] = (raw, stat.S_IMODE(path.stat().st_mode))
        return raw
    path = Path(emission)
    raw = c.read(path)
    observed[str(path)] = (raw, stat.S_IMODE(path.stat().st_mode))
    manifest = json.loads(raw)
    c.need(manifest["status"] == "ORIGINAL_FLUSH_UPDATE_AND_ENCODER_ARM_OBJECTS_EMITTED"
           and manifest["source_interval_unchanged"]
           and manifest["source_before"] == manifest["source_after"]
           and manifest["production_roles"] == ["update"]
           and manifest["qualification_only_roles"] == ["encoder"]
           and [row["role"] for row in manifest["programs"]] == list(c.OPERATIONS),
           "Both complete original operations and actual source interval")
    c.need(all(current_sources.get(name) == pin for name, pin in manifest["source_before"].items()),
           "Every actual emission source remains physically unchanged")
    c.need(json.loads(exact(manifest["explicit_arm_authoring"])) == authoring,
           "Entire original authoring proof remains unchanged")
    api, admitted = c.admit(compiler)
    c.need(admitted == authoring, "Independent current authoring admission")
    entry = importlib.import_module("hia.platform.worker_decisions_aarch64_v1.borrowed_extents")
    from hepta.hia_agent_assembly import assemble_program
    artifacts, proofs = {}, {}
    for row in manifest["programs"]:
        role = row["role"]
        c.need(row["source"] == c.OPERATIONS[role], "Exact original HIA operation")
        values = {name: exact(row[name]) for name in
                  ("object", "bounded_reference", "receipt", "bounded_receipt", "core",
                   "independent_verification")}
        receipt, reference_receipt, core = (json.loads(values[name]) for name in
                                            ("receipt", "bounded_receipt", "core"))
        composed, inputs = api.compose_source(ROOT / c.OPERATIONS[role]["source"])
        actual_core = assemble_program(composed)
        c.need(actual_core.as_dict() == core
               and actual_core.sha256 == receipt["core_sha256"]
               and actual_core.input_sha256 == receipt["input_sha256"],
               "Complete Core assembled from actual physical original input")
        folder = output / "independent-emission" / role
        folder.mkdir(parents=True)
        again, again_core, bounded = entry.build(api, ROOT / c.OPERATIONS[role]["source"],
            folder / "program.o", folder / "bounded-reference.o", compiler)
        c.need(c.read(folder / "program.o") == values["object"]
               and c.read(folder / "bounded-reference.o") == values["bounded_reference"]
               and again_core == core, "Both complete actual and bounded objects independently re-emitted")
        projected_bounded = copy.deepcopy(bounded)
        projected_bounded["output"] = reference_receipt["output"]
        projected_current = copy.deepcopy(again)
        projected_current["output"] = receipt["output"]
        projected_current["bounded_reference"]["receipt"] = c.identity(c.jb(projected_bounded))
        c.need(projected_bounded == reference_receipt and projected_current == receipt,
               "Entire two receipts equal under only explicit output-path projection")
        verified = entry.verify_emission(values["object"], receipt, core,
            values["bounded_reference"], reference_receipt, api, compiler)
        c.need(verified == json.loads(values["independent_verification"]),
               "Complete independent original entry/Core/nonentry verification")
        for input_path, input_raw in inputs:
            c.need(c.read(input_path) == input_raw, "All original composed HIA inputs unchanged")
        for name, value in values.items():
            put(output / "originals" / role / (name + (".o" if name in
                ("object", "bounded_reference") else ".json")), value)
        proofs[role] = {"object": c.identity(values["object"]), "core": c.identity(values["core"]),
            "complete_core_from_current_physical_source": True,
            "complete_receipts_reproduced": True,
            "only_receipt_path_changes": {"bounded_before": bounded["output"],
                "bounded_after": reference_receipt["output"], "current_before": again["output"],
                "current_after": receipt["output"]},
            "independent_verification": save(folder / "verification.json", verified),
            "actual_receipt": save(folder / "receipt.json", again),
            "bounded_receipt": save(folder / "bounded-receipt.json", bounded)}
        artifacts[role] = values["object"]
    return artifacts, proofs


def namespace_object(raw, renamed):
    h0, sections0, symbols0, relocs0 = binding.elf(raw)
    h1, sections1, symbols1, relocs1 = binding.elf(renamed)
    names = {s["name"]: c.SYMBOL if s["name"] == "f0" else "wifu1_" + s["name"]
             for s in symbols0[".symtab"] if s["bind"] == 1 and s["section"] == ".text"}
    c.need("f0" in names and len(set(names.values())) == len(names),
           "Unique original exports and public update symbol")
    def symkey(s, project):
        name = names.get(s["name"], s["name"]) if project else s["name"]
        bind = 0 if project and s["name"] in names and s["name"] != "f0" else s["bind"]
        return name, bind, s["type"], s["other"], s["section"], s["value"], s["size"]
    c.need(h0[1] == h1[1] == 1 and h0[2] == h1[2] == 183 and set(sections0) == set(sections1)
           and sorted(symkey(s, True) for s in symbols0[".symtab"])
           == sorted(symkey(s, False) for s in symbols1[".symtab"]),
           "Every symbol retains type, position and size under exact namespace/localization")
    def relkey(r, project):
        return r["section"], r["offset"], r["type"], symkey(r["symbol"], project), r["addend"]
    c.need(sorted(relkey(r, True) for r in relocs0) == sorted(relkey(r, False) for r in relocs1),
           "All original semantic relocation records remain exact")
    for name, old in sections0.items():
        new = sections1[name]
        keys = ("type", "addr", "align", "entsize")
        c.need(all(old[k] == new[k] for k in keys), "Unchanged original section properties")
        expected_flags = 64 if name == ".rela.text" and old["flags"] == 0 else old["flags"]
        c.need(new["flags"] == expected_flags,
               "Only GNU objcopy SHF_INFO_LINK on the original relocation section")
        def linked_name(sections, index):
            if index == 0:
                return None
            rows = [s["name"] for s in sections.values() if s["index"] == index]
            c.need(len(rows) == 1, "Unique complete linked section")
            return rows[0]
        c.need(linked_name(sections0, old["link"]) == linked_name(sections1, new["link"]),
               "Exact logical linked section despite metadata reordering")
        if old["type"] == 2:
            for section, table in ((old, symbols0[".symtab"]), (new, symbols1[".symtab"])):
                c.need(section["info"] == sum(s["bind"] == 0 for s in table)
                       and all(s["bind"] == 0 for s in table[:section["info"]])
                       and all(s["bind"] != 0 for s in table[section["info"]:]),
                       "Exact original and localized symbol-table boundary")
        elif old["type"] == 4:
            c.need(linked_name(sections0, old["info"]) == linked_name(sections1, new["info"]),
                   "Exact original relocation target section")
        else:
            c.need(old["info"] == new["info"], "Unchanged non-symbol section info")
        if old["type"] != 3:
            c.need(old["size"] == new["size"], "Complete original non-string section extent")
        if old["type"] not in (2, 3, 4):
            c.need(old["size"] == new["size"] and
                   raw[old["offset"]:old["offset"] + old["size"]]
                   == renamed[new["offset"]:new["offset"] + new["size"]],
                   "Every original instruction and constant remains exact")
    table = symbols1[".symtab"]
    c.need([s["name"] for s in table if s["bind"] == 1 and s["section"] != "UND"] == [c.SYMBOL]
           and not any(s["bind"] == 2 for s in table), "Only the one original public update symbol")
    return {"original": c.identity(raw), "static_member": c.identity(renamed), "renames": names,
            "localized": sorted(n for n in names.values() if n != c.SYMBOL),
            "all_original_text_and_semantic_relocations_unchanged": True}


def inspect_image(raw, object_raw, role, *, fixture):
    header, sections, symbols, _ = binding.elf(raw)
    c.need(header[1] == 3 and (header[4] == 0 if fixture else header[4] != 0)
           and header[9] == 56 and header[10] > 0
           and header[5] + 56 * header[10] <= len(raw),
           "Actual ARM callable fixture or ordinary PIE with complete program headers")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + 56 * i)
                for i in range(header[10])]
    loads = [s for s in segments if s[0] == 1]
    c.need(loads and all(s[1] in (4, 5, 6) and s[5] <= s[6]
                        and s[2] + s[5] <= len(raw) and s[3] + s[6] <= 1 << 64 for s in loads)
           and [s[1] for s in segments if s[0] == 0x6474e551] == [6]
           and len([s for s in segments if s[0] == 0x6474e552 and s[1] == 4]) == 1,
           "No RWX LOAD, non-executable stack and one GNU RELRO")
    dynamic, strings = sections[".dynamic"], sections[".dynstr"]
    table = raw[strings["offset"]:strings["offset"] + strings["size"]]
    def string(at):
        end = table.find(b"\0", at)
        c.need(0 <= at < len(table) and end >= 0, "Complete dynamic string")
        return table[at:end].decode()
    c.need(dynamic["size"] % 16 == 0, "Complete ordinary dynamic table")
    entries = list(struct.iter_unpack("<QQ", raw[dynamic["offset"]:dynamic["offset"] + dynamic["size"]]))
    needed = [string(v) for t, v in entries if t == 1]
    c.need(needed == ["libc.so.6"] and not any(t in (15, 22, 29) for t, _ in entries)
           and any(t == 30 and v & 8 for t, v in entries)
           and any(t == 0x6ffffffb and v & 1 for t, v in entries),
           "Only original libc, no runtime search path/text relocation, eager linking")
    exported = [s["name"] for s in symbols[".dynsym"]
                if s["name"] and s["section"] != "UND" and s["bind"] in (1, 2)]
    c.need(exported == ["f0"] if fixture else c.SYMBOL not in exported,
           "Only test f0 is dynamic; production update remains statically bound")
    text = binding.bind(object_raw, raw, role)
    return {"artifact": c.identity(raw), "original_object": c.identity(object_raw),
            "complete_text_and_relocations": text, "needed": needed,
            "dynamic_exports": exported, "fixture_only": fixture,
            "rwx": False, "executable_stack": False, "relro": True, "bind_now": True}


def build(output, *, emission, compiler):
    output, compiler = Path(output).absolute(), Path(compiler).resolve(strict=True)
    c.need(platform.system() == "Linux" and platform.machine() == "aarch64",
           "Actual native Linux AArch64 packaging")
    c.need(not output.exists() and not output.is_symlink()
           and output.parent.resolve() == output.parent and not output.is_relative_to(ROOT),
           "Fresh canonical external package directory")
    output.mkdir(mode=0o700)
    result = {"schema": SCHEMA, "status": "FAIL", "commands": [],
              "product_semantics_qualified_by_this_build": False, "whole_worker_qualified": False,
              "ordinary_worker_selected": False, "compiler_self_hosted": False}
    before, observed, original_path = None, {}, list(sys.path)
    try:
        sys.path.insert(0, str(compiler))
        sys.path.insert(0, str(ROOT / "hia/tools"))
        before, authoring = sources(compiler)
        save(output / "source-before.json", before)
        artifacts, proofs = verify_emission(emission, compiler, output, before, authoring, observed)
        original = output / "originals/update/object.o"
        _, _, symbols, _ = binding.elf(artifacts["update"])
        renames = {s["name"]: c.SYMBOL if s["name"] == "f0" else "wifu1_" + s["name"]
                   for s in symbols[".symtab"] if s["bind"] == 1 and s["section"] == ".text"}
        rename_file = put(output / "symbol-renames.txt",
                          "".join(name + " " + value + "\n" for name, value in sorted(renames.items())).encode())
        renamed, member = output / "renamed.o", output / MEMBER
        argv = ["/usr/bin/objcopy", "--redefine-syms=" + rename_file["path"], original, renamed]
        _, record = command(output / "commands/rename", argv)
        result["commands"].append(record)
        locals_file = put(output / "local-symbols.txt",
                          "".join(name + "\n" for name in sorted(renames.values()) if name != c.SYMBOL).encode())
        _, record = command(output / "commands/localize",
                            ["/usr/bin/objcopy", "--localize-symbols=" + locals_file["path"], renamed, member])
        result["commands"].append(record)
        renaming = namespace_object(artifacts["update"], c.read(member))
        archive, repeated = output / "ingress-update.a", output / "ingress-update-repeat.a"
        for label, target in (("archive", archive), ("archive-repeat", repeated)):
            _, record = command(output / "commands" / label, ["/usr/bin/ar", "rcD", target, member])
            result["commands"].append(record)
        c.need(c.read(archive) == c.read(repeated), "Deterministic whole original static archive")
        roster, record = command(output / "commands/archive-roster", ["/usr/bin/ar", "t", archive])
        result["commands"].append(record)
        c.need(roster == (MEMBER + "\n").encode(), "Exact single production object")
        extracted, record = command(output / "commands/archive-extract", ["/usr/bin/ar", "p", archive, MEMBER])
        result["commands"].append(record)
        c.need(extracted == c.read(member), "Complete archive member equals actual renamed original")
        put(output / "extracted.o", extracted)
        version = put(output / "qualification-exports.map", b"{ global: f0; local: *; };\n")
        images = {}
        for role in c.OPERATIONS:
            target = output / (role + ".so")
            _, record = command(output / "commands" / ("link-qualification-" + role),
                ["/usr/bin/ld", "-shared", *LINK_OPTIONS, "--version-script=" + version["path"],
                 "-o", target, output / "originals" / role / "object.o", "-lc"])
            result["commands"].append(record)
            image = c.read(target)
            images[role] = {"path": str(target), "identity": c.identity(image),
                           "inspection": inspect_image(image, artifacts[role], "f0", fixture=True)}
        c.need(len(result["commands"]) == 8, "All eight actual packaging commands")
        result.update(status="PASS", sources=before, compiler=str(compiler), emission={
            "path": str(emission), "identity": c.identity(c.read(emission))}, authoring=authoring,
            archive={"path": str(archive), "identity": c.identity(c.read(archive))},
            member={"path": str(member), "identity": c.identity(c.read(member))},
            member_order=[MEMBER], public=[c.SYMBOL], renaming=renaming,
            complete_original_emission_proofs=proofs, qualification_images=images,
            production_roles=["update"], qualification_only_roles=["encoder"],
            original_input_source_extension_explicit=True, archive_reproducible=True,
            original_core_and_nonentry_reverified=True, runtime_host_business_proxy=False)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        try:
            errors = [name for name, (raw, mode) in observed.items()
                      if c.read(name) != raw or stat.S_IMODE(Path(name).stat().st_mode) != mode]
            if before is not None:
                after, authoring_after = sources(compiler)
                result["source_after"] = after
                if before != after or authoring_after != authoring:
                    errors.append("complete-source-and-authoring-interval")
            result["final_guard_errors"] = errors
            result["source_unchanged"] = before is not None and not errors
            if errors:
                result["status"] = "FAIL"
        except BaseException as error:
            result.update(status="FAIL", final_guard_error=repr(error),
                          final_guard_traceback=traceback.format_exc())
        sys.path[:] = original_path
        save(output / "build.json", result)
    c.need(result["status"] == "PASS", "Static package failed; complete failure retained in build.json")
    return result


def inspect_consumer(path, directory, *, compiler):
    directory, path = Path(directory), Path(path)
    manifest_raw = c.read(directory / "build.json")
    manifest = json.loads(manifest_raw)
    current, authoring = sources(compiler)
    c.need(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
           and manifest["source_unchanged"] and manifest["final_guard_errors"] == []
           and manifest["sources"] == manifest["source_after"] == current
           and manifest["authoring"] == authoring and manifest["member_order"] == [MEMBER]
           and manifest["public"] == [c.SYMBOL] and manifest["production_roles"] == ["update"]
           and manifest["qualification_only_roles"] == ["encoder"], "Complete current static package manifest")
    raw, member = c.read(path), c.read(manifest["member"]["path"])
    archive = c.read(manifest["archive"]["path"])
    c.need(c.identity(member) == manifest["member"]["identity"]
           and c.identity(archive) == manifest["archive"]["identity"], "Exact original static artifacts")
    result = inspect_image(raw, member, c.SYMBOL, fixture=False)
    c.need(c.read(path) == raw and c.read(manifest["member"]["path"]) == member
           and c.read(manifest["archive"]["path"]) == archive
           and c.read(directory / "build.json") == manifest_raw
           and sources(compiler) == (current, authoring), "Consumer/package/full source interval unchanged")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--emission", required=True, type=Path)
    parser.add_argument("--compiler", required=True, type=Path)
    args = parser.parse_args()
    result = build(args.output, emission=args.emission, compiler=args.compiler)
    print(json.dumps({"status": result["status"], "result_path": str(args.output / "build.json")}))


if __name__ == "__main__":
    main()
