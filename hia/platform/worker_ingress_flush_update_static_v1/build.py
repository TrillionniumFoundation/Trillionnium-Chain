"""Complete static binding of the existing pure ingress-flush operation.

This is another packaging schema, not another business kernel or foreign ABI.
The existing export and safe Rust boundary are unchanged. Only the object's
text-section spelling changes to give its final code an exact owned extent.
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

from hia.platform.worker_ingress_flush_update import static_build as original
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCHEMA = "trnm.worker-ingress-flush-update-static-owner.v1"
SYMBOL = original.SYMBOL
PUBLIC = (SYMBOL,)
MEMBER = "ingress-update-v1.o"
SECTION = ".wigfu1_rx"
MANIFEST_NAME = "ingress_flush_update_source.json"
FROZEN_MANIFEST_SHA256 = "47c7971d5e92cb75bfeae00d7693954274d78398340e95b1b3bb9bdab9c3fcef"
RUST_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs"
RUST_BOUNDARY_SHA256 = "6947f56ada6c6cfff48fdfa8ce83619c5f75db37973ee63280eccbb93dba09da"
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "objcopy")}
require = original.require


def identity(value):
    raw = value if isinstance(value, bytes) else Path(value).read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def frozen_manifest():
    raw = (original.BOUNDARY / MANIFEST_NAME).read_bytes()
    require(identity(raw)["sha256"] == FROZEN_MANIFEST_SHA256,
            "The existing ingress-update manifest changed")
    result = json.loads(raw)
    require(result["symbol"] == SYMBOL and result["imports"] == []
            and result["compiler_sha256"] == original.COMPILER
            and result["toolchain_commit"] == original.TOOLCHAIN
            and result["self_hosted"] and not result["fallback_used"],
            "Existing ingress update is not the pinned pure Selfhost owner")
    require(identity(ROOT / RUST_BOUNDARY)["sha256"] == RUST_BOUNDARY_SHA256,
            "The existing safe Rust ingress boundary changed")
    return result


def sources():
    frozen = frozen_manifest()
    actual = original.sources()
    require(actual == frozen["sources"], "Original fifteen-source native closure changed")
    names = set(actual) | {RUST_BOUNDARY}
    names.update((original.BOUNDARY / name).relative_to(ROOT).as_posix() for name in (
        MANIFEST_NAME, "ingress_flush_update_binding.rs", "ingress_flush_update_selfhost.hex"))
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_ingress_flush_update_static_v1.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    result = {}
    for name in sorted(names):
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased ingress-update source: " + name)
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
    artifacts_after = {name: identity(name) for name in watched}
    save(directory / "command.json", {
        "argv": arguments, "cwd": str(ROOT), "exit_code": code,
        "timed_out": timed_out, "launch_error": launch_error,
        "seconds": time.monotonic() - started, "timeout_seconds": timeout,
        "source_before": before, "source_after": after,
        "source_unchanged": before == after, "inputs_before": watched,
        "inputs_after": artifacts_after, "stdout": identity(stdout), "stderr": identity(stderr),
    })
    require(before == after and watched == artifacts_after, "Static command changed source or inputs")
    require(code == 0 and not timed_out and not launch_error,
            "Actual ingress-update static command failed: " + str(directory))
    return stdout


def compare_object(before, after):
    """Permit the one section name change; preserve every symbol and machine byte."""
    h0, s0, symbols0, _ = elf(before)
    h1, s1, symbols1, _ = elf(after)
    renamed = lambda name: SECTION if name == ".text" else name
    require(h0[1] == h1[1] == 1 and h0[2] == h1[2] == 62
            and {renamed(name) for name in s0} == set(s1),
            "Static ingress update changed ELF kind or section roster")
    require(symbols0(".symtab") == symbols1(".symtab"),
            "Static ingress update changed an existing symbol or ABI")
    indexes0 = {row["index"]: renamed(name) for name, row in s0.items()}
    indexes1 = {row["index"]: name for name, row in s1.items()}
    for name, left in s0.items():
        right = s1[renamed(name)]
        require(all(left[key] == right[key] for key in
                    ("type", "flags", "address", "alignment", "entry_bytes")),
                "Static ingress update changed section properties: " + name)
        require(indexes0.get(left["link"]) == indexes1.get(right["link"]),
                "Static ingress update changed a section link: " + name)
        info0 = struct.unpack_from("<I", before, h0[6] + left["index"] * 64 + 44)[0]
        info1 = struct.unpack_from("<I", after, h1[6] + right["index"] * 64 + 44)[0]
        require(info0 == info1, "Static ingress update changed section auxiliary data: " + name)
        if name != ".shstrtab":
            require(left["data"] == right["data"],
                    "Static ingress update changed code, constant, symbol or relocation bytes: " + name)
    return {"original": identity(before), "artifact": identity(after),
            "section_renames": {".text": SECTION}, "symbol_renames": {},
            "all_instruction_constant_relocation_bytes_unchanged": True}


def object_contract(raw):
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1 and header[2] == 62, "Static update member must be x86-64 ET_REL")
    rows = symbols(".symtab")
    definitions = Counter(row["name"] for row in rows if row["section"] and row["info"] >> 4 == 1)
    imports = sorted({row["name"] for row in rows if row["name"] and not row["section"]})
    require(definitions == Counter({SYMBOL: 1}) and not imports
            and not any(row["info"] >> 4 == 2 for row in rows),
            "Pure ingress-update complete global/import roster differs")
    require(not any(section["bytes"] for section in sections.values() if section["type"] in (4, 9)),
            "Pure ingress update gained relocations")
    allocated = {name: row for name, row in sections.items() if row["bytes"] and row["flags"] & 2}
    require(set(allocated) == {SECTION} and allocated[SECTION]["flags"] == 6,
            "Pure ingress update gained undeclared code, constants or state")
    code = allocated[SECTION]
    entries = [row for row in rows if row["name"] == SYMBOL]
    require(len(entries) == 1 and entries[0]["section"] == code["index"]
            and 0 <= entries[0]["value"] < code["bytes"], "Static update entry is outside its code")
    return {"defined_globals": sorted(definitions), "public": list(PUBLIC), "runtime_imports": [],
            "complete_text": identity(code["data"]), "entry_offset": entries[0]["value"],
            "allocated_sections": [SECTION], "relocations": 0, "mutable_native_storage_bytes": 0,
            "weak_bindings": False}


def build(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(ROOT), "Keep static ingress-update output outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    result = {"schema": SCHEMA, "status": "FAIL", "source_unchanged": False,
              "ordinary_worker_selected": False, "ordinary_worker_runtime_accepted": False,
              "original_business_kernel_changed": False, "original_rust_boundary_changed": False,
              "semantic_qualification_by_this_build": False, "production_activation": False,
              "whole_worker_native": False, "retirement_accepted": False}
    tools = {name: identity(path) for name, path in TOOLS.items()}
    try:
        frozen = frozen_manifest()
        original.build(out / "native")
        actual = json.loads((out / "native" / MANIFEST_NAME).read_bytes())
        require(actual == frozen, "Fresh actual Selfhost construction differs from frozen original")
        for name in (MANIFEST_NAME, "ingress_flush_update_binding.rs", "ingress_flush_update_selfhost.hex"):
            require((out / "native" / name).read_bytes() == (original.BOUNDARY / name).read_bytes(),
                    "Fresh original ingress publication differs: " + name)
        (out / "objects").mkdir()
        source = out / "native/ingress_update.o"
        member = out / "objects" / MEMBER
        command(out / "commands/place-section", [TOOLS["objcopy"], "--rename-section",
                ".text=" + SECTION, source, member], inputs=(source,))
        rename = compare_object(source.read_bytes(), member.read_bytes())
        profile = object_contract(member.read_bytes())
        require(profile["complete_text"] == frozen["code"], "Complete code differs from frozen Selfhost")
        archive = out / "owner.a"
        command(out / "commands/archive", [TOOLS["ar"], "rcD", archive, member], inputs=(member,))
        require(command(out / "commands/members", [TOOLS["ar"], "t", archive], inputs=(archive,))
                == (MEMBER + "\n").encode(), "Static update member order differs")
        recovered = command(out / "commands/readback", [TOOLS["ar"], "p", archive, MEMBER],
                            inputs=(archive,))
        (out / "recovered").mkdir()
        (out / "recovered" / MEMBER).write_bytes(recovered)
        require(recovered == member.read_bytes(), "Archive changed the complete update object")
        command(out / "commands/repeat", [TOOLS["ar"], "rcD", out / "owner-repeated.a", member],
                inputs=(member,))
        require((out / "owner-repeated.a").read_bytes() == archive.read_bytes(),
                "Static update archive is not deterministic")
        shutil.copyfile(HERE / "owner_sections.ld", out / "owner_sections.ld")
        require(all(identity(path) == tools[name] for name, path in TOOLS.items()),
                "Static ingress-update packaging tool changed")
        result.update(status="PASS", target="x86_64-unknown-linux-gnu", backend="selfhost",
                      self_hosted=True, compiler_sha256=original.COMPILER, toolchain_commit=original.TOOLCHAIN,
                      fallback_used=False, sources=before, archive=identity(archive),
                      members={MEMBER: identity(member)}, member_order=[MEMBER],
                      defined_globals=profile["defined_globals"], public=list(PUBLIC), runtime_imports=[],
                      native_components={MEMBER: profile}, linker_script=identity(out / "owner_sections.ld"),
                      original_manifest=identity(out / "native" / MANIFEST_NAME),
                      original_archive=actual["archive"], original_code=actual["code"],
                      original_object=actual["original_object"], renamed_object=rename,
                      original_rust_boundary={"path": RUST_BOUNDARY, **identity(ROOT / RUST_BOUNDARY)},
                      symbol_renames={}, section_renames={".text": SECTION}, tools=tools,
                      exact_native_object_count=1, exact_global_count=len(profile["defined_globals"]),
                      exact_public_count=len(PUBLIC), archive_reproducible=True,
                      mutable_native_storage_bytes=0, file_caches=0, runtime_host_business_proxy=False)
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
    require(result["status"] == "PASS" and result["source_unchanged"], "Static update construction failed")
    return out / "owner.a", result


def inspect_consumer(path, directory, *, expected_needed=("libc.so.6",), expected_runpaths=()):
    """Inspect the exact final executable without changing the package directory."""
    directory = Path(directory)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["schema"] == SCHEMA and manifest["status"] == "PASS"
            and manifest["source_unchanged"] and manifest["member_order"] == [MEMBER]
            and set(manifest["members"]) == {MEMBER}
            and manifest["defined_globals"] == list(PUBLIC) and manifest["runtime_imports"] == [],
            "Static ingress-update manifest or exact roster differs")
    for name, expected in {"owner.a": manifest["archive"],
                           "owner_sections.ld": manifest["linker_script"],
                           "native/" + MANIFEST_NAME: manifest["original_manifest"],
                           "native/original.o": manifest["original_object"]}.items():
        require(identity(directory / name) == expected, "Static update artifact changed: " + name)
    raw_object = (directory / "objects" / MEMBER).read_bytes()
    require(identity(raw_object) == manifest["members"][MEMBER]
            and (directory / "recovered" / MEMBER).read_bytes() == raw_object,
            "The actual static ingress-update member changed")
    profile = object_contract(raw_object)
    require(profile == manifest["native_components"][MEMBER], "Static update object profile changed")
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56,
            "Static update consumer must be an x86-64 PIE")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56)
                for index in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and not any(row[1] & 3 == 3 for row in loads), "Final image contains RWX memory")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and any(row[0] == 0x6474e552 and row[6] for row in programs),
            "Final image requires one non-executable stack and GNU RELRO")
    require(SECTION in sections and {name for name in sections if name.startswith(".wigfu1_")}
            == {SECTION}, "Final update section is absent or has undeclared companions")
    code = sections[SECTION]
    require(code["flags"] == 6 and identity(code["data"]) == profile["complete_text"],
            "Final complete ingress-update instruction bytes differ")
    owners = [row for row in loads if row[3] <= code["address"]
              and code["address"] + code["bytes"] <= row[3] + row[6]]
    require(len(owners) == 1 and owners[0][1] == 5
            and code["offset"] == owners[0][2] + code["address"] - owners[0][3]
            and code["offset"] + code["bytes"] <= owners[0][2] + owners[0][5] <= len(raw),
            "Final ingress-update code is not in exactly one read-execute file segment")
    entries = [row for row in symbols(".symtab") if row["name"] == SYMBOL]
    require(len(entries) == 1 and entries[0]["section"] == code["index"]
            and entries[0]["info"] >> 4 == 1
            and entries[0]["value"] == code["address"] + profile["entry_offset"],
            "Final ingress-update unique entry or binding differs")
    section_globals = [row["name"] for row in symbols(".symtab")
                       if row["section"] == code["index"] and row["info"] >> 4 in (1, 2)]
    require(section_globals == list(PUBLIC), "Final ingress-update global roster differs")
    require(".dynsym" in sections and not any(row["name"] == SYMBOL for row in symbols(".dynsym")),
            "Static update entry crossed a dynamic linking boundary")
    dynamic = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    strings = sections[".dynstr"]["data"]

    def name(offset):
        require(offset < len(strings) and b"\0" in strings[offset:], "Invalid dynamic string extent")
        return strings[offset:strings.index(b"\0", offset)].decode("utf-8")

    needed = [name(value) for tag, value in dynamic if tag == 1]
    runpaths = [name(value) for tag, value in dynamic if tag in (15, 29)]
    require(sorted(needed) == sorted(expected_needed) and runpaths == list(expected_runpaths),
            "Final update platform dependency or search path roster differs")
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1
                for tag, value in dynamic), "Final update image lacks eager dynamic binding")
    original_text = original.inspect_linked_text(raw, directory / "native")
    artifact = identity(raw)
    require(identity(path) == artifact, "Final executable changed during complete inspection")
    return {"schema": SCHEMA, "status": "PASS", "artifact": artifact,
            "defined_globals": list(PUBLIC), "runtime_imports": [], "complete_native_objects": 1,
            "complete_text": profile["complete_text"], "original_inspection": original_text,
            "section": SECTION, "text_address": code["address"], "dynamic_needed": needed,
            "runpaths": runpaths, "relocations": 0, "file_caches": 0,
            "mutable_native_storage_bytes": 0, "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "original_exported_abi_unchanged": True,
            "ordinary_worker_runtime_qualified_by_inspection": False,
            "whole_worker_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    archive, result = build(args.output)
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "archive": str(archive),
                      "objects": result["exact_native_object_count"],
                      "defined_globals": result["defined_globals"]}, sort_keys=True))
