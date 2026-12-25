"""Strict seventeen-member validation over the exact retained fifteen-member reader.

The nine-member initialization, descriptor metadata, marker-open and pathname
metadata checks remain in the retained readers. This layer adds ordinary owner
open/flock acquisition with one private step and one transport. Directory sync
remains a separately checked two-member archive.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import struct

FIFTEEN_READER_PATH = "hia/platform/node_path_metadata_statx_v1/node_init_elf.py"
FIFTEEN_READER_PIN = (20187, "2d1a84c8b81308ebd049df13ccfa33e831888911c164b6278edf9fc1ea08219d")

def retained_reader():
    root = Path(__file__).absolute().parents[3]
    path = root / FIFTEEN_READER_PATH
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("retained fifteen-member reader path is linked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("retained fifteen-member reader is not one regular file")
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != FIFTEEN_READER_PIN:
        raise ValueError("retained fifteen-member reader identity differs")
    def frame(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    spec = importlib.util.spec_from_file_location("_owner_lock_retained_fifteen_elf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if frame(before) != frame(path.stat()) or path.read_bytes() != raw:
        raise ValueError("retained fifteen-member reader changed during import")
    return module


FIFTEEN = retained_reader()
THIRTEEN, ELEVEN, NINE = FIFTEEN.THIRTEEN, FIFTEEN.ELEVEN, FIFTEEN.NINE
THIRTEEN_READER_PATH, THIRTEEN_READER_PIN = FIFTEEN.THIRTEEN_READER_PATH, FIFTEEN.THIRTEEN_READER_PIN
ELEVEN_READER_PATH, ELEVEN_READER_PIN = FIFTEEN.ELEVEN_READER_PATH, FIFTEEN.ELEVEN_READER_PIN
NINE_READER_PATH, NINE_READER_PIN = FIFTEEN.NINE_READER_PATH, FIFTEEN.NINE_READER_PIN
METADATA_MEMBERS, METADATA_STEP, METADATA_ENTRY = FIFTEEN.METADATA_MEMBERS, FIFTEEN.METADATA_STEP, FIFTEEN.METADATA_ENTRY
METADATA_TEXT_PINS, METADATA_SOURCE_PREFIX = FIFTEEN.METADATA_TEXT_PINS, FIFTEEN.METADATA_SOURCE_PREFIX
METADATA_EXECUTABLE_PINS, METADATA_CALL = FIFTEEN.METADATA_EXECUTABLE_PINS, FIFTEEN.METADATA_CALL
OPEN_MEMBERS, OPEN_STEP, OPEN_ENTRY = FIFTEEN.OPEN_MEMBERS, FIFTEEN.OPEN_STEP, FIFTEEN.OPEN_ENTRY
OPEN_TEXT_PINS, OPEN_SOURCE_PREFIX = FIFTEEN.OPEN_TEXT_PINS, FIFTEEN.OPEN_SOURCE_PREFIX
OPEN_EXECUTABLE_PINS, OPEN_CALL = FIFTEEN.OPEN_EXECUTABLE_PINS, FIFTEEN.OPEN_CALL
PATH_METADATA_MEMBERS, PATH_METADATA_STEP, PATH_METADATA_ENTRY = FIFTEEN.PATH_METADATA_MEMBERS, FIFTEEN.PATH_METADATA_STEP, FIFTEEN.PATH_METADATA_ENTRY
PATH_METADATA_TEXT_PINS, PATH_METADATA_SOURCE_PREFIX = FIFTEEN.PATH_METADATA_TEXT_PINS, FIFTEEN.PATH_METADATA_SOURCE_PREFIX
PATH_METADATA_EXECUTABLE_PINS, PATH_METADATA_CALL = FIFTEEN.PATH_METADATA_EXECUTABLE_PINS, FIFTEEN.PATH_METADATA_CALL
Elf, require, identity, pin = FIFTEEN.Elf, FIFTEEN.require, FIFTEEN.identity, FIFTEEN.pin
manifest_state, exact_refusal = FIFTEEN.manifest_state, FIFTEEN.exact_refusal
COMPILER_SHA = FIFTEEN.COMPILER_SHA
STEP, CLEANUP_STEP, TRANSPORT = FIFTEEN.STEP, FIFTEEN.CLEANUP_STEP, FIFTEEN.TRANSPORT
MARKER_ENTRY, PATH_ENTRY = FIFTEEN.MARKER_ENTRY, FIFTEEN.PATH_ENTRY
GUARD_ENTRY, SCHEMA_ENTRY = FIFTEEN.GUARD_ENTRY, FIFTEEN.SCHEMA_ENTRY
SCHEMA = "trnm.node-init-io.complete-owner-lock-static-publication.v10"
OWNER_LOCK_MEMBERS = ("node_owner_lock_step.o", "node_owner_lock_transport.o")
OWNER_LOCK_STEP = "trnm_node_owner_lock_step_hia_v1"
OWNER_LOCK_ENTRY = "trnm_node_owner_lock_hia_v1"
MEMBERS = FIFTEEN.MEMBERS + OWNER_LOCK_MEMBERS
PUBLIC = FIFTEEN.PUBLIC + (OWNER_LOCK_ENTRY,)
STEPS = FIFTEEN.STEPS + (OWNER_LOCK_STEP,)
OWNER_LOCK_CALL = dict(offset=131, relocation="R_X86_64_PLT32", addend=-4, target=OWNER_LOCK_STEP)
CALLS = {**FIFTEEN.CALLS, OWNER_LOCK_MEMBERS[1]: OWNER_LOCK_CALL}
PINS = {**FIFTEEN.PINS,
    OWNER_LOCK_MEMBERS[0]: (14424, "d95015485a7c10b41432d0abddf9ecde6c9bd0046e73a2a264816855863c6df5"),
    OWNER_LOCK_MEMBERS[1]: (1984, "fa06f1008cf474b428fda3546811ccf740d4ba10b27d70977bfcee49752b655f"),
}
OWNER_LOCK_TEXT_PINS = {
    OWNER_LOCK_MEMBERS[0]: (13811, "b65ab4cf3e42d03c3ed2d2bcc833296f578610e200c33bd8e0fc3bbf388d91dc"),
    OWNER_LOCK_MEMBERS[1]: (1111, "2319b0914b4d47afb2094ecfa407a03cc3f22936d12d85602faa7bf42f85fed6"),
}
ARCHIVE_PIN = (164812, "0fa92c004a09ecfab932d7c42996cc69359395fb0e268d63117f7f8ad72202f7")
HEX_PIN = (329625, "722f4b643a803cc86ff20cff9abab4ba7820ec6a733da9cd3b1367efc798a161")
FIFTEEN_HEX_PIN = FIFTEEN.HEX_PIN
OWNER_LOCK_SOURCE_PREFIX = "hia/platform/node_owner_lock_v1/"
OWNER_LOCK_EXECUTABLE_PINS = {
    OWNER_LOCK_SOURCE_PREFIX + "step.hepta": (14472, "6ad0fd61ea627ca84cb8de8af5f6759c93c580a95817de194de47ea6cc80a107"),
    OWNER_LOCK_SOURCE_PREFIX + "linux_x64.S": (6288, "45b45c05f1bbe4b50f1c6accff7b7ee3cb9bad866194cc247623508ae15a37a7"),
}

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

def validate_fifteen_predecessor(manifest):
    prior = manifest.get("prior_fifteen_manifest")
    manifest_state(prior, FIFTEEN.SCHEMA)
    FIFTEEN.validate_thirteen_predecessor(prior)
    require(manifest.get("prior_fifteen_archive_unchanged") is True,
            "fifteen-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": FIFTEEN.ARCHIVE_PIN[0], "sha256": FIFTEEN.ARCHIVE_PIN[1]}
            and prior.get("archive_hex") == {"bytes": FIFTEEN_HEX_PIN[0], "sha256": FIFTEEN_HEX_PIN[1]},
            "fifteen-member predecessor archive identity differs")
    require(prior.get("member_order") == list(FIFTEEN.MEMBERS)
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in FIFTEEN.MEMBERS},
            "fifteen-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(FIFTEEN.PUBLIC)
            and prior.get("private_step_symbols") == list(FIFTEEN.STEPS)
            and prior.get("transport_calls") == FIFTEEN.CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "fifteen-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "fifteen-member predecessor compiler identity differs")
    require("actual_published_parent" in manifest and manifest["actual_published_parent"] is None,
            "static owner-lock emission makes a published-parent claim")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "fifteen-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    owner_lock_sources = {OWNER_LOCK_SOURCE_PREFIX + name for name in
                        ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py")}
    require(isinstance(old_sources, dict) and len(old_sources) == 35
            and isinstance(sources, dict) and len(sources) == 39
            and set(sources) - set(old_sources) == owner_lock_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "fifteen-member predecessor source binding was changed or reduced")
    for name, expected in OWNER_LOCK_EXECUTABLE_PINS.items():
        require(sources.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "owner-lock executable source identity differs: " + name)
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step",
                "node_init_marker_validation", "node_init_path_validation",
                "node_init_guard_validation", "node_init_schema_validation",
                "node_marker_metadata_statx_step", "node_marker_open_step",
                "node_path_metadata_statx_step"}
            and isinstance(builds, dict)
            and set(builds) == set(old_builds) | {"node_owner_lock_step"}
            and all(builds.get(name) == value for name, value in old_builds.items()),
            "fifteen-member predecessor build records were changed or reduced")
    owner = builds["node_owner_lock_step"]
    original = {"bytes": 14392, "sha256": "1a4c0afcfea4b4d22a98445976202049e7671226fbbf957bce161f8dcb871ff3"}
    require(owner.get("original") == original
            and owner.get("renamed") == {"bytes": PINS[OWNER_LOCK_MEMBERS[0]][0],
                                         "sha256": PINS[OWNER_LOCK_MEMBERS[0]][1]}
            and owner.get("export") == OWNER_LOCK_STEP, "owner-lock owner build record differs")
    receipt = owner.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"],
            "owner-lock owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "owner-lock owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    source = OWNER_LOCK_SOURCE_PREFIX + "step.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "owner-lock registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[source]["sha256"]
            and chain.get("composed_source_sha256") == sources[source]["sha256"]
            and chain.get("inputs") == [
                {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "owner-lock emission does not bind its complete current source closure")
    # The complete retained pathname-metadata predecessor checks ran before this layer.

def validate_archive(encoded, manifest):
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_fifteen_predecessor(manifest)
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
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY}, {METADATA_STEP}, {METADATA_ENTRY}, {OPEN_STEP}, {OPEN_ENTRY}, {PATH_METADATA_STEP}, {PATH_METADATA_ENTRY}, {OWNER_LOCK_STEP}, {OWNER_LOCK_ENTRY})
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
    require(tuple(members) == MEMBERS, "complete seventeen-member inspection roster differs")
    prior = FIFTEEN.inspect_elf(raw, {name: members[name] for name in FIFTEEN.MEMBERS}, mode)
    linked = Elf(raw)
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection({OWNER_LOCK_ENTRY, OWNER_LOCK_STEP}),
                "default ELF contains Node initialization HIA symbols")
        return prior
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1,
            "native text section is not executable read-only")
    rows = list(prior["objects"])
    for name, anchor in zip(OWNER_LOCK_MEMBERS, (OWNER_LOCK_STEP, OWNER_LOCK_ENTRY)):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        pin(parsed.bytes(text), OWNER_LOCK_TEXT_PINS[name], "complete owner-lock object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        require(0 <= original_symbol["value"] < text["size"],
                "owner-lock entry is outside its complete original text")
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
            "complete seventeen-member inspection roster differs")
    return {"mode": mode, "elf": identity(raw), "objects": rows}
