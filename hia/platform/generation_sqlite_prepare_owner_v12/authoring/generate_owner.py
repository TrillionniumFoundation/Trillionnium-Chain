"""Author the HIA physical coordinator and its real writer-COMMIT continuation."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent.parent
HELPER_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
MAKE_SHA256 = "d2cbd42213cc1552fcf8714b2d4f7c24951c56c1a9e05e7dd9a9366d8c8bc551"
MAKE_FRAGMENT_SHA256 = "7e7f7b5c0bd378faefae38e0357b56d32313045953cf9adc8c5ba9e6535822a2"
PREFIX = "platform/generation_sqlite_prepare_owner_v12/"
MAKE = "platform/generation_sqlite_prepare_v10/"
COMMON = {
    "src/control_plane/core.hepta": ("cp_get", "cp_put", "cp_copy", "cp_wcopy", "cp_wout"),
    "src/crypto/sha256_stream.hepta": ("tr_read",),
    "src/service_settlement/generation_event_codec_v2.hepta": ("gev2_read_u32",),
    "platform/generation_sqlite_owner_v2/owner.hepta": ("gpo_equal", "gpo_put32"),
}
COMMIT_NAMES = (
    "gso_status", "gso_same", "gso_prepare_commit",
    "gso_commit_prep", "gso_commit_step", "gso_commit_end",
    "gso_handle", "gso_issue",
)


def derive(root):
    helper = root / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    raw = helper.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HELPER_SHA256:
        raise ValueError("Frozen structured SSA authoring source changed")
    spec = importlib.util.spec_from_file_location("v12_original_ssa_authoring", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    inputs = {str(helper): hashlib.sha256(raw).hexdigest()}
    api = {}
    for relative, names in COMMON.items():
        path = root / "hia" / relative
        data = path.read_bytes()
        signatures = module.signatures(data.decode())
        api.update({name: signatures[name] for name in names})
        inputs[str(path)] = hashlib.sha256(data).hexdigest()
    make_path = root / "hia" / MAKE / "core.hepta"
    make = make_path.read_bytes()
    if hashlib.sha256(make).hexdigest() != MAKE_SHA256:
        raise ValueError("The frozen actual v10 make core changed")
    fragment_path = root / "hia" / MAKE / "component-fragment.json"
    fragment_raw = fragment_path.read_bytes()
    if hashlib.sha256(fragment_raw).hexdigest() != MAKE_FRAGMENT_SHA256:
        raise ValueError("The frozen v10 explicit dependency roster changed")
    inputs[str(make_path)] = MAKE_SHA256
    inputs[str(fragment_path)] = MAKE_FRAGMENT_SHA256
    signatures = module.signatures(make.decode())
    make_names = tuple(name for name in signatures if name != "f0")
    api.update({name: signatures[name] for name in make_names})
    wrapper = re.search(r"(?m)^fn f0\([\s\S]*?^end$", make.decode())
    if wrapper is None:
        raise ValueError("Original make wrapper boundary is absent")
    renamed = wrapper.group().replace("fn f0(", "fn gp12_make(", 1)
    binding = ("hia-asm.v1 hepta.hia.program.v8 trnm_generation_prepare_make_binding_v12\n"
               + renamed + "\n")
    api["gp12_make"] = signatures["f0"]
    api["g12_make_initial"] = (["readbuf", "mutbuf", "mutbuf", "u64"], ["u32"])
    api["g12_validate"] = (["readbuf", "mutbuf", "mutbuf", "u64", "bool"], ["u32"])
    api["g12_write32"] = (["mutbuf", "u64", "u64"], ["u64"])
    semantics = (HERE / "authoring/owner.dsl.py").read_text()
    ownership = (HERE / "authoring/ownership.hepta.inc").read_text()
    main = module.compile_source(semantics, api, program="trnm_generation_sqlite_prepare_owner_v12")
    main = main.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)")
    main += "\n" + ownership
    observation = root / "hia/platform/generation_sqlite_observation_v2/observation.hepta"
    original = observation.read_bytes()
    inputs[str(observation)] = hashlib.sha256(original).hexdigest()
    observation_api = module.signatures(original.decode())
    commit_api = {**api, **{name: observation_api[name] for name in COMMIT_NAMES}}
    commit = module.compile_source(
        (HERE / "authoring/replay_commit.dsl.py").read_text(), commit_api,
        program="trnm_generation_sqlite_replay_commit_v12")
    inherited = json.loads(fragment_raw)[MAKE + "core.hepta"]
    make_rows = [{"source": MAKE + "core.hepta", "functions": list(make_names)}, *inherited]
    fragment = {
        PREFIX + "owner.hepta": [
            {"source": PREFIX + "make_binding.hepta", "functions": ["gp12_make"]},
            *make_rows,
        ],
        PREFIX + "make_binding.hepta": make_rows,
        PREFIX + "replay_commit.hepta": [
            {"source": "platform/generation_sqlite_observation_v2/observation.hepta",
             "functions": list(COMMIT_NAMES)},
            {"source": "src/control_plane/core.hepta", "functions": ["cp_get", "cp_put"]},
            {"source": "src/crypto/sha256_stream.hepta", "functions": ["tr_read"]},
        ],
    }
    files = {"owner.hepta": main, "make_binding.hepta": binding,
             "replay_commit.hepta": commit,
             "component-fragment.json": json.dumps(fragment, indent=2) + "\n"}
    return files, inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.reference_root.resolve(strict=True)
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root,
                   check=True, capture_output=True, timeout=30)
    files, inputs = derive(root)
    for name, value in files.items():
        path = HERE / name
        if args.check:
            if path.read_text() != value:
                raise ValueError("Authored HIA source differs: " + name)
        else:
            path.write_text(value)
    print(json.dumps({
        "mode": "check" if args.check else "write",
        "files": {name: {"bytes": len(value.encode()),
                         "sha256": hashlib.sha256(value.encode()).hexdigest(),
                         "functions": value.count("\nfn ") if name.endswith(".hepta") else None}
                  for name, value in files.items()},
        "authoring_inputs": inputs, "native_execution_qualified": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
