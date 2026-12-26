"""Sample one local wall clock inside ordered monotonic calls, plus child process checks."""
import json
import subprocess
import sys
import time


def read():
    before = time.monotonic_ns()
    wall = time.time_ns()
    after = time.monotonic_ns()
    return (before, wall, after)


def one():
    before = time.monotonic_ns()
    a = time.time_ns()
    child = subprocess.run([
        sys.executable, "-B", "-c",
        "import json,time;print(json.dumps([time.monotonic_ns(),time.time_ns(),time.monotonic_ns()]))"
    ], timeout=15, capture_output=True, check=True)
    b = time.time_ns()
    after = time.monotonic_ns()
    u, w, v = json.loads(child.stdout)
    return after - before, b - a, u - before, v - before, w - a


if __name__ == "__main__":
    samples = [read() for _ in range(10)]
    a, b, _ = samples[0]
    print(json.dumps(dict(samples=[(x-a, y-b, z-a) for x,y,z in samples],
                          spawn=[one() for i in range(8)])))
