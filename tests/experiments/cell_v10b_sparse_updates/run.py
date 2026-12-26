"""Paired independent cold/full V10b transfers and bounded application-side deltas."""
import argparse
import base64
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import sys
import tempfile
import time
import resource
import zlib

from basis import HERE, ARMS, target, cases, carrier, fragments
from study import FLAGS, helpers, libraries, require, sha, short, source


def build(args, work):
    root, deps = args.candidate.resolve(), args.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    origin = source(root)
    paths = libraries(deps, args.cargo)
    rustc = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(rustc.startswith("rustc 1.95.0 "), "compiler")
    work.mkdir(mode=0o700)
    data = fragments(root)
    for name, raw in data.items():
        (work/name).write_bytes(raw)
    cmd = ["rustc", *FLAGS, "delta.rs", "-L", f"dependency={deps}", "-o", "delta"]
    for name, path in sorted(paths.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": origin, "libs": {p.name: sha(p.read_bytes()) for p in paths.values()},
            "scripts": {p: sha((HERE/p).read_bytes()) for p in ("basis.py", "run.py", "delta.rs")},
            "helpers": {p: sha(b) for p, b in data.items()}, "rustc": rustc, "flags": FLAGS,
            "binary": sha((work/"delta").read_bytes()), "python": sys.version.split()[0],
            "smoke": args.smoke, "nice": os.nice(0), "files": {}}


def directory_bytes(home):
    return sum(f.stat().st_size for f in home.rglob("*") if f.is_file())


def cycle(binary, temp, table, name, adaptive):
    kind = target(name)
    warm = name not in ("missing", "checked")
    require(shutil.disk_usage(temp).free >= 384 << 20, "temporary file space")
    with tempfile.TemporaryDirectory(dir=temp) as home:
        root = Path(home)
        (root/"meta").mkdir()
        (root/"seeds").mkdir()
        env = dict(os.environ, TMPDIR=home)

        launched = []
        def start(role, target, **args):
            if role != "offer":
                args["pins"] = table[target]["pins"]
            payload = short(args)
            launched.append([role, len(payload.encode())])
            return subprocess.Popen([binary, role, target, payload], cwd=home, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def finish(child):
            text, err = child.communicate(timeout=80)
            if child.returncode:
                print(child.args[1:3], child.returncode, err[:280], flush=True)
                raise RuntimeError("worker returned an error")
            return json.loads(text)

        def transfer(target, peers, operation):
            started = time.perf_counter_ns()
            ports, entered = [None]*5, []
            for p in peers:
                worker = start("provider", target, peer=p)
                entered.append(worker)
                with selectors.DefaultSelector() as sel:
                    sel.register(worker.stdout, selectors.EVENT_READ)
                    require(sel.select(timeout=10), "listener ready")
                ports[p] = int(worker.stdout.readline())
                require(0 < ports[p] <= 65535, "own loopback port")
            request = finish(start("get", target, ports=ports, op=operation))
            seeds = [finish(worker) for worker in entered]
            return {"name": target, "client": request, "sources": seeds,
                    "wall_ns": time.perf_counter_ns()-started, "files": directory_bytes(root),
                    "seeds_present": (root/"seeds").exists()}

        began = time.perf_counter_ns()
        parent = table["parent"]["pins"]
        published = [finish(start("init", version, parent=parent)) for version in ("parent", kind)]
        warmup = transfer("parent", list(range(5)), 211) if warm else None
        extra = carrier(table, kind)
        args = {"parent": parent, "aux": extra["pins"] if extra else []}
        plan = {}
        through = time.perf_counter_ns()
        branch = "direct"
        start_index = len(launched)
        chosen = resource.getrusage(resource.RUSAGE_CHILDREN)
        if adaptive and name == "checked":
            plan["condition"] = finish(start("present", kind, parent=parent))
            require(not plan["condition"]["parent_manifest"], "empty receiver")
            branch = "checked"
        elif adaptive:
            plan["packet"] = finish(start("pack", kind, **args))
            plan["build_ns"] = time.perf_counter_ns()-through
            if plan["packet"]["decision"] == "dense":
                branch = "dense"
            else:
                plan["condition"] = finish(start("present", kind, **args))
                if plan["condition"]["parent_manifest"]:
                    branch = "side"
                    begin_side = time.perf_counter_ns()
                    sender = start("offer", kind, aux=args["aux"])
                    with selectors.DefaultSelector() as sel:
                        sel.register(sender.stdout, selectors.EVENT_READ)
                        require(sel.select(timeout=10), "auxiliary source ready")
                    port = int(sender.stdout.readline())
                    require(0 < port <= 65535, "own loopback port")
                    plan["receiver"] = finish(start("rebuild", kind, port=port, **args))
                    plan["provider"] = finish(sender)
                    plan["side_ns"] = time.perf_counter_ns()-begin_side
                else:
                    branch = "missing"
        if branch == "side":
            peers = []
        elif warm:
            peers = sorted({i % 2 for i, key in enumerate(table[kind]["keys"])
                            if key not in table["parent"]["keys"]})
        else:
            peers = list(range(5))
        delivery = transfer(kind, peers, 212)
        complete_ns = time.perf_counter_ns()-through
        controls = launched[start_index:]
        end = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu_us = round(1e6*((end.ru_utime-chosen.ru_utime)+(end.ru_stime-chosen.ru_stime)))
        require(complete_ns < 60_000_000_000, "bounded update")
        shutil.rmtree(root/"seeds")
        if (root/"meta/manifest").exists():
            (root/"meta/manifest").unlink()
            (root/"meta/mapping").unlink()
        recall = transfer(kind, [], 213)
        print(name, branch, delivery["client"]["final"]["wire"], complete_ns, flush=True)
        return {"name": name, "adaptive": adaptive, "init": published, "parent": warmup,
                "branch": branch, "aux": plan, "delivery": delivery, "update_ns": complete_ns,
                "offline": recall, "controls": controls, "cpu_us": cpu_us, "elapsed_ns": time.perf_counter_ns()-began}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "deps", "work", "out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    parser.add_argument("--cargo", type=Path)
    parser.add_argument("--smoke", action="store_true")
    a = parser.parse_args()
    work, out = a.work.resolve(), a.out.resolve()
    require(not work.exists() and not out.exists(), "fresh work directories")
    meta = build(a, work)
    out.mkdir(mode=0o700)
    table = cases()
    for i in range(1 if a.smoke else 4):
        order = ARMS[i:]+ARMS[:i]
        rows = []
        for j, name in enumerate(order):
            for k in range(1 if a.smoke else 2):
                rows.append(cycle(work/"delta", a.temp.resolve(), table, name, a.smoke or (j+k) % 2 == 1))
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        filename = f"round-{i}.txt"
        (out/filename).write_bytes(raw)
        meta["files"][filename] = sha(raw)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
