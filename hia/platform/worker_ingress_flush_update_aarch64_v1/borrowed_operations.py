"""Emit both unchanged HIA operations with the existing actual-slice entry.

Only update is the production mutation object. The encoder is retained for the
original full update-to-JSON qualification. Both bounded reference objects and
complete receipts remain independently reproducible.
"""
from pathlib import Path
import argparse
import importlib
import json
import os
import sys
import traceback
from . import contract as c


def emit(compiler, output):
    compiler = Path(compiler).resolve(strict=True)
    output = Path(output).absolute()
    c.need(not output.exists() and not output.is_symlink()
           and output.parent.resolve() == output.parent, "Fresh canonical emission directory")
    output.mkdir(mode=0o700)
    result = {"schema": "trnm.ingress-flush-update.arm-emission.v1", "status": "FAIL",
              "programs": [], "native_execution_qualified": False, "whole_worker_qualified": False}
    original_path = list(sys.path)
    before = None
    def put(name, raw):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        path.chmod(0o600)
        c.need(c.read(path) == raw, "Complete persisted emission output")
        return {"path": str(path), "identity": c.identity(raw)}
    try:
        before, authoring = c.sources(compiler)
        result["source_before"] = before
        result["explicit_arm_authoring"] = put("authoring.json", c.jb(authoring))
        sys.path.insert(0, str(compiler))
        sys.path.insert(0, str(c.ROOT / "hia/tools"))
        api = importlib.import_module("direct_target")
        entry = importlib.import_module("hia.platform.worker_decisions_aarch64_v1.borrowed_extents")
        c.need(Path(api.__file__).resolve() == c.ROOT / "hia/tools/direct_target.py"
               and Path(entry.__file__).resolve() == c.ROOT / c.ENTRY
               and c.identity(c.read(entry.__file__)) == c.ENTRY_PIN, "Fixed actual API and entry origins")
        for role, source in c.OPERATIONS.items():
            folder = output / role
            folder.mkdir(mode=0o700)
            current, core, reference = entry.build(api, c.ROOT / source["source"],
                folder / "program.o", folder / "bounded-reference.o", compiler)
            raw, old = c.read(folder / "program.o"), c.read(folder / "bounded-reference.o")
            verified = entry.verify_emission(raw, current, core, old, reference, api, compiler)
            c.need(current["chain_migration"]["source_sha256"] == source["identity"]["sha256"]
                   and current["claims"]["shared_bounded_api_modified"] is False,
                   "Original business input and unchanged bounded API")
            row = {"role": role, "source": source,
                   "object": {"path": str(folder / "program.o"), "identity": c.identity(raw)},
                   "bounded_reference": {"path": str(folder / "bounded-reference.o"), "identity": c.identity(old)},
                   "receipt": put(role + "/receipt.json", c.jb(current)),
                   "bounded_receipt": put(role + "/bounded-receipt.json", c.jb(reference)),
                   "core": put(role + "/core.json", c.jb(core)),
                   "independent_verification": put(role + "/verification.json", c.jb(verified))}
            result["programs"].append(row)
        c.need([r["role"] for r in result["programs"]] == list(c.OPERATIONS), "Both complete operations")
        result.update(status="ORIGINAL_FLUSH_UPDATE_AND_ENCODER_ARM_OBJECTS_EMITTED",
                      production_roles=["update"], qualification_only_roles=["encoder"],
                      compiler=str(compiler), compiler_self_hosted=False,
                      original_core_and_all_nonentry_functions_unchanged=True)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        sys.path[:] = original_path
        if before is not None:
            try:
                after, authoring_after = c.sources(compiler)
                result["source_after"] = after
                result["source_interval_unchanged"] = after == before and authoring_after == authoring
                if not result["source_interval_unchanged"]:
                    result["status"] = "FAIL"
            except BaseException as error:
                result.update(status="FAIL", final_guard_error=repr(error),
                              final_guard_traceback=traceback.format_exc())
        put("result.json", c.jb(result))
    c.need(result["status"] == "ORIGINAL_FLUSH_UPDATE_AND_ENCODER_ARM_OBJECTS_EMITTED",
           "ARM emission failed; original failure remains in result.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    value = emit(args.compiler, args.output)
    print(json.dumps({"status": value["status"], "result_path": str(args.output / "result.json")}))


if __name__ == "__main__":
    main()
