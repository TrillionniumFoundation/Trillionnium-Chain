"""Emit the unchanged five Ingress HIA programs with actual slice entries.

The existing explicit entry implementation is reused under its original profile.
No shared direct API, compiler source, Core body or other public wrapper changes.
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
           and output.parent.resolve() == output.parent, "Fresh canonical emission directory required")
    output.mkdir(mode=0o700)
    before = c.sources()
    result = {"schema": "trnm.ingress-v3.arm-original-operation-emission.v1", "status": "FAIL",
              "programs": [], "source_before": before, "native_execution_qualified": False,
              "whole_worker_qualified": False, "entry_profile": c.ENTRY_PROFILE}

    def put(path, raw):
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        path.chmod(0o600)
        c.need(c.read(path) == raw, "Complete persisted emission bytes")
        return {"path": str(path), "identity": c.identity(raw)}

    original_path = list(sys.path)
    try:
        sys.path.insert(0, str(compiler))
        sys.path.insert(0, str(c.ROOT / "hia/tools"))
        api = importlib.import_module("direct_target")
        entry = importlib.import_module("hia.platform.worker_decisions_aarch64_v1.borrowed_extents")
        c.need(Path(api.__file__).resolve() == c.ROOT / "hia/tools/direct_target.py"
               and Path(entry.__file__).resolve() == c.ROOT / c.ENTRY_MODULE,
               "Exact current shared API and explicit entry origins")
        c.exact(c.read(entry.__file__), c.ENTRY_IDENTITY, "complete reused entry implementation")
        for role, expected in c.OPERATIONS.items():
            folder = output / role
            folder.mkdir(mode=0o700)
            source = c.ROOT / expected["source"]
            c.exact(c.read(source), expected["source_identity"], "unchanged original business source")
            current, core, reference = entry.build(
                api, source, folder / "program.o", folder / "bounded-reference.o", compiler)
            raw, old = c.read(folder / "program.o"), c.read(folder / "bounded-reference.o")
            c.exact(raw, expected["object"], "exact current operation")
            c.exact(old, expected["bounded_object"], "exact original bounded reference")
            core_raw = c.jb(core)
            c.exact(core_raw, expected["core_file"], "complete original Core")
            verified = entry.verify_emission(raw, current, core, old, reference, api, compiler)
            c.verify_operation(role, raw, current, core_raw, old, reference)
            row = {"role": role, "source": {"path": str(source), "identity": expected["source_identity"]},
                   "object": {"path": str(folder / "program.o"), "identity": c.identity(raw)},
                   "bounded_reference": {"path": str(folder / "bounded-reference.o"), "identity": c.identity(old)},
                   "receipt": put(folder / "receipt.json", c.jb(current)),
                   "bounded_receipt": put(folder / "bounded-receipt.json", c.jb(reference)),
                   "core": put(folder / "core.json", core_raw),
                   "complete_independent_verification": put(folder / "verification.json", c.jb(verified))}
            result["programs"].append(row)
        c.need(len(result["programs"]) == 5, "All five original programs emitted")
        result.update(status="FIVE_ORIGINAL_INGRESS_OPERATIONS_WITH_ACTUAL_SLICE_ENTRIES_EMITTED",
                      shared_bounded_api_unchanged=True, original_core_and_all_other_functions_unchanged=True,
                      compiler=str(compiler))
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        sys.path[:] = original_path
        after = c.sources()
        result["source_after"] = after
        result["source_interval_unchanged"] = after == before
        if before != after:
            result["status"] = "FAIL"
        put(output / "result.json", c.jb(result))
    c.need(result["status"] == "FIVE_ORIGINAL_INGRESS_OPERATIONS_WITH_ACTUAL_SLICE_ENTRIES_EMITTED",
           "Emission failed; the complete original result is retained")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = emit(args.compiler, args.output)
    print(json.dumps({"status": result["status"], "operation_count": len(result["programs"]),
                      "result": str(args.output / "result.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
