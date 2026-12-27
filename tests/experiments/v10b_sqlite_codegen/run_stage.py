"""Reproduce the finite measurements in a new empty copy. Keep the original gates."""
import argparse
from pathlib import Path
import os
import subprocess
import sys

from build_engine import HERE, check, space
import pair_engine
import verify_engine


def run(source, work, phase):
    def invoke(script, *args):
        subprocess.run([sys.executable, "-B", script + ".py", *args], cwd=HERE, check=True,
                       env=dict(os.environ, TMPDIR=str(work), RUSTUP_TOOLCHAIN="1.95.0",
                                CARGO_NET_OFFLINE="true", RAYON_NUM_THREADS="2"))

    space(work)
    repeat = phase in ("recheck", "dense")
    if phase == "initial":
        invoke("owner_check", work)
    elif phase == "recheck":
        try:
            verify_engine.proof("smoke", repeat=False)
        except ValueError as error:
            check(str(error) == "sampled RSS", "only the recorded telemetry refusal permits this replication")
        else:
            raise ValueError("independent experiment did not reproduce the initial refusal")
    elif phase == "probe":
        # No performance status is conferred by the functional observer.
        invoke("probe_engine", "--run", source, work)
        invoke("probe_engine", "--capture", work)
        return
    else:
        import probe_engine
        result = verify_engine.proof("smoke")
        check(any(result["gate"].values()), "performance prerequisite")
        probe_engine.verify(HERE / "probe")
    stage = "dense" if phase == "dense" else "smoke"
    pair_engine.pair(source, work, stage, repeat=repeat)
    result = verify_engine.proof(stage, work / "recheck" if repeat else work, repeat=repeat)
    print(result["stage"], result.get("gate"))
    space(work)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("work", type=Path)
    cli.add_argument("phase", choices=("initial", "recheck", "probe", "dense"))
    args = cli.parse_args()
    run(args.source.resolve(), args.work.resolve(), args.phase)
