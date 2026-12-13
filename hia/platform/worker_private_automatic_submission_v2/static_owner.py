"""Package the complete private owner as a reproducible ordinary static archive.

Only two internal clock symbols are namespaced to avoid the already deployed
Ack archive. Public v1/v2 ABIs and every instruction/constant/relocation byte
remain unchanged. This package does not select a production Worker profile.
"""
from pathlib import Path
import argparse
import collections
import json
import shutil
import struct
import subprocess

from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_ack_append.static_build import plt_target
from hia.platform.worker_private_automatic_submission import contract
from . import build_owner

HERE, ROOT = build_owner.HERE, build_owner.ROOT
identity, save = build_owner.identity, build_owner.save
PUBLIC = build_owner.PUBLIC
IMPORTS = contract.IMPORTS
RENAMES = (("trnm_worker_now_ms_v1", "trnm_private_owner_now_ms_v2"),
           ("wnow_millis_hia", "wpov2_millis_hia"))
MEMBERS = (
    ("auto-v2.o", "adapter.o"), ("v2-replay.o", "replay-private.o"),
    ("manual-typed.o", "v1/adapter.o"), ("auto-v1.o", "v1/automatic/adapter.o"),
    ("clock.o", "v1/automatic/clock/adapter.o"),
    ("clock-millis.o", "v1/automatic/clock/conversion-renamed.o"),
    ("commitment.o", "v1/automatic/commitment-private.o"),
    ("manual-raw.o", "v1/automatic/manual/adapter.o"),
    ("manual-policy.o", "v1/automatic/manual/policy-private.o"),
    ("auto-policy.o", "v1/automatic/policy-private.o"),
    ("auto-record.o", "v1/automatic/record-private.o"),
    ("auto-replay.o", "v1/automatic/replay-private.o"),
    ("typed-encode.o", "v1/encode-private.o"),
    ("typed-prepare.o", "v1/prepare-private.o"),
    ("typed-record.o", "v1/record-private.o"),
    ("typed-tmpl.o", "v1/template-private.o"),
)
GENUINE = (
    ("v2-replay.o", "wpav2_replay_hia", "diagnostic/replay-original.o"),
    ("clock-millis.o", "wpov2_millis_hia", "v1/automatic/clock/conversion.o"),
    ("manual-policy.o", "wpm_policy_hia", "v1/automatic/manual/policy.o"),
    ("commitment.o", "wpa_commitment_hia", "v1/automatic/commitment.o"),
    ("auto-policy.o", "wpa_policy_hia", "v1/automatic/policy.o"),
    ("auto-record.o", "wpa_record_hia", "v1/automatic/record.o"),
    ("auto-replay.o", "wpa_replay_hia", "v1/automatic/replay.o"),
    ("typed-encode.o", "wms_encode_hia", "v1/encode.o"),
    ("typed-prepare.o", "wms_prepare_hia", "v1/prepare.o"),
    ("typed-record.o", "wms_record_hia", "v1/record.o"),
    ("typed-tmpl.o", "wms_template_hia", "v1/template.o"),
)
ACK_BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/native"
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ar", "ld", "objcopy")}


def sources():
    names = set(build_owner.sources())
    names.update(("hia/platform/worker_journal_ack_append/static_build.py",
                  "hia/platform/worker_journal_next_task/contract.py",
                  "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_source.json",
                  "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_selfhost.hex"))
    return {name: identity(ROOT / name) for name in sorted(names)}


def command(directory, argv, *, cwd=ROOT, allow_failure=False):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    args = list(map(str, argv)); tool = Path(args[0]).resolve(strict=True)
    tool_before = identity(tool)
    try:
        process = subprocess.run(args, cwd=cwd, capture_output=True, timeout=60)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": args, "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
               "timeout_seconds": 60, "tool_before": tool_before, "tool_after": identity(tool),
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")}
    save(directory / "command.json", receipt)
    contract.require(tool_before == receipt["tool_after"], "Static packaging tool changed")
    if not allow_failure:
        contract.require(code == 0 and not timed_out and not stderr,
                         "Static owner command failed: " + stderr.decode(errors="replace"))
    return code, stdout, stderr


def object_contract(objects):
    definitions = collections.Counter()
    undefined = set()
    rows = {}
    for name, path in objects.items():
        raw = path.read_bytes(); header, sections, symbols, _ = elf(raw)
        contract.require(header[1] == 1, "Static owner input must be ET_REL")
        table = symbols(".symtab")
        contract.require(not any(row["info"] >> 4 == 2 for row in table), "Weak native binding is not admitted")
        defined = [row["name"] for row in table if row["section"] and row["info"] >> 4 == 1]
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        definitions.update(defined); undefined.update(imports)
        rows[name] = {"artifact": identity(path), "defined_globals": sorted(defined), "undefined": imports}
    contract.require(all(count == 1 for count in definitions.values()), "Duplicate native global definitions")
    external = sorted(undefined - definitions.keys())
    contract.require(tuple(external) == IMPORTS, "Static owner runtime import roster differs")
    contract.require(set(PUBLIC) <= definitions.keys(), "Static owner public entry is missing")
    contract.require(not any(old in definitions or old in undefined for old, _ in RENAMES),
                     "Old shared clock namespace leaked into the static owner")
    ack = json.loads((ACK_BOUNDARY / "ack_append_source.json").read_bytes())
    contract.require(not definitions.keys() & set(ack["defined_globals"]),
                     "Static private owner collides with frozen Ack globals")
    return {"members": rows, "defined_globals": sorted(definitions), "runtime_imports": external,
            "public": list(PUBLIC), "ack_symbol_collision": False, "weak_bindings": False}


def build(output):
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    before = sources(); save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    dynamic, dependency = build_owner.build(out / "native")
    contract.require({Path(name).relative_to(out / "native").as_posix()
                      for name in dependency["link"]["objects"]} == {relative for _, relative in MEMBERS},
                     "Complete shared owner object roster changed")
    copies = out / "objects"; copies.mkdir()
    objects, renames = {}, {}
    for member, relative in MEMBERS:
        original = out / "native" / relative
        current = original
        steps = []
        for index, (old, new) in enumerate(RENAMES):
            _, _, symbols, _ = elf(current.read_bytes())
            if not any(row["name"] == old for row in symbols(".symtab")):
                continue
            renamed = out / (member + ".rename-" + str(index))
            command(out / "commands" / (member + "-rename-" + str(index)),
                    [TOOLS["objcopy"], "--redefine-sym", old + "=" + new, current, renamed])
            steps.append(verify_renamed_object(current.read_bytes(), renamed.read_bytes(), old, new))
            current = renamed
        target = copies / member
        shutil.copyfile(current, target)
        objects[member] = target
        renames[member] = {"original": identity(original), "archive_member": identity(target), "steps": steps}
    object_profile = object_contract(objects)
    genuine = {}
    for member, entry, original in GENUINE:
        source = out / "native" / original
        genuine[entry] = contract.verify_renamed_hia_object(
            source.read_bytes(), objects[member].read_bytes(), "f0", entry)
    archive = out / "owner.a"
    command(out / "commands/archive", [TOOLS["ar"], "rcD", archive, *objects.values()])
    _, roster, _ = command(out / "commands/archive-members", [TOOLS["ar"], "t", archive])
    contract.require(roster == ("\n".join(objects) + "\n").encode(), "Static archive member order differs")
    recovered = out / "recovered"; recovered.mkdir()
    for member, path in objects.items():
        _, raw, _ = command(out / "commands" / ("read-" + member), [TOOLS["ar"], "p", archive, member])
        (recovered / member).write_bytes(raw)
        contract.require(raw == path.read_bytes(), "Archive changed a native object: " + member)
    second = out / "owner-repeated.a"
    command(out / "commands/archive-repeat", [TOOLS["ar"], "rcD", second, *objects.values()])
    contract.require(archive.read_bytes() == second.read_bytes(), "Static archive is not reproducible")
    shutil.copyfile(out / "native/owner_sections.ld", out / "owner_sections.ld")
    script = ROOT / "hia/platform/worker_private_manual_append/owner_sections.ld"
    contract.require((out / "owner_sections.ld").read_bytes() == script.read_bytes(),
                     "Static owner changed the frozen File section plan")
    # A real partial link with frozen Ack proves the two deliberately versioned
    # internal clock names remove the previous strong-symbol collision.
    ack_manifest = json.loads((ACK_BOUNDARY / "ack_append_source.json").read_bytes())
    ack = out / "frozen-ack.a"
    ack.write_bytes(bytes.fromhex((ACK_BOUNDARY / "ack_append_selfhost.hex").read_text()))
    contract.require(identity(ack) == ack_manifest["archive"], "Frozen Ack archive changed")
    command(out / "commands/coexist-with-frozen-ack",
            [TOOLS["ld"], "-r", "--whole-archive", archive, ack, "--no-whole-archive",
             "-o", out / "private-plus-ack.o"])
    contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()),
                     "A static packaging tool changed")
    after = sources(); save(out / "source-after.json", after)
    contract.require(before == after, "Static owner construction source changed")
    manifest = {
        "schema": "trnm.worker-private-automatic-owner-static.v2", "status": "PASS",
        "target": "x86_64-unknown-linux-gnu", "backend": "selfhost", "self_hosted": True,
        "compiler_sha256": contract.COMPILER_SHA256, "fallback_used": False,
        "sources": before, "archive": identity(archive),
        "members": {member: identity(path) for member, path in objects.items()},
        "member_order": list(objects), "public": list(PUBLIC), "runtime_imports": list(IMPORTS),
        "defined_globals": object_profile["defined_globals"], "clock_symbol_renames": [list(row) for row in RENAMES],
        "linker_script": {"source": script.relative_to(ROOT).as_posix(), **identity(script)},
        "complete_archive_link_flags": ["--whole-archive", "--no-whole-archive"],
        "genuine_hia_objects": genuine, "symbol_renamings": renames, "object_profile": object_profile,
        "dynamic_reference": identity(dynamic), "archive_reproducible": True,
        "frozen_ack_partial_link": identity(out / "private-plus-ack.o"),
        "exactly_one_private_context_and_cache": True, "runtime_host_business_proxy": False,
        "platform_isa_boundary": True, "emitted_object_literals_are_business_hia": False,
        "production_dispatch_changed": False, "production_activation": False,
        "semantic_qualification_by_this_build": False, "whole_worker_native": False,
    }
    save(out / "static-owner.json", manifest)
    save(out / "build.json", {"status": "PASS", "manifest": manifest, "dynamic_dependency": dependency,
                             "source_inputs": before, "source_after": after, "tools": tools})
    return archive, manifest


def unique(rows, name):
    entries = [row for row in rows if row["name"] == name and row["section"]]
    contract.require(len(entries) == 1, "Static owner symbol is not unique: " + name)
    return entries[0]


def inspect_consumer(path, directory):
    directory = Path(directory)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    contract.require(identity(directory / "owner.a") == manifest["archive"],
                     "Qualified static archive changed")
    contract.require(identity(directory / "owner_sections.ld") ==
                     {key: manifest["linker_script"][key] for key in ("bytes", "sha256")},
                     "Qualified static section plan changed")
    for member, expected in manifest["members"].items():
        contract.require(identity(directory / "objects" / member) == expected,
                         "Qualified static member changed: " + member)
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    contract.require(header[1] == 3 and header[9] == 56 and header[10] > 0,
                     "Ordinary static owner consumer must be an ELF PIE")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56)
                for index in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    contract.require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                     and row[2] + row[5] <= len(raw) for row in loads),
                     "Static owner consumer has invalid or writable executable mappings")
    contract.require([row[1] for row in segments if row[0] == 0x6474e551] == [6],
                     "Static owner consumer requires one non-executable stack")
    contract.require(len([row for row in segments if row[0] == 0x6474e552 and row[1] == 4]) == 1,
                     "Static owner consumer requires GNU RELRO")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    original_file = directory / "native/v1/automatic/manual/file/owner.elf"
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
                     and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 8192
                     and rx["data"] + rw["data"] == original_file.read_bytes(),
                     "Static private File image or one-cache layout differs")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        contract.require(len(owners) == 1 and owners[0][1] == flags
                         and section["offset"] - owners[0][2] == section["address"] - owners[0][3],
                         "Static File section has incorrect mapping permissions")
    linked = symbols(".symtab")
    shared = {name: unique(linked, name)["value"] for name in
              ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state")}
    contract.require(shared["wpm_statx_state"] == rw["address"], "Static metadata cache is not shared")
    for name in manifest["defined_globals"]:
        unique(linked, name)
    contract.require(not any(row["name"] in manifest["defined_globals"] for row in symbols(".dynsym")),
                     "Static owner symbol crossed a runtime dynamic boundary")
    contract.require(not any(row["name"] in {old for old, _ in RENAMES} for row in linked),
                     "Frozen shared clock names escaped static namespace isolation")
    dynamics = list(struct.iter_unpack("<QQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag == 1]
    contract.require(needed == ["libc.so.6"] and not any(tag in (15, 22, 29) for tag, _ in dynamics),
                     "Unexpected static consumer dependency, search path or text relocation")
    contract.require(any(tag == 30 and value & 8 for tag, value in dynamics)
                     and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamics),
                     "Static consumer requires eager binding")
    targets = {name: plt_target(sections, symbols, name) for name in ("calloc", "free")}
    observations = {}
    for member, entry_name, _ in GENUINE:
        _, original, original_symbols, _ = elf((directory / "objects" / member).read_bytes())
        table = original_symbols(".symtab")
        source_entry = unique(table, entry_name)
        contract.require(source_entry["value"] == 0
                         and source_entry["section"] == original[".text"]["index"],
                         "Genuine HIA object origin changed")
        entry = unique(linked, entry_name)
        destination = next(section for section in sections.values() if section["index"] == entry["section"])
        contract.require(destination["flags"] == 6, "Genuine static HIA text is not read/execute")
        expected = bytearray(original[".text"]["data"])
        relocations, positions = [], set()
        for section_name, section in original.items():
            if section["type"] not in (4, 9) or not section["bytes"]:
                continue
            contract.require(section_name == ".rela.text" and section["type"] == 4
                             and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                             "Unexpected genuine HIA relocation section")
            for offset, information, addend in struct.iter_unpack("<QQq", section["data"]):
                index, kind = information >> 32, information & 0xffffffff
                contract.require(kind == 4 and addend == -4 and index < len(table)
                                 and 1 <= offset <= len(expected) - 4 and offset not in positions,
                                 "Unexpected genuine HIA static relocation")
                imported = table[index]
                contract.require(imported["name"] in targets and imported["section"] == 0
                                 and expected[offset - 1] == 0xe8 and expected[offset:offset + 4] == bytes(4),
                                 "Genuine HIA relocation is not an exact calloc/free call")
                positions.add(offset)
                target = targets[imported["name"]]
                relative = target + addend - (entry["value"] + offset)
                contract.require(-(1 << 31) <= relative < 1 << 31, "Static allocation call exceeds rel32")
                struct.pack_into("<i", expected, offset, relative)
                relocations.append({"offset": offset, "symbol": imported["name"], "kind": kind,
                                    "addend": addend, "target": target})
        at = entry["value"] - destination["address"]
        contract.require(0 <= at and at + len(expected) <= destination["bytes"]
                         and destination["data"][at:at + len(expected)] == expected,
                         "Final static consumer changed genuine HIA bytes: " + entry_name)
        observations[entry_name] = {"bytes": len(expected), "original_text_sha256": contract.digest(original[".text"]["data"]),
                                    "linked_text_sha256": contract.digest(expected), "relocations": relocations,
                                    "all_instruction_bytes_compared": True}
    contract.require(len(observations) == 11, "Complete static HIA roster differs")
    return {"artifact": identity(path), "shared_symbols": shared, "genuine_hia_text": observations,
            "public": list(PUBLIC), "archive_runtime_imports": list(IMPORTS), "needed": needed,
            "private_file_image": identity(original_file), "exactly_one_private_context_and_cache": True,
            "static_owner_dynamic_symbols": [], "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "whole_executable_static": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    archive, manifest = build(args.output)
    print(json.dumps({"status": "PASS", "archive": str(archive), **identity(archive)}))
