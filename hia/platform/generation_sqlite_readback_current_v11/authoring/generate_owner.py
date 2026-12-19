"""Textual authoring only; never a runtime evaluator or business oracle."""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
HELPER_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
EXTERNAL = {
    "src/control_plane/core.hepta": ("cp_get","cp_put","cp_copy","cp_wout"),
    "platform/generation_sqlite_owner_v2/owner.hepta": ("gpo_equal","gpo_put32"),
    "src/service_settlement/generation_event_codec_v2.hepta": ("gev2_read_u32",),
    "src/crypto/sha256_stream.hepta": ("tr_read",),
    "src/service_settlement/generation_recovery_checkpoint_v3.hepta": ("generation_recovery_checkpoint_prefix",),
    "src/crypto/sha512_arena.hepta": ("sha512_arena",),
}

def derive(root):
    helper = root / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    raw = helper.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HELPER_SHA256:
        raise ValueError("frozen textual authoring translator changed")
    spec = importlib.util.spec_from_file_location("v11_frozen_ssa_authoring",helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    api = {}
    inputs = {str(helper):hashlib.sha256(raw).hexdigest()}
    for relative,names in EXTERNAL.items():
        path = root / "hia" / relative
        data = path.read_bytes()
        signatures = module.signatures(data.decode())
        api.update({name:signatures[name] for name in names})
        inputs[str(path)] = hashlib.sha256(data).hexdigest()
    api["gc11_compute"] = (["readbuf","mutbuf","mutbuf","u64"],["u32"])
    api["gc11_write32"] = (["mutbuf","u64","u64"],["u64"])
    api["gc11_move_context"] = (["mutbuf"],["u64"])
    semantics = (HERE / "authoring/current.dsl.py").read_text()
    ownership = (HERE / "authoring/ownership.hepta.inc").read_text()
    text = module.compile_source(semantics,api,program="trnm_generation_sqlite_readback_current_v11")
    text = text.replace("effects(read,write,trap)","effects(alloc,read,write,trap)")
    return text + "\n" + ownership, inputs

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root",type=Path,required=True)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    root=args.reference_root.resolve(strict=True)
    subprocess.run(["bash",root/"scripts/project-preflight.sh","--dev"],cwd=root,check=True,capture_output=True,timeout=30)
    text,inputs=derive(root)
    path=HERE/"owner.hepta"
    if args.check:
        if path.read_text()!=text:
            raise ValueError("current readback HIA differs from its authoring source")
    else:
        path.write_text(text)
    print(json.dumps({"owner_sha256":hashlib.sha256(text.encode()).hexdigest(),
                      "functions":text.count("\nfn "),"authoring_inputs":inputs,
                      "mode":"check" if args.check else "write"},sort_keys=True))
if __name__=="__main__":
    main()
