"""Text authoring for the native callback packet adapter; no native claim."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent.parent
SSA_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
CP_SHA256 = "4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8"
HELPERS = ("cp_read", "cp_put", "cp_copy")


def derive(root):
    helper = root / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    cp = root / "hia/src/control_plane/core.hepta"
    for path, wanted in ((helper, SSA_SHA256), (cp, CP_SHA256)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
            raise ValueError("Frozen authoring dependency differs: " + str(path))
    spec = importlib.util.spec_from_file_location("gc14_frozen_ssa", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    signatures = module.signatures(cp.read_text())
    source = (HERE / "authoring/callback.dsl.py").read_text()
    text = module.compile_source(source, {name: signatures[name] for name in HELPERS},
                                 program="trnm_generation_native_current_callback_v14")
    return text, {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in (helper, cp)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.reference_root.resolve(strict=True)
    subprocess.run(["bash", root / "scripts/project-preflight.sh", "--dev"],
                   cwd=root, check=True, capture_output=True, timeout=30)
    text, inputs = derive(root)
    path = HERE / "callback.hepta"
    if args.check:
        if path.read_text() != text:
            raise ValueError("HIA callback differs from reviewed textual authoring")
    else:
        path.write_text(text)
    print(json.dumps({"callback_sha256": hashlib.sha256(text.encode()).hexdigest(),
                      "inputs": inputs, "native_execution": False,
                      "mode": "check" if args.check else "write"}, sort_keys=True))


if __name__ == "__main__":
    main()
