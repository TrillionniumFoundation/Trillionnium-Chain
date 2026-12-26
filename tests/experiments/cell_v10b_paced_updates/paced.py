"""Independent warm requests through one shared local relay, with unchanged V10b workers."""
import argparse
import base64
import json
import os
from pathlib import Path
import resource
import selectors
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent/"cell_v10b_sparse_updates"
sys.path.insert(0, str(PREVIOUS))
from basis import cases, carrier, fragments
from relay import Relay
from study import require, sha, short, source


def order(i, smoke=False):
    rates = [16, 48, 128, 0]
    if smoke:
        return [("spread", False, 16), ("packed", True, 128), ("packed", False, 0)]
    pairs = []
    for j, rate in enumerate(rates[i % 4:]+rates[:i % 4]):
        names = ("packed", "spread") if (i+j//2) % 2 == 0 else ("spread", "packed")
        for name in names:
            for k in (0, 1):
                which = (i+rates.index(rate)+int(name == "spread")+k) % 2 == 1
                pairs.append((name, which, rate))
    return pairs


def directory_bytes(home):
    return sum(f.stat().st_size for f in home.rglob("*") if f.is_file())


def cycle(binary, temp, table, carriers, kind, adaptive, rate):
    require(shutil.disk_usage(temp).free >= 384 << 20, "temporary file space")
    with tempfile.TemporaryDirectory(dir=temp) as home:
        root = Path(home)
        (root/"meta").mkdir()
        (root/"seeds").mkdir()
        env = dict(os.environ, TMPDIR=home)
        launched = []
        relay_receipts = []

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

        def local_port(worker):
            with selectors.DefaultSelector() as sel:
                sel.register(worker.stdout, selectors.EVENT_READ)
                require(sel.select(timeout=10), "listener ready")
            port = int(worker.stdout.readline())
            require(0 < port <= 65535, "own loopback port")
            return port

        def transfer(target, peers, operation):
            started = time.perf_counter_ns()
            ports, entered = [None]*5, []
            for p in peers:
                worker = start("provider", target, peer=p)
                entered.append(worker)
                ports[p] = local_port(worker)
            relay = None
            if operation == 212 and peers:
                relay = Relay([ports[p] for p in peers], rate)
                for p, inlet in zip(peers, relay.ports, strict=True):
                    ports[p] = inlet
            request = finish(start("get", target, ports=ports, op=operation))
            seeds = [finish(worker) for worker in entered]
            if relay is not None:
                relay_receipts.append(relay.finish())
            return {"name": target, "client": request, "sources": seeds,
                    "wall_ns": time.perf_counter_ns()-started, "files": directory_bytes(root),
                    "seeds_present": (root/"seeds").exists()}

        began = time.perf_counter_ns()
        parent = table["parent"]["pins"]
        published = [finish(start("init", version, parent=parent)) for version in ("parent", kind)]
        warmup = transfer("parent", list(range(5)), 211)
        args = {"parent": parent, "aux": carriers[kind]["pins"]}
        plan = {}
        through = time.perf_counter_ns()
        branch = "direct"
        start_index = len(launched)
        chosen = resource.getrusage(resource.RUSAGE_CHILDREN)
        if adaptive:
            plan["packet"] = finish(start("pack", kind, **args))
            plan["build_ns"] = time.perf_counter_ns()-through
            plan["condition"] = finish(start("present", kind, **args))
            require(plan["packet"]["decision"] == "available" and plan["condition"]["parent_manifest"],
                    "packed application update and warm parent")
            branch = "side"
            begin_side = time.perf_counter_ns()
            sender = start("offer", kind, aux=args["aux"])
            relay = Relay([local_port(sender)], rate)
            plan["receiver"] = finish(start("rebuild", kind, port=relay.ports[0], **args))
            plan["provider"] = finish(sender)
            relay_receipts.append(relay.finish())
            plan["side_ns"] = time.perf_counter_ns()-begin_side
            peers = []
        else:
            peers = sorted({i % 2 for i, key in enumerate(table[kind]["keys"])
                            if key not in table["parent"]["keys"]})
        delivery = transfer(kind, peers, 212)
        complete_ns = time.perf_counter_ns()-through
        controls = launched[start_index:]
        end = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu_us = round(1e6*((end.ru_utime-chosen.ru_utime)+(end.ru_stime-chosen.ru_stime)))
        require(complete_ns < 60_000_000_000, "bounded update")
        observed, = relay_receipts
        require(through <= observed["start_ns"] < observed["end_ns"] <= through+complete_ns,
                "relay inside measured update")
        observed["first_offset_ns"] = observed.pop("start_ns")-through
        observed["last_offset_ns"] = observed.pop("end_ns")-through
        shutil.rmtree(root/"seeds")
        if (root/"meta/manifest").exists():
            (root/"meta/manifest").unlink()
            (root/"meta/mapping").unlink()
        recall = transfer(kind, [], 213)
        print(kind, branch, rate, complete_ns, flush=True)
        return {"name": kind, "adaptive": adaptive, "init": published, "parent": warmup,
                "branch": branch, "aux": plan, "delivery": delivery, "update_ns": complete_ns,
                "offline": recall, "controls": controls, "cpu_us": cpu_us, "relay": observed,
                "elapsed_ns": time.perf_counter_ns()-began}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "deps", "work", "prior", "out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    parser.add_argument("--smoke", action="store_true")
    a = parser.parse_args()
    work, out = a.work.resolve(), a.out.resolve()
    require(not out.exists(), "fresh output")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=a.candidate, check=True)
    before = json.loads((a.prior/"metadata.json").read_bytes())
    binary = work/"delta"
    require(sha(binary.read_bytes()) == before["binary"] and not before["smoke"], "prior executable")
    require(before["source"] == source(a.candidate) and
            before["helpers"] == {p: sha(f) for p, f in fragments(a.candidate).items()}, "prior source")
    for n, digest in before["libs"].items():
        require(Path(n).name == n and sha((a.deps/n).read_bytes()) == digest, "native rlibs")
    out.mkdir(mode=0o700)
    table = cases()
    carriers = {k: carrier(table, k) for k in ("packed", "spread")}
    meta = {"scripts": {p: sha((HERE/p).read_bytes()) for p in ("plan.json", "paced.py", "relay.py")},
            "library": before["libs"], "binary": before["binary"], "source": before["source"],
            "prior": sha((a.prior/"metadata.json").read_bytes()), "python": sys.version.split()[0],
            "smoke": a.smoke, "nice": os.nice(0), "files": {}}
    for i in range(1 if a.smoke else 6):
        rows = [cycle(binary, a.temp.resolve(), table, carriers, *spec) for spec in order(i, a.smoke)]
        raw = base64.b64encode(zlib.compress(short(rows).encode(), 9))+b"\n"
        filename = f"round-{i}.txt"
        (out/filename).write_bytes(raw)
        meta["files"][filename] = sha(raw)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()
