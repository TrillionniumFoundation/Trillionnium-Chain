"""Strict joint27 validator; the complete21 reader remains unchanged in its capsule.
Directory sync remains a separate two-member archive; no entry is executed.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import struct

TWENTYONE_READER_PATH = 'hia/platform/node_path_exists_v1/node_init_elf.py'
TWENTYONE_READER_PIN = (22407, 'ce5aaa7f7d4ca08856e7274bcc7562baa5fb84a39b4eeb0b075bc71fb86a54b3')

def retained_reader():
    root = Path(__file__).absolute().parents[3]
    path = root / TWENTYONE_READER_PATH
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("retained twenty-one-member reader path is linked")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("retained twenty-one-member reader is not one regular file")
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != TWENTYONE_READER_PIN:
        raise ValueError("retained twenty-one-member reader identity differs")
    def frame(item):
        return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    spec = importlib.util.spec_from_file_location("_directory_joint27_retained_twentyone_elf", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if frame(before) != frame(path.stat()) or path.read_bytes() != raw:
        raise ValueError("retained twenty-one-member reader changed during import")
    return module

TWENTYONE = retained_reader()
NINETEEN = TWENTYONE.NINETEEN
NINETEEN_READER_PATH = TWENTYONE.NINETEEN_READER_PATH
NINETEEN_READER_PIN = TWENTYONE.NINETEEN_READER_PIN
SEVENTEEN = TWENTYONE.SEVENTEEN
FIFTEEN = TWENTYONE.FIFTEEN
THIRTEEN = TWENTYONE.THIRTEEN
ELEVEN = TWENTYONE.ELEVEN
NINE = TWENTYONE.NINE
SEVENTEEN_READER_PATH = TWENTYONE.SEVENTEEN_READER_PATH
SEVENTEEN_READER_PIN = TWENTYONE.SEVENTEEN_READER_PIN
FIFTEEN_READER_PATH = TWENTYONE.FIFTEEN_READER_PATH
FIFTEEN_READER_PIN = TWENTYONE.FIFTEEN_READER_PIN
THIRTEEN_READER_PATH = TWENTYONE.THIRTEEN_READER_PATH
THIRTEEN_READER_PIN = TWENTYONE.THIRTEEN_READER_PIN
ELEVEN_READER_PATH = TWENTYONE.ELEVEN_READER_PATH
ELEVEN_READER_PIN = TWENTYONE.ELEVEN_READER_PIN
NINE_READER_PATH = TWENTYONE.NINE_READER_PATH
NINE_READER_PIN = TWENTYONE.NINE_READER_PIN
METADATA_MEMBERS = TWENTYONE.METADATA_MEMBERS
METADATA_STEP = TWENTYONE.METADATA_STEP
METADATA_ENTRY = TWENTYONE.METADATA_ENTRY
METADATA_TEXT_PINS = TWENTYONE.METADATA_TEXT_PINS
METADATA_SOURCE_PREFIX = TWENTYONE.METADATA_SOURCE_PREFIX
METADATA_EXECUTABLE_PINS = TWENTYONE.METADATA_EXECUTABLE_PINS
METADATA_CALL = TWENTYONE.METADATA_CALL
OPEN_MEMBERS = TWENTYONE.OPEN_MEMBERS
OPEN_STEP = TWENTYONE.OPEN_STEP
OPEN_ENTRY = TWENTYONE.OPEN_ENTRY
OPEN_TEXT_PINS = TWENTYONE.OPEN_TEXT_PINS
OPEN_SOURCE_PREFIX = TWENTYONE.OPEN_SOURCE_PREFIX
OPEN_EXECUTABLE_PINS = TWENTYONE.OPEN_EXECUTABLE_PINS
OPEN_CALL = TWENTYONE.OPEN_CALL
PATH_METADATA_MEMBERS = TWENTYONE.PATH_METADATA_MEMBERS
PATH_METADATA_STEP = TWENTYONE.PATH_METADATA_STEP
PATH_METADATA_ENTRY = TWENTYONE.PATH_METADATA_ENTRY
PATH_METADATA_TEXT_PINS = TWENTYONE.PATH_METADATA_TEXT_PINS
PATH_METADATA_SOURCE_PREFIX = TWENTYONE.PATH_METADATA_SOURCE_PREFIX
PATH_METADATA_EXECUTABLE_PINS = TWENTYONE.PATH_METADATA_EXECUTABLE_PINS
PATH_METADATA_CALL = TWENTYONE.PATH_METADATA_CALL
OWNER_LOCK_MEMBERS = TWENTYONE.OWNER_LOCK_MEMBERS
OWNER_LOCK_STEP = TWENTYONE.OWNER_LOCK_STEP
OWNER_LOCK_ENTRY = TWENTYONE.OWNER_LOCK_ENTRY
OWNER_LOCK_TEXT_PINS = TWENTYONE.OWNER_LOCK_TEXT_PINS
OWNER_LOCK_SOURCE_PREFIX = TWENTYONE.OWNER_LOCK_SOURCE_PREFIX
OWNER_LOCK_EXECUTABLE_PINS = TWENTYONE.OWNER_LOCK_EXECUTABLE_PINS
OWNER_LOCK_CALL = TWENTYONE.OWNER_LOCK_CALL
CREATE_MEMBERS = TWENTYONE.CREATE_MEMBERS
CREATE_STEP = TWENTYONE.CREATE_STEP
CREATE_ENTRY = TWENTYONE.CREATE_ENTRY
CREATE_TEXT_PINS = TWENTYONE.CREATE_TEXT_PINS
CREATE_SOURCE_PREFIX = TWENTYONE.CREATE_SOURCE_PREFIX
CREATE_EXECUTABLE_PINS = TWENTYONE.CREATE_EXECUTABLE_PINS
CREATE_CALL = TWENTYONE.CREATE_CALL
Elf = TWENTYONE.Elf
require = TWENTYONE.require
identity = TWENTYONE.identity
pin = TWENTYONE.pin
manifest_state = TWENTYONE.manifest_state
exact_refusal = TWENTYONE.exact_refusal
COMPILER_SHA = TWENTYONE.COMPILER_SHA
STEP = TWENTYONE.STEP
CLEANUP_STEP = TWENTYONE.CLEANUP_STEP
TRANSPORT = TWENTYONE.TRANSPORT
MARKER_ENTRY = TWENTYONE.MARKER_ENTRY
PATH_ENTRY = TWENTYONE.PATH_ENTRY
GUARD_ENTRY = TWENTYONE.GUARD_ENTRY
SCHEMA_ENTRY = TWENTYONE.SCHEMA_ENTRY
EXISTS_MEMBERS = TWENTYONE.EXISTS_MEMBERS
EXISTS_STEP = TWENTYONE.EXISTS_STEP
EXISTS_ENTRY = TWENTYONE.EXISTS_ENTRY
EXISTS_CALL = TWENTYONE.EXISTS_CALL
EXISTS_TEXT_PINS = TWENTYONE.EXISTS_TEXT_PINS
NINETEEN_HEX_PIN = TWENTYONE.NINETEEN_HEX_PIN
EXISTS_SOURCE_PREFIX = TWENTYONE.EXISTS_SOURCE_PREFIX
EXISTS_EXECUTABLE_PINS = TWENTYONE.EXISTS_EXECUTABLE_PINS
SCHEMA = 'trnm.node-init-io.complete-directory-joint27-static-publication.v13'
ARCHIVE_PIN = (279018, 'bc1ab1adf07d54a685a98f63e295753aaf405fd3cfc8abfd85f8cd5b14b0aba7')
HEX_PIN = (558037, '5e993d90629bdfd05c8f39ac13e501db0b45f57b8eec60a667b3339eb464245e')
TWENTYONE_HEX_PIN = TWENTYONE.HEX_PIN
PERMISSIONS_MEMBERS = ('node_directory_permissions_step.o', 'node_directory_permissions_transport.o')
PERMISSIONS_STEP = 'trnm_node_directory_permissions_step_hia_v1'
PERMISSIONS_ENTRY = 'trnm_node_directory_permissions_hia_v1'
PERMISSIONS_CALL = {'addend': -4, 'offset': 103, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_permissions_step_hia_v1'}
PERMISSIONS_SOURCE_PREFIX = 'hia/platform/node_directory_permissions_v1/'
PERMISSIONS_TEXT_PINS = {'node_directory_permissions_step.o': (10240, 'e3d844be151cb7db81ba1ecdb95dde94cf9c46b3a0eda8765a73c5950f090839'), 'node_directory_permissions_transport.o': (412, '50961a8fdb0b7186f477ccc1248180be09eb24aa69d194e7a8eb2fc3bc97dfeb')}
PERMISSIONS_EXECUTABLE_PINS = {'hia/platform/node_directory_permissions_v1/step.hepta': (10682, 'c8342a2897928994df2080391cd6e2d00586376114bb577f942c674824d221fe'), 'hia/platform/node_directory_permissions_v1/linux_x64.S': (3268, 'dd065ac135e5f16fb5b14c338a0531bb25ceb268e49761ad5cb1bb0e3ee64687')}
CREATE_ALL_MEMBERS = ('node_directory_create_all_step.o', 'node_directory_create_all_transport.o')
CREATE_ALL_STEP = 'trnm_node_directory_create_all_step_hia_v1'
CREATE_ALL_ENTRY = 'trnm_node_directory_create_all_hia_v1'
CREATE_ALL_CALL = {'addend': -4, 'offset': 201, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_create_all_step_hia_v1'}
CREATE_ALL_SOURCE_PREFIX = 'hia/platform/node_directory_create_all_v1/'
CREATE_ALL_TEXT_PINS = {'node_directory_create_all_step.o': (42521, 'bac7c38f87db57ed1f4915158f9d9c984cd14bf56cfa38b16fec57c04d9da01a'), 'node_directory_create_all_transport.o': (1355, 'e3bcdf8eb9d1a9de72c90b4e1c5c03b78389bbfe377227a90b71763ba449d8a2')}
CREATE_ALL_EXECUTABLE_PINS = {'hia/platform/node_directory_create_all_v1/step.hepta': (44096, '2b300311e6c8704f0332329adeb99a30458f16485038cfd9ee301a4a904d5cbc'), 'hia/platform/node_directory_create_all_v1/linux_x64.S': (6956, '8fb9f9ecb065f44eb39dc0abb359c8aa952ff43268feb7a6827bd6e357fe3769')}
DIRECTORY_METADATA_MEMBERS = ('node_directory_metadata_statx_step.o', 'node_directory_metadata_statx_transport.o')
DIRECTORY_METADATA_STEP = 'trnm_node_directory_metadata_statx_step_hia_v1'
DIRECTORY_METADATA_ENTRY = 'trnm_node_directory_metadata_statx_hia_v1'
DIRECTORY_METADATA_CALL = {'addend': -4, 'offset': 119, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_metadata_statx_step_hia_v1'}
DIRECTORY_METADATA_SOURCE_PREFIX = 'hia/platform/node_directory_metadata_statx_v1/'
DIRECTORY_METADATA_TEXT_PINS = {'node_directory_metadata_statx_step.o': (20529, 'c872a3810e20dba02c92e39eb5217331f524ffd3f5186ffc88b7d09650ced518'), 'node_directory_metadata_statx_transport.o': (950, '540639edda1f3df1e5b4cc7cbc3ff7bc261794e4aa212f3156467769935d4cb2')}
DIRECTORY_METADATA_EXECUTABLE_PINS = {'hia/platform/node_directory_metadata_statx_v1/step.hepta': (21716, '601309acdf086f574d1a362afe43c5c98289755de6554888b06002ee442ad985'), 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S': (5574, 'e42c9649418eefaf4b18790780bca880795ad66919a8dd0fdf1591927befa439')}
DIRECTORY_LEAVES = ({'name': 'permissions', 'prefix': 'hia/platform/node_directory_permissions_v1/', 'stem': 'node_directory_permissions_step', 'members': ('node_directory_permissions_step.o', 'node_directory_permissions_transport.o'), 'step': 'trnm_node_directory_permissions_step_hia_v1', 'entry': 'trnm_node_directory_permissions_hia_v1', 'call': {'addend': -4, 'offset': 103, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_permissions_step_hia_v1'}, 'original': (10816, '504d3178e333a6d10e7ea2eb969050d4b799f5d390e23d2571c5873056a013bf')}, {'name': 'mkdir', 'prefix': 'hia/platform/node_directory_create_all_v1/', 'stem': 'node_directory_create_all_step', 'members': ('node_directory_create_all_step.o', 'node_directory_create_all_transport.o'), 'step': 'trnm_node_directory_create_all_step_hia_v1', 'entry': 'trnm_node_directory_create_all_hia_v1', 'call': {'addend': -4, 'offset': 201, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_create_all_step_hia_v1'}, 'original': (43104, '3a4df0f45c72db77654e2ee415f555e63344eda2aefec31199b8b548200b075b')}, {'name': 'metadata', 'prefix': 'hia/platform/node_directory_metadata_statx_v1/', 'stem': 'node_directory_metadata_statx_step', 'members': ('node_directory_metadata_statx_step.o', 'node_directory_metadata_statx_transport.o'), 'step': 'trnm_node_directory_metadata_statx_step_hia_v1', 'entry': 'trnm_node_directory_metadata_statx_hia_v1', 'call': {'addend': -4, 'offset': 119, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_metadata_statx_step_hia_v1'}, 'original': (21112, '00fd4e3d917b4b6aa057621e0e8d88c54210ecd7ed61a9637982a910c3fbeb13')})
DIRECTORY_MEMBERS = tuple(name for leaf in DIRECTORY_LEAVES for name in leaf["members"])
DIRECTORY_TEXT_PINS = {'node_directory_permissions_step.o': (10240, 'e3d844be151cb7db81ba1ecdb95dde94cf9c46b3a0eda8765a73c5950f090839'), 'node_directory_permissions_transport.o': (412, '50961a8fdb0b7186f477ccc1248180be09eb24aa69d194e7a8eb2fc3bc97dfeb'), 'node_directory_create_all_step.o': (42521, 'bac7c38f87db57ed1f4915158f9d9c984cd14bf56cfa38b16fec57c04d9da01a'), 'node_directory_create_all_transport.o': (1355, 'e3bcdf8eb9d1a9de72c90b4e1c5c03b78389bbfe377227a90b71763ba449d8a2'), 'node_directory_metadata_statx_step.o': (20529, 'c872a3810e20dba02c92e39eb5217331f524ffd3f5186ffc88b7d09650ced518'), 'node_directory_metadata_statx_transport.o': (950, '540639edda1f3df1e5b4cc7cbc3ff7bc261794e4aa212f3156467769935d4cb2')}
DIRECTORY_EXECUTABLE_PINS = {'hia/platform/node_directory_permissions_v1/step.hepta': (10682, 'c8342a2897928994df2080391cd6e2d00586376114bb577f942c674824d221fe'), 'hia/platform/node_directory_permissions_v1/linux_x64.S': (3268, 'dd065ac135e5f16fb5b14c338a0531bb25ceb268e49761ad5cb1bb0e3ee64687'), 'hia/platform/node_directory_create_all_v1/step.hepta': (44096, '2b300311e6c8704f0332329adeb99a30458f16485038cfd9ee301a4a904d5cbc'), 'hia/platform/node_directory_create_all_v1/linux_x64.S': (6956, '8fb9f9ecb065f44eb39dc0abb359c8aa952ff43268feb7a6827bd6e357fe3769'), 'hia/platform/node_directory_metadata_statx_v1/step.hepta': (21716, '601309acdf086f574d1a362afe43c5c98289755de6554888b06002ee442ad985'), 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S': (5574, 'e42c9649418eefaf4b18790780bca880795ad66919a8dd0fdf1591927befa439')}
MEMBERS = TWENTYONE.MEMBERS + DIRECTORY_MEMBERS
PUBLIC = TWENTYONE.PUBLIC + tuple(leaf["entry"] for leaf in DIRECTORY_LEAVES)
STEPS = TWENTYONE.STEPS + tuple(leaf["step"] for leaf in DIRECTORY_LEAVES)
CALLS = {**TWENTYONE.CALLS, **{leaf["members"][1]: leaf["call"] for leaf in DIRECTORY_LEAVES}}
PINS = {**TWENTYONE.PINS, **{'node_directory_permissions_step.o': (10856, '3ff3c8f904974185b4d3a628ab39f55f27f6ebc696566f134827609e89706d0f'), 'node_directory_permissions_transport.o': (1312, '33efa9fa8a94a071d011e7a38b18990d97ecea15a931a07825c78deba69c5ac3'), 'node_directory_create_all_step.o': (43144, '84a139f53c04345a07a6ffc8ece7ba37c8585f209e3665ca79a3fb0db1b446d1'), 'node_directory_create_all_transport.o': (2256, 'a44c3741a9a95b100d03e7972069bc68e472843c3634d524c892fe6a385ab2ab'), 'node_directory_metadata_statx_step.o': (21160, '0a275353f81bc3086eecff54748b0bd5e952669d3197cb9724c12cf2d0f58360'), 'node_directory_metadata_statx_transport.o': (1856, '405a644e7f4991e0b6e204f3f198c8aec8a4cc270e98f3e3040851fe2ad4d570')}}


def measured_archive_pins():
    require(isinstance(ARCHIVE_PIN, tuple) and len(ARCHIVE_PIN) == 2
            and isinstance(HEX_PIN, tuple) and len(HEX_PIN) == 2,
            "joint27 archive calibration is pending")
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

def validate_twentyone_predecessor(manifest):
    prior = manifest.get("prior_twentyone_manifest")
    manifest_state(prior, TWENTYONE.SCHEMA)
    TWENTYONE.validate_nineteen_predecessor(prior)
    require(manifest.get("prior_twentyone_archive_unchanged") is True,
            "twenty-one-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": TWENTYONE.ARCHIVE_PIN[0], "sha256": TWENTYONE.ARCHIVE_PIN[1]}
            and prior.get("archive_hex") == {"bytes": TWENTYONE_HEX_PIN[0], "sha256": TWENTYONE_HEX_PIN[1]},
            "twenty-one-member predecessor archive identity differs")
    require(prior.get("member_order") == list(TWENTYONE.MEMBERS)
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in TWENTYONE.MEMBERS},
            "twenty-one-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(TWENTYONE.PUBLIC)
            and prior.get("private_step_symbols") == list(TWENTYONE.STEPS)
            and prior.get("transport_calls") == TWENTYONE.CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "twenty-one-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "twenty-one-member predecessor compiler identity differs")
    require("actual_published_parent" in manifest and manifest["actual_published_parent"] is None,
            "static joint27 emission makes a published-parent claim")
    require(manifest.get("three_directory_leaves_freshly_emitted") ==
            [leaf["name"] for leaf in DIRECTORY_LEAVES], "directory leaf fresh-emission roster differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "twenty-one-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    directory_sources = {leaf["prefix"] + name for leaf in DIRECTORY_LEAVES
                         for name in ("step.hepta", "linux_x64.S", "CONTRACT.md")}
    directory_sources.add("hia/platform/node_directory_joint27_v1/static_build.py")
    require(isinstance(old_sources, dict) and len(old_sources) == 47
            and isinstance(sources, dict) and len(sources) == 57
            and set(sources) - set(old_sources) == directory_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "twenty-one-member predecessor source binding was changed or reduced")
    for name, expected in DIRECTORY_EXECUTABLE_PINS.items():
        require(sources.get(name) == {"bytes": expected[0], "sha256": expected[1]},
                "directory executable source identity differs: " + name)
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and len(old_builds) == 13
            and isinstance(builds, dict)
            and set(builds) == set(old_builds) | {leaf["stem"] for leaf in DIRECTORY_LEAVES}
            and all(builds.get(name) == value for name, value in old_builds.items()),
            "twenty-one-member predecessor build records were changed or reduced")
    for leaf in DIRECTORY_LEAVES:
        row = builds[leaf["stem"]]
        original = {"bytes": leaf["original"][0], "sha256": leaf["original"][1]}
        require(row.get("original") == original
                and row.get("renamed") == {"bytes": PINS[leaf["members"][0]][0],
                                            "sha256": PINS[leaf["members"][0]][1]}
                and row.get("export") == leaf["step"], "directory HIA build record differs")
        receipt = row.get("receipt", {})
        require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
                and receipt.get("ok") is True and receipt.get("kind") == "object"
                and receipt.get("status") == "native_emitted_not_executed"
                and receipt.get("exports") == ["f0"]
                and receipt.get("compiler_sha256") == COMPILER_SHA
                and receipt.get("artifact_bytes") == original["bytes"]
                and receipt.get("artifact_sha256") == original["sha256"]
                and receipt.get("object_sha256") == original["sha256"],
                "directory HIA emission receipt differs")
        require(receipt.get("claims") == {
            "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
            "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
        }, "directory HIA emission scope differs")
        chain = receipt.get("chain_migration", {})
        source = leaf["prefix"] + "step.hepta"
        components = manifest["support_files"].get("hia/components.json")
        require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
                "directory registry source binding is absent")
        require(chain.get("backend") == "selfhost"
                and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
                and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
                and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
                and chain.get("source_sha256") == sources[source]["sha256"]
                and chain.get("composed_source_sha256") == sources[source]["sha256"]
                and chain.get("inputs") == [
                    {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                    {"path": "components.json", "sha256": components["sha256"]},
                ], "directory emission does not bind its complete current source closure")

def validate_archive(encoded, manifest):
    measured_archive_pins()
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_twentyone_predecessor(manifest)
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
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY}, {METADATA_STEP}, {METADATA_ENTRY}, {OPEN_STEP}, {OPEN_ENTRY}, {PATH_METADATA_STEP}, {PATH_METADATA_ENTRY}, {OWNER_LOCK_STEP}, {OWNER_LOCK_ENTRY}, {CREATE_STEP}, {CREATE_ENTRY}, {EXISTS_STEP}, {EXISTS_ENTRY}) + tuple({symbol} for leaf in DIRECTORY_LEAVES for symbol in (leaf["step"], leaf["entry"]))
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
    require(tuple(members) == MEMBERS, "complete twenty-seven-member inspection roster differs")
    prior = TWENTYONE.inspect_elf(raw, {name: members[name] for name in TWENTYONE.MEMBERS}, mode)
    linked = Elf(raw)
    names = {symbol["name"] for symbol in linked.symbols}
    if mode == "default":
        require(not names.intersection({symbol for leaf in DIRECTORY_LEAVES for symbol in (leaf["step"], leaf["entry"])}),
                "default ELF contains Node initialization HIA symbols")
        return prior
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1,
            "native text section is not executable read-only")
    rows = list(prior["objects"])
    for name, anchor in zip(DIRECTORY_MEMBERS,
                            tuple(symbol for leaf in DIRECTORY_LEAVES for symbol in (leaf["step"], leaf["entry"]))):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        pin(parsed.bytes(text), DIRECTORY_TEXT_PINS[name], "complete directory object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        require(0 <= original_symbol["value"] < text["size"],
                "directory entry is outside its complete original text")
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
            "complete twenty-seven-member inspection roster differs")
    return {"mode": mode, "elf": identity(raw), "objects": rows}
