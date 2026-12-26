"""Strict fifteen-member validation over the exact retained thirteen-member reader.

All nine-member, descriptor metadata and marker-open checks remain in the
retained readers. This layer adds no-follow pathname metadata with one private
step and one transport. The independent directory-sync archive remains separate.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import struct

THIRTEEN_READER_PATH = "hia/platform/node_marker_open_v1/node_init_elf.py"
THIRTEEN_READER_PIN = (18927, "54318fb01ea5870f8ae0250a90b214b431d5c84498f3f166b4e097e7875e4960")

def retained_reader():
    root = Path(__file__).absolute().parents[3]
    path = root / THIRTEEN_READER_PATH
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("retained thirteen-member reader path is linked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("retained thirteen-member reader is not one regular file")
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != THIRTEEN_READER_PIN:
        raise ValueError("retained thirteen-member reader identity differs")
    def frame(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    spec = importlib.util.spec_from_file_location("_path_metadata_retained_thirteen_elf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if frame(before) != frame(path.stat()) or path.read_bytes() != raw:
        raise ValueError("retained thirteen-member reader changed during import")
    return module


THIRTEEN = retained_reader()
ELEVEN, NINE = THIRTEEN.ELEVEN, THIRTEEN.NINE
ELEVEN_READER_PATH, ELEVEN_READER_PIN = THIRTEEN.ELEVEN_READER_PATH, THIRTEEN.ELEVEN_READER_PIN
NINE_READER_PATH, NINE_READER_PIN = THIRTEEN.NINE_READER_PATH, THIRTEEN.NINE_READER_PIN
METADATA_MEMBERS, METADATA_STEP, METADATA_ENTRY = THIRTEEN.METADATA_MEMBERS, THIRTEEN.METADATA_STEP, THIRTEEN.METADATA_ENTRY
METADATA_TEXT_PINS, METADATA_SOURCE_PREFIX = THIRTEEN.METADATA_TEXT_PINS, THIRTEEN.METADATA_SOURCE_PREFIX
METADATA_EXECUTABLE_PINS, METADATA_CALL = THIRTEEN.METADATA_EXECUTABLE_PINS, THIRTEEN.METADATA_CALL
OPEN_MEMBERS, OPEN_STEP, OPEN_ENTRY = THIRTEEN.OPEN_MEMBERS, THIRTEEN.OPEN_STEP, THIRTEEN.OPEN_ENTRY
OPEN_TEXT_PINS, OPEN_SOURCE_PREFIX = THIRTEEN.OPEN_TEXT_PINS, THIRTEEN.OPEN_SOURCE_PREFIX
OPEN_EXECUTABLE_PINS, OPEN_CALL = THIRTEEN.OPEN_EXECUTABLE_PINS, THIRTEEN.OPEN_CALL
Elf, require, identity, pin = THIRTEEN.Elf, THIRTEEN.require, THIRTEEN.identity, THIRTEEN.pin
manifest_state, exact_refusal = THIRTEEN.manifest_state, THIRTEEN.exact_refusal
COMPILER_SHA = THIRTEEN.COMPILER_SHA
STEP, CLEANUP_STEP, TRANSPORT = THIRTEEN.STEP, THIRTEEN.CLEANUP_STEP, THIRTEEN.TRANSPORT
MARKER_ENTRY, PATH_ENTRY = THIRTEEN.MARKER_ENTRY, THIRTEEN.PATH_ENTRY
GUARD_ENTRY, SCHEMA_ENTRY = THIRTEEN.GUARD_ENTRY, THIRTEEN.SCHEMA_ENTRY
SCHEMA = "trnm.node-init-io.complete-path-metadata-statx-static-publication.v9"
PATH_METADATA_MEMBERS = ("node_path_metadata_statx_step.o", "node_path_metadata_statx_transport.o")
PATH_METADATA_STEP = "trnm_node_path_metadata_statx_step_hia_v1"
PATH_METADATA_ENTRY = "trnm_node_path_metadata_statx_hia_v1"
MEMBERS = THIRTEEN.MEMBERS + PATH_METADATA_MEMBERS
PUBLIC = THIRTEEN.PUBLIC + (PATH_METADATA_ENTRY,)
STEPS = THIRTEEN.STEPS + (PATH_METADATA_STEP,)
PATH_METADATA_CALL = dict(offset=119, relocation="R_X86_64_PLT32", addend=-4, target=PATH_METADATA_STEP)
CALLS = {**THIRTEEN.CALLS, PATH_METADATA_MEMBERS[1]: PATH_METADATA_CALL}
PINS = {**THIRTEEN.PINS,
    PATH_METADATA_MEMBERS[0]: (19392, "f1dd01de1c9966d6422db01c2e7a36bd8bdead18d96030d5549478498dad5567"),
    PATH_METADATA_MEMBERS[1]: (1496, "875a1a1a484f164cceae96d8afc07d30c93409905da1e82b84ee975350daeefb"),
}
PATH_METADATA_TEXT_PINS = {
    PATH_METADATA_MEMBERS[0]: (18770, "2217e5411ddadaccd9297a18aa6eac9096571979ddd511be3e6aefcc600c80f4"),
    PATH_METADATA_MEMBERS[1]: (601, "5a01c4c4b057bd3351df3895765da3a8646dc0258903b5fc66e9b67cadfca674"),
}
ARCHIVE_PIN = (148162, "0429e81e3e3f7a0cd5610f9329e8ccfa91fceab262591ca4856656a6a1cd96c4")
HEX_PIN = (296325, "7e4e8a3fc088e40d4383e70a8b1850b8da1cae9544c2960da3bfa16ac57bfe8f")
THIRTEEN_HEX_PIN = THIRTEEN.HEX_PIN
PATH_METADATA_SOURCE_PREFIX = "hia/platform/node_path_metadata_statx_v1/"
PATH_METADATA_EXECUTABLE_PINS = {
    PATH_METADATA_SOURCE_PREFIX + "step.hepta": (19474, "121b110b68b3ca4464e5679be9e982307512dfc2fb2890bed5d3909eab187f48"),
    PATH_METADATA_SOURCE_PREFIX + "linux_x64.S": (3436, "e283992db45b03963360f2b5f6a1d17f3828de4de56ea811d42794a126534679"),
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

def validate_thirteen_predecessor(manifest):
    prior = manifest.get("prior_thirteen_manifest")
    manifest_state(prior, THIRTEEN.SCHEMA)
    THIRTEEN.validate_eleven_predecessor(prior)
    require(manifest.get("prior_thirteen_archive_unchanged") is True,
            "thirteen-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": THIRTEEN.ARCHIVE_PIN[0], "sha256": THIRTEEN.ARCHIVE_PIN[1]}
            and prior.get("archive_hex") == {"bytes": THIRTEEN_HEX_PIN[0], "sha256": THIRTEEN_HEX_PIN[1]},
            "thirteen-member predecessor archive identity differs")
    require(prior.get("member_order") == list(THIRTEEN.MEMBERS)
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in THIRTEEN.MEMBERS},
            "thirteen-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(THIRTEEN.PUBLIC)
            and prior.get("private_step_symbols") == list(THIRTEEN.STEPS)
            and prior.get("transport_calls") == THIRTEEN.CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "thirteen-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "thirteen-member predecessor compiler identity differs")
    require("actual_published_parent" in manifest and manifest["actual_published_parent"] is None,
            "static pathname-metadata emission makes a published-parent claim")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "thirteen-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    path_metadata_sources = {PATH_METADATA_SOURCE_PREFIX + name for name in
                        ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py")}
    require(isinstance(old_sources, dict) and len(old_sources) == 31
            and isinstance(sources, dict) and len(sources) == 35
            and set(sources) - set(old_sources) == path_metadata_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "thirteen-member predecessor source binding was changed or reduced")
    for name, expected in PATH_METADATA_EXECUTABLE_PINS.items():
        require(sources.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "pathname-metadata executable source identity differs: " + name)
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step",
                "node_init_marker_validation", "node_init_path_validation",
                "node_init_guard_validation", "node_init_schema_validation",
                "node_marker_metadata_statx_step", "node_marker_open_step"}
            and isinstance(builds, dict)
            and set(builds) == set(old_builds) | {"node_path_metadata_statx_step"}
            and all(builds.get(name) == value for name, value in old_builds.items()),
            "thirteen-member predecessor build records were changed or reduced")
    owner = builds["node_path_metadata_statx_step"]
    original = {"bytes": 19352, "sha256": "c19c889b3178acd907377e15d44aedd49d17b540d63ec1b5fcf230c2787c879d"}
    require(owner.get("original") == original
            and owner.get("renamed") == {"bytes": PINS[PATH_METADATA_MEMBERS[0]][0],
                                         "sha256": PINS[PATH_METADATA_MEMBERS[0]][1]}
            and owner.get("export") == PATH_METADATA_STEP, "pathname-metadata owner build record differs")
    receipt = owner.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"],
            "pathname-metadata owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "pathname-metadata owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    source = PATH_METADATA_SOURCE_PREFIX + "step.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "pathname-metadata registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[source]["sha256"]
            and chain.get("composed_source_sha256") == sources[source]["sha256"]
            and chain.get("inputs") == [
                {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "pathname-metadata emission does not bind its complete current source closure")
    # The complete retained marker-open predecessor checks ran before this layer.

def validate_archive(encoded, manifest):
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_thirteen_predecessor(manifest)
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
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY}, {METADATA_STEP}, {METADATA_ENTRY}, {OPEN_STEP}, {OPEN_ENTRY}, {PATH_METADATA_STEP}, {PATH_METADATA_ENTRY})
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
    require(tuple(members) == MEMBERS, "complete fifteen-member inspection roster differs")
    prior = THIRTEEN.inspect_elf(raw, {name: members[name] for name in THIRTEEN.MEMBERS}, mode)
    linked = Elf(raw)
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection({PATH_METADATA_ENTRY, PATH_METADATA_STEP}),
                "default ELF contains Node initialization HIA symbols")
        return prior
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1,
            "native text section is not executable read-only")
    rows = list(prior["objects"])
    for name, anchor in zip(PATH_METADATA_MEMBERS, (PATH_METADATA_STEP, PATH_METADATA_ENTRY)):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        pin(parsed.bytes(text), PATH_METADATA_TEXT_PINS[name], "complete pathname-metadata object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        require(0 <= original_symbol["value"] < text["size"],
                "pathname-metadata entry is outside its complete original text")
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
            "complete fifteen-member inspection roster differs")
    return {"mode": mode, "elf": identity(raw), "objects": rows}
