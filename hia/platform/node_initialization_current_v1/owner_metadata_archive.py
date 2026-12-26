"""Validate the separate owner-metadata archive and its actual linked ELF bytes.

The retained 29-member initialization, 2-member directory-sync and 2-member
DB metadata archive readers stay unchanged. No artifact mutation control is written to disk or executed.
"""
from __future__ import annotations
import json
from pathlib import PurePosixPath
import re
import struct
from node_init_elf import Elf, COMPILER_SHA, exact_refusal, identity, pin, require

OWNER_MEMBERS = ("node_owner_metadata_statx_step.o", "node_owner_metadata_statx_transport.o")
OWNER_STEP = "trnm_node_owner_metadata_statx_step_hia_v1"
OWNER_PUBLIC = "trnm_node_owner_metadata_statx_hia_v1"
OWNER_ARCHIVE = (18224, "0dd94ffdeecc3083be4efc31721e989448fca12339bb85b95624252d612283d5")
OWNER_HEX = (36449, "532281d6830a30c095156cdb12c6ee9c8783c33f5b1a57253c1da92ce1f3b527")
OWNER_PINS = {
    OWNER_MEMBERS[0]: (16424, "bdd9851c9af533338f2ba177a689519adae7284b03d1377124329e691ec5280f"),
    OWNER_MEMBERS[1]: (1384, "851615c7e28b2f8c6d2ee5117bc14e6e0ece31fd0c4c39ee52434b60c12cc232"),
}
OWNER_TEXT = {
    OWNER_MEMBERS[0]: (15804, "cf11bc2fa1406832b59059195f7c81af1f784fc01c82ebb1eba2c78c15e3c558"),
    OWNER_MEMBERS[1]: (488, "155683e6720962b932f12aeaa1c6cd09c65f69b239c90f7a5194f4d3af2727e0"),
}
OWNER_CALL = {"offset": 87, "type": 4, "symbol": OWNER_STEP, "addend": -4}
OWNER_ORIGINAL = {"bytes": 16384, "sha256": "74f902e5d350e169e7be539929a653c91016e6aed40f48bd3bbd5016cd39cca5"}
OWNER_SCHEMA = "trnm.node-owner-metadata.static-publication.v1"

PREFIX = "hia/platform/node_owner_metadata_statx_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
OWNER_MANIFEST_PATH = NATIVE + "node_owner_metadata_statx_selfhost.manifest.json"
OWNER_HEX_PATH = NATIVE + "node_owner_metadata_statx_selfhost.hex"
OWNER_BINDING_PATH = NATIVE + "node_owner_metadata_statx_binding.rs"
OWNER_GENERATED = (OWNER_HEX_PATH, OWNER_MANIFEST_PATH, OWNER_BINDING_PATH)
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_owner_metadata_statx.rs",
    "hia/platform/node_initialization_current_v1/source_census.py",
)
REQUIRED_SOURCES = set(REQUIRED_CALLERS) | {
    PREFIX + name for name in ("step.hepta", "linux_x64.S", "static_build.py", "CONTRACT.md")
} | {
    "hia/components.json", "hia/toolchain.lock.json", "hia/tools/toolchain.py",
    "hia/platform/node_init_io_v1/static_build.py",
    "hia/tests/rust_node_owner_metadata_statx_step.rs",
    "hia/tests/rust_node_owner_metadata_statx_filesystem.rs",
}
ALL_GENERATED = set(OWNER_GENERATED) | {
    NATIVE + name + suffix for name in ("node_init_io", "node_directory_sync", "node_db_metadata_statx")
    for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
}

def owner_members(raw):
    require(raw.startswith(b"!<arch>\n"), "invalid static archive")
    cursor, names, result, order = 8, b"", {}, []
    while cursor < len(raw):
        require(cursor + 60 <= len(raw), "truncated archive header")
        header = raw[cursor:cursor + 60]
        require(header[58:60] == b"\x60\n", "invalid archive header trailer")
        try:
            size = int(header[48:58].strip())
            name = header[:16].rstrip().decode("ascii")
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("invalid archive member header") from error
        require(size >= 0 and cursor + 60 + size <= len(raw), "archive member exceeds extent")
        body = raw[cursor + 60:cursor + 60 + size]
        cursor += 60 + size
        if cursor & 1:
            require(cursor < len(raw) and raw[cursor:cursor + 1] == b"\n", "invalid archive padding")
            cursor += 1
        if name == "/":
            continue
        if name == "//":
            require(not names, "duplicate archive filename table")
            names = body
            continue
        if name.startswith("/") and name[1:].isdigit():
            off = int(name[1:])
            require(off < len(names), "archive filename index exceeds table")
            end = names.find(b"/\n", off)
            require(end >= 0, "unterminated archive filename")
            name = names[off:end].decode("ascii")
        elif name.endswith("/"):
            name = name[:-1]
        require(name in OWNER_MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == OWNER_MEMBERS, "archive member roster differs")
    return result

def validate_owner_archive(encoded, manifest, expected_sources=None):
    require(isinstance(manifest, dict) and manifest.get("schema") == OWNER_SCHEMA
            and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "owner metadata publication state differs")
    require(manifest.get("target") == "x86_64-linux-gnu"
            and manifest.get("profile") == "selfhost"
            and manifest.get("compiler") == {"bytes": 673903, "sha256": COMPILER_SHA},
            "owner metadata publication target or compiler differs")
    require(manifest.get("source_interval_unchanged") is True
            and manifest.get("minimum_caller_binding_present") is True
            and manifest.get("native_io_executed_by_this_build") is False
            and manifest.get("whole_node_qualified") is False
            and manifest.get("production_activation") is False,
            "owner metadata publication scope differs")
    require(manifest.get("member_order") == list(OWNER_MEMBERS)
            and set(manifest.get("archive_members", {})) == set(OWNER_MEMBERS)
            and manifest.get("public_symbol") == OWNER_PUBLIC
            and manifest.get("private_step_symbol") == OWNER_STEP,
            "owner metadata publication member or symbol roster differs")
    require(manifest.get("transport_call") == {
                "offset": 87, "relocation": "R_X86_64_PLT32",
                "addend": -4, "target": OWNER_STEP},
            "owner metadata publication transport contract differs")
    require(re.fullmatch(rb"[0-9a-f]+\n", encoded) is not None,
            "owner metadata archive hex framing differs")
    try:
        archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("owner metadata archive hex encoding differs") from error
    require(encoded == archive.hex().encode("ascii") + b"\n",
            "owner metadata archive hex is not canonical")
    pin(encoded, OWNER_HEX, "reviewed owner metadata archive hex differs")
    pin(archive, OWNER_ARCHIVE, "reviewed owner metadata archive bytes differ")
    require(identity(archive) == manifest.get("archive")
            and identity(encoded) == manifest.get("archive_hex"),
            "owner metadata archive manifest identity differs")
    members = owner_members(archive)
    for name, symbol in zip(OWNER_MEMBERS, (OWNER_STEP, OWNER_PUBLIC)):
        body = members[name]
        pin(body, OWNER_PINS[name], "reviewed owner metadata object differs: " + name)
        parsed = Elf(body)
        require(parsed.kind == 1, "owner metadata archive member is not ET_REL")
        text = parsed.section(".text")
        pin(parsed.bytes(text), OWNER_TEXT[name], "reviewed owner metadata object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text",
                        "owner metadata object contains unexpected allocated section")
        actual = {s["name"] for s in parsed.symbols
                  if s["section"] != 0 and s["info"] >> 4 in (1, 2)}
        undefined = {s["name"] for s in parsed.symbols
                     if s["section"] == 0 and s["info"] >> 4 in (1, 2)}
        require(actual == {symbol}
                and undefined == ({OWNER_STEP} if name == OWNER_MEMBERS[1] else set()),
                "owner metadata object symbol closure differs")
        row = manifest["archive_members"][name]
        require(row.get("object") == identity(body)
                and row.get("text") == identity(parsed.bytes(text))
                and row.get("defined_symbols") == [symbol],
                "owner metadata object manifest differs")
        relocations = {s["name"]: identity(parsed.bytes(s)) for s in parsed.sections
                       if s["type"] in (4, 9) and s["size"]}
        require(relocations == row.get("relocation_sections"),
                "owner metadata relocation section binding differs")
        require(parsed.relocations(text) ==
                ([OWNER_CALL] if name == OWNER_MEMBERS[1] else []),
                "owner metadata relocation contract differs")
        if name == OWNER_MEMBERS[0]:
            require(not relocations, "owner metadata HIA object gained an external relocation")
    receipt = manifest.get("step_receipt", {})
    require(manifest.get("original_step") == OWNER_ORIGINAL
            and receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == OWNER_ORIGINAL["bytes"]
            and receipt.get("artifact_sha256") == OWNER_ORIGINAL["sha256"]
            and receipt.get("object_sha256") == OWNER_ORIGINAL["sha256"],
            "owner metadata original emission receipt differs")
    require(receipt.get("claims") == {
                "direct_machine_code": True, "external_linker_used": False,
                "fallback_used": False, "python_emitter_used": False,
                "self_hosted": True, "whole_native_delivery_qualified": False},
            "owner metadata emission claim scope differs")
    sources = source_bindings(manifest)
    if expected_sources is not None:
        require(sources == expected_sources,
                "owner metadata publication does not bind the complete actual input map")
    inputs = (PREFIX + "step.hepta", "hia/components.json")
    chain = receipt.get("chain_migration", {})
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("hosted_build_driver") is True
            and chain.get("whole_chain_native") is False
            and chain.get("source_sha256") == sources[inputs[0]]["sha256"]
            and chain.get("composed_source_sha256") == sources[inputs[0]]["sha256"]
            and chain.get("inputs") == [
                {"path": name.removeprefix("hia/"), "sha256": sources[name]["sha256"]}
                for name in inputs],
            "owner metadata emission does not bind its complete current source closure")
    return archive, members

def source_bindings(manifest):
    sources = manifest.get("sources")
    require(isinstance(sources, dict) and REQUIRED_SOURCES <= set(sources)
            and not ALL_GENERATED.intersection(sources),
            "owner metadata source roster is incomplete or cyclic")
    for name, value in sources.items():
        require(isinstance(name, str) and name
                and not PurePosixPath(name).is_absolute()
                and PurePosixPath(name).as_posix() == name
                and ".." not in PurePosixPath(name).parts
                and isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and value["bytes"] >= 0
                and isinstance(value["sha256"], str)
                and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
                "owner metadata source binding shape differs")
    return dict(sources)


def render_binding(manifest_raw):
    manifest = json.loads(manifest_raw)
    sources = source_bindings(manifest)
    values = {
        "COMPILER_SHA256": manifest["compiler"]["sha256"],
        "MANIFEST_BYTES": len(manifest_raw),
        "MANIFEST_SHA256": identity(manifest_raw)["sha256"],
        "ARCHIVE_BYTES": manifest["archive"]["bytes"],
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ARCHIVE_HEX_BYTES": manifest["archive_hex"]["bytes"],
        "ARCHIVE_HEX_SHA256": manifest["archive_hex"]["sha256"],
    }
    lines = ["// Generated from the actual owner metadata static build.\n"]
    for name, value in values.items():
        typ = "usize" if isinstance(value, int) else "&str"
        literal = str(value) if isinstance(value, int) else json.dumps(value)
        line = "pub const %s: %s = %s;" % (name, typ, literal)
        if len(line) > 100:
            line = "pub const %s: %s =\n    %s;" % (name, typ, literal)
        lines.append(line + "\n")
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[\n")
    for name, value in sorted(sources.items()):
        lines.append("    (\n        %s,\n        %d,\n        %s,\n    ),\n" %
                     (json.dumps(name), value["bytes"], json.dumps(value["sha256"])))
    lines.append("];\n")
    return "".join(lines).encode("utf-8")



def bind_cargo_archive(event, raw_output, mode, target_root, archive, manifest,
                       evidence, searches, regular):
    """Bind the fourth archive to the original, unmodified Cargo event and stdout."""
    library = "trnm_node_owner_metadata_statx_hia_" + manifest["archive"]["sha256"][:16]
    links = [item for item in event.get("linked_libs", [])
             if "trnm_node_owner_metadata_statx_hia_" in item]
    prefix = "cargo:rustc-link-lib=static=trnm_node_owner_metadata_statx_hia_"
    output = raw_output.decode("utf-8").splitlines()
    lines = [line for line in output if line.startswith(prefix)]
    require(mode in ("default", "selected"), "unknown owner metadata Cargo mode")
    if mode == "default":
        require(not links and not lines,
                "default build selected owner metadata native archive")
        return {"native_selection_absent": True}
    require(links == ["static=" + library]
            and lines == ["cargo:rustc-link-lib=static=" + library],
            "owner metadata selected library or raw build stdout differs")
    from pathlib import Path
    candidates = []
    for search in searches:
        path = Path(search.removeprefix("native="))
        require(path.is_absolute() and path.resolve() == path
                and path.is_relative_to(target_root),
                "owner metadata link search leaves dedicated target")
        candidate = path / ("lib" + library + ".a")
        if candidate.exists():
            candidate = regular(candidate)
            if candidate not in candidates:
                candidates.append(candidate)
    require(len(candidates) == 1,
            "owner metadata linked archive is missing or duplicated")
    raw = candidates[0].read_bytes()
    require(raw == archive, "actual linked owner metadata archive differs")
    copied = evidence / "linked-owner-metadata-native.a"
    copied.write_bytes(raw)
    return {"library": library, "archive": {
        "path": str(candidates[0]), "captured_path": str(copied), **identity(raw)}}



def inspect_owner_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown owner metadata artifact role")
    require(tuple(members) == OWNER_MEMBERS, "complete owner metadata inspection roster differs")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "owner metadata artifact is not executable ELF")
    names = {s["name"] for s in linked.symbols}
    if mode == "default":
        require(not names.intersection({OWNER_STEP, OWNER_PUBLIC}),
                "default ELF contains owner-metadata HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    target = linked.section(".text")
    require(target["flags"] & 4 and not target["flags"] & 1,
            "owner metadata text section is not executable read-only")
    rows = []
    for name, anchor in zip(OWNER_MEMBERS, (OWNER_STEP, OWNER_PUBLIC)):
        pin(members[name], OWNER_PINS[name], "reviewed owner metadata object differs: " + name)
        obj = Elf(members[name])
        text = obj.section(".text")
        original = obj.symbol(anchor)
        selected = linked.symbol(anchor)
        require(original["section"] == text["index"]
                and 0 <= original["value"] < text["size"]
                and selected["section"] == target["index"],
                "owner metadata entry section or offset differs")
        start = selected["value"] - original["value"]
        wanted = bytearray(obj.bytes(text))
        relocations = obj.relocations(text)
        require(relocations == ([OWNER_CALL] if name == OWNER_MEMBERS[1] else []),
                "owner metadata relocation contract differs")
        for relocation in relocations:
            offset = relocation["offset"]
            require(wanted[offset - 1] == 0xe8, "owner metadata transport CALL opcode differs")
            destination = linked.symbol(OWNER_STEP)["value"]
            displacement = destination - 4 - (start + offset)
            require(-(1 << 31) <= displacement < (1 << 31),
                    "owner metadata transport CALL exceeds signed rel32")
            struct.pack_into("<i", wanted, offset, displacement)
            relocation["resolved_target"] = destination
        require(target["address"] <= start
                and start + len(wanted) <= target["address"] + target["size"],
                "owner metadata text exceeds linked executable section")
        offset = target["offset"] + start - target["address"]
        require(raw[offset:offset + len(wanted)] == wanted,
                "owner metadata native text differs: " + name)
        segments = [p for p in linked.segments if p["type"] == 1 and p["vaddr"] <= start
                    and start + len(wanted) <= p["vaddr"] + p["filesz"]]
        require(len(segments) == 1 and segments[0]["flags"] == 5,
                "owner metadata text lacks one complete R-X PT_LOAD mapping")
        segment = segments[0]
        mapped = segment["offset"] + start - segment["vaddr"]
        require(raw[mapped:mapped + len(wanted)] == wanted,
                "owner metadata actual PT_LOAD bytes differ: " + name)
        rows.append({"member": name, "anchor": anchor, "address": start,
                     "file_offset": offset, "mapped_file_offset": mapped,
                     "complete_text": identity(bytes(wanted)), "segment": segment,
                     "relocations": relocations})
    return {"mode": mode, "elf": identity(raw), "objects": rows}


def owner_mutation_controls(raw, members):
    baseline = inspect_owner_elf(raw, members, "selected")
    parsed = Elf(raw)
    records = []
    for row in baseline["objects"]:
        changed = bytearray(raw)
        offset = row["file_offset"]
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_owner_elf(data, members, "selected"),
            "owner metadata native text differs: " + row["member"])
        records.append({"name": "complete-text-" + row["member"],
                        "mutation_offset": offset, "mutant": identity(bytes(changed)), **result})
    transport = baseline["objects"][1]
    changed = bytearray(raw)
    offset = transport["file_offset"] + OWNER_CALL["offset"]
    changed[offset] ^= 1
    result = exact_refusal(
        lambda: inspect_owner_elf(bytes(changed), members, "selected"),
        "owner metadata native text differs: " + OWNER_MEMBERS[1])
    records.append({"name": "resolved-owner-metadata-transport-call", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    symtab = parsed.section(".symtab")
    for name in (OWNER_STEP, OWNER_PUBLIC):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        result = exact_refusal(
            lambda data=bytes(changed): inspect_owner_elf(data, members, "selected"),
            "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "mutant": identity(bytes(changed)), **result})
    result = exact_refusal(lambda: inspect_owner_elf(raw, members, "default"),
                           "default ELF contains owner-metadata HIA symbols")
    records.append({"name": "selected-owner-metadata-elf-as-default", **result})
    first = baseline["objects"][0]
    segment = first["segment"]
    changed = bytearray(raw)
    delta = 1 if segment["offset"] + segment["filesz"] + 1 <= len(raw) else -1
    require(segment["offset"] + delta >= 0, "cannot construct owner metadata PT_LOAD control")
    offset = segment["header_offset"] + 8
    struct.pack_into("<Q", changed, offset, segment["offset"] + delta)
    result = exact_refusal(lambda: inspect_owner_elf(bytes(changed), members, "selected"),
                           "owner metadata actual PT_LOAD bytes differ: " + OWNER_MEMBERS[0])
    records.append({"name": "owner-metadata-actual-PT_LOAD-mapping", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    require(len(records) == 7 and len({row["name"] for row in records}) == 7,
            "owner metadata ELF negative-control roster differs")
    return {"schema": "trnm.node-initialization-current.owner-metadata-elf-controls.v1",
            "status": "PASS", "cases": records, "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}
