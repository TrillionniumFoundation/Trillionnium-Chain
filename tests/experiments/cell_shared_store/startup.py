"""One-file startup control. Requires the prior local Cargo build and its metadata."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import time

import run


def observation(binary, directory, file):
    with tempfile.TemporaryDirectory(dir=directory, prefix="cell-control-") as temp:
        start = time.monotonic_ns()
        try:
            with ExitStack() as stack:
                proc, _, input_length = run.seed(stack, binary, Path(temp)/"seed", file)
                ready = time.monotonic_ns()-start
                proc.stdin.write(b"finished\n")
                proc.stdin.flush()
                run.check(proc.wait(timeout=10) == 0, "stop")
                done = json.loads(proc.stdout.read())
                run.check(done["status"] == "unused" and all(n == 0 for n in done["ledger"].values()),
                          "unused endpoint")
                return dict(path=directory, ready_ns=ready, elapsed_ns=time.monotonic_ns()-start,
                            status="unused", input_length=input_length)
        except ValueError as err:
            if str(err) != "seed startup":
                raise
            return dict(path=directory, elapsed_ns=time.monotonic_ns()-start, status="timeout")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target-dir", type=Path, required=True)
    p.add_argument("--records", type=Path, default=run.HERE/"records")
    args = p.parse_args()
    metadata = json.loads((args.records/"metadata.json").read_text())
    binary = args.target_dir.resolve()/"release/examples/shared_cell"
    run.check(run.digest(binary) == metadata["receiver"], "use matching experiment binary")
    data = run.ref.release(2)[0][0]
    trials = [observation(binary, place, data)
              for place in ["/dev/shm", "/tmp", "/tmp", "/dev/shm"]]
    print(json.dumps(dict(binary=metadata["receiver"], size=len(data["data"]),
                          readiness_limit_s=10, trials=trials), sort_keys=True))


if __name__ == "__main__":
    main()
