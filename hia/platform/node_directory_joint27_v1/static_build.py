"""Fresh27 production builder. Rebuild actual21 and all three directory leaf pairs.
The reference archive does not replace source compilation. No native entry runs.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import struct

ROOT = Path(__file__).absolute().parents[3]
PREFIX = 'hia/platform/node_directory_joint27_v1/'
PARENT_BUILDER = 'hia/platform/node_path_exists_v1/static_build.py'
PARENT_BUILDER_PIN = (16411, 'b7d2c18862153145368319f9376b8343af61858c65593ad309cddefd4929527b')
SCHEMA = 'trnm.node-init-io.complete-directory-joint27-static-publication.v13'
LEAVES = [{'name': 'permissions', 'prefix': 'hia/platform/node_directory_permissions_v1/', 'stem': 'node_directory_permissions_step', 'members': ('node_directory_permissions_step.o', 'node_directory_permissions_transport.o'), 'step_symbol': 'trnm_node_directory_permissions_step_hia_v1', 'public_symbol': 'trnm_node_directory_permissions_hia_v1', 'call': {'addend': -4, 'offset': 103, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_permissions_step_hia_v1'}}, {'name': 'mkdir', 'prefix': 'hia/platform/node_directory_create_all_v1/', 'stem': 'node_directory_create_all_step', 'members': ('node_directory_create_all_step.o', 'node_directory_create_all_transport.o'), 'step_symbol': 'trnm_node_directory_create_all_step_hia_v1', 'public_symbol': 'trnm_node_directory_create_all_hia_v1', 'call': {'addend': -4, 'offset': 201, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_create_all_step_hia_v1'}}, {'name': 'metadata', 'prefix': 'hia/platform/node_directory_metadata_statx_v1/', 'stem': 'node_directory_metadata_statx_step', 'members': ('node_directory_metadata_statx_step.o', 'node_directory_metadata_statx_transport.o'), 'step_symbol': 'trnm_node_directory_metadata_statx_step_hia_v1', 'public_symbol': 'trnm_node_directory_metadata_statx_hia_v1', 'call': {'addend': -4, 'offset': 119, 'relocation': 'R_X86_64_PLT32', 'target': 'trnm_node_directory_metadata_statx_step_hia_v1'}}]
DIRECTORY_SOURCES = ('hia/platform/node_directory_permissions_v1/step.hepta', 'hia/platform/node_directory_permissions_v1/linux_x64.S', 'hia/platform/node_directory_permissions_v1/CONTRACT.md', 'hia/platform/node_directory_create_all_v1/step.hepta', 'hia/platform/node_directory_create_all_v1/linux_x64.S', 'hia/platform/node_directory_create_all_v1/CONTRACT.md', 'hia/platform/node_directory_metadata_statx_v1/step.hepta', 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S', 'hia/platform/node_directory_metadata_statx_v1/CONTRACT.md', 'hia/platform/node_directory_joint27_v1/static_build.py')
EXECUTABLE_PINS = {'hia/platform/node_directory_permissions_v1/step.hepta': (10682, 'c8342a2897928994df2080391cd6e2d00586376114bb577f942c674824d221fe'), 'hia/platform/node_directory_permissions_v1/linux_x64.S': (3268, 'dd065ac135e5f16fb5b14c338a0531bb25ceb268e49761ad5cb1bb0e3ee64687'), 'hia/platform/node_directory_create_all_v1/step.hepta': (44096, '2b300311e6c8704f0332329adeb99a30458f16485038cfd9ee301a4a904d5cbc'), 'hia/platform/node_directory_create_all_v1/linux_x64.S': (6956, '8fb9f9ecb065f44eb39dc0abb359c8aa952ff43268feb7a6827bd6e357fe3769'), 'hia/platform/node_directory_metadata_statx_v1/step.hepta': (21716, '601309acdf086f574d1a362afe43c5c98289755de6554888b06002ee442ad985'), 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S': (5574, 'e42c9649418eefaf4b18790780bca880795ad66919a8dd0fdf1591927befa439')}
OBJECT_PINS = {'node_directory_permissions_step.original.o': (10816, '504d3178e333a6d10e7ea2eb969050d4b799f5d390e23d2571c5873056a013bf'), 'node_directory_permissions_step.o': (10856, '3ff3c8f904974185b4d3a628ab39f55f27f6ebc696566f134827609e89706d0f'), 'node_directory_permissions_transport.o': (1312, '33efa9fa8a94a071d011e7a38b18990d97ecea15a931a07825c78deba69c5ac3'), 'node_directory_create_all_step.original.o': (43104, '3a4df0f45c72db77654e2ee415f555e63344eda2aefec31199b8b548200b075b'), 'node_directory_create_all_step.o': (43144, '84a139f53c04345a07a6ffc8ece7ba37c8585f209e3665ca79a3fb0db1b446d1'), 'node_directory_create_all_transport.o': (2256, 'a44c3741a9a95b100d03e7972069bc68e472843c3634d524c892fe6a385ab2ab'), 'node_directory_metadata_statx_step.original.o': (21112, '00fd4e3d917b4b6aa057621e0e8d88c54210ecd7ed61a9637982a910c3fbeb13'), 'node_directory_metadata_statx_step.o': (21160, '0a275353f81bc3086eecff54748b0bd5e952669d3197cb9724c12cf2d0f58360'), 'node_directory_metadata_statx_transport.o': (1856, '405a644e7f4991e0b6e204f3f198c8aec8a4cc270e98f3e3040851fe2ad4d570')}
TEXT_PINS = {'node_directory_permissions_step.o': (10240, 'e3d844be151cb7db81ba1ecdb95dde94cf9c46b3a0eda8765a73c5950f090839'), 'node_directory_permissions_transport.o': (412, '50961a8fdb0b7186f477ccc1248180be09eb24aa69d194e7a8eb2fc3bc97dfeb'), 'node_directory_create_all_step.o': (42521, 'bac7c38f87db57ed1f4915158f9d9c984cd14bf56cfa38b16fec57c04d9da01a'), 'node_directory_create_all_transport.o': (1355, 'e3bcdf8eb9d1a9de72c90b4e1c5c03b78389bbfe377227a90b71763ba449d8a2'), 'node_directory_metadata_statx_step.o': (20529, 'c872a3810e20dba02c92e39eb5217331f524ffd3f5186ffc88b7d09650ced518'), 'node_directory_metadata_statx_transport.o': (950, '540639edda1f3df1e5b4cc7cbc3ff7bc261794e4aa212f3156467769935d4cb2')}
ARCHIVE_PIN = (279018, 'bc1ab1adf07d54a685a98f63e295753aaf405fd3cfc8abfd85f8cd5b14b0aba7')
HEX_PIN = (558037, '5e993d90629bdfd05c8f39ac13e501db0b45f57b8eec60a667b3339eb464245e')
PRIOR_ARCHIVE_PIN = (197568, '617f95d32cacd171f2875439490ddf7e4eafd518917a719da83a79041c0a0e91')
REQUIRED_CALLERS = ('hia/platform/node_directory_create_all_v1/CONTRACT.md', 'hia/platform/node_directory_create_all_v1/INHERITANCE.md', 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.json', 'hia/platform/node_directory_create_all_v1/consumer_delta_v2.py', 'hia/platform/node_directory_create_all_v1/linux_x64.S', 'hia/platform/node_directory_create_all_v1/step.hepta', 'hia/platform/node_directory_metadata_statx_v1/CONTRACT.md', 'hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json', 'hia/platform/node_directory_metadata_statx_v1/consumer_original.py', 'hia/platform/node_directory_metadata_statx_v1/linux_x64.S', 'hia/platform/node_directory_metadata_statx_v1/step.hepta', 'hia/platform/node_directory_permissions_v1/CONTRACT.md', 'hia/platform/node_directory_permissions_v1/INHERITANCE.md', 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.json', 'hia/platform/node_directory_permissions_v1/consumer_delta_v2.py', 'hia/platform/node_directory_permissions_v1/linux_x64.S', 'hia/platform/node_directory_permissions_v1/step.hepta', 'hia/platform/node_initialization_current_v1/DIRECTORY_JOINT27.md', 'hia/platform/node_initialization_current_v1/directory_joint27_contract.json', 'hia/platform/node_initialization_current_v1/directory_joint27_source.py', 'hia/tests/node_directory_create_all_layout.c', 'hia/tests/node_directory_metadata_statx_layout.c', 'hia/tests/node_directory_permissions_constants.c', 'hia/tests/rust_node_directory_create_all_filesystem.rs', 'hia/tests/rust_node_directory_create_all_mock.rs', 'hia/tests/rust_node_directory_create_all_step.rs', 'hia/tests/rust_node_directory_create_all_transport_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_filesystem.rs', 'hia/tests/rust_node_directory_metadata_statx_mock.rs', 'hia/tests/rust_node_directory_metadata_statx_step.rs', 'hia/tests/rust_node_directory_metadata_statx_transport_mock.rs', 'hia/tests/rust_node_directory_permissions_filesystem.rs', 'hia/tests/rust_node_directory_permissions_mock.rs', 'hia/tests/rust_node_directory_permissions_step.rs', 'hia/tests/rust_node_directory_permissions_transport_mock.rs', 'trillionnium/crates/trnm-pon-node/src/store.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_open.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_lock.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c')
DIRECTORY_MEMBERS = tuple(name for leaf in LEAVES for name in leaf["members"])


def _measured_constants():
    if ARCHIVE_PIN is None or HEX_PIN is None:
        raise ValueError("joint27 archive calibration remains pending")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked twenty-one-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("twenty-one-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged twenty-one-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_path_exists_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("twenty-one-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    _measured_constants()
    parent = load_parent(source_root)
    creator = parent.load_parent(source_root)
    owner = creator.load_parent(source_root)
    pathname = owner.load_parent(source_root)
    opening = pathname.load_parent(source_root)
    metadata = opening.load_parent(source_root)
    schema = metadata.load_parent(source_root)
    guard = schema.load_parent(source_root)
    path = guard.load_parent(source_root)
    marker = path.load_parent(source_root)
    cleanup = marker.load_parent(source_root)
    base = cleanup.load_parent(source_root)
    source_root = base.checked_path(source_root, directory=True)
    tooling_root = base.checked_path(tooling_root, directory=True)
    caller_root = base.checked_path(caller_root, directory=True) if caller_root else source_root
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or source_root in output.parents:
        raise ValueError("output must be new and external to sources")
    source_names = (base.SOURCES + cleanup.CLEANUP_SOURCES + marker.MARKER_SOURCES
                    + path.PATH_SOURCES + guard.GUARD_SOURCES + schema.SCHEMA_SOURCES
                    + metadata.METADATA_SOURCES + opening.OPEN_SOURCES
                    + pathname.PATH_METADATA_SOURCES + owner.OWNER_LOCK_SOURCES
                    + creator.CREATE_SOURCES + parent.EXISTS_SOURCES + DIRECTORY_SOURCES)
    if len(source_names) != len(set(source_names)) or len(source_names) != 57:
        raise ValueError("complete joint27 producer source roster differs")
    sources_before = base.capture(source_root, source_names)
    support_before = base.capture(source_root, ("hia/components.json", "hia/toolchain.lock.json"))
    tooling_before = base.capture(tooling_root, ("hia/tools/toolchain.py",))
    caller_names = tuple(sorted(set(caller_sources)))
    callers_before = base.capture(caller_root, caller_names)
    compiler = base.checked_path(compiler)
    compiler_before = identity(compiler.read_bytes())
    if compiler_before["sha256"] != compiler_sha256:
        raise ValueError("compiler identity differs")
    if identity(Path(__file__).read_bytes()) != sources_before[PREFIX + "static_build.py"]:
        raise ValueError("executing joint27 builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    # Freshly emit all21 from this source root; reference27 is never a build input.
    prior = parent.build(source_root, tooling_root, output / "prior-twentyone", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-twentyone/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged twenty-one-member archive")
    prior_order = (base.MEMBERS + cleanup.CLEANUP_MEMBERS
                   + (marker.MARKER_MEMBER, path.PATH_MEMBER, guard.GUARD_MEMBER, schema.SCHEMA_MEMBER)
                   + metadata.METADATA_MEMBERS + opening.OPEN_MEMBERS + pathname.PATH_METADATA_MEMBERS
                   + owner.OWNER_LOCK_MEMBERS + creator.CREATE_MEMBERS + parent.EXISTS_MEMBERS)
    if len(prior_order) != 21 or list(prior_order) != prior["member_order"]:
        raise ValueError("twenty-one-member predecessor order differs")
    for name in prior_order:
        raw = (output / "prior-twentyone" / name).read_bytes()
        if identity(raw) != prior["archive_members"][name]["object"]:
            raise ValueError("unchanged twenty-one-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-twentyone" / (stem + suffix)).read_bytes())
    from hia.tools import toolchain
    for leaf in LEAVES:
        source, assembly = leaf["prefix"] + "step.hepta", leaf["prefix"] + "linux_x64.S"
        original = output / (leaf["stem"] + ".original.o")
        receipt, _ = toolchain.build_native(
            source_root / source, original, byte_exports=("f0",),
            kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
        )
        base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
        base.save(output / (leaf["stem"] + ".receipt.json"), receipt)
        renamed = output / leaf["members"][0]
        base.command(output, leaf["name"] + "-step-rename",
                     ["objcopy", "--redefine-sym", "f0=" + leaf["step_symbol"], original, renamed], tooling_root)
        base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
        undefined = base.command(output, leaf["name"] + "-step-undefined",
                                 ["nm", "--undefined-only", renamed], tooling_root)
        if undefined:
            raise ValueError("pure directory HIA step imports an unexpected symbol")
        records[leaf["stem"]] = {
            "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
            "export": leaf["step_symbol"], "receipt": receipt,
        }
        transport = output / leaf["members"][1]
        base.command(output, leaf["name"] + "-assemble-transport",
                     ["as", "--64", "-o", transport, source_root / assembly], tooling_root)
        base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
        undefined = base.command(output, leaf["name"] + "-transport-undefined",
                                 ["nm", "--undefined-only", transport], tooling_root).decode().split()
        if undefined != ["U", leaf["step_symbol"]]:
            raise ValueError("directory transport imports an unexpected symbol")
        sections = base.section_inventory(transport.read_bytes())
        relocs = [value[1] for value in sections.values() if value[0][1] in (4, 9) and value[0][5]]
        if len(relocs) != 1 or len(relocs[0]) != 24 or relocs[0] != sections[".rela.text"][1]:
            raise ValueError("directory transport must have one complete text relocation")
        offset, info, addend = struct.unpack("<QQq", relocs[0])
        if offset != leaf["call"]["offset"] or info & 0xffffffff != 4 or addend != leaf["call"]["addend"]:
            raise ValueError("directory transport relocation differs")
    order = prior_order + DIRECTORY_MEMBERS
    calls = {**prior["transport_calls"], **{leaf["members"][1]: leaf["call"] for leaf in LEAVES}}
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in calls and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        if name in TEXT_PINS:
            base.pin(sections[".text"][1], TEXT_PINS[name], "complete directory text: " + name)
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in prior_order} != prior["archive_members"]:
        raise ValueError("twenty-one-member predecessor changed during joint27 composition")
    public = tuple(prior["public_symbols"]) + tuple(leaf["public_symbol"] for leaf in LEAVES)
    private = tuple(prior["private_step_symbols"]) + tuple(leaf["step_symbol"] for leaf in LEAVES)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete twenty-seven-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("twenty-seven-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("twenty-seven-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete twenty-seven-member archive")
    base.pin(encoded, HEX_PIN, "canonical twenty-seven-member archive encoding")
    (output / "node_init_io_selfhost.hex").write_bytes(encoded)
    if sources_before != base.capture(source_root, source_names) or support_before != base.capture(source_root, support_before):
        raise ValueError("source interval changed")
    if tooling_before != base.capture(tooling_root, tooling_before) or compiler_before != identity(compiler.read_bytes()):
        raise ValueError("tool interval changed")
    if callers_before != base.capture(caller_root, caller_names):
        raise ValueError("caller interval changed")
    manifest = {
        "schema": SCHEMA, "status": "EMITTED_NOT_EXECUTED", "profile": "selfhost", "target": base.PLATFORM,
        "source_files": sources_before, "support_files": support_before, "tooling_files": tooling_before,
        "compiler": compiler_before, "archive": identity(raw), "archive_hex": identity(encoded),
        "archive_members": members, "member_order": list(order), "public_symbols": list(public),
        "private_step_symbols": list(private), "transport_calls": calls,
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "actual_published_parent": None,
        "prior_twentyone_manifest": prior, "prior_twentyone_archive_unchanged": True,
        "three_directory_leaves_freshly_emitted": [leaf["name"] for leaf in LEAVES],
    }
    base.save(output / "node_init_io_selfhost.manifest.json", manifest)
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--tooling-root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256"))
    parser.add_argument("--caller-root", type=Path)
    parser.add_argument("--caller-source", action="append", default=[])
    args = parser.parse_args()
    if not args.compiler or not args.compiler_sha256:
        parser.error("explicit pinned compiler path and SHA256 are required")
    result = build(args.source_root, args.tooling_root, args.output_dir, args.compiler,
                   args.compiler_sha256, args.caller_root, args.caller_source)
    print(json.dumps({"status": result["status"], "archive": result["archive"],
          "archive_hex": result["archive_hex"], "member_order": result["member_order"],
          "minimum_caller_binding_present": result["minimum_caller_binding_present"]}, sort_keys=True))

if __name__ == "__main__":
    main()
