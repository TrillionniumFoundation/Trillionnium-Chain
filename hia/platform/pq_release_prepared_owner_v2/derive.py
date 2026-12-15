"""Emit reviewed SysV objects from HIA. Retained C is a behavioral reference."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("TRNM_PQ_V2_SOURCE_ROOT") or HERE.parents[2]).resolve()
ANCHOR = "19e2d770576b0cd4fe9d9060b4a6493c88f92667"
V1 = "hia/platform/pq_release_prepared_owner_v1/"
ROLES = (("lifetime", "P65LIF02"), ("bundle_bridge", "P65BND02"))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def generate(root=ROOT):
    root = Path(root).resolve(strict=True)
    sys.path.insert(0, str(root))
    from hia.tools.toolchain import pinned_toolchain
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program
    from hepta.object_symbols import inspect_object_symbols
    inputs = {}
    for name in (V1 + "lifetime.c", V1 + "bundle_bridge.c", V1 + "prepared_owner.h",
                 V1 + "source-binding.json", V1 + "derive.py",
                 "hia/platform/model_state_owner/authoring/structured_ssa.py"):
        path = root / name
        raw = path.read_bytes()
        old = subprocess.run(["git", "-C", str(root), "cat-file", "blob", ANCHOR + ":" + name],
                             capture_output=True, check=True, timeout=30).stdout
        if path.is_symlink() or raw != old:
            raise ValueError("Frozen behavioral/generator source differs: " + name)
        inputs[name] = identity(raw)
    # Reuse only its source-to-ISA emitter routine, not generate() or C bridges.
    spec = importlib.util.spec_from_file_location("pq_v2_isa_emitter",
                                                  root / (V1 + "derive.py"))
    author = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(author)
    sources, objects, authored = {}, {}, {}
    for name, tag in ROLES:
        path = HERE / (name + "_linux_x64.S")
        if path.is_symlink():
            raise ValueError("Linked authored ISA")
        assembly = path.read_bytes()
        source, raw = author.emitter(assembly, tag.encode(), name)
        header, body = source.split(b"\n", 1)
        if not header.endswith(b"_emitter_v1"):
            raise ValueError("Unexpected retained emitter header")
        source = header[:-2] + b"v2\n" + body
        program = assemble_program(source.decode())
        symbols = inspect_object_symbols(raw, "ELF64", 62)
        expected_defined = ({
            "trnm_prepared_cache_new", "trnm_prepared_cache_drop",
            "trnm_prepared_map_verify", "trnm_prepared_callback_verify",
            "trnm_pq_prepared_map_snapshot_v1", "trnm_pq_prepared_material_references_v2",
        } if name == "lifetime" else {"trnm_pq_bundle_accept_v1"})
        expected_imports = ({
            "trnm_bundle_v1_cache_prepare", "trnm_bundle_v1_cached_verify",
            "trnm_bundle_v1_selection", "trnm_pq_kind", "trnm_pq_key_public_spki",
            "trnm_pq_key_public_key_id", "trnm_pq_rotation_kind", "trnm_pq_release_kind",
            "calloc", "free", "memcpy", "memcmp",
        } if name == "lifetime" else {
            "trnm_bundle_v1_unsigned", "trnm_bundle_v1_identity", "trnm_bundle_v1_locator",
            "trnm_bundle_v1_message", "trnm_bundle_v1_state", "trnm_bundle_v1_guard",
            "trnm_prepared_callback_verify", "trnm_pq_rotation_kind",
            "trnm_pq_transition_kind", "calloc", "free",
        })
        if symbols["defined"] != expected_defined or symbols["undefined"] != expected_imports:
            raise ValueError("Authored runtime object symbol surface differs: " + name)
        sources[name + "_emitter.hepta"] = source
        authored[path.name] = identity(assembly)
        objects[name] = {**identity(raw), "tag": tag,
                        "defined": sorted(symbols["defined"]),
                        "undefined": sorted(symbols["undefined"]),
                        "core_sha256": program.sha256,
                        "functions": len(program.as_dict()["functions"])}
    binding = {"schema": "trnm.pq-prepared-owner-source-binding.v2", "anchor": ANCHOR,
        "behavioral_references": inputs, "authored_isa": authored, "objects": objects,
        "outputs": {name: identity(raw) for name, raw in sorted(sources.items())},
        "generator": identity(Path(__file__).read_bytes()), "reference_c_compiled": False,
        "runtime_objects_emitted_by_hia": True, "independent_as_byte_check_required": True,
        "native_lifetime_bridge_language": "HIA-emitted-Linux-x86-64-SysV-ISA",
        "pure_portable_hia_owner_claimed": False, "map_bytes": 3968,
        "cache_payload_bytes": 36992, "cache_allocation_bytes": 37032,
        "bundle_transient_header_bytes": 1322}
    return sources, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources, binding = generate()
    sources["source-binding.json"] = (json.dumps(binding, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in sources.items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != raw:
                raise ValueError("Derived v2 source differs: " + name)
        else:
            path.write_bytes(raw)
    print(json.dumps({"status": "SOURCE_DERIVATION_CHECKED", "objects": binding["objects"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
