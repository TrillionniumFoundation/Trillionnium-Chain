"""Build a standalone V10b driver from public interfaces, then run fresh cases."""
import argparse
import base64
import hashlib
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
PIN = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"
CRATE = "trillionnium/crates/trnm-data-availability"
MODES = ["window", "parallel1", "parallel2", "stripe2"]
IDS = {
    "trnm_data_availability": "20820597bacddc51",
    "serde_json": "9733387d040083fa",
    "sha2": "9f922834f7213f62",
    "hex": "2fc7d26d85c71ab4",
    "tempfile": "3eeabcd6c176d59d",
    "rustix": "a1af3d27a12e026b",
}
FLAGS = ["--edition=2021", "-Copt-level=2", "-Ccodegen-units=1",
         "-Coverflow-checks=yes"]
NN = 8


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def short(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True)


def source(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root,
                                       env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))

    require(git("rev-parse", "HEAD").decode().strip() == PIN, "candidate")
    require(git("rev-parse", "HEAD^{tree}").decode().strip() == TREE, "tree")
    listing = git("ls-tree", "-rz", "HEAD", CRATE, "trillionnium/Cargo.toml",
                  "trillionnium/Cargo.lock")
    for entry in listing.rstrip(b"\0").split(b"\0"):
        meta, path = entry.split(b"\t")
        payload = (root/path.decode()).read_bytes()
        obj = b"blob %d\0" % len(payload) + payload
        require(hashlib.sha1(obj).hexdigest().encode() == meta.split()[2], path)
    return {"sha": PIN, "tree": TREE, "listing": sha(listing), "files": listing.count(b"\0"),
            "lock": sha((root/"trillionnium/Cargo.lock").read_bytes())}


def helpers(root):
    """Copy pinned example fragments only, with visibility for two local helpers."""
    examples = root/CRATE/"examples"
    a = (examples/"parallel_throughput_observer.rs").read_text()
    b = (examples/"partial_release_observer.rs").read_text()
    helper = (
        a[a.index("const SEGMENT_BYTES:"):a.index("#[path")] +
        a[a.index("type Worker"):a.index("#[derive(Clone, Copy)]")] +
        a[a.index("fn bound("):a.index("fn batch_observation(")] +
        "mod comparison {\nuse super::*;\n" +
        b[b.index("fn bound("):b.index("fn owner_limits(")] +
        b[b.index("fn snapshot("):b.index("fn phase(")]
        .replace("fn snapshot(", "pub(super) fn snapshot(")
        .replace("fn compute(", "pub(super) fn compute(") +
        "}\n"
    )
    return {"fixture.rs": (examples/"parallel_throughput_observer/fixture.rs").read_bytes(),
            "helpers.rs": helper.encode(), "driver.rs": (HERE/"driver.rs").read_bytes()}


def libraries(deps, cargo):
    if cargo is None:
        libs = {k: deps/f"lib{k}-{v}.rlib" for k, v in IDS.items()}
    else:
        libs = {}
        for line in cargo.read_text().splitlines():
            record = json.loads(line)
            if record["reason"] != "compiler-artifact":
                continue
            name = record["target"]["name"]
            if name not in IDS:
                continue
            if name == "sha2" and "0.10." not in record["package_id"]:
                continue
            for filename in map(Path, record["filenames"]):
                if filename.suffix == ".rlib" and filename.parent.resolve() == deps:
                    require(libs.setdefault(name, filename) == filename, "ambiguous dependency")
        require(set(libs) == set(IDS), "cargo output")
    return libs


def build(args):
    root = args.candidate.resolve()
    work = args.work.resolve()
    deps = args.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    identity = source(root)
    sources = helpers(root)
    libs = libraries(deps, args.cargo)
    version = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(version.startswith("rustc 1.95.0 "), version)
    work.mkdir(mode=0o700)
    for name, data in sources.items():
        (work/name).write_bytes(data)
    cmd = ["rustc", *FLAGS, "driver.rs", "-L", f"dependency={deps}", "-o", "observe"]
    for name, path in sorted(libs.items()):
        cmd.extend(["--extern", f"{name}={path}"])
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": identity, "scripts": {name: sha(body) for name, body in sources.items()},
            "study": sha((HERE/"study.py").read_bytes()), "rustc": version, "flags": FLAGS,
            "rlibs": {p.name: sha(p.read_bytes()) for p in libs.values()},
            "binary": sha((work/"observe").read_bytes()), "python": sys.version.split()[0],
            "affinity_count": len(os.sched_getaffinity(0)), "nice": os.nice(0),
            "architecture": os.uname().machine, "temp_is_dev_shm": args.temp.resolve() == Path("/dev/shm")}


def order(k):
    # Each mode occupies every rank at each delay. Alternate the delay order.
    for delay in ([0, 20] if (k + k//4) % 2 == 0 else [20, 0]):
        for j in (0, 1, 3, 2):
            yield MODES[(k+j if k < 4 else k-j) % 4], delay


def observe(binary, temp, mode, delay):
    require(shutil.disk_usage(temp).free >= 256 << 20, "temporary storage")
    with tempfile.TemporaryDirectory(dir=temp) as d:
        with tempfile.TemporaryFile(dir=d) as out, tempfile.TemporaryFile(dir=d) as err:
            start = time.perf_counter_ns()
            proc = subprocess.Popen([binary, mode, str(delay)], stdout=out, stderr=err,
                                    cwd=d, env=dict(os.environ, TMPDIR=d))
            _, status, usage = os.wait4(proc.pid, 0)
            elapsed = time.perf_counter_ns()-start
            proc.returncode = os.waitstatus_to_exitcode(status)
            err.seek(0)
            out.seek(0)
            row = {"mode": mode, "delay": delay, "exit": proc.returncode,
                   "wall_ns": elapsed, "cpu_us": round((usage.ru_utime+usage.ru_stime)*1e6),
                   "rss_kib": usage.ru_maxrss}
            if proc.returncode == 0:
                row["record"] = json.load(out)
            else:
                message = err.read()
                row["stderr_sha256"] = sha(message)
                print("runner error", message[:300], flush=True)
            return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "deps", "work", "out"):
        p.add_argument("--"+arg, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    require(sys.platform == "linux" and sys.version_info >= (3, 11), "Linux 3.11+")
    require(not args.out.exists() and not args.work.exists(), "fresh output directories")
    meta = build(args)
    meta["rounds"] = 1 if args.smoke else NN
    meta["smoke"] = args.smoke
    args.out.mkdir(mode=0o700)
    files = {}
    for k in range(meta["rounds"]):
        rows = []
        for mode, delay in order(k):
            row = observe(args.work.resolve()/"observe", args.temp.resolve(), mode, delay)
            rows.append(row)
            r = row.get("record", {})
            print(k, mode, delay, row["exit"], r.get("fetch_ns"), r.get("complete_ns"),
                  r.get("error"), flush=True)
        text = base64.b64encode(zlib.compress(short(rows).encode(), 9)) + b"\n"
        file = f"round-{k}.txt"
        (args.out/file).write_bytes(text)
        files[file] = sha(text)
    meta["files"] = files
    (args.out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
