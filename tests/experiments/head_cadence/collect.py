"""Collect three sequential runs of the supplied, locally built paced.rs."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import tempfile
import time


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def collect(exe, dest):
    if sys.platform != "linux":
        raise RuntimeError("Linux development fixture only")
    dest.mkdir(parents=True, exist_ok=False)
    executable_hash = digest(exe)
    for attempt in range(1, 4):
        print(f"Starting run {attempt}", flush=True)
        calls = dest / f"calls-{attempt}.csv"
        events = dest / f"events-{attempt}.jsonl"
        with (tempfile.TemporaryDirectory() as tmp,
              calls.open("xb") as stdout, events.open("xb") as stderr):
            if digest(exe) != executable_hash:
                raise RuntimeError("binary changed")
            env = {"TMPDIR": tmp, "RAYON_NUM_THREADS": "1", "LANG": "C"}
            start = time.monotonic_ns()
            prev = resource.getrusage(resource.RUSAGE_CHILDREN)
            try:
                rc = subprocess.run([exe], cwd=tmp, env=env, stdin=subprocess.DEVNULL,
                                    stdout=stdout, stderr=stderr, timeout=80).returncode
            except subprocess.TimeoutExpired:
                rc = None
            end = resource.getrusage(resource.RUSAGE_CHILDREN)
            wall = time.monotonic_ns() - start
        result = {
            "attempt": attempt, "exit": rc, "process_wall_ns": wall,
            "process_system_us": round((end.ru_stime - prev.ru_stime) * 1e6),
            "process_user_us": round((end.ru_utime - prev.ru_utime) * 1e6),
            "calls_sha256": digest(calls), "events_sha256": digest(events),
            "binary_sha256": executable_hash,
            "source_sha256": digest(Path(__file__).resolve().with_name("paced.rs")),
        }
        (dest / f"receipt-{attempt}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(f"Run {attempt} exit {rc}, elapsed {wall/1e9:.3f} s", flush=True)
        if rc != 0:
            raise SystemExit("Stopped at first failed paced run. Keep the partial evidence.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("collect.py LOCAL_PACED_BINARY FRESH_OUTPUT_DIRECTORY")
    collect(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
