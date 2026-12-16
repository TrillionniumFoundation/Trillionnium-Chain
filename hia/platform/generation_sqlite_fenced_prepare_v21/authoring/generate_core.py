"""Derive the two independent V21 HIA units without changing frozen V12."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
PREFIX = "platform/generation_sqlite_fenced_prepare_v21/"
HELPER_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
SHA512 = ("sha512_arena", "sha512_padding_byte", "sha512_rotr64",
          "sha512_work_load64", "sha512_work_store64", "sha512_state_init",
          "sha512_compress", "sha512_load64", "sha512_store64")
DEPENDENCIES = [
    {"source": "src/crypto/sha512_arena.hepta", "functions": list(SHA512)},
    {"source": "src/service_settlement/generation_recovery_checkpoint_v3.hepta",
     "functions": ["generation_recovery_checkpoint_prefix"]},
    {"source": "src/service_settlement/generation_recovery_context_v3.hepta",
     "functions": ["generation_recovery_hash_context"]},
]


def derive():
    helper = ROOT / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA256:
        raise ValueError("Frozen structured SSA author changed")
    spec = importlib.util.spec_from_file_location("v21_frozen_ssa", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    api = {"g21_owned_hash": (["readbuf", "mutbuf", "mutbuf", "u64"], ["u32"])}
    for row in DEPENDENCIES:
        signatures = module.signatures((ROOT / "hia" / row["source"]).read_text())
        api.update({name: signatures[name] for name in row["functions"]})
    files = {}
    for role in ("frame", "fence"):
        source = (HERE / "authoring" / (role + ".dsl.py")).read_text()
        value = module.compile_source(source, api if role == "fence" else {},
                                      program="trnm_generation_fenced_prepare_v21_" + role)
        if role == "fence":
            value = value.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)")
            value += "\n" + (HERE / "authoring/ownership.hepta.inc").read_text()
        files[role + ".hepta"] = value
    files["component-fragment.json"] = json.dumps({
        PREFIX + "frame.hepta": [], PREFIX + "fence.hepta": DEPENDENCIES,
    }, indent=2) + "\n"
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = derive()
    for name, value in files.items():
        path = HERE / name
        if args.check:
            if path.read_text() != value:
                raise ValueError("Authored V21 unit differs: " + name)
        else:
            path.write_text(value)
    print(json.dumps({"mode": "check" if args.check else "write",
                      "files": {name: {"bytes": len(value.encode()),
                          "sha256": hashlib.sha256(value.encode()).hexdigest()}
                                for name, value in files.items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
