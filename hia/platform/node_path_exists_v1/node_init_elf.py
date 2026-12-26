"""Strict twenty-one-member validation over the exact retained nineteen-member reader.

All prior initialization and filesystem checks remain in the retained readers.
This layer adds follow-symlink pathname existence with one private HIA step
and one transport. Directory sync remains a separately checked two-member archive.
Archive calibration is required before any current archive or product validation.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import struct

NINETEEN_READER_PATH = "hia/platform/node_marker_create_v1/node_init_elf.py"
NINETEEN_READER_PIN = (21821, "450fe2e4df803ebfbba0465366298a6c772abb69b540679625e07aa16775e32e")

def retained_reader():
    root = Path(__file__).absolute().parents[3]
    path = root / NINETEEN_READER_PATH
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("retained nineteen-member reader path is linked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("retained nineteen-member reader is not one regular file")
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != NINETEEN_READER_PIN:
        raise ValueError("retained nineteen-member reader identity differs")
    def frame(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    spec = importlib.util.spec_from_file_location("_path_exists_retained_nineteen_elf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if frame(before) != frame(path.stat()) or path.read_bytes() != raw:
        raise ValueError("retained nineteen-member reader changed during import")
    return module


NINETEEN = retained_reader()
SEVENTEEN, FIFTEEN, THIRTEEN, ELEVEN, NINE = (NINETEEN.SEVENTEEN, NINETEEN.FIFTEEN,
                                                   NINETEEN.THIRTEEN, NINETEEN.ELEVEN, NINETEEN.NINE)
SEVENTEEN_READER_PATH, SEVENTEEN_READER_PIN = NINETEEN.SEVENTEEN_READER_PATH, NINETEEN.SEVENTEEN_READER_PIN
FIFTEEN_READER_PATH, FIFTEEN_READER_PIN = NINETEEN.FIFTEEN_READER_PATH, NINETEEN.FIFTEEN_READER_PIN
THIRTEEN_READER_PATH, THIRTEEN_READER_PIN = NINETEEN.THIRTEEN_READER_PATH, NINETEEN.THIRTEEN_READER_PIN
ELEVEN_READER_PATH, ELEVEN_READER_PIN = NINETEEN.ELEVEN_READER_PATH, NINETEEN.ELEVEN_READER_PIN
NINE_READER_PATH, NINE_READER_PIN = NINETEEN.NINE_READER_PATH, NINETEEN.NINE_READER_PIN
METADATA_MEMBERS, METADATA_STEP, METADATA_ENTRY = NINETEEN.METADATA_MEMBERS, NINETEEN.METADATA_STEP, NINETEEN.METADATA_ENTRY
METADATA_TEXT_PINS, METADATA_SOURCE_PREFIX = NINETEEN.METADATA_TEXT_PINS, NINETEEN.METADATA_SOURCE_PREFIX
METADATA_EXECUTABLE_PINS, METADATA_CALL = NINETEEN.METADATA_EXECUTABLE_PINS, NINETEEN.METADATA_CALL
OPEN_MEMBERS, OPEN_STEP, OPEN_ENTRY = NINETEEN.OPEN_MEMBERS, NINETEEN.OPEN_STEP, NINETEEN.OPEN_ENTRY
OPEN_TEXT_PINS, OPEN_SOURCE_PREFIX = NINETEEN.OPEN_TEXT_PINS, NINETEEN.OPEN_SOURCE_PREFIX
OPEN_EXECUTABLE_PINS, OPEN_CALL = NINETEEN.OPEN_EXECUTABLE_PINS, NINETEEN.OPEN_CALL
PATH_METADATA_MEMBERS, PATH_METADATA_STEP, PATH_METADATA_ENTRY = NINETEEN.PATH_METADATA_MEMBERS, NINETEEN.PATH_METADATA_STEP, NINETEEN.PATH_METADATA_ENTRY
PATH_METADATA_TEXT_PINS, PATH_METADATA_SOURCE_PREFIX = NINETEEN.PATH_METADATA_TEXT_PINS, NINETEEN.PATH_METADATA_SOURCE_PREFIX
PATH_METADATA_EXECUTABLE_PINS, PATH_METADATA_CALL = NINETEEN.PATH_METADATA_EXECUTABLE_PINS, NINETEEN.PATH_METADATA_CALL
OWNER_LOCK_MEMBERS, OWNER_LOCK_STEP, OWNER_LOCK_ENTRY = NINETEEN.OWNER_LOCK_MEMBERS, NINETEEN.OWNER_LOCK_STEP, NINETEEN.OWNER_LOCK_ENTRY
OWNER_LOCK_TEXT_PINS, OWNER_LOCK_SOURCE_PREFIX = NINETEEN.OWNER_LOCK_TEXT_PINS, NINETEEN.OWNER_LOCK_SOURCE_PREFIX
OWNER_LOCK_EXECUTABLE_PINS, OWNER_LOCK_CALL = NINETEEN.OWNER_LOCK_EXECUTABLE_PINS, NINETEEN.OWNER_LOCK_CALL
CREATE_MEMBERS, CREATE_STEP, CREATE_ENTRY = NINETEEN.CREATE_MEMBERS, NINETEEN.CREATE_STEP, NINETEEN.CREATE_ENTRY
CREATE_TEXT_PINS, CREATE_SOURCE_PREFIX = NINETEEN.CREATE_TEXT_PINS, NINETEEN.CREATE_SOURCE_PREFIX
CREATE_EXECUTABLE_PINS, CREATE_CALL = NINETEEN.CREATE_EXECUTABLE_PINS, NINETEEN.CREATE_CALL
Elf, require, identity, pin = NINETEEN.Elf, NINETEEN.require, NINETEEN.identity, NINETEEN.pin
manifest_state, exact_refusal = NINETEEN.manifest_state, NINETEEN.exact_refusal
COMPILER_SHA = NINETEEN.COMPILER_SHA
STEP, CLEANUP_STEP, TRANSPORT = NINETEEN.STEP, NINETEEN.CLEANUP_STEP, NINETEEN.TRANSPORT
MARKER_ENTRY, PATH_ENTRY = NINETEEN.MARKER_ENTRY, NINETEEN.PATH_ENTRY
GUARD_ENTRY, SCHEMA_ENTRY = NINETEEN.GUARD_ENTRY, NINETEEN.SCHEMA_ENTRY
SCHEMA = "trnm.node-init-io.complete-path-exists-static-publication.v12"
EXISTS_MEMBERS = ("node_path_exists_step.o", "node_path_exists_transport.o")
EXISTS_STEP = "trnm_node_path_exists_step_hia_v1"
EXISTS_ENTRY = "trnm_node_path_exists_hia_v1"
MEMBERS = NINETEEN.MEMBERS + EXISTS_MEMBERS
PUBLIC = NINETEEN.PUBLIC + (EXISTS_ENTRY,)
STEPS = NINETEEN.STEPS + (EXISTS_STEP,)
EXISTS_CALL = dict(offset=119, relocation="R_X86_64_PLT32", addend=-4, target=EXISTS_STEP)
CALLS = {**NINETEEN.CALLS, EXISTS_MEMBERS[1]: EXISTS_CALL}
PINS = {**NINETEEN.PINS,
    EXISTS_MEMBERS[0]: (18400, "82351819a6926db84d611c06e637937e9195335b6029b57926241922555d0b11"),
    EXISTS_MEMBERS[1]: (1496, "0f0477553cebc83eaca5c766b3ea96a9a2b206d38d863625823f163683ad67ab"),
}
EXISTS_TEXT_PINS = {
    EXISTS_MEMBERS[0]: (17786, "a418b2dbe6c42db35c4013050e995a2d992fac95f9cb64c98d41284d8684407b"),
    EXISTS_MEMBERS[1]: (623, "47c33c87c7047ecf7f094d3f88f178c5d732c83f7b30a15bcf01abfb16fab6ba"),
}
ARCHIVE_PIN = (197568, "617f95d32cacd171f2875439490ddf7e4eafd518917a719da83a79041c0a0e91")
HEX_PIN = (395137, "7db573a9b3d418f56b8369027b529b463c3509bc8416b2f53e2bad6ea3002933")
NINETEEN_HEX_PIN = NINETEEN.HEX_PIN
EXISTS_SOURCE_PREFIX = "hia/platform/node_path_exists_v1/"
EXISTS_EXECUTABLE_PINS = {
    EXISTS_SOURCE_PREFIX + "step.hepta": (18008, "8b6a1d3b5111d2d8b140b9da9912602797b78816debade4b1f9a384359daf669"),
    EXISTS_SOURCE_PREFIX + "linux_x64.S": (3459, "2cde0a655be65a1a3584db854b15ec07fc7e8b3c434809ad97d6385128a0fe5c"),
}

def measured_archive_pins():
    require(isinstance(ARCHIVE_PIN, tuple) and len(ARCHIVE_PIN) == 2
            and isinstance(HEX_PIN, tuple) and len(HEX_PIN) == 2,
            "path-exists archive calibration is pending")
    return ARCHIVE_PIN, HEX_PIN

def ar_members(raw):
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
        require(name in MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == MEMBERS, "archive member roster differs")
    return result

def validate_nineteen_predecessor(manifest):
    prior = manifest.get("prior_nineteen_manifest")
    manifest_state(prior, NINETEEN.SCHEMA)
    NINETEEN.validate_seventeen_predecessor(prior)
    require(manifest.get("prior_nineteen_archive_unchanged") is True,
            "nineteen-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": NINETEEN.ARCHIVE_PIN[0], "sha256": NINETEEN.ARCHIVE_PIN[1]}
            and prior.get("archive_hex") == {"bytes": NINETEEN_HEX_PIN[0], "sha256": NINETEEN_HEX_PIN[1]},
            "nineteen-member predecessor archive identity differs")
    require(prior.get("member_order") == list(NINETEEN.MEMBERS)
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in NINETEEN.MEMBERS},
            "nineteen-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(NINETEEN.PUBLIC)
            and prior.get("private_step_symbols") == list(NINETEEN.STEPS)
            and prior.get("transport_calls") == NINETEEN.CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "nineteen-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "nineteen-member predecessor compiler identity differs")
    require("actual_published_parent" in manifest and manifest["actual_published_parent"] is None,
            "static path-exists emission makes a published-parent claim")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "nineteen-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    path_exists_sources = {EXISTS_SOURCE_PREFIX + name for name in
                        ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py")}
    require(isinstance(old_sources, dict) and len(old_sources) == 43
            and isinstance(sources, dict) and len(sources) == 47
            and set(sources) - set(old_sources) == path_exists_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "nineteen-member predecessor source binding was changed or reduced")
    for name, expected in EXISTS_EXECUTABLE_PINS.items():
        require(sources.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "path-exists executable source identity differs: " + name)
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step",
                "node_init_marker_validation", "node_init_path_validation",
                "node_init_guard_validation", "node_init_schema_validation",
                "node_marker_metadata_statx_step", "node_marker_open_step",
                "node_path_metadata_statx_step", "node_owner_lock_step", "node_marker_create_step"}
            and isinstance(builds, dict)
            and set(builds) == set(old_builds) | {"node_path_exists_step"}
            and all(builds.get(name) == value for name, value in old_builds.items()),
            "nineteen-member predecessor build records were changed or reduced")
    owner = builds["node_path_exists_step"]
    original = {"bytes": 18368, "sha256": "2e8fa3abd36a67bb23afaa774e53e4a08e75d81936ee60cb403314727224aff2"}
    require(owner.get("original") == original
            and owner.get("renamed") == {"bytes": PINS[EXISTS_MEMBERS[0]][0],
                                         "sha256": PINS[EXISTS_MEMBERS[0]][1]}
            and owner.get("export") == EXISTS_STEP, "path-exists owner build record differs")
    receipt = owner.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"],
            "path-exists owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "path-exists owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    source = EXISTS_SOURCE_PREFIX + "step.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "path-exists registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[source]["sha256"]
            and chain.get("composed_source_sha256") == sources[source]["sha256"]
            and chain.get("inputs") == [
                {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "path-exists emission does not bind its complete current source closure")
    # The complete retained marker-create predecessor checks ran before this layer.

def validate_archive(encoded, manifest):
    measured_archive_pins()
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_nineteen_predecessor(manifest)
    require(identity(encoded) == manifest.get("archive_hex"), "native archive hex identity differs")
    try:
        require(encoded.endswith(b"\n") and encoded.count(b"\n") == 1, "native archive hex framing differs")
        raw = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("native archive hex encoding differs") from error
    require(encoded == raw.hex().encode("ascii") + b"\n", "native archive hex is not canonical")
    pin(raw, ARCHIVE_PIN, "reviewed native archive bytes differ")
    require(identity(raw) == manifest.get("archive"), "native archive manifest identity differs")
    members = ar_members(raw)
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY}, {METADATA_STEP}, {METADATA_ENTRY}, {OPEN_STEP}, {OPEN_ENTRY}, {PATH_METADATA_STEP}, {PATH_METADATA_ENTRY}, {OWNER_LOCK_STEP}, {OWNER_LOCK_ENTRY}, {CREATE_STEP}, {CREATE_ENTRY}, {EXISTS_STEP}, {EXISTS_ENTRY})
    for name, declared in zip(MEMBERS, expected_defined):
        body = members[name]
        pin(body, PINS[name], "reviewed native object bytes differ: " + name)
        row = manifest["archive_members"][name]
        parsed = Elf(body)
        require(parsed.kind == 1, "native archive member is not ET_REL")
        text = parsed.section(".text")
        if name in METADATA_TEXT_PINS:
            pin(parsed.bytes(text), METADATA_TEXT_PINS[name], "complete metadata object text differs: " + name)
        if name in OPEN_TEXT_PINS:
            pin(parsed.bytes(text), OPEN_TEXT_PINS[name], "complete open object text differs: " + name)
        if name in PATH_METADATA_TEXT_PINS:
            pin(parsed.bytes(text), PATH_METADATA_TEXT_PINS[name], "complete pathname-metadata object text differs: " + name)
        if name in OWNER_LOCK_TEXT_PINS:
            pin(parsed.bytes(text), OWNER_LOCK_TEXT_PINS[name], "complete owner-lock object text differs: " + name)
        if name in CREATE_TEXT_PINS:
            pin(parsed.bytes(text), CREATE_TEXT_PINS[name], "complete marker-create object text differs: " + name)
        if name in EXISTS_TEXT_PINS:
            pin(parsed.bytes(text), EXISTS_TEXT_PINS[name], "complete path-exists object text differs: " + name)
        require(identity(body) == row.get("object") and identity(parsed.bytes(text)) == row.get("text"),
                "native object manifest text differs: " + name)
        actual = {s["name"] for s in parsed.symbols if s["section"] != 0 and s["info"] >> 4 in (1, 2)}
        require(actual == declared and set(row.get("defined_symbols", [])) == declared,
                "native object export roster differs: " + name)
        relocs = {s["name"]: identity(parsed.bytes(s)) for s in parsed.sections
                  if s["type"] in (4, 9) and s["size"]}
        require(relocs == row.get("relocation_sections"), "native object relocation identity differs")
        actual_relocations = parsed.relocations(text)
        if name in CALLS:
            call = CALLS[name]
            require(actual_relocations == [dict(offset=call["offset"], type=4, symbol=call["target"], addend=-4)],
                    "native transport object relocation differs: " + name)
        else:
            require(not relocs and not actual_relocations, "pure HIA object gained a relocation")
    return raw, members

def inspect_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown Node artifact role")
    require(tuple(members) == MEMBERS, "complete twenty-one-member inspection roster differs")
    prior = NINETEEN.inspect_elf(raw, {name: members[name] for name in NINETEEN.MEMBERS}, mode)
    linked = Elf(raw)
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection({EXISTS_ENTRY, EXISTS_STEP}),
                "default ELF contains Node initialization HIA symbols")
        return prior
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1,
            "native text section is not executable read-only")
    rows = list(prior["objects"])
    for name, anchor in zip(EXISTS_MEMBERS, (EXISTS_STEP, EXISTS_ENTRY)):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        pin(parsed.bytes(text), EXISTS_TEXT_PINS[name], "complete path-exists object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        require(0 <= original_symbol["value"] < text["size"],
                "path-exists entry is outside its complete original text")
        start = selected_symbol["value"] - original_symbol["value"]
        expected = bytearray(parsed.bytes(text))
        relocations = parsed.relocations(text)
        require(len(relocations) == (1 if name in CALLS else 0), "native relocation count differs")
        for relocation in relocations:
            call = CALLS[name]
            require(relocation == dict(offset=call["offset"], type=4, symbol=call["target"], addend=-4),
                    "native transport relocation differs")
            off = relocation["offset"]
            require(expected[off - 1] == 0xe8, "native transport CALL opcode differs")
            destination = linked.symbol(call["target"])["value"]
            displacement = destination - 4 - (start + off)
            require(-(1 << 31) <= displacement < (1 << 31), "native transport CALL exceeds signed rel32")
            struct.pack_into("<i", expected, off, displacement)
            relocation["resolved_target"] = destination
        require(target_text["address"] <= start
                and start + len(expected) <= target_text["address"] + target_text["size"],
                "native text exceeds linked executable section")
        offset = target_text["offset"] + start - target_text["address"]
        require(raw[offset:offset + len(expected)] == expected, "native text differs: " + name)
        segments = [segment for segment in linked.segments
                    if segment["type"] == 1 and segment["vaddr"] <= start
                    and start + len(expected) <= segment["vaddr"] + segment["filesz"]]
        require(len(segments) == 1 and segments[0]["flags"] == 5,
                "native text lacks one complete R-X PT_LOAD mapping")
        segment = segments[0]
        mapped = segment["offset"] + start - segment["vaddr"]
        require(raw[mapped:mapped + len(expected)] == expected,
                "native actual PT_LOAD bytes differ: " + name)
        rows.append(dict(member=name, anchor=anchor, address=start, file_offset=offset,
                         complete_text=identity(bytes(expected)), mapped_file_offset=mapped,
                         segment=segment, relocations=relocations))
    require(tuple(row["member"] for row in rows) == MEMBERS,
            "complete twenty-one-member inspection roster differs")
    return {"mode": mode, "elf": identity(raw), "objects": rows}
