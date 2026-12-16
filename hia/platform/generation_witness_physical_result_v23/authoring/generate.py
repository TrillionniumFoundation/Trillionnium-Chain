"""Derive the independent typed transport-result HIA unit."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
PREFIX = "platform/generation_witness_physical_result_v23/"
HELPER_SHA256 = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"


def derive():
    helper = ROOT / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA256:
        raise ValueError("Frozen structured SSA author changed")
    spec = importlib.util.spec_from_file_location("v23_frozen_ssa", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    value = module.compile_source((HERE / "authoring/decision.dsl.py").read_text(), {},
                                  program="trnm_generation_witness_physical_result_v23")
    return {"decision.hepta": value,
            "component-fragment.json": json.dumps({PREFIX + "decision.hepta": []}, indent=2) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = derive()
    for name, value in files.items():
        path = HERE / name
        if args.check:
            if path.read_text() != value:
                raise ValueError("Authored V23 unit differs: " + name)
        else:
            path.write_text(value)
    print(json.dumps({"mode": "check" if args.check else "write",
                      "files": {name: {"bytes": len(value.encode()),
                          "sha256": hashlib.sha256(value.encode()).hexdigest()}
                                for name, value in files.items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
