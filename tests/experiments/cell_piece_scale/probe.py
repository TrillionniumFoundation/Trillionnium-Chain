"""Replay the public, bounded 16 MiB model probe. Requires Linux and local Rust."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
V5 = HERE.parent/"cell_v5_materialization"
sys.path.insert(0, str(V5))
from run import LIBS, SNAP, ROOT, check, compact, sha, compile_libs, libraries, source_id
WIDTHS = (16, 64, 512, 1024, 4096)


def sequence():
    for repeat in range(2):
        for j, piece in enumerate(WIDTHS[::1-2*repeat]):
            for parity in range(2):
                yield piece*1024, bool((j+parity+repeat) % 2), bool(repeat)


def scripts():
    check(sha(V5/"run.py") == "2e925b3e660a10f8f42f65522e646b7f0561dbe7bbf524a4eea60b51fe29bf76",
          "prior launcher")
    return {name: sha(HERE/name) for name in ("scale.rs", "probe.py")}


def launch(work, out, cache, temp):
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(os.nice(0) == 10 and rust.startswith("rustc 1.95.0 "), "build conditions")
    data = dict(scripts=scripts(), build=source_id(), snap=SNAP, rust=rust, nice=10, jobs=1)
    if not cache:
        compile_libs(ROOT, work)
        cache = work
    libs = libraries(cache)
    data["libs"] = {name: sha(p) for name, p in libs.items()}
    binary = work/"scale"
    shutil.copyfile(HERE/"scale.rs", work/"scale.rs")
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cache/'target/release/deps'}"]
    for name in LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[str(work/"scale.rs"), "-o", str(binary)], check=True)
    data["binary"] = sha(binary)
    out.mkdir(parents=True, exist_ok=False)
    data["fs"] = subprocess.check_output(["stat", "-f", "-c", "%T", str(temp)], text=True).strip()
    files = {}
    for j, (piece, split, rev) in enumerate(sequence()):
        check(shutil.disk_usage(temp).free >= 1024**3 and
              int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
              >= 2*1024*1024, "available capacity")
        with tempfile.TemporaryDirectory(dir=temp) as folder:
            start = time.monotonic_ns()
            cmd = [binary, str(piece), str(split).lower(), str(rev).lower()]
            with tempfile.TemporaryFile() as response:
                proc = subprocess.Popen(cmd, cwd=folder, stdout=response)
                try:
                    pid, status, usage = os.wait4(proc.pid, 0)
                    proc.returncode = os.waitstatus_to_exitcode(status)
                finally:
                    if proc.returncode is None:
                        proc.kill()
                        proc.wait()
                elapsed = time.monotonic_ns()-start
                check(pid == proc.pid and proc.returncode == 0, f"native case {j}")
                response.seek(0)
                record = json.load(response)
        record.update(elapsed=elapsed, rss_kib=usage.ru_maxrss,
                      cpu_us=round(1e6*(usage.ru_utime+usage.ru_stime)))
        path = out/f"case-{j:02d}.json"
        path.write_bytes(compact(record)+b"\n")
        files[path.name] = sha(path)
        print(j, piece, split, rev, round(elapsed*1e-9, 3), record["rss_kib"], flush=True)
    check(data["libs"] == {name: sha(p) for name, p in libs.items()} and
          sha(binary) == data["binary"] and data["scripts"] == scripts(), "stable inputs")
    data["cases"] = files
    (out/"receipt.json").write_bytes(compact(data)+b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for required in ("work", "out"):
        parser.add_argument("--"+required, type=Path, required=True)
    parser.add_argument("--cached", type=Path)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    a = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    w = a.work.resolve()
    w.mkdir(parents=True, mode=0o700, exist_ok=True)
    (w/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ.update(RUSTUP_TOOLCHAIN="1.95.0", CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true",
                      TMPDIR=str(w/"tmp"))
    launch(w, a.out.resolve(), a.cached.resolve() if a.cached else None, a.temp.resolve())
