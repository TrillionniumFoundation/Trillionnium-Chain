"""Validate the separate database-metadata archive and its actual linked ELF bytes.

The retained 29-member initialization and 2-member directory-sync readers stay
unchanged. No artifact mutation control is written to disk or executed.
"""
from __future__ import annotations
import json
from pathlib import PurePosixPath
import re
import struct
from node_init_elf import Elf, COMPILER_SHA, exact_refusal, identity, pin, require

DB_MEMBERS = ("node_db_metadata_statx_step.o", "node_db_metadata_statx_transport.o")
DB_STEP = "trnm_node_db_metadata_statx_step_hia_v1"
DB_PUBLIC = "trnm_node_db_metadata_statx_hia_v1"
DB_ARCHIVE = (23396, "c50763fd263b6d6ab294278900c8fd1acedeb815e38fe51d9d480229d7bcd64f")
DB_HEX = (46793, "4c1df8801b6b4efd4d788f261d9527bf21bc554b750039964c3408d9f89e86e1")
DB_PINS = {
    DB_MEMBERS[0]: (21152, "cef412b767ce70b03a5d0c62cde0ab7ca86dee212e959d4ef15c7e076b90a543"),
    DB_MEMBERS[1]: (1840, "6320fb5bb6249caeabc330d21720589a7419fcad2bcacc16eeb9a6f6832d735b"),
}
DB_TEXT = {
    DB_MEMBERS[0]: (20529, "c872a3810e20dba02c92e39eb5217331f524ffd3f5186ffc88b7d09650ced518"),
    DB_MEMBERS[1]: (950, "ce8c1c940712060aa7ade6e5c3f1b8cae7b356cc6c8b44b24a222edf867ee395"),
}
DB_CALL = {"offset": 119, "type": 4, "symbol": DB_STEP, "addend": -4}
DB_ORIGINAL = {"bytes": 21112, "sha256": "00fd4e3d917b4b6aa057621e0e8d88c54210ecd7ed61a9637982a910c3fbeb13"}
DB_SCHEMA = "trnm.node-database-metadata.static-publication.v1"

PREFIX = "hia/platform/node_db_metadata_statx_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
DB_MANIFEST_PATH = NATIVE + "node_db_metadata_statx_selfhost.manifest.json"
DB_HEX_PATH = NATIVE + "node_db_metadata_statx_selfhost.hex"
DB_BINDING_PATH = NATIVE + "node_db_metadata_statx_binding.rs"
DB_GENERATED = (DB_HEX_PATH, DB_MANIFEST_PATH, DB_BINDING_PATH)
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_db_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_db_metadata_statx.rs",
    "hia/platform/node_initialization_current_v1/source_census.py",
)
REQUIRED_SOURCES = set(REQUIRED_CALLERS) | {
    PREFIX + name for name in ("step.hepta", "linux_x64.S", "static_build.py", "CONTRACT.md")
} | {
    "hia/components.json", "hia/toolchain.lock.json", "hia/tools/toolchain.py",
    "hia/platform/node_init_io_v1/static_build.py",
    "hia/tests/rust_node_db_metadata_statx_step.rs",
    "hia/tests/rust_node_db_metadata_statx_filesystem.rs",
}
ALL_GENERATED = set(DB_GENERATED) | {
    NATIVE + name + suffix for name in ("node_init_io", "node_directory_sync")
    for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
}

def db_members(raw):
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
        require(name in DB_MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == DB_MEMBERS, "archive member roster differs")
    return result

def validate_db_archive(encoded, manifest, expected_sources=None):
    require(isinstance(manifest, dict) and manifest.get("schema") == DB_SCHEMA
            and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "database metadata publication state differs")
    require(manifest.get("target") == "x86_64-linux-gnu"
            and manifest.get("profile") == "selfhost"
            and manifest.get("compiler") == {"bytes": 673903, "sha256": COMPILER_SHA},
            "database metadata publication target or compiler differs")
    require(manifest.get("source_interval_unchanged") is True
            and manifest.get("minimum_caller_binding_present") is True
            and manifest.get("native_io_executed_by_this_build") is False
            and manifest.get("whole_node_qualified") is False
            and manifest.get("production_activation") is False,
            "database metadata publication scope differs")
    require(manifest.get("member_order") == list(DB_MEMBERS)
            and set(manifest.get("archive_members", {})) == set(DB_MEMBERS)
            and manifest.get("public_symbol") == DB_PUBLIC
            and manifest.get("private_step_symbol") == DB_STEP,
            "database metadata publication member or symbol roster differs")
    require(manifest.get("transport_call") == {
                "offset": 119, "relocation": "R_X86_64_PLT32",
                "addend": -4, "target": DB_STEP},
            "database metadata publication transport contract differs")
    require(re.fullmatch(rb"[0-9a-f]+\n", encoded) is not None,
            "database metadata archive hex framing differs")
    try:
        archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("database metadata archive hex encoding differs") from error
    require(encoded == archive.hex().encode("ascii") + b"\n",
            "database metadata archive hex is not canonical")
    pin(encoded, DB_HEX, "reviewed database metadata archive hex differs")
    pin(archive, DB_ARCHIVE, "reviewed database metadata archive bytes differ")
    require(identity(archive) == manifest.get("archive")
            and identity(encoded) == manifest.get("archive_hex"),
            "database metadata archive manifest identity differs")
    members = db_members(archive)
    for name, symbol in zip(DB_MEMBERS, (DB_STEP, DB_PUBLIC)):
        body = members[name]
        pin(body, DB_PINS[name], "reviewed database metadata object differs: " + name)
        parsed = Elf(body)
        require(parsed.kind == 1, "database metadata archive member is not ET_REL")
        text = parsed.section(".text")
        pin(parsed.bytes(text), DB_TEXT[name], "reviewed database metadata object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text",
                        "database metadata object contains unexpected allocated section")
        actual = {s["name"] for s in parsed.symbols
                  if s["section"] != 0 and s["info"] >> 4 in (1, 2)}
        undefined = {s["name"] for s in parsed.symbols
                     if s["section"] == 0 and s["info"] >> 4 in (1, 2)}
        require(actual == {symbol}
                and undefined == ({DB_STEP} if name == DB_MEMBERS[1] else set()),
                "database metadata object symbol closure differs")
        row = manifest["archive_members"][name]
        require(row.get("object") == identity(body)
                and row.get("text") == identity(parsed.bytes(text))
                and row.get("defined_symbols") == [symbol],
                "database metadata object manifest differs")
        relocations = {s["name"]: identity(parsed.bytes(s)) for s in parsed.sections
                       if s["type"] in (4, 9) and s["size"]}
        require(relocations == row.get("relocation_sections"),
                "database metadata relocation section binding differs")
        require(parsed.relocations(text) ==
                ([DB_CALL] if name == DB_MEMBERS[1] else []),
                "database metadata relocation contract differs")
        if name == DB_MEMBERS[0]:
            require(not relocations, "database metadata HIA object gained an external relocation")
    receipt = manifest.get("step_receipt", {})
    require(manifest.get("original_step") == DB_ORIGINAL
            and receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == DB_ORIGINAL["bytes"]
            and receipt.get("artifact_sha256") == DB_ORIGINAL["sha256"]
            and receipt.get("object_sha256") == DB_ORIGINAL["sha256"],
            "database metadata original emission receipt differs")
    require(receipt.get("claims") == {
                "direct_machine_code": True, "external_linker_used": False,
                "fallback_used": False, "python_emitter_used": False,
                "self_hosted": True, "whole_native_delivery_qualified": False},
            "database metadata emission claim scope differs")
    sources = source_bindings(manifest)
    if expected_sources is not None:
        require(sources == expected_sources,
                "database metadata publication does not bind the complete actual input map")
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
            "database metadata emission does not bind its complete current source closure")
    return archive, members

def source_bindings(manifest):
    sources = manifest.get("sources")
    require(isinstance(sources, dict) and REQUIRED_SOURCES <= set(sources)
            and not ALL_GENERATED.intersection(sources),
            "database metadata source roster is incomplete or cyclic")
    for name, value in sources.items():
        require(isinstance(name, str) and name
                and not PurePosixPath(name).is_absolute()
                and PurePosixPath(name).as_posix() == name
                and ".." not in PurePosixPath(name).parts
                and isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and value["bytes"] >= 0
                and isinstance(value["sha256"], str)
                and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
                "database metadata source binding shape differs")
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
    lines = ["// Generated from the actual database metadata static build.\n"]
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
    """Bind the third archive to the original, unmodified Cargo event and stdout."""
    library = "trnm_node_db_metadata_statx_hia_" + manifest["archive"]["sha256"][:16]
    links = [item for item in event.get("linked_libs", [])
             if "trnm_node_db_metadata_statx_hia_" in item]
    prefix = "cargo:rustc-link-lib=static=trnm_node_db_metadata_statx_hia_"
    output = raw_output.decode("utf-8").splitlines()
    lines = [line for line in output if line.startswith(prefix)]
    require(mode in ("default", "selected"), "unknown database metadata Cargo mode")
    if mode == "default":
        require(not links and not lines,
                "default build selected database metadata native archive")
        return {"native_selection_absent": True}
    require(links == ["static=" + library]
            and lines == ["cargo:rustc-link-lib=static=" + library],
            "database metadata selected library or raw build stdout differs")
    from pathlib import Path
    candidates = []
    for search in searches:
        path = Path(search.removeprefix("native="))
        require(path.is_absolute() and path.resolve() == path
                and path.is_relative_to(target_root),
                "database metadata link search leaves dedicated target")
        candidate = path / ("lib" + library + ".a")
        if candidate.exists():
            candidate = regular(candidate)
            if candidate not in candidates:
                candidates.append(candidate)
    require(len(candidates) == 1,
            "database metadata linked archive is missing or duplicated")
    raw = candidates[0].read_bytes()
    require(raw == archive, "actual linked database metadata archive differs")
    copied = evidence / "linked-database-metadata-native.a"
    copied.write_bytes(raw)
    return {"library": library, "archive": {
        "path": str(candidates[0]), "captured_path": str(copied), **identity(raw)}}



def inspect_db_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown database metadata artifact role")
    require(tuple(members) == DB_MEMBERS, "complete database metadata inspection roster differs")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "database metadata artifact is not executable ELF")
    names = {s["name"] for s in linked.symbols}
    if mode == "default":
        require(not names.intersection({DB_STEP, DB_PUBLIC}),
                "default ELF contains database-metadata HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    target = linked.section(".text")
    require(target["flags"] & 4 and not target["flags"] & 1,
            "database metadata text section is not executable read-only")
    rows = []
    for name, anchor in zip(DB_MEMBERS, (DB_STEP, DB_PUBLIC)):
        pin(members[name], DB_PINS[name], "reviewed database metadata object differs: " + name)
        obj = Elf(members[name])
        text = obj.section(".text")
        original = obj.symbol(anchor)
        selected = linked.symbol(anchor)
        require(original["section"] == text["index"]
                and 0 <= original["value"] < text["size"]
                and selected["section"] == target["index"],
                "database metadata entry section or offset differs")
        start = selected["value"] - original["value"]
        wanted = bytearray(obj.bytes(text))
        relocations = obj.relocations(text)
        require(relocations == ([DB_CALL] if name == DB_MEMBERS[1] else []),
                "database metadata relocation contract differs")
        for relocation in relocations:
            offset = relocation["offset"]
            require(wanted[offset - 1] == 0xe8, "database metadata transport CALL opcode differs")
            destination = linked.symbol(DB_STEP)["value"]
            displacement = destination - 4 - (start + offset)
            require(-(1 << 31) <= displacement < (1 << 31),
                    "database metadata transport CALL exceeds signed rel32")
            struct.pack_into("<i", wanted, offset, displacement)
            relocation["resolved_target"] = destination
        require(target["address"] <= start
                and start + len(wanted) <= target["address"] + target["size"],
                "database metadata text exceeds linked executable section")
        offset = target["offset"] + start - target["address"]
        require(raw[offset:offset + len(wanted)] == wanted,
                "database metadata native text differs: " + name)
        segments = [p for p in linked.segments if p["type"] == 1 and p["vaddr"] <= start
                    and start + len(wanted) <= p["vaddr"] + p["filesz"]]
        require(len(segments) == 1 and segments[0]["flags"] == 5,
                "database metadata text lacks one complete R-X PT_LOAD mapping")
        segment = segments[0]
        mapped = segment["offset"] + start - segment["vaddr"]
        require(raw[mapped:mapped + len(wanted)] == wanted,
                "database metadata actual PT_LOAD bytes differ: " + name)
        rows.append({"member": name, "anchor": anchor, "address": start,
                     "file_offset": offset, "mapped_file_offset": mapped,
                     "complete_text": identity(bytes(wanted)), "segment": segment,
                     "relocations": relocations})
    return {"mode": mode, "elf": identity(raw), "objects": rows}


def db_mutation_controls(raw, members):
    baseline = inspect_db_elf(raw, members, "selected")
    parsed = Elf(raw)
    records = []
    for row in baseline["objects"]:
        changed = bytearray(raw)
        offset = row["file_offset"]
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_db_elf(data, members, "selected"),
            "database metadata native text differs: " + row["member"])
        records.append({"name": "complete-text-" + row["member"],
                        "mutation_offset": offset, "mutant": identity(bytes(changed)), **result})
    transport = baseline["objects"][1]
    changed = bytearray(raw)
    offset = transport["file_offset"] + DB_CALL["offset"]
    changed[offset] ^= 1
    result = exact_refusal(
        lambda: inspect_db_elf(bytes(changed), members, "selected"),
        "database metadata native text differs: " + DB_MEMBERS[1])
    records.append({"name": "resolved-database-metadata-transport-call", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    symtab = parsed.section(".symtab")
    for name in (DB_STEP, DB_PUBLIC):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        result = exact_refusal(
            lambda data=bytes(changed): inspect_db_elf(data, members, "selected"),
            "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "mutant": identity(bytes(changed)), **result})
    result = exact_refusal(lambda: inspect_db_elf(raw, members, "default"),
                           "default ELF contains database-metadata HIA symbols")
    records.append({"name": "selected-database-metadata-elf-as-default", **result})
    first = baseline["objects"][0]
    segment = first["segment"]
    changed = bytearray(raw)
    delta = 1 if segment["offset"] + segment["filesz"] + 1 <= len(raw) else -1
    require(segment["offset"] + delta >= 0, "cannot construct database metadata PT_LOAD control")
    offset = segment["header_offset"] + 8
    struct.pack_into("<Q", changed, offset, segment["offset"] + delta)
    result = exact_refusal(lambda: inspect_db_elf(bytes(changed), members, "selected"),
                           "database metadata actual PT_LOAD bytes differ: " + DB_MEMBERS[0])
    records.append({"name": "database-metadata-actual-PT_LOAD-mapping", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    require(len(records) == 7 and len({row["name"] for row in records}) == 7,
            "database metadata ELF negative-control roster differs")
    return {"schema": "trnm.node-initialization-current.database-metadata-elf-controls.v1",
            "status": "PASS", "cases": records, "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}
