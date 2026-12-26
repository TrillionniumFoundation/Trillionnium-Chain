"""Fresh29 production builder. Rebuild all27 predecessors and the Names pair.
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
PREFIX = "hia/platform/node_directory_names29_v1/"
PARENT_BUILDER = "hia/platform/node_directory_joint27_v1/static_build.py"
PARENT_BUILDER_PIN = (22472, 'fddb6e32da183b281881f90bfd37b13a7115427775c0c4126e031236f4def8d4')
SCHEMA = 'trnm.node-init-io.complete-directory-names29-static-publication.v14'
LEAVES = [{"name":"names","prefix":"hia/platform/node_directory_names_v1/","stem":"node_directory_names_step","members":["node_directory_names_step.o","node_directory_names_transport.o"],"step_symbol":"trnm_node_directory_names_step_hia_v1","public_symbol":"trnm_node_directory_names_hia_v1","call":{"addend":-4,"offset":192,"relocation":"R_X86_64_PLT32","target":"trnm_node_directory_names_step_hia_v1"}}]
NAMES_SOURCES = ("hia/platform/node_directory_names_v1/step.hepta", "hia/platform/node_directory_names_v1/linux_x64.S", "hia/platform/node_directory_names_v1/CONTRACT.md", "hia/platform/node_directory_names29_v1/static_build.py",)
EXECUTABLE_PINS = {"hia/platform/node_directory_names_v1/step.hepta": (47478, '3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a'), "hia/platform/node_directory_names_v1/linux_x64.S": (10341, 'a3bdea7b0dbfdcfc367952f1b41de19d4846b637d786fa9a33c5ad54fa246d62')}
OBJECT_PINS = {"node_directory_names_step.original.o": (40472, '5b2d951067165991c5fb253389a1d588af35aab3f261732d4af58b47fc6e2a3f'), "node_directory_names_step.o": (40504, 'f2a6d3e988001975858729a3f6f5b7130ce9081adb78d6909169033d2f6edfdf'), "node_directory_names_transport.o": (3144, '563f74b52a1c9bf6cf418fc0cbf581d1884ab4b73a2bea2eb9e9ff98e1c1a973')}
TEXT_PINS = {"node_directory_names_step.o": (39893, 'a4c26672220964b605cb4ed6eb525978e842fe0f36dbbbda28d8c916d9157c0d'), "node_directory_names_transport.o": (2258, '9a8e3bdfa6ca06b50e7cc7406d404025c4314e122859927ef04cfa0b91b4058e')}
ARCHIVE_PIN = (322928, 'b17537d3b48f8fa6c33ac29517ac8f6ff5d990382935d9cb2539440fca51bc08')
HEX_PIN = (645857, '43f875e1db8eac39069519be6cab004e23e446f3cc1ab19ec2705c7403195721')
PRIOR_ARCHIVE_PIN = (279018, 'bc1ab1adf07d54a685a98f63e295753aaf405fd3cfc8abfd85f8cd5b14b0aba7')
REQUIRED_CALLERS = ("hia/platform/node_directory_create_all_v1/CONTRACT.md", "hia/platform/node_directory_create_all_v1/INHERITANCE.md", "hia/platform/node_directory_create_all_v1/consumer_delta_v2.json", "hia/platform/node_directory_create_all_v1/consumer_delta_v2.py", "hia/platform/node_directory_create_all_v1/linux_x64.S", "hia/platform/node_directory_create_all_v1/step.hepta", "hia/platform/node_directory_metadata_statx_v1/CONTRACT.md", "hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json", "hia/platform/node_directory_metadata_statx_v1/consumer_original.py", "hia/platform/node_directory_metadata_statx_v1/linux_x64.S", "hia/platform/node_directory_metadata_statx_v1/step.hepta", "hia/platform/node_directory_names_v1/CONTRACT.md", "hia/platform/node_directory_names_v1/INHERITANCE.md", "hia/platform/node_directory_names_v1/consumer_source.py", "hia/platform/node_directory_names_v1/linux_x64.S", "hia/platform/node_directory_names_v1/step.hepta", "hia/platform/node_directory_permissions_v1/CONTRACT.md", "hia/platform/node_directory_permissions_v1/INHERITANCE.md", "hia/platform/node_directory_permissions_v1/consumer_delta_v2.json", "hia/platform/node_directory_permissions_v1/consumer_delta_v2.py", "hia/platform/node_directory_permissions_v1/linux_x64.S", "hia/platform/node_directory_permissions_v1/step.hepta", "hia/platform/node_initialization_current_v1/DIRECTORY_JOINT27.md", "hia/platform/node_initialization_current_v1/DIRECTORY_NAMES29.md", "hia/platform/node_initialization_current_v1/directory_joint27_contract.json", "hia/platform/node_initialization_current_v1/directory_joint27_source.py", "hia/platform/node_initialization_current_v1/directory_names29_contract.json", "hia/platform/node_initialization_current_v1/directory_names29_source.py", "hia/tests/node_directory_create_all_layout.c", "hia/tests/node_directory_metadata_statx_layout.c", "hia/tests/node_directory_names_native.rs", "hia/tests/node_directory_names_step.c", "hia/tests/node_directory_names_transport.c", "hia/tests/node_directory_names_wrapper.rs", "hia/tests/node_directory_permissions_constants.c", "hia/tests/rust_node_directory_create_all_filesystem.rs", "hia/tests/rust_node_directory_create_all_mock.rs", "hia/tests/rust_node_directory_create_all_step.rs", "hia/tests/rust_node_directory_create_all_transport_mock.rs", "hia/tests/rust_node_directory_metadata_statx_filesystem.rs", "hia/tests/rust_node_directory_metadata_statx_mock.rs", "hia/tests/rust_node_directory_metadata_statx_step.rs", "hia/tests/rust_node_directory_metadata_statx_transport_mock.rs", "hia/tests/rust_node_directory_names_consumer.rs", "hia/tests/rust_node_directory_permissions_filesystem.rs", "hia/tests/rust_node_directory_permissions_mock.rs", "hia/tests/rust_node_directory_permissions_step.rs", "hia/tests/rust_node_directory_permissions_transport_mock.rs", "trillionnium/crates/trnm-pon-node/src/store.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_open.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_lock.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs", "trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs", "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c",)
NAMES_MEMBERS = tuple(name for leaf in LEAVES for name in leaf["members"])


def _measured_constants():
    if ARCHIVE_PIN is None or HEX_PIN is None:
        raise ValueError("names29 archive calibration remains pending")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked twenty-seven-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("twenty-seven-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged twenty-seven-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_directory_joint27_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("twenty-seven-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    _measured_constants()
    parent = load_parent(source_root)
    exists = parent.load_parent(source_root)
    creator = exists.load_parent(source_root)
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
                    + creator.CREATE_SOURCES + exists.EXISTS_SOURCES
                    + parent.DIRECTORY_SOURCES + NAMES_SOURCES)
    if len(source_names) != len(set(source_names)) or len(source_names) != 61:
        raise ValueError("complete names29 producer source roster differs")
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
        raise ValueError("executing names29 builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    # Freshly emit all27 from this source root; reference29 is never a build input.
    prior = parent.build(source_root, tooling_root, output / "prior-twentyseven", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-twentyseven/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged twenty-seven-member archive")
    prior_order = (base.MEMBERS + cleanup.CLEANUP_MEMBERS
                   + (marker.MARKER_MEMBER, path.PATH_MEMBER, guard.GUARD_MEMBER, schema.SCHEMA_MEMBER)
                   + metadata.METADATA_MEMBERS + opening.OPEN_MEMBERS + pathname.PATH_METADATA_MEMBERS
                   + owner.OWNER_LOCK_MEMBERS + creator.CREATE_MEMBERS + exists.EXISTS_MEMBERS
                   + parent.DIRECTORY_MEMBERS)
    if len(prior_order) != 27 or list(prior_order) != prior["member_order"]:
        raise ValueError("twenty-seven-member predecessor order differs")
    for name in prior_order:
        raw = (output / "prior-twentyseven" / name).read_bytes()
        if identity(raw) != prior["archive_members"][name]["object"]:
            raise ValueError("unchanged twenty-seven-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-twentyseven" / (stem + suffix)).read_bytes())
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
    order = prior_order + NAMES_MEMBERS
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
        raise ValueError("twenty-seven-member predecessor changed during names29 composition")
    public = tuple(prior["public_symbols"]) + tuple(leaf["public_symbol"] for leaf in LEAVES)
    private = tuple(prior["private_step_symbols"]) + tuple(leaf["step_symbol"] for leaf in LEAVES)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete twenty-nine-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("twenty-nine-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("twenty-nine-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete twenty-nine-member archive")
    base.pin(encoded, HEX_PIN, "canonical twenty-nine-member archive encoding")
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
        "prior_twentyseven_manifest": prior, "prior_twentyseven_archive_unchanged": True,
        "directory_names_freshly_emitted": True,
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
