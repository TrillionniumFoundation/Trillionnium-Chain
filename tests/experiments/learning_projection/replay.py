"""Read the public projection, leaving the original native evidence gate intact."""
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = Path("evidence/cell-learning-completion-20261108/native-readbacks")
BATCH = "docs/security/public-evidence-redaction-20261224-r004-batch-002.json"
MANIFEST = "fixture-manifest.json"
LOG = "native.stdout"
TEST = "test_cell_learning_completion_join.py"
INPUT_PIN = "5961e55adc9207139fbc4914e51331365d3e9d41b73d6e15d5d375627cb6a13c"
MANIFEST_PIN = "20494674f908eb9b2565a561b5a5567abb5666b6fdfa450f8e89daf02dec31e7"
BATCH_PIN = "6e6bf6809e3e87e02036b7b889d7e12ee78f04cba7645ca6539f5efeaebe621f"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, pin):
    raw = path.read_bytes()
    check(digest(raw) == pin, "source changed: " + path.name)
    return raw


def reconcile(previous, current, entry):
    check(entry["path"] == (DATA / LOG).as_posix() and entry["redactions"] == 154,
          "projection identity")
    check(previous["source_log_sha256"] == entry["source_sha256"]
          and current["source_log_sha256"] == entry["redacted_sha256"]
          and entry["redacted_sha256"] != entry["source_sha256"], "log provenance")
    expected = copy.deepcopy(previous)
    expected["source_log_sha256"] = entry["redacted_sha256"]
    changes = []
    for phase, records in expected["exports"].items():
        for kind, point in records["captures"].items():
            before = point["byte_offset"]
            point["byte_offset"] -= 8435
            check(point["byte_offset"] >= 0, "negative offset")
            changes.append(dict(phase=phase, kind=kind, earlier=before,
                                public=point["byte_offset"], length=point["byte_length"]))
    check(len(changes) == 10 and current == expected, "change outside reviewed metadata")
    return changes


def run():
    scripts = json.loads(pinned(HERE / "inputs.json", INPUT_PIN))
    sources = {name: pinned(ROOT / "scripts" / name, pin) for name, pin in scripts.items()}
    old = json.loads(pinned(ROOT / DATA / MANIFEST, MANIFEST_PIN))
    rows = json.loads(pinned(ROOT / BATCH, BATCH_PIN))["paths"]
    targets = [r for r in rows if r["path"] == (DATA / LOG).as_posix()]
    check(len(targets) == 1, "projection roster")
    item = targets[0]
    raw_log = pinned(ROOT / DATA / LOG, item["redacted_sha256"])
    files = {p: pinned(ROOT / DATA / p, sha)
             for phase in old["exports"].values() for p, sha in phase["files"].items()}
    check(len(files) == 30, "retained file count")
    # Verify the unchanged source still refuses the redacted log. Do not suppress
    # a different error or convert this to native qualification.
    first = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / TEST)],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
    check(first.returncode in (1, 5) and "AssertionError: original native stdout changed" in first.stderr
          and "Ran 0 tests" in first.stderr and "FAILED (errors=1)" in first.stderr,
          "expected original setup refusal")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        code = base / "scripts"
        code.mkdir()
        for name, data in sources.items():
            (code / name).write_bytes(data)
        dest = base / DATA
        public_log = base / "projected.log"
        public_log.write_bytes(raw_log)
        # Generate only in a new tree, never in the original fixture directory.
        subprocess.run([sys.executable, "-B", str(code / "capture_cell_learning_completion.py"),
                        "--log", str(public_log), "--native-source", old["native_source"],
                        "--output", str(dest)], cwd=base, capture_output=True, timeout=60, check=True)
        check({f.name for f in dest.iterdir()} == set(files) | {LOG, MANIFEST}, "derived file roster")
        check((dest / LOG).read_bytes() == raw_log, "log")
        for name, retained in files.items():
            check((dest / name).read_bytes() == retained, "different export " + name)
        new = json.loads((dest / MANIFEST).read_bytes())
        shifts = reconcile(old, new, item)
        control = subprocess.run([sys.executable, "-B", str(code / TEST), "-v"], cwd=base,
                                 capture_output=True, text=True, timeout=60)
        tests = re.findall(r"^(test_\w+) \(.*\) \.\.\. ok$", control.stderr, re.M)
        check(control.returncode == 0 and len(set(tests)) == len(tests) == 13
              and "Ran 13 tests" in control.stderr and control.stderr.strip().endswith("OK"),
              "projected replay")
        for name, source in sources.items():
            check((code / name).read_bytes() == source, "copied script changed")
        projection_sha256 = digest((dest / MANIFEST).read_bytes())
    pinned(ROOT / DATA / MANIFEST, MANIFEST_PIN)
    pinned(ROOT / DATA / LOG, item["redacted_sha256"])
    return dict(scope="public redacted projection in a disposable directory",
                historical_manifest_sha256=MANIFEST_PIN,
                public_capture_manifest_sha256=projection_sha256,
                recorded_source_log_sha256=item["source_sha256"],
                public_log_sha256=item["redacted_sha256"], retained_files=len(files),
                original_refusal="original native stdout changed", original_tests_executed=0,
                projected_tests=sorted(tests), captures=shifts,
                original_log_verified=False, independent_operator_verified=False,
                model_quality_verified=False, production_activation=False, qualification="HOLD_NO_GO")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
