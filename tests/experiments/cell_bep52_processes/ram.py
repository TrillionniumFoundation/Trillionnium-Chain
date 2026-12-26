"""Matched tmpfs run of the identical completed ext4 binary, without rebuilding."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zlib

from launcher import (HERE, ROOT, MODES, ROUNDS, check, compact, order, run_batch, sha, source_id)


def follow(work, initial, out, temp):
    binary = work/"worker"
    ref = initial/"metadata.json"
    receipt = json.loads(ref.read_bytes())
    fs = subprocess.check_output(["findmnt", "-T", temp, "-n", "-o", "FSTYPE"], text=True).strip()
    check(fs == "tmpfs" and receipt["fs"] == "ext4" and receipt["binary"] == sha(binary) and
          receipt["source"] == source_id() and receipt["nice"] == os.nice(0) == 10 and
          receipt["scripts"] == {n: sha(HERE/n) for n in ("worker.rs", "launcher.py")}, "same binary and inputs")
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for k in range(ROUNDS):
        group = []
        for mode in order(k):
            check(shutil.disk_usage(temp).free >= 1024**3 and
                  int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
                  >= 2*1024*1024, "capacity")
            with tempfile.TemporaryDirectory(dir=temp) as folder:
                row = run_batch(binary, Path(folder), 8*(k % 2), mode)
            group.append(row)
            print(k, mode, round(row["ns"][-1]/1e9, 3),
                  sum(r["result"]["status"] == "complete" for r in row["waves"][0]["results"]), flush=True)
        path = out/f"round-{k}.txt"
        path.write_bytes(base64.b64encode(zlib.compress(compact(group), 9))+b"\n")
        hashes[path.name] = sha(path)
    check(receipt["binary"] == sha(binary), "unchanged native application")
    meta = dict(fs=fs, binary=sha(binary), linked=sha(ref), helper=sha(HERE/"ram.py"), records=hashes)
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "initial", "out"):
        arg.add_argument("--"+name, required=True, type=Path)
    arg.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    opts = arg.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    follow(opts.work.resolve(), opts.initial, opts.out.resolve(), opts.temp.resolve())
