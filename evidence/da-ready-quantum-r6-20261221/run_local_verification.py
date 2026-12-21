"""Recompute downloaded frozen R6 evidence; do not run native workloads."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = HERE / "frozen" / "evidence"
EXP = FROZEN / "ext4-ready-quantum-abba-v2"
MANIFEST = FROZEN / "native-gates-v1" / "source-before-gates.json"
SCRIPTS = FROZEN / "delivery-inputs"
ORIGINAL = EXP / "input-original-independent-checker.py"
OUTPUT = HERE / "local-recomputation-v1"
OUTPUT.mkdir(exist_ok=False)
steps = []


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(name, argv):
    with (OUTPUT / (name + ".stdout")).open("wb") as out:
        with (OUTPUT / (name + ".stderr")).open("wb") as err:
            result = subprocess.run(argv, stdout=out, stderr=err, timeout=60)
    steps.append({"name": name, "argv": argv, "exit_code": result.returncode,
                  "stdout_sha256": sha(OUTPUT / (name + ".stdout")),
                  "stderr_sha256": sha(OUTPUT / (name + ".stderr"))})
    (OUTPUT / "steps.json").write_text(json.dumps(steps, indent=2) + "\n")
    assert result.returncode == 0, name


run("full-abba", [sys.executable, str(SCRIPTS / "independent_quantum_recompute_v2.py"),
                  str(EXP), str(MANIFEST), str(OUTPUT / "full-abba"), str(ORIGINAL)])
pairs = [(OUTPUT / "full-abba" / name, EXP / "independent-v1" / name)
         for name in ["A1-original.json", "B1-original.json", "B2-original.json",
                      "A2-original.json", "summary.json"]]
for cohort, raw, original_expected, phase_expected in [
    ("v2-compat", EXP / "phase-compat/native.stdout",
     EXP / "phase-compat/independent-original.json", EXP / "phase-compat/independent-subphases.json"),
    ("v1-failed-functional-only", FROZEN / "ext4-ready-quantum-abba-v1/phase-compat/native.stdout",
     FROZEN / "failed-v1-functional-only-analysis/original-functional.json",
     FROZEN / "failed-v1-functional-only-analysis/phase-functional.json"),
]:
    original_out = OUTPUT / (cohort + "-original.json")
    phase_out = OUTPUT / (cohort + "-phase.json")
    run(cohort + "-original", [sys.executable, str(ORIGINAL), str(raw), str(original_out)])
    run(cohort + "-phase", [sys.executable, str(SCRIPTS / "independent_phase_compatibility.py"),
                           str(raw), str(MANIFEST), str(phase_out)])
    pairs.extend([(original_out, original_expected), (phase_out, phase_expected)])

equal = []
for actual, expected in pairs:
    assert actual.read_bytes() == expected.read_bytes(), (actual, expected)
    equal.append({"local": str(actual.relative_to(HERE)),
                  "frozen": str(expected.relative_to(HERE)), "sha256": sha(actual)})

summary = json.loads((OUTPUT / "full-abba/summary.json").read_text())
receipt = {
    "status": "PASS_LOCAL_RECOMPUTATION_BYTE_EQUAL_TO_NATIVE_ANALYSIS",
    "native_executions_added": 0,
    "byte_equal_json_outputs": equal,
    "original_owner_and_arithmetic_checks": summary["original_arithmetic_owner_checks"],
    "additional_full_abba_checks": summary["checks"],
    "full_matrix_observations": summary["observed_observations"],
    "legacy_subset_observations_included_in_full_matrix": False,
    "prior_v1_environment_cohort_status": "FAILED_NATIVE_COHORT_PRESERVED",
    "prior_v1_abba_invocations": 0,
    "frozen_inputs_modified": False,
}
(OUTPUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps({k: v for k, v in receipt.items() if k != "byte_equal_json_outputs"}
                 | {"byte_equal_json_count": len(equal)}))
