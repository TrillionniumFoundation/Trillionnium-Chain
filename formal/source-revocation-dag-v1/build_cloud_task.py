"""Build a self-contained, inspectable CPU task from exact local module bytes."""

from __future__ import annotations

import hashlib
from pathlib import Path
import unittest

import test_revocation_model as tests
from benchmark_model import FAMILIES, QUERIES, SIZES


FILES = ("revocation_model.py", "oracle.py", "test_revocation_model.py",
         "benchmark_model.py", "run_validation.py")


def main():
    root = Path(__file__).resolve().parent
    plan = {
        "unit_tests": unittest.defaultTestLoader.loadTestsFromModule(tests).countTestCases(),
        "random_graphs": tests.RANDOM_DAGS,
        "random_cases_per_oracle": tests.RANDOM_DAGS * tests.RANDOM_SETS_PER_DAG,
        "oracle_baselines": 2,
        "benchmark_rows": len(FAMILIES) * len(SIZES) * len(QUERIES),
    }
    embedded = {}
    for name in FILES:
        raw = (root / name).read_bytes()
        embedded[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "source": raw.decode("utf-8")}
    prefix = '''"""Bounded CPU reference-model task. No network, credentials, real models or authority.

Writes revocation_report.json, revocation_benchmark.csv and revocation_tests.txt
in the task working directory. A caller must retain provider/job receipts
separately; this script does not assert that it ran on any cloud provider.
"""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import traceback

'''
    suffix = '''

def main():
    output = Path.cwd()
    names = ("revocation_report.json", "revocation_benchmark.csv", "revocation_tests.txt")
    if any((output / name).exists() for name in names):
        raise RuntimeError("refusing to overwrite an earlier task result")
    capsule_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    try:
        with tempfile.TemporaryDirectory(prefix="revocation-reference-") as temporary:
            root = Path(temporary)
            for name, item in EMBEDDED.items():
                raw = item["source"].encode("utf-8")
                if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    raise RuntimeError("embedded source hash mismatch: " + name)
                (root / name).write_bytes(raw)
            sys.path.insert(0, str(root))
            import run_validation
            report = run_validation.run(root / "evidence")
            report["capsule"] = {
                "sha256": capsule_hash, "bytes": Path(__file__).stat().st_size,
                "embedded_files_verified": len(EMBEDDED),
                "provider_identity": "must_be_established_by_external_runtime_receipt",
                "purpose": "finite_in_memory_reference_model_only",
            }
            (output / names[0]).write_text(json.dumps(report, indent=2) + "\\n", encoding="utf-8")
            (output / names[1]).write_bytes((root / "evidence" / "benchmark.csv").read_bytes())
            (output / names[2]).write_bytes((root / "evidence" / "test_output.txt").read_bytes())
            print(json.dumps({
                "scope": report["qualification_scope"],
                "passed": report["overall_model_checks_passed"],
                "tests": report["unit_tests"]["run"],
                "random_cases": report["random_dag_verification"]["comparisons_attempted"],
                "linear_oracle_cases": report["random_dag_verification"]["linear_comparisons_attempted"],
                "benchmark_rows": len(report["benchmark"]["rows"]) if report["benchmark"] else 0,
                "capsule_sha256": capsule_hash,
                "duration_seconds": report["duration_seconds"],
            }))
            return 0 if report["overall_model_checks_passed"] else 1
    except Exception:
        failure = {
            "schema": "trnm.research.revocation.capsule-failure.v1",
            "qualification_scope": "finite_reference_model_only",
            "overall_model_checks_passed": False,
            "production_authority": False, "final_use_authorized": False,
            "capsule_sha256": capsule_hash,
            "plan": PLAN,
            "error": traceback.format_exc(),
        }
        if not (output / names[0]).exists():
            (output / names[0]).write_text(json.dumps(failure, indent=2) + "\\n", encoding="utf-8")
        print(json.dumps({"scope": "finite_reference_model_only", "passed": False,
                          "capsule_sha256": capsule_hash, "error_recorded": True}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
'''
    raw = (prefix + "PLAN = " + repr(plan) + "\nEMBEDDED = " + repr(embedded) + "\n" + suffix).encode("utf-8")
    if len(raw) > 262144:
        raise RuntimeError("capsule exceeds the observed Colab source-size contract")
    destination = root / "cloud_task.py"
    destination.write_bytes(raw)
    import json
    manifest = {
        "schema": "trnm.research.revocation.capsule-manifest.v1",
        "qualification_scope": "finite_reference_model_only",
        "capsule_file": destination.name, "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(), "plan": plan,
        "embedded_files": {name: {"sha256": item["sha256"],
                                    "bytes": len(item["source"].encode("utf-8"))}
                           for name, item in embedded.items()},
        "artifacts": ["revocation_report.json", "revocation_benchmark.csv", "revocation_tests.txt"],
        "production_authority": False,
    }
    (root / "capsule_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print({"path": str(destination), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})


if __name__ == "__main__":
    main()
