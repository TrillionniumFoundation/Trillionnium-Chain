"""Alternate two already-built local test binaries across every paired observation."""
import argparse
import os
from pathlib import Path
import subprocess

PARTIAL = "parallel_partial_body_peer_times_out_without_losing_other_verified_chunks"
CANCEL = "parallel_midflight_cancellation_stays_latched_after_the_flag_is_cleared"
ORDERS = ("natural", "first_late", "second_late")
FIXTURES = (PARTIAL, CANCEL)


def schedule():
    for index in range(1, 13):
        for offset, order in enumerate(ORDERS):
            for case, name in enumerate(FIXTURES):
                first = (index + offset + case) % 2
                for arm in (first, 1 - first):
                    yield arm, f"{order}-{index}-{name}.log", order, name


def run(original, candidate):
    sources = (original, candidate)
    for source in sources:
        (source / "paired").mkdir()
    for arm, path, order, name in schedule():
        root = sources[arm]
        with (root / "paired" / path).open("xb") as log:
            result = subprocess.run(
                [root / "test-executable", "--nocapture", "--test-threads=1", name],
                cwd=root, env=dict(os.environ, TRNM_TEST_ORDER=order),
                stdout=log, stderr=subprocess.STDOUT, check=False)
        if result.returncode not in (0, 101):
            raise RuntimeError(f"aborted run {arm} {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("original", "candidate"):
        parser.add_argument(arg, type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    run(args.original, args.candidate)
