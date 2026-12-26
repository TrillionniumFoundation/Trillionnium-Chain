"""Strict Names29 validator with the complete27 reader preserved in its capsule.
Directory sync remains a separate two-member archive; no entry is executed.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import struct

TWENTYSEVEN_READER_PATH = "hia/platform/node_directory_joint27_v1/node_init_elf.py"
TWENTYSEVEN_READER_PIN = (29127, "7f6cdbe1995edb5e7cd931438580f2425a659ee4f18fb59f59084632c249ca15")

def retained_reader():
    root = Path(__file__).absolute().parents[3]
    path = root / TWENTYSEVEN_READER_PATH
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("retained twenty-seven-member reader path is linked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("retained twenty-seven-member reader is not one regular file")
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != TWENTYSEVEN_READER_PIN:
        raise ValueError("retained twenty-seven-member reader identity differs")
    def frame(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    spec = importlib.util.spec_from_file_location("_directory_names29_retained_twentyseven_elf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if frame(before) != frame(path.stat()) or path.read_bytes() != raw:
        raise ValueError("retained twenty-seven-member reader changed during import")
    return module

TWENTYSEVEN = retained_reader()
TWENTYONE_READER_PATH = TWENTYSEVEN.TWENTYONE_READER_PATH
TWENTYONE_READER_PIN = TWENTYSEVEN.TWENTYONE_READER_PIN
TWENTYONE = TWENTYSEVEN.TWENTYONE
NINETEEN = TWENTYSEVEN.NINETEEN
NINETEEN_READER_PATH = TWENTYSEVEN.NINETEEN_READER_PATH
NINETEEN_READER_PIN = TWENTYSEVEN.NINETEEN_READER_PIN
SEVENTEEN = TWENTYSEVEN.SEVENTEEN
FIFTEEN = TWENTYSEVEN.FIFTEEN
THIRTEEN = TWENTYSEVEN.THIRTEEN
ELEVEN = TWENTYSEVEN.ELEVEN
NINE = TWENTYSEVEN.NINE
SEVENTEEN_READER_PATH = TWENTYSEVEN.SEVENTEEN_READER_PATH
SEVENTEEN_READER_PIN = TWENTYSEVEN.SEVENTEEN_READER_PIN
FIFTEEN_READER_PATH = TWENTYSEVEN.FIFTEEN_READER_PATH
FIFTEEN_READER_PIN = TWENTYSEVEN.FIFTEEN_READER_PIN
THIRTEEN_READER_PATH = TWENTYSEVEN.THIRTEEN_READER_PATH
THIRTEEN_READER_PIN = TWENTYSEVEN.THIRTEEN_READER_PIN
ELEVEN_READER_PATH = TWENTYSEVEN.ELEVEN_READER_PATH
ELEVEN_READER_PIN = TWENTYSEVEN.ELEVEN_READER_PIN
NINE_READER_PATH = TWENTYSEVEN.NINE_READER_PATH
NINE_READER_PIN = TWENTYSEVEN.NINE_READER_PIN
METADATA_MEMBERS = TWENTYSEVEN.METADATA_MEMBERS
METADATA_STEP = TWENTYSEVEN.METADATA_STEP
METADATA_ENTRY = TWENTYSEVEN.METADATA_ENTRY
METADATA_TEXT_PINS = TWENTYSEVEN.METADATA_TEXT_PINS
METADATA_SOURCE_PREFIX = TWENTYSEVEN.METADATA_SOURCE_PREFIX
METADATA_EXECUTABLE_PINS = TWENTYSEVEN.METADATA_EXECUTABLE_PINS
METADATA_CALL = TWENTYSEVEN.METADATA_CALL
OPEN_MEMBERS = TWENTYSEVEN.OPEN_MEMBERS
OPEN_STEP = TWENTYSEVEN.OPEN_STEP
OPEN_ENTRY = TWENTYSEVEN.OPEN_ENTRY
OPEN_TEXT_PINS = TWENTYSEVEN.OPEN_TEXT_PINS
OPEN_SOURCE_PREFIX = TWENTYSEVEN.OPEN_SOURCE_PREFIX
OPEN_EXECUTABLE_PINS = TWENTYSEVEN.OPEN_EXECUTABLE_PINS
OPEN_CALL = TWENTYSEVEN.OPEN_CALL
PATH_METADATA_MEMBERS = TWENTYSEVEN.PATH_METADATA_MEMBERS
PATH_METADATA_STEP = TWENTYSEVEN.PATH_METADATA_STEP
PATH_METADATA_ENTRY = TWENTYSEVEN.PATH_METADATA_ENTRY
PATH_METADATA_TEXT_PINS = TWENTYSEVEN.PATH_METADATA_TEXT_PINS
PATH_METADATA_SOURCE_PREFIX = TWENTYSEVEN.PATH_METADATA_SOURCE_PREFIX
PATH_METADATA_EXECUTABLE_PINS = TWENTYSEVEN.PATH_METADATA_EXECUTABLE_PINS
PATH_METADATA_CALL = TWENTYSEVEN.PATH_METADATA_CALL
OWNER_LOCK_MEMBERS = TWENTYSEVEN.OWNER_LOCK_MEMBERS
OWNER_LOCK_STEP = TWENTYSEVEN.OWNER_LOCK_STEP
OWNER_LOCK_ENTRY = TWENTYSEVEN.OWNER_LOCK_ENTRY
OWNER_LOCK_TEXT_PINS = TWENTYSEVEN.OWNER_LOCK_TEXT_PINS
OWNER_LOCK_SOURCE_PREFIX = TWENTYSEVEN.OWNER_LOCK_SOURCE_PREFIX
OWNER_LOCK_EXECUTABLE_PINS = TWENTYSEVEN.OWNER_LOCK_EXECUTABLE_PINS
OWNER_LOCK_CALL = TWENTYSEVEN.OWNER_LOCK_CALL
CREATE_MEMBERS = TWENTYSEVEN.CREATE_MEMBERS
CREATE_STEP = TWENTYSEVEN.CREATE_STEP
CREATE_ENTRY = TWENTYSEVEN.CREATE_ENTRY
CREATE_TEXT_PINS = TWENTYSEVEN.CREATE_TEXT_PINS
CREATE_SOURCE_PREFIX = TWENTYSEVEN.CREATE_SOURCE_PREFIX
CREATE_EXECUTABLE_PINS = TWENTYSEVEN.CREATE_EXECUTABLE_PINS
CREATE_CALL = TWENTYSEVEN.CREATE_CALL
Elf = TWENTYSEVEN.Elf
require = TWENTYSEVEN.require
identity = TWENTYSEVEN.identity
pin = TWENTYSEVEN.pin
manifest_state = TWENTYSEVEN.manifest_state
exact_refusal = TWENTYSEVEN.exact_refusal
COMPILER_SHA = TWENTYSEVEN.COMPILER_SHA
STEP = TWENTYSEVEN.STEP
CLEANUP_STEP = TWENTYSEVEN.CLEANUP_STEP
TRANSPORT = TWENTYSEVEN.TRANSPORT
MARKER_ENTRY = TWENTYSEVEN.MARKER_ENTRY
PATH_ENTRY = TWENTYSEVEN.PATH_ENTRY
GUARD_ENTRY = TWENTYSEVEN.GUARD_ENTRY
SCHEMA_ENTRY = TWENTYSEVEN.SCHEMA_ENTRY
EXISTS_MEMBERS = TWENTYSEVEN.EXISTS_MEMBERS
EXISTS_STEP = TWENTYSEVEN.EXISTS_STEP
EXISTS_ENTRY = TWENTYSEVEN.EXISTS_ENTRY
EXISTS_CALL = TWENTYSEVEN.EXISTS_CALL
EXISTS_TEXT_PINS = TWENTYSEVEN.EXISTS_TEXT_PINS
NINETEEN_HEX_PIN = TWENTYSEVEN.NINETEEN_HEX_PIN
EXISTS_SOURCE_PREFIX = TWENTYSEVEN.EXISTS_SOURCE_PREFIX
EXISTS_EXECUTABLE_PINS = TWENTYSEVEN.EXISTS_EXECUTABLE_PINS
TWENTYONE_HEX_PIN = TWENTYSEVEN.TWENTYONE_HEX_PIN
PERMISSIONS_MEMBERS = TWENTYSEVEN.PERMISSIONS_MEMBERS
PERMISSIONS_STEP = TWENTYSEVEN.PERMISSIONS_STEP
PERMISSIONS_ENTRY = TWENTYSEVEN.PERMISSIONS_ENTRY
PERMISSIONS_CALL = TWENTYSEVEN.PERMISSIONS_CALL
PERMISSIONS_SOURCE_PREFIX = TWENTYSEVEN.PERMISSIONS_SOURCE_PREFIX
PERMISSIONS_TEXT_PINS = TWENTYSEVEN.PERMISSIONS_TEXT_PINS
PERMISSIONS_EXECUTABLE_PINS = TWENTYSEVEN.PERMISSIONS_EXECUTABLE_PINS
CREATE_ALL_MEMBERS = TWENTYSEVEN.CREATE_ALL_MEMBERS
CREATE_ALL_STEP = TWENTYSEVEN.CREATE_ALL_STEP
CREATE_ALL_ENTRY = TWENTYSEVEN.CREATE_ALL_ENTRY
CREATE_ALL_CALL = TWENTYSEVEN.CREATE_ALL_CALL
CREATE_ALL_SOURCE_PREFIX = TWENTYSEVEN.CREATE_ALL_SOURCE_PREFIX
CREATE_ALL_TEXT_PINS = TWENTYSEVEN.CREATE_ALL_TEXT_PINS
CREATE_ALL_EXECUTABLE_PINS = TWENTYSEVEN.CREATE_ALL_EXECUTABLE_PINS
DIRECTORY_METADATA_MEMBERS = TWENTYSEVEN.DIRECTORY_METADATA_MEMBERS
DIRECTORY_METADATA_STEP = TWENTYSEVEN.DIRECTORY_METADATA_STEP
DIRECTORY_METADATA_ENTRY = TWENTYSEVEN.DIRECTORY_METADATA_ENTRY
DIRECTORY_METADATA_CALL = TWENTYSEVEN.DIRECTORY_METADATA_CALL
DIRECTORY_METADATA_SOURCE_PREFIX = TWENTYSEVEN.DIRECTORY_METADATA_SOURCE_PREFIX
DIRECTORY_METADATA_TEXT_PINS = TWENTYSEVEN.DIRECTORY_METADATA_TEXT_PINS
DIRECTORY_METADATA_EXECUTABLE_PINS = TWENTYSEVEN.DIRECTORY_METADATA_EXECUTABLE_PINS
DIRECTORY_LEAVES = TWENTYSEVEN.DIRECTORY_LEAVES
DIRECTORY_MEMBERS = TWENTYSEVEN.DIRECTORY_MEMBERS
DIRECTORY_TEXT_PINS = TWENTYSEVEN.DIRECTORY_TEXT_PINS
DIRECTORY_EXECUTABLE_PINS = TWENTYSEVEN.DIRECTORY_EXECUTABLE_PINS

SCHEMA = "trnm.node-init-io.complete-directory-names29-static-publication.v14"
ARCHIVE_PIN = (322928, "b17537d3b48f8fa6c33ac29517ac8f6ff5d990382935d9cb2539440fca51bc08")
HEX_PIN = (645857, "43f875e1db8eac39069519be6cab004e23e446f3cc1ab19ec2705c7403195721")
TWENTYSEVEN_HEX_PIN = TWENTYSEVEN.HEX_PIN
NAMES_MEMBERS = ("node_directory_names_step.o", "node_directory_names_transport.o")
NAMES_STEP = "trnm_node_directory_names_step_hia_v1"
NAMES_ENTRY = "trnm_node_directory_names_hia_v1"
NAMES_SOURCE_PREFIX = "hia/platform/node_directory_names_v1/"
NAMES_CALL = {"offset":192,"addend":-4,"relocation":"R_X86_64_PLT32","target":"trnm_node_directory_names_step_hia_v1"}
NAMES_LEAF = {"name":"names","prefix":"hia/platform/node_directory_names_v1/","stem":"node_directory_names_step","members":["node_directory_names_step.o","node_directory_names_transport.o"],"step":"trnm_node_directory_names_step_hia_v1","entry":"trnm_node_directory_names_hia_v1","call":{"offset":192,"addend":-4,"relocation":"R_X86_64_PLT32","target":"trnm_node_directory_names_step_hia_v1"},"original":[40472,"5b2d951067165991c5fb253389a1d588af35aab3f261732d4af58b47fc6e2a3f"]}
NAMES_LEAVES = (NAMES_LEAF,)
NAMES_TEXT_PINS = {"node_directory_names_step.o": (39893, 'a4c26672220964b605cb4ed6eb525978e842fe0f36dbbbda28d8c916d9157c0d'), "node_directory_names_transport.o": (2258, '9a8e3bdfa6ca06b50e7cc7406d404025c4314e122859927ef04cfa0b91b4058e')}
NAMES_EXECUTABLE_PINS = {"hia/platform/node_directory_names_v1/step.hepta": (47478, "3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a"), "hia/platform/node_directory_names_v1/linux_x64.S": (10341, "a3bdea7b0dbfdcfc367952f1b41de19d4846b637d786fa9a33c5ad54fa246d62")}
NAMES_COMPOSED_SOURCE_PIN = (47478, "3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a")
NAMES_CORE_SHA256 = "14b997226d8d2cccc533f64d1935bdf13fbcbf3a7295600ce63f351aff2aa4d0"
MEMBERS = TWENTYSEVEN.MEMBERS + NAMES_MEMBERS
PUBLIC = TWENTYSEVEN.PUBLIC + (NAMES_ENTRY,)
STEPS = TWENTYSEVEN.STEPS + (NAMES_STEP,)
CALLS = {**TWENTYSEVEN.CALLS, NAMES_MEMBERS[1]: NAMES_CALL}
PINS = {**TWENTYSEVEN.PINS, **{"node_directory_names_step.o": (40504, 'f2a6d3e988001975858729a3f6f5b7130ce9081adb78d6909169033d2f6edfdf'), "node_directory_names_transport.o": (3144, '563f74b52a1c9bf6cf418fc0cbf581d1884ab4b73a2bea2eb9e9ff98e1c1a973')}}

def measured_archive_pins():
    require(isinstance(ARCHIVE_PIN, tuple) and len(ARCHIVE_PIN) == 2
            and isinstance(HEX_PIN, tuple) and len(HEX_PIN) == 2,
            "Names29 archive calibration is pending")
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

def validate_twentyseven_predecessor(manifest):
    prior = manifest.get("prior_twentyseven_manifest")
    manifest_state(prior, TWENTYSEVEN.SCHEMA)
    TWENTYSEVEN.validate_twentyone_predecessor(prior)
    require(manifest.get("prior_twentyseven_archive_unchanged") is True,
            "twenty-seven-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": TWENTYSEVEN.ARCHIVE_PIN[0], "sha256": TWENTYSEVEN.ARCHIVE_PIN[1]}
            and prior.get("archive_hex") == {"bytes": TWENTYSEVEN_HEX_PIN[0], "sha256": TWENTYSEVEN_HEX_PIN[1]},
            "twenty-seven-member predecessor archive identity differs")
    require(prior.get("member_order") == list(TWENTYSEVEN.MEMBERS)
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in TWENTYSEVEN.MEMBERS},
            "twenty-seven-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(TWENTYSEVEN.PUBLIC)
            and prior.get("private_step_symbols") == list(TWENTYSEVEN.STEPS)
            and prior.get("transport_calls") == TWENTYSEVEN.CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "twenty-seven-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "twenty-seven-member predecessor compiler identity differs")
    require("actual_published_parent" in manifest and manifest["actual_published_parent"] is None,
            "static Names29 emission makes a published-parent claim")
    require(manifest.get("directory_names_freshly_emitted") is True,
            "Names leaf fresh-emission evidence absent")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "twenty-seven-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    names_sources = {NAMES_SOURCE_PREFIX + name for name in ("step.hepta", "linux_x64.S", "CONTRACT.md")}
    names_sources.add("hia/platform/node_directory_names29_v1/static_build.py")
    require(isinstance(old_sources, dict) and len(old_sources) == 57
            and isinstance(sources, dict) and len(sources) == 61
            and set(sources) - set(old_sources) == names_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "twenty-seven-member predecessor source binding was changed or reduced")
    for name, expected in NAMES_EXECUTABLE_PINS.items():
        require(sources.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "Names executable source identity differs: " + name)
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and len(old_builds) == 16
            and isinstance(builds, dict) and len(builds) == 17
            and set(builds) == set(old_builds) | {NAMES_LEAF["stem"]}
            and all(builds.get(name) == value for name, value in old_builds.items()),
            "twenty-seven-member predecessor build records were changed or reduced")
    row = builds[NAMES_LEAF["stem"]]
    original = {"bytes": NAMES_LEAF["original"][0], "sha256": NAMES_LEAF["original"][1]}
    require(row.get("original") == original
            and row.get("renamed") == {"bytes": PINS[NAMES_MEMBERS[0]][0], "sha256": PINS[NAMES_MEMBERS[0]][1]}
            and row.get("export") == NAMES_STEP, "Names HIA build record differs")
    receipt = row.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"],
            "Names HIA emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "Names HIA emission scope differs")
    chain = receipt.get("chain_migration", {})
    source = NAMES_SOURCE_PREFIX + "step.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "Names registry source binding is absent")
    # compose_component retains source bytes as an input and normalizes the
    # composed final newline. The two identities are intentionally distinct.
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[source]["sha256"]
            and chain.get("composed_source_sha256") == NAMES_COMPOSED_SOURCE_PIN[1]
            and chain.get("core_sha256") == NAMES_CORE_SHA256
            and chain.get("inputs") == [
                {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "Names emission does not bind its complete current source closure")

def validate_archive(encoded, manifest):
    measured_archive_pins()
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_twentyseven_predecessor(manifest)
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
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY}, {METADATA_STEP}, {METADATA_ENTRY}, {OPEN_STEP}, {OPEN_ENTRY}, {PATH_METADATA_STEP}, {PATH_METADATA_ENTRY}, {OWNER_LOCK_STEP}, {OWNER_LOCK_ENTRY}, {CREATE_STEP}, {CREATE_ENTRY}, {EXISTS_STEP}, {EXISTS_ENTRY}) + tuple({symbol} for leaf in DIRECTORY_LEAVES for symbol in (leaf["step"], leaf["entry"])) + ({NAMES_STEP}, {NAMES_ENTRY})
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
        if name in DIRECTORY_TEXT_PINS:
            pin(parsed.bytes(text), DIRECTORY_TEXT_PINS[name], "complete directory object text differs: " + name)
        if name in NAMES_TEXT_PINS:
            pin(parsed.bytes(text), NAMES_TEXT_PINS[name], "complete Names object text differs: " + name)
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
    require(tuple(members) == MEMBERS, "complete twenty-nine-member inspection roster differs")
    prior = TWENTYSEVEN.inspect_elf(raw, {name: members[name] for name in TWENTYSEVEN.MEMBERS}, mode)
    linked = Elf(raw)
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection({symbol for leaf in NAMES_LEAVES for symbol in (leaf["step"], leaf["entry"])}),
                "default ELF contains Node initialization HIA symbols")
        return prior
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1,
            "native text section is not executable read-only")
    rows = list(prior["objects"])
    for name, anchor in zip(NAMES_MEMBERS,
                            tuple(symbol for leaf in NAMES_LEAVES for symbol in (leaf["step"], leaf["entry"]))):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        pin(parsed.bytes(text), NAMES_TEXT_PINS[name], "complete Names object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        require(0 <= original_symbol["value"] < text["size"],
                "Names entry is outside its complete original text")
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
            "complete twenty-nine-member inspection roster differs")
    return {"mode": mode, "elf": identity(raw), "objects": rows}
