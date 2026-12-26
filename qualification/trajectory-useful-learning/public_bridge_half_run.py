"""Balanced rotations over six local fixture cases, preserving every Rust result."""
from pathlib import Path
import subprocess
import sys

from public_bridge_trace_run import CANCEL, PARTIAL


CASES = ((0, CANCEL), (1, PARTIAL), (0, "one_trigger_with_strict_count"),
         (1, "early_eof_count"), (0, "one_trigger_with_positive_count"), (1, "early_eof_strict"))


def schedule():
    for i in range(12):
        cases = CASES if i < 6 else tuple(reversed(CASES))
        start = i % len(cases)
        for arm, name in cases[start:] + cases[:start]:
            yield i+1, arm, name


def run(first, second, output):
    output.mkdir(exist_ok=False)
    for i, arm, name in schedule():
        root = (first, second)[arm]
        with (output / f"{name}-{i}.log").open("xb") as log:
            result = subprocess.run([root / "test-executable", "--test-threads=1", "--nocapture", name],
                                    cwd=root, stdout=log, stderr=subprocess.STDOUT, check=False)
        if result.returncode not in (0, 101):
            raise RuntimeError(f"abnormal exit {name} {i}")


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
