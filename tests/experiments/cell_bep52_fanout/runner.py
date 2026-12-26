"""Run the native multi-receiver comparison with the pinned split tensor fixture."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
SCALE = HERE.parent/"cell_piece_scale"
sys.path.insert(0, str(SCALE))
from probe import check, compact, sha, LIBS, SNAP, ROOT, compile_libs, libraries, source_id

DEPENDENCIES = {
    "scale.rs": "4e2e5d9fd3ebd73f7bb83fa50e413b85d9b5e0a6c7929b14e4cfd7d9e56f1721",
    "probe.py": "b349a10660b826a88ffbd525a99b19353fa120bba689ab20a929c18ba49cde68",
    "verify.py": "e84ad3522aba3b5b17251cb5aca6fe028421baf521f1cadb97e59046e8181941"}
ARMS = ["cold", "even", "paired", "grouped", "tail", "warm"]
ROUNDS = 6


def order(k):
    for i in range(len(ARMS)):
        a = (k+i) % len(ARMS)
        arm = ARMS[a]
        caps = ["serial", "unprimed", "primed"]
        start = (k+a) % 3
        caps = caps[start:]+caps[:start]
        if k >= 3:
            caps.reverse()
        if arm == "warm":
            caps = ["unprimed"]
        for cap in caps:
            yield arm, cap, bool(k % 2)


def helpers():
    check({name: sha(SCALE/name) for name in DEPENDENCIES} == DEPENDENCIES, "pinned fixture")
    check(sha(SCALE.parent/"cell_v5_materialization/run.py") ==
          "2e925b3e660a10f8f42f65522e646b7f0561dbe7bbf524a4eea60b51fe29bf76", "launcher")
    raw = (SCALE/"scale.rs").read_text()
    return (raw[raw.index("use serde_json"):raw.index("fn transfer(")] +
            raw[raw.index("fn scan("):raw.index("fn cycle(")]).encode()


def scripts():
    return {n: sha(HERE/n) for n in ("fanout.rs", "runner.py")}


def sample(binary, temp, arm, limit, flip):
    check(shutil.disk_usage(temp).free >= 1024**3 and
          int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
          >= 2*1024*1024, "capacity")
    with tempfile.TemporaryDirectory(dir=temp) as folder, tempfile.TemporaryFile() as response:
        clock = time.monotonic_ns()
        proc = subprocess.Popen([binary, arm, str(limit), str(flip).lower()], stdout=response, cwd=folder)
        try:
            pid, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
        finally:
            if proc.returncode is None:
                proc.kill()
                proc.wait()
        elapsed = time.monotonic_ns()-clock
        check(pid == proc.pid and proc.returncode == 0, f"aborted {arm}/{limit}/{flip}")
        response.seek(0)
        item = json.load(response)
    item.update(elapsed=elapsed, rss_kib=usage.ru_maxrss, cpu_us=round(1e6*(usage.ru_utime+usage.ru_stime)))
    return item


def run(work, out, cache, temp):
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(os.nice(0) == 10 and rust.startswith("rustc 1.95.0 "), "host")
    fixture = helpers()
    (work/"fixture.rs").write_bytes(fixture)
    shutil.copyfile(HERE/"fanout.rs", work/"fanout.rs")
    meta = dict(scripts=scripts(), build=source_id(), snap=SNAP, rust=rust, nice=10, jobs=1,
                fixture=sha(work/"fixture.rs"), fs=subprocess.check_output(
                    ["stat", "-f", "-c", "%T", temp], text=True).strip())
    if not cache:
        compile_libs(ROOT, work)
        cache = work
    libs = libraries(cache)
    meta["libs"] = {k: sha(p) for k, p in libs.items()}
    binary = work/"fanout"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cache/'target/release/deps'}"]
    for name in LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[work/"fanout.rs", "-o", binary], check=True)
    meta["binary"] = sha(binary)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for k in range(ROUNDS):
        group = []
        for label, cap, flip in order(k):
            row = sample(binary, temp, label, cap, flip)
            group.append(row)
            print(k, label, cap, round(row["elapsed"]/1e9, 3), row["rss_kib"], flush=True)
        path = out/f"round-{k}.txt"
        path.write_bytes(base64.b64encode(zlib.compress(compact(group), 9))+b"\n")
        hashes[path.name] = sha(path)
    check(meta["libs"] == {k: sha(p) for k, p in libs.items()} and sha(binary) == meta["binary"]
          and meta["scripts"] == scripts() and helpers() == fixture, "build stability")
    meta["records"] = hashes
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for required in ("work", "out"):
        parser.add_argument("--"+required, type=Path, required=True)
    parser.add_argument("--cached", type=Path)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    a = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    w = a.work.resolve()
    w.mkdir(parents=True, mode=0o700, exist_ok=False)
    (w/"tmp").mkdir(mode=0o700)
    os.environ.update(RUSTUP_TOOLCHAIN="1.95.0", CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true",
                      TMPDIR=str(w/"tmp"))
    run(w, a.out.resolve(), a.cached.resolve() if a.cached else None, a.temp.resolve())
