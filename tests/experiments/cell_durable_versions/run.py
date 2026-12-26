"""Check the seven owner phases, or run each phase as a separate process."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIELDS = "phase generation protected active pending expired historical_versions historical_objects occupied promised copied readbacks".split()
EXPECTED = [
    (1, 1, 1, 0, 1, 0, 1, 2, 8192, 0, 4080, 0),
    (2, 1, 1, 0, 1, 0, 1, 2, 8192, 0, 4208, 0),
    (3, 3, 2, 1, 1, 0, 2, 3, 12288, 0, 8288, 1),
    (4, 4, 2, 2, 0, 0, 2, 3, 12288, 0, 8288, 2),
    (5, 5, 1, 1, 0, 1, 2, 3, 8192, 0, 8288, 0),
    (6, 6, 0, 0, 0, 0, 2, 3, 0, 0, 8288, 1),
    (7, 6, 0, 0, 0, 0, 2, 3, 0, 0, 8288, 0),
]


def verify(rows):
    if len(rows) != len(EXPECTED):
        raise ValueError("require all seven phases")
    for row, expected in zip(rows, EXPECTED):
        if (type(row) is not dict or any(type(v) is not int for v in row.values())
                or row != dict(zip(FIELDS, expected, strict=True))):
            raise ValueError(f"owner state differs at phase {expected[0]}")


def execute(binary):
    rows = []
    with tempfile.TemporaryDirectory(prefix="trnm-durable-") as scratch:
        work = Path(scratch)
        for phase in range(1, 8):
            result = subprocess.run([binary, str(phase)], cwd=work, check=True,
                                    capture_output=False, stdout=subprocess.PIPE, text=True,
                                    timeout=90)
            rows.append(json.loads(result.stdout))
            if phase in (2, 3):
                shutil.rmtree(work / ("publisher-a" if phase == 2 else "publisher-b"))
            # Neither the publisher nor any earlier materialization can seed
            # the next read. Retain only the owner, its external anchor, and
            # the initial process's publisher until the second call.
            for child in work.glob("copy-*.sqlite*"):
                child.unlink()
            expected = {"owner", "last-anchor"}
            if phase == 1:
                expected.add("publisher-a")
            if {child.name for child in work.iterdir()} != expected:
                raise ValueError("unexpected retained input")
    verify(rows)
    for row in rows:
        print(json.dumps(row, sort_keys=True))


def build(offline, source=None, driver=execute):
    with tempfile.TemporaryDirectory(prefix="trnm-owner-build-") as scratch:
        work = Path(scratch)
        shutil.copytree(ROOT / "trillionnium/crates", work / "trillionnium/crates",
                        ignore=shutil.ignore_patterns("target", ".git"))
        for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                     "config/pon/work-profile-v1.json"):
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, work / name)
        probe = (HERE / "versions.rs").read_bytes() if source is None else source
        # Concurrent observers can share Cargo's artifact cache. Ensure that a
        # different probe cannot resolve to a prior example's executable.
        name = "durable_versions_" + hashlib.sha256(probe).hexdigest()[:24]
        example = work / "trillionnium/crates/trnm-data-availability/examples" / (name + ".rs")
        example.parent.mkdir(exist_ok=True)
        with example.open("xb") as f:
            f.write(probe)
        command = ["cargo", "build", "--locked", "--release", "-p", "trnm-data-availability",
                   "--example", name, "--message-format=json-render-diagnostics"]
        if offline:
            command.append("--offline")
        result = subprocess.run(command, cwd=work / "trillionnium", check=True,
                                text=True, stdout=subprocess.PIPE)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        binaries = [e["executable"] for e in events if e["reason"] == "compiler-artifact"
                    and e["target"]["name"] == name and e.get("executable")]
        if len(binaries) != 1:
            raise RuntimeError("missing unique example binary")
        driver(Path(binaries[0]).resolve(strict=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true", help="only check stored results")
    group.add_argument("--offline", action="store_true", help="use cached Cargo inputs")
    args = parser.parse_args()
    if args.verify:
        verify([json.loads(line) for line in (HERE / "phases.jsonl").read_text().splitlines()])
        print("Checked all seven retained owner records")
    else:
        build(args.offline)
