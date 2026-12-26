"""Observe native configured-peer transport of coded physical shards on loopback."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
E = Path(os.environ.get("CELL_EXPERIMENTS", HERE.parent)).resolve()
B = E/"cell_v10b_retained_shards"
sys.path.insert(0, str(B))
import trial as prev
from fixture import cases, arguments
from study import require, sha, short, source, libraries, FLAGS

PROFILES = [("TCQ2", False), ("TCQ3", True), ("TCQ3", False), ("TCQ2", True)]
ALL = 53
FIRST = 17
SECOND = 36


def support(root):
    files = prev.support(root)
    require(sha(files["shards.rs"]) ==
            "cdeaee9522c19e87632c3f8131f4f806bed386911463e5436169f560a8d75daf", "prior driver")
    old = files.pop("shards.rs").decode()
    old = old[old.index('include!("baseline.rs")'):]
    old = old.replace("fn main()", "fn local_action()")
    key = "let mut provider = Provider::open(&directory(s), provider_config(s))?;"
    require(old.count(key) == 1, "one local source path")
    old = old.replace(key, """if !fill {
                    wires.push(cached_wire(&b,decode(&ops[s])?,job,s,code)?);
                    continue;
                }
                """+key)
    files["previous.rs"] = old.encode()
    files["bridge.rs"] = (HERE/"bridge.rs").read_bytes()
    return files


def build(a, work):
    root, deps = a.candidate.resolve(), a.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    ident = source(root)
    libs = libraries(deps, a.cargo)
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(rust.startswith("rustc 1.95.0 "), "compiler")
    work.mkdir(mode=0o700)
    data = support(root)
    for name, raw in data.items():
        (work/name).write_bytes(raw)
    cmd = ["rustc", *FLAGS, "bridge.rs", "-L", f"dependency={deps}", "-o", "bridge"]
    for name, path in sorted(libs.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": ident, "libs": {p.name: sha(p.read_bytes()) for p in libs.values()},
            "runner": sha(Path(__file__).read_bytes()), "binary": sha((work/"bridge").read_bytes()),
            "helpers": {n: sha(b) for n, b in data.items()}, "rustc": rust, "flags": FLAGS,
            "python": sys.version.split()[0], "nice": os.nice(0), "files": {}, "smoke": a.smoke}


def cpu():
    ticks = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((ticks.ru_utime+ticks.ru_stime)*1e6)


def slots(mask):
    return [j for j in range(6) if mask & (1 << j)]


def dump(root, receipt, name, row):
    data = base64.b64encode(zlib.compress(short(row).encode(), 9))+b"\n"
    (root/name).write_bytes(data)
    receipt["files"][name] = sha(data)


def run(args):
    out, work = args.out.resolve(), args.work.resolve()
    out.mkdir(mode=0o700)
    receipt = build(args, work)
    temp = args.temp.resolve()
    require(shutil.disk_usage(temp).free >= 64 << 20, "available temporary storage")
    with tempfile.TemporaryDirectory(dir=temp) as d:
        origin = Path(d)
        for item in ("stores", "meta"):
            (origin/item).mkdir()
        (origin/"args.json").write_text(short(arguments(cases())))

        def start(root, act, selection, *extra):
            return subprocess.Popen([work/"bridge", act, str(selection), "13", *extra], cwd=root,
                                    env=dict(os.environ, TMPDIR=str(root)), stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)

        def finish(proc):
            output, err = proc.communicate(timeout=75)
            if proc.returncode:
                raise RuntimeError((proc.args[1:4], proc.returncode, err.decode()[:800]))
            return json.loads(output)

        def local(root, act, mask, *extra):
            t = time.monotonic_ns()
            data = finish(start(root, act, mask, *extra))
            return dict(command=act, mask=mask, value=data, elapsed=time.monotonic_ns()-t)

        bootstrap = []
        for action, mask in (("start", 63), ("retain", 63), ("fill", 15), ("fill", 30)):
            (origin/"receiver").mkdir()
            bootstrap.append(local(origin, action, mask))
            shutil.rmtree(origin/"receiver")
        dump(out, receipt, "publication.txt", bootstrap)

        def phase(consumer, active, union, profile, preload):
            timers = {}
            before = cpu()
            began = time.monotonic_ns()
            ports = [None]*6
            endpoints = []
            service = []
            switches = [profile, str(preload).lower()]
            with tempfile.TemporaryDirectory(dir=temp) as path:
                try:
                    for i in slots(active):
                        stage = Path(path)/str(i)
                        stage.mkdir()
                        proc = start(origin, "serve", i, *switches, stage)
                        endpoints.append((i, proc, stage))
                    for i, proc, stage in endpoints:
                        line = proc.stdout.readline()
                        require(line, "no native Ready")
                        info = json.loads(line)
                        require(info["slot"] == i and 0 < info["port"] <= 65535, "Ready")
                        ports[i] = info["port"]
                        for j in range(8):
                            name = f"{j}-{i}.csp"
                            target = consumer/"descriptors"/name
                            require(not target.exists(), "fresh descriptor")
                            shutil.copyfile(stage/name, target)
                    timers["ready"] = time.monotonic_ns()-began
                    fetch = local(consumer, "fetch", union, *switches, short(ports))
                finally:
                    errors = []
                    for i, proc, stage in endpoints:
                        try:
                            service.append(finish(proc))
                        except Exception as e:
                            errors.append(str(e))
                    if errors:
                        raise RuntimeError(errors)
                timers["done"] = time.monotonic_ns()-began
            # All serving processes are gone. Only copied public declarations, CSP1s
            # and the received physical wire cache remain in the receiver directory.
            raw = consumer/"receiver"
            require(not raw.exists() and not (consumer/"stores").exists(), "no direct provider store")
            raw.mkdir()
            recover = local(consumer, "load", union)
            read = local(consumer, "open", union)
            timers["ns"] = time.monotonic_ns()-began
            timers["cpu_us"] = cpu()-before
            sizes = dict(descriptors=prev.directory_bytes(consumer/"descriptors"),
                         receiver=prev.directory_bytes(raw), physical=(consumer/"wire.sqlite").stat().st_size)
            shutil.rmtree(raw)
            return dict(active=active, union=union, sources=service, clocks=timers,
                        fetch=fetch, recover=recover, read=read, files=sizes)

        def cycle(profile, preload, first):
            with tempfile.TemporaryDirectory(dir=temp) as home:
                consumer = Path(home)
                shutil.copytree(origin/"meta", consumer/"meta")
                for name in ("args.json", "catalog.json"):
                    shutil.copyfile(origin/name, consumer/name)
                (consumer/"descriptors").mkdir()
                common = prev.directory_bytes(consumer)
                live = [first, ALL^first] if first != ALL else [ALL]
                union = 0
                results = []
                for active in live+[0]:
                    union |= active
                    results.append(phase(consumer, active, union, profile, preload))
                return dict(profile=profile, preload=preload, first=first, metadata=common, phases=results)

        orders = (PROFILES, PROFILES[::-1], PROFILES[2:]+PROFILES[:2],
                  PROFILES[1::-1]+PROFILES[3:1:-1])
        for k, order in enumerate(orders[:2] if args.smoke else orders):
            rows = []
            for profile, preload in order:
                for first in ([ALL, FIRST], [SECOND, ALL], [ALL, SECOND], [FIRST, ALL])[k]:
                    row = cycle(profile, preload, first)
                    print(k, profile, preload, first,
                          [round(r["clocks"]["ns"]/1e6, 1) for r in row["phases"]], flush=True)
                    rows.append(row)
                if args.smoke and len(rows) >= 4:
                    break
            dump(out, receipt, f"round-{k}.txt", rows)
    (out/"metadata.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for item in ("candidate", "deps", "work", "out"):
        p.add_argument("--"+item, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    p.add_argument("--smoke", action="store_true")
    run(p.parse_args())
