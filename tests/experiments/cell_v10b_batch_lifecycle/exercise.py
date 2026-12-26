"""Normal loopback cancellation, provider absence and recovery in fresh processes."""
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
OWNER = HERE.parent/"cell_v10b_owner_batch"
sys.path.insert(0, str(OWNER))
from build import LIB, FLAGS, inputs, rustc
from oracle import fixture
from study import helpers, libraries, require, sha, short, source

BOUNDARIES = ("runtime", "base", "both", "partial")
PHASES = ("init", "cancel", "missing", "itemized", "resume", "offline")


def compile_observer(args, work):
    root, prior, deps = args.candidate.resolve(), args.build.resolve(), args.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    meta = json.loads((prior/"build.json").read_bytes())
    require(meta["source"] == source(root) and meta["patch"] == sha((OWNER/"entry.patch").read_bytes()),
            "prior proposal and original tree")
    require(meta["build"] == sha((OWNER/"build.py").read_bytes()), "prior builder")
    work.mkdir(mode=0o700)
    for name, body in (helpers(root) | inputs()).items():
        require(meta["support"][name] == sha(body), name)
        (work/name).write_bytes(body)
    paths = libraries(deps, args.cargo)
    for path in paths.values():
        require(meta["rlibs"][path.name] == sha(path.read_bytes()), path.name)
    variant = meta["variants"]["experimental"]
    paths[LIB] = prior/"experimental"/f"lib{LIB}.rlib"
    require(sha(paths[LIB].read_bytes()) == variant["library"], "experimental library")
    require(subprocess.check_output(["rustc", "--version"], text=True).strip() == meta["rustc"],
            "same rustc")
    (work/"lifecycle.rs").write_bytes((HERE/"lifecycle.rs").read_bytes())
    rustc(work, deps, [*FLAGS, "lifecycle.rs", "-o", "lifecycle"], paths)
    return {"candidate": meta["source"], "owner_patch": meta["patch"],
            "sources": variant["sources"], "driver_flags": FLAGS, "support": meta["support"],
            "binary": sha((work/"lifecycle").read_bytes()), "rustc": meta["rustc"],
            "linked": {p.name: sha(p.read_bytes()) for p in paths.values()},
            "scripts": {n: sha((HERE/n).read_bytes()) for n in ("lifecycle.rs", "exercise.py")},
            "python": sys.version.split()[0], "nice": os.nice(0), "files": {}}


def cycle(binary, temp, point, pins):
    require(shutil.disk_usage(temp).free >= 256 << 20, "temporary space")
    with tempfile.TemporaryDirectory(dir=temp) as home:
        home = Path(home)
        root = home/"trial"
        root.mkdir(mode=0o700)
        rows = []
        for stage in PHASES:
            if stage == "missing":
                (root/"seeds").rename(home/"held")
            elif stage == "resume":
                (home/"held").rename(root/"seeds")
            elif stage == "offline":
                shutil.rmtree(root/"seeds")
            start = time.perf_counter_ns()
            result = subprocess.run([binary, stage, point, short(pins)], cwd=root, capture_output=True,
                                    env=dict(os.environ, TMPDIR=str(root)), timeout=90)
            ns = time.perf_counter_ns()-start
            if result.returncode:
                print(stage, point, result.returncode, result.stderr[:420], flush=True)
                rows.append({"stage": stage, "exit": result.returncode, "error": sha(result.stderr)})
                break
            r = json.loads(result.stdout)
            require(r["pin"] == pins["v3"], "independent pin")
            rows.append({"stage": stage, "exit": 0, "record": r, "child_ns": ns})
            print(point, stage, r.get("fetch_error"), r.get("final", {}).get("scans"), flush=True)
        return {"point": point, "phases": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("candidate", "build", "work", "out", "deps"):
        p.add_argument("--"+n, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    work, out = args.work.resolve(), args.out.resolve()
    require(not work.exists() and not out.exists(), "fresh paths")
    m = compile_observer(args, work)
    out.mkdir(mode=0o700)
    pins, values = fixture()
    pins["snapshot"] = values["snapshot_sha512"]
    m["smoke"] = args.smoke
    for i in range(1 if args.smoke else 4):
        order = BOUNDARIES[i:]+BOUNDARIES[:i]
        rows = [cycle(work/"lifecycle", args.temp.resolve(), point, pins) for point in order]
        data = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        filename = f"cycles-{i}.txt"
        (out/filename).write_bytes(data)
        m["files"][filename] = sha(data)
    (out/"metadata.json").write_text(json.dumps(m, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
