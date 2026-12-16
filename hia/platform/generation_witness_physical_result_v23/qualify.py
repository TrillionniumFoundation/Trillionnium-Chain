"""Retain actual dual-backend executions of the independent V23 HIA unit.

This receipt covers the typed decision unit only, not an owned transport or a
Node replacement. The ordinary unit assertions consume the real native results;
this driver additionally retains the images and every input/returned byte.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import time
import traceback
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hia.tests import test_settlement_generation_witness_physical_result_v23 as tests
from hia.tests.native_support import NativeModule, unlinked_path

SCHEMA = "trnm.generation-witness-physical-result-unit.v23"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def source_paths():
    inputs = json.loads((HERE / "source-inputs.json").read_text())
    paths = [p for p in HERE.rglob("*") if p.is_file()]
    paths += [ROOT / p for p in inputs["sources"]]
    paths += [Path(tests.__file__), ROOT / "hia/tests/native_support.py",
              ROOT / "hia/tools/toolchain.py", ROOT / "hia/components.json",
              ROOT / "hia/toolchain.lock.json"]
    if any("__pycache__" in p.parts for p in paths):
        raise ValueError("Use -B and retain a source tree without Python bytecode")
    return sorted(set(unlinked_path(p) for p in paths))


def capture_sources(paths, destination=None):
    captured = {}
    for path in paths:
        raw = path.read_bytes()
        name = path.relative_to(ROOT).as_posix()
        captured[name] = identity(raw)
        if destination is not None:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    return captured


def bytes_argument(value):
    if type(value) in (bytes, bytearray):
        return {"base64": base64.b64encode(value).decode(), **identity(value)}
    return {"scalar": value}


def qualify(output):
    output = Path(output).absolute()
    if output.is_relative_to(ROOT) or output.exists() or output.is_symlink():
        raise ValueError("Use a fresh output directory outside the checkout")
    unlinked_path(output.parent, directory=True)
    output.mkdir()
    started = time.monotonic()
    paths = source_paths()
    before = capture_sources(paths, output / "source")
    save(output / "source-before.json", before)
    observations = {"selfhost": [], "direct": []}
    builds = {}
    result = {"schema": SCHEMA, "status": "FAIL", "scope": "independent-typed-physical-decision-unit",
              "fresh_native_builds": True, "previous_images_or_results_reused": False,
              "owned_adapter_integrated": False, "actual_socket_outcomes_qualified": False,
              "original_rust_differential_executed": False, "all_error_domains_qualified": False,
              "deadline_performance_closed": False, "full_original_constructor_retired": False,
              "production_activation": False, "whole_chain_native": False}

    class RetainedNativeModule(NativeModule):
        def __init__(self, *args, **kwargs):
            self.retained_backend = kwargs.get("backend", "selfhost")
            super().__init__(*args, **kwargs)
            destination = output / self.retained_backend
            destination.mkdir()
            image = self.library.read_bytes()
            (destination / "decision.so").write_bytes(image)
            if identity(image)["sha256"] != self.artifact_sha256:
                raise ValueError("Native image capture differs from executed image")
            builds[self.retained_backend] = {"build": self.receipt, "image": identity(image)}
            save(destination / "build.json", builds[self.retained_backend])

        def call_many(self, cases, *, timeout=30):
            cases = list(cases)
            actual = super().call_many(cases, timeout=timeout)
            rows = observations[self.retained_backend]
            for (function, arguments), answer in zip(cases, actual):
                row = {"index": len(rows), "function": function,
                       "inputs": [bytes_argument(a) for a in arguments],
                       "status": answer.status, "process_returncode": answer.returncode,
                       "native_value": answer.value, "abi_status": answer.abi_status,
                       "stderr": answer.stderr,
                       "outputs": None if answer.arguments is None else
                           [bytes_argument(a) for a in answer.arguments]}
                rows.append(row)
            # Retain the actual batch before the ordinary semantic assertions
            # run, so a failing case never disappears from the receipt.
            save(output / self.retained_backend / "observations.json", rows)
            return actual

    original_module = tests.NativeModule
    tests.NativeModule = RetainedNativeModule
    log = io.StringIO()
    try:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.GenerationWitnessPhysicalResultV23)
        actual = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        result["tests_run"] = actual.testsRun
        result["test_failures"] = len(actual.failures)
        result["test_errors"] = len(actual.errors)
        result["test_skips"] = len(actual.skipped)
        if not actual.wasSuccessful() or actual.testsRun != 6 or actual.skipped:
            raise ValueError("The actual independent V23 unit assertions did not pass")
        left, right = observations["selfhost"], observations["direct"]
        if not left or left != right or set(builds) != {"selfhost", "direct"}:
            raise ValueError("Actual backend corpus/results differ or a native build is absent")
        if any(row["status"] != "returned" or row["process_returncode"] != 0
               or row["abi_status"] != 0 for row in left + right):
            raise ValueError("A native process failed, trapped or returned an ABI error")
        result.update({"status": "TYPED_PHYSICAL_DECISION_UNIT_PASS",
                       "cases_per_backend": len(left), "actual_native_calls": len(left) + len(right),
                       "same_inputs_and_results_across_backends": True,
                       "host_business_decision_proxy": False, "host_crypto_callbacks": 0,
                       "corpus_sha256": identity(json.dumps([
                           {"function": row["function"], "inputs": row["inputs"]}
                           for row in left], sort_keys=True).encode())["sha256"]})
    except BaseException as error:
        result["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        tests.NativeModule = original_module
        (output / "tests.log").write_text(log.getvalue())
        after = capture_sources(paths)
        save(output / "source-after.json", after)
        result["source_unchanged"] = before == after and paths == source_paths()
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["source_interval_error"] = "Actual unit qualification inputs changed"
        result["native_images"] = {key: value["image"] for key, value in builds.items()}
        result["seconds"] = time.monotonic() - started
        result["evidence"] = {p.relative_to(output).as_posix(): identity(p.read_bytes())
                              for p in sorted(output.rglob("*"))
                              if p.is_file() and not p.is_relative_to(output / "source")}
        save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "source_unchanged", "owned_adapter_integrated",
        "whole_chain_native")}, sort_keys=True))
    return 0 if result["status"] == "TYPED_PHYSICAL_DECISION_UNIT_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
