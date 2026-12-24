"""Emit the six-member ordinary Node initialization archive.

Freshly emit and verify the unchanged five-member cleanup predecessor, then
append the marker intake state owner. No Node or native I/O is executed.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_marker_validation_v1/"
PARENT_BUILDER = "hia/platform/node_init_cleanup_v1/static_build.py"
PARENT_BUILDER_PIN = (12669, "506bb3b7ac801bcdd5a4847493deefa064d6d7da4375421d81889a2b368086e8")
SCHEMA = "trnm.node-init-io.complete-marker-static-publication.v3"
PUBLIC_SYMBOL = "trnm_node_init_marker_validate_hia_v1"
MARKER_SOURCES = tuple(PREFIX + name for name in
    ("validate.hepta", "CONTRACT.md", "static_build.py"))
EXECUTABLE_PIN = (8576, "0be835e1bb09fe38a017813238634c29284ec95f34991fbee2a3449ebff2c8ed")
MARKER_MEMBER = "node_init_marker_validation.o"
OBJECT_PINS = {
    "node_init_marker_validation.original.o": (10936, "7cd84219efbff32ce9bf64d94670002d90fcfc43c6ef1231a827e0c815030354"),
    MARKER_MEMBER: (10968, "f2372be2e7eea96ee8511b86889537dd881008a567243ee21fe46af536c1265b"),
}
ARCHIVE_PIN = (58526, "602cc2a8bf58764cb1bcff57a0e9ab4c7645d2c9d72c787f36e8cc827979cb9e")
HEX_PIN = (117053, "063bb4ab7f8d24cf03c83e1277f73fef9b8cbf1f6df92e87ae6f87b9ad7c4639")
PRIOR_ARCHIVE_PIN = (47426, "ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4")
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked five-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("five-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged five-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_init_cleanup_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("five-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    parent = load_parent(source_root)
    base = parent.load_parent(source_root)
    source_root = base.checked_path(source_root, directory=True)
    tooling_root = base.checked_path(tooling_root, directory=True)
    caller_root = base.checked_path(caller_root, directory=True) if caller_root else source_root
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or source_root in output.parents:
        raise ValueError("output must be new and external to sources")
    source_names = base.SOURCES + parent.CLEANUP_SOURCES + MARKER_SOURCES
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
        raise ValueError("executing marker builder differs from captured source")
    base.pin((source_root / MARKER_SOURCES[0]).read_bytes(), EXECUTABLE_PIN, "marker HIA source")
    output.mkdir(mode=0o700)
    prior = parent.build(source_root, tooling_root, output / "prior-five", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-five/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged five-member archive")
    prior_order = base.MEMBERS + parent.CLEANUP_MEMBERS
    for name in prior_order:
        raw = (output / "prior-five" / name).read_bytes()
        expected = prior["archive_members"][name]["object"]
        if identity(raw) != expected:
            raise ValueError("unchanged five-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-five" / (stem + suffix)).read_bytes())
    from hia.tools import toolchain
    original = output / "node_init_marker_validation.original.o"
    receipt, _ = toolchain.build_native(
        source_root / MARKER_SOURCES[0], original, byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_init_marker_validation.receipt.json", receipt)
    renamed = output / MARKER_MEMBER
    base.command(output, "marker-rename", ["objcopy", "--redefine-sym", "f0=" + PUBLIC_SYMBOL,
                 original, renamed], tooling_root)
    base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
    undefined = base.command(output, "marker-undefined", ["nm", "--undefined-only", renamed],
                             tooling_root)
    if undefined:
        raise ValueError("pure marker state owner imports an unexpected symbol")
    records["node_init_marker_validation"] = {
        "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
        "export": PUBLIC_SYMBOL, "receipt": receipt,
    }
    order = prior_order + (MARKER_MEMBER,)
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in (base.MEMBERS[2], parent.CLEANUP_MEMBERS[1]) and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in prior_order} != prior["archive_members"]:
        raise ValueError("five-member predecessor changed during marker composition")
    public = tuple(prior["public_symbols"]) + (PUBLIC_SYMBOL,)
    private = tuple(prior["private_step_symbols"])
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete six-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("six-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("six-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete six-member archive")
    base.pin(encoded, HEX_PIN, "canonical six-member archive encoding")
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
        "private_step_symbols": list(private), "transport_calls": prior["transport_calls"],
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "prior_five_manifest": prior, "prior_five_archive_unchanged": True,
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
