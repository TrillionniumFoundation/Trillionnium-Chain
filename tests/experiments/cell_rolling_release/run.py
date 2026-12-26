#!/usr/bin/env python3
"""Exercise M09's public API in a temporary copy of the native workspace.

The integration test stays outside the embedded node source inventory. It does
not authorize changes to that inventory or to any live release. Uses the same
Cargo.lock as the checked-out workspace and accepts --offline for cached crates.
"""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TARGET = Path("trillionnium/crates/trnm-data-availability/tests/rolling_release.rs")


def run(offline: bool) -> None:
    command = ["cargo", "test", "--locked", "-p", "trnm-data-availability",
               "--test", "rolling_release"]
    if offline:
        command.append("--offline")
    command.extend(["--", "--nocapture"])
    with tempfile.TemporaryDirectory(prefix="trnm-rolling-") as directory:
        scratch = Path(directory)
        # Cargo loads all workspace members even when building just M09.
        shutil.copytree(ROOT / "trillionnium/crates", scratch / "trillionnium/crates",
                        ignore=shutil.ignore_patterns("target", ".git"))
        for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                     "config/pon/work-profile-v1.json"):
            (scratch / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, scratch / name)
        with (scratch / TARGET).open("xb") as out:
            out.write((HERE / TARGET.name).read_bytes())
        process = subprocess.run(command, cwd=scratch / "trillionnium", text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        sys.stdout.write(process.stdout)
        process.check_returncode()
        # Empty Cargo filters and omitted operations cannot qualify a run.
        operations = [line.split()[1] for line in process.stdout.splitlines()
                      if line.startswith("rolling operation=")]
        if ("test result: ok. 1 passed" not in process.stdout or
                operations != [f"operation={i}" for i in range(10, 22)]):
            raise SystemExit("expected one passing test and all twelve operations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use only cached Cargo crates")
    run(parser.parse_args().offline)
