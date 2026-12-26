"""Package the six actual AArch64 Ingress Snapshot objects for static consumers.

The original builder authenticates the HIA owner and five business operations.
Only five internal names and two reader section names change. Every instruction,
symbol and relocation is checked before a deterministic archive is constructed.
"""
from pathlib import Path
from collections import Counter
import argparse
import json
import os
import platform
import stat
import struct
import subprocess
import time
import traceback

from hia.platform.worker_journal_ingress_snapshot_aarch64_v1 import contract as c
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1 import build as original
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1.elf_binding import elf
from .elf_binding import bind_object, plt_entries

HERE = Path(__file__).resolve().parent
ROOT = c.ROOT
SCHEMA = "trnm.worker-ingress-snapshot.aarch64-static.v1"
PUBLIC = tuple(c.PUBLIC_SYMBOLS)
RENAMES = {"wjt_" + name: "wis3_" + name
           for name in ("plan", "ack", "ingress", "digest", "capture")}
SECTION_RENAMES = {".wjt_read_rx": ".wis3_read_rx", ".wjt_read_rw": ".wis3_read_rw"}
MEMBERS = (("snapshot-v3.o", "owner.o"),) + tuple(
    ("wis3-" + name + ".o", "wjt_" + name + ".o")
    for name in ("plan", "ack", "ingress", "digest", "capture"))
GLOBALS = tuple(sorted((*PUBLIC, *RENAMES.values())))
IMPORTS = ("abort", "memcpy", "memset")


def identity(path):
    return c.identity(c.read(path))


def sources():
    result = c.sources()
    names = {p.relative_to(ROOT).as_posix() for p in HERE.rglob("*") if p.is_file()}
    names.update("hia/platform/worker_journal_ingress_snapshot_v3/" + name for name in
                 ("caller.c", "rust_boundary.rs", "rust_regression_tests.rs",
                  "rust_utf8_tests.rs", "utf8_error.rs", "qualify.py"))
    names.update("hia/platform/worker_journal_ingress_snapshot_static_v1/" + name
                 for name in ("build.py", "qualify.py", "owner_sections.ld"))
    for name in sorted(names):
        path = ROOT / name
        result[name] = {"identity": identity(path), "mode": stat.S_IMODE(path.stat().st_mode)}
    return dict(sorted(result.items()))


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)
    c.need(c.read(path) == raw, "Complete persisted static package")
    return {"path": str(path), "identity": c.identity(raw)}


def save(path, value):
    return put(path, c.jb(value))


def command(directory, argv):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    executable = Path(argv[0]).resolve(strict=True)
    before = identity(executable)
    started = time.monotonic_ns()
    try:
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=60,
                                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C"})
        code, stdout, stderr, timed_out = result.returncode, result.stdout, result.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    record = {"argv": argv, "cwd": str(ROOT), "returncode": code, "timed_out": timed_out,
              "timeout_seconds": 60, "tool": str(executable), "tool_before": before,
              "tool_after": identity(executable), "started_monotonic_ns": started,
              "finished_monotonic_ns": time.monotonic_ns(),
              "stdout": put(directory / "stdout.raw", stdout),
              "stderr": put(directory / "stderr.raw", stderr)}
    save(directory / "command.json", record)
    c.need(before == record["tool_after"], "Original static packaging tool changed")
    c.need(code == 0 and not timed_out and not stderr, "Original static packaging command failed")
    return stdout, record


def compare_renamed_object(before, after):
    h0, sections0, symbols0, relocs0 = elf(before)
    h1, sections1, symbols1, relocs1 = elf(after)
    c.need(h0[1] == h1[1] == 1 and h0[2] == h1[2] == 183
           and all(h0[i] == h1[i] for i in (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13))
           and {SECTION_RENAMES.get(n, n) for n in sections0} == set(sections1),
           "Only symbol and section names may change")
    def symbol_key(s, rename):
        name = RENAMES.get(s["name"], s["name"]) if rename else s["name"]
        if rename and s["type"] == 3:
            name = SECTION_RENAMES.get(name, name)
        section = SECTION_RENAMES.get(s["section"], s["section"]) if rename else s["section"]
        return (name, s["bind"], s["type"], s["other"], section, s["value"], s["size"], s["index"])
    c.need([symbol_key(s, True) for s in symbols0[".symtab"]]
           == [symbol_key(s, False) for s in symbols1[".symtab"]],
           "Complete original symbol order, bindings, offsets and sizes")
    def relocation_key(r, rename):
        section = SECTION_RENAMES.get(r["section"], r["section"]) if rename else r["section"]
        return (section, r["offset"], r["type"], symbol_key(r["symbol"], rename), r["addend"])
    c.need([relocation_key(r, True) for r in relocs0]
           == [relocation_key(r, False) for r in relocs1],
           "Complete original relocation records")
    for name, old in sections0.items():
        new = sections1[SECTION_RENAMES.get(name, name)]
        c.need(all(old[k] == new[k] for k in
                   ("index", "type", "flags", "addr", "link", "info", "align", "entsize")),
               "Original section properties and linked identities")
        if name not in (".symtab", ".strtab", ".shstrtab"):
            c.need(old["size"] == new["size"]
                   and before[old["offset"]:old["offset"] + old["size"]]
                   == after[new["offset"]:new["offset"] + new["size"]],
                   "All original instructions, constants and relocation bytes")
    return {"original": c.identity(before), "renamed": c.identity(after),
            "symbol_renames": RENAMES, "section_renames": SECTION_RENAMES,
            "all_instruction_constant_relocation_bytes_unchanged": True}


def object_contract(objects):
    definitions, undefined, members = Counter(), set(), {}
    for name, path in objects.items():
        header, _, symbols, _ = elf(c.read(path))
        table = symbols[".symtab"]
        c.need(header[1] == 1 and not any(s["bind"] == 2 for s in table),
               "Exact AArch64 relocatable member with no weak aliases")
        defined = sorted(s["name"] for s in table if s["bind"] == 1 and s["section"] != "UND")
        imported = sorted({s["name"] for s in table if s["name"] and s["section"] == "UND"})
        definitions.update(defined)
        undefined.update(imported)
        members[name] = {"identity": identity(path), "defined_globals": defined, "undefined": imported}
    c.need(tuple(sorted(definitions)) == GLOBALS and all(n == 1 for n in definitions.values())
           and tuple(sorted(undefined - definitions.keys())) == IMPORTS
           and not (set(definitions) | undefined) & set(RENAMES),
           "All seventeen unique globals and three original platform imports")
    return {"members": members, "defined_globals": list(GLOBALS), "runtime_imports": list(IMPORTS),
            "public": list(PUBLIC), "weak_bindings": False}


def build(output, *, owner_image, reader_image, operation_manifest):
    output = Path(output).absolute()
    c.need(platform.system() == "Linux" and platform.machine() == "aarch64",
           "Native Linux AArch64 required")
    c.need(not output.exists() and not output.is_symlink() and output.parent.resolve() == output.parent
           and not output.is_relative_to(ROOT), "Fresh external static output")
    output.mkdir(mode=0o700)
    before = sources()
    save(output / "source-before.json", before)
    result = {"schema": SCHEMA, "status": "FAIL", "commands": [],
              "semantic_qualification_by_this_build": False, "ordinary_worker_selected": False,
              "whole_worker_qualified": False, "self_hosted_compiler": False,
              "actual_hia_constructor_execution_by_this_build": False}
    observed = {}
    try:
        for path in (owner_image, reader_image, operation_manifest):
            observed[str(Path(path))] = (c.read(path), stat.S_IMODE(Path(path).stat().st_mode))
        dependency = original.link(output / "native", owner_image, reader_image, operation_manifest)
        c.need(dependency["status"] == "EXACT_HIA_OWNER_AND_FIVE_ORIGINAL_OPERATIONS_LINKED"
               and dependency["final_guard_errors"] == [], "Original complete native source and link gate")
        result["original_native_build"] = {"path": str(output / "native/result.json"),
                                           "identity": identity(output / "native/result.json")}
        objects, renamings = {}, {}
        for member, original_name in MEMBERS:
            src, target = output / "native" / original_name, output / "objects" / member
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = c.read(src)
            _, sections, symbols, _ = elf(raw)
            names = {s["name"] for s in symbols[".symtab"]}
            argv = ["/usr/bin/objcopy"]
            for old, new in RENAMES.items():
                if old in names:
                    c.need(new not in names, "Unambiguous original symbol rename")
                    argv += ["--redefine-sym", old + "=" + new]
            for old, new in SECTION_RENAMES.items():
                if old in sections:
                    c.need(new not in sections, "Unambiguous original section rename")
                    argv += ["--rename-section", old + "=" + new]
            _, record = command(output / "commands" / ("namespace-" + member), [*argv, src, target])
            result["commands"].append(record)
            renamings[member] = compare_renamed_object(raw, c.read(target))
            objects[member] = target
        profile = object_contract(objects)
        archive = output / "owner.a"
        _, record = command(output / "commands/archive", ["/usr/bin/ar", "rcD", archive, *objects.values()])
        result["commands"].append(record)
        roster, record = command(output / "commands/archive-roster", ["/usr/bin/ar", "t", archive])
        result["commands"].append(record)
        c.need(roster == ("\n".join(objects) + "\n").encode(), "Exact ordered six archive members")
        for member, path in objects.items():
            raw, record = command(output / "commands" / ("extract-" + member),
                                  ["/usr/bin/ar", "p", archive, member])
            result["commands"].append(record)
            put(output / "recovered" / member, raw)
            c.need(raw == c.read(path), "Every extracted archive member is byte-identical")
        repeated = output / "owner-repeated.a"
        _, record = command(output / "commands/archive-repeat",
                            ["/usr/bin/ar", "rcD", repeated, *objects.values()])
        result["commands"].append(record)
        c.need(c.read(archive) == c.read(repeated), "Deterministic complete static archive")
        put(output / "owner_sections.ld", c.read(HERE / "owner_sections.ld"))
        c.need(len(result["commands"]) == 15, "All fifteen original packaging commands")
        result.update(status="PASS", target="aarch64-unknown-linux-gnu", sources=before,
                      archive=identity(archive), member_order=list(objects),
                      members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=list(GLOBALS), public=list(PUBLIC),
                      runtime_imports=list(IMPORTS), symbol_renames=RENAMES,
                      section_renames=SECTION_RENAMES, renamings=renamings,
                      reader_image=identity(output / "native/reader-image.elf"),
                      linker_script=identity(output / "owner_sections.ld"),
                      original_dynamic_artifact=dependency["library"],
                      archive_reproducible=True, exact_native_object_count=6,
                      genuine_hia_component_count=5, embedded_genuine_hia_validator_retained=True,
                      original_hia_constructor_artifacts_reused=True,
                      original_core_and_actual_slice_receipts_reverified=True,
                      runtime_host_business_proxy=False)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        errors = [p for p, (raw, mode) in observed.items()
                  if c.read(p) != raw or stat.S_IMODE(Path(p).stat().st_mode) != mode]
        after = sources()
        if after != before:
            errors.append("complete-static-source-interval")
        result.update(source_after=after, source_unchanged=not errors, final_guard_errors=errors)
        if errors:
            result["status"] = "FAIL"
        save(output / "static-owner.json", result)
        save(output / "build.json", result)
    c.need(result["status"] == "PASS", "Static package failed; complete original failure is retained")
    return archive, result


def inspect_consumer(path, directory, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    path, directory = Path(path), Path(directory)
    manifest = json.loads(c.read(directory / "static-owner.json"))
    c.need(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
           and manifest["source_unchanged"] and manifest["final_guard_errors"] == []
           and manifest["sources"] == sources()
           and manifest["member_order"] == [m for m, _ in MEMBERS]
           and set(manifest["members"]) == set(dict(MEMBERS))
           and manifest["public"] == list(PUBLIC) and manifest["defined_globals"] == list(GLOBALS)
           and manifest["runtime_imports"] == list(IMPORTS) and manifest["symbol_renames"] == RENAMES
           and manifest["section_renames"] == SECTION_RENAMES, "Exact current source-bound static manifest")
    frozen = {}
    for name, wanted in {"owner.a": manifest["archive"], "owner_sections.ld": manifest["linker_script"],
                         "native/reader-image.elf": manifest["reader_image"],
                         **{"objects/" + n: v for n, v in manifest["members"].items()}}.items():
        raw = c.read(directory / name)
        c.need(c.identity(raw) == wanted, "Fixed static artifact " + name)
        frozen[name] = raw
    c.need(frozen["owner_sections.ld"] == c.read(HERE / "owner_sections.ld"),
           "Actual complete source-owned linker script")
    profile = object_contract({n: directory / "objects" / n for n, _ in MEMBERS})
    c.need(profile == manifest["native_components"], "Complete actual static member profile")
    raw = c.read(path)
    header, sections, symbols, _ = elf(raw)
    c.need(header[1] == 3 and header[4] != 0 and header[9] == 56 and header[10] > 0,
           "Ordinary AArch64 PIE executable, not a callable DSO")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [s for s in segments if s[0] == 1]
    c.need(loads and all(s[1] in (4, 5, 6) and s[5] <= s[6] and s[2] + s[5] <= len(raw) for s in loads)
           and [s[1] for s in segments if s[0] == 0x6474e551] == [6]
           and len([s for s in segments if s[0] == 0x6474e552 and s[1] == 4]) == 1,
           "No RWX mapping, non-executable stack and one GNU RELRO")
    rx, rw = sections[".wis3_read_rx"], sections[".wis3_read_rw"]
    reader = frozen["native/reader-image.elf"]
    c.inspect_reader(reader)
    c.need((rx["size"], rw["size"], rx["flags"], rw["flags"]) == (c.RX_BYTES, c.RW_BYTES, 6, 3)
           and rx["addr"] % 4096 == 0 and rw["addr"] == rx["addr"] + c.RX_BYTES
           and raw[rx["offset"]:rx["offset"] + rx["size"]]
           + raw[rw["offset"]:rw["offset"] + rw["size"]] == reader,
           "Complete actual HIA reader image and single contiguous cache")
    for section, permissions in ((rx, 5), (rw, 6)):
        owners = [s for s in loads if s[3] <= section["addr"]
                  and section["addr"] + section["size"] <= s[3] + s[6]]
        c.need(len(owners) == 1 and owners[0][1] == permissions
               and section["offset"] - owners[0][2] == section["addr"] - owners[0][3],
               "Exact RX and RW mapping permissions")
    for name in GLOBALS:
        c.need(len([s for s in symbols[".symtab"] if s["name"] == name and s["section"] != "UND"]) == 1,
               "Each original static global is unique")
    c.need(not any(s["name"] in GLOBALS for s in symbols[".dynsym"]),
           "No native owner crosses the dynamic symbol boundary")
    dynamic, strings = sections[".dynamic"], sections[".dynstr"]
    table = raw[strings["offset"]:strings["offset"] + strings["size"]]
    def string(at):
        end = table.find(b"\0", at)
        c.need(0 <= at < len(table) and end >= 0, "Complete dynamic string")
        return table[at:end].decode()
    entries = list(struct.iter_unpack("<QQ", raw[dynamic["offset"]:dynamic["offset"] + dynamic["size"]]))
    needed = [string(v) for t, v in entries if t == 1]
    runpaths = [string(v) for t, v in entries if t in (15, 29)]
    c.need(tuple(needed) == tuple(expected_needed) and tuple(runpaths) == tuple(expected_runpaths)
           and not any(t == 22 for t, _ in entries)
           and any(t == 30 and v & 8 for t, v in entries)
           and any(t == 0x6ffffffb and v & 1 for t, v in entries),
           "Exact original runtime dependencies, no text relocations and eager linking")
    plt = plt_entries(raw)
    bindings = {member: bind_object(frozen["objects/" + member], raw,
                 "trnm_worker_journal_ingress_snapshot_read_v3" if member == "snapshot-v3.o"
                 else RENAMES[original_name[:-2]], plt) for member, original_name in MEMBERS}
    c.need(c.read(path) == raw and all(c.read(directory / n) == b for n, b in frozen.items())
           and sources() == manifest["sources"], "Complete consumer and package read interval")
    return {"artifact": c.identity(raw), "native_text": bindings, "public": list(PUBLIC),
            "defined_globals": list(GLOBALS), "runtime_imports": list(IMPORTS),
            "reader_image": c.identity(reader), "reader_rx_address": rx["addr"],
            "reader_rw_address": rw["addr"], "exactly_one_ingress_reader_cache": True,
            "needed": needed, "runpaths": runpaths, "native_ingress_dso_loaded": False,
            "static_owner_dynamic_symbols": [], "all_six_complete_native_texts_compared": True,
            "rwx": False, "executable_stack": False, "relro": True, "bind_now": True,
            "whole_executable_static": False, "ordinary_worker_runtime_qualified_by_inspection": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--owner-image", type=Path, required=True)
    parser.add_argument("--reader-image", type=Path, required=True)
    parser.add_argument("--operation-manifest", type=Path, required=True)
    args = parser.parse_args()
    archive, result = build(args.output, owner_image=args.owner_image, reader_image=args.reader_image,
                            operation_manifest=args.operation_manifest)
    print(json.dumps({"status": result["status"], "archive": str(archive),
                      "identity": identity(archive)}, sort_keys=True))


if __name__ == "__main__":
    main()
