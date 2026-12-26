"""Real verified-prefix cancellation, new version requests and read-only authorization checks."""
import argparse
import base64
from contextlib import ExitStack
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
PREV = HERE.parent/"cell_bep52_processes"
sys.path.insert(0, str(PREV))
import launcher as disk
from launcher import (LIBS, ROOT, SNAP, check, compact, sha, source_id, compile_libs, libraries,
                      launch, line, finish, space)

ROUNDS = 4
GOALS = (0, 2, 8, 12)
clock = time.monotonic_ns


def helpers():
    check(sha(PREV/"launcher.py") == "ec0b243a5d1c16d3df0d8d12713a529819c732ca1933d200f656d3d28ec68619"
          and sha(PREV/"worker.rs") == "ff1737761208f9b77e89c35958a05cf30fb9745a4a4a55ae69cc46f2e786cb9d",
          "previous public application")
    src = disk.subset()
    application = src["application.rs"].decode()
    # Permit publication of the original parent as well as the two prior children.
    for x, y in [
            ("parent: &CellModelReleaseRootV1", "parent: Option<&CellModelReleaseRootV1>"),
            ("layout.publish(store, Some(parent))", "layout.publish(store, parent)"),
            ("parent: parent.encode(),", "parent: parent.map(|x|x.encode()).unwrap_or_default(),")]:
        check(application.count(x) == 1, "public fixture fragment")
        application = application.replace(x, y)
    src["application.rs"] = application.encode()
    raw = (PREV/"worker.rs").read_text()
    a = raw[raw.index("fn bytes("):raw.index("fn publish(")]
    a += "fn describe(p:&Public)->Value{\n" + raw[raw.index("    let packet ="):raw.index("    let published =")]
    a = a.replace('"owner.json"', 'format!("owner{}.json",p.layout.change)')
    a += 'json!({"digest":hex::encode(Sha256::digest(&raw)),"receipt":p.receipts(),"bytes":raw.len()})\n}\n'
    b = raw[raw.index("fn load("):raw.index("fn source(")]
    b = b.replace("load(digest: &str)", "load(digest:&str, change:u8)")
    b = b.replace('"owner.json"', 'format!("owner{change}.json")')
    b = b.replace("change: 1,", "change,")
    existing = b[b.index("    view.model()"):b.index("    let snap =")]
    b = b.replace(existing, """    if change==0{
        assert!(parent.is_empty());
        view.model().verify_parent_roots(&[]).unwrap();
    }else{
        view.model().verify_parent_roots(&[CellModelReleaseRootV1::decode(&parent).unwrap()]).unwrap();
    }
""")
    src["owner.rs"] = (a+b).encode()
    return src


def order(k):
    targets = [0, 1, 2]
    shift = k % 3
    for change in targets[shift:]+targets[:shift]:
        offset = (k+change) % 4
        yield change, GOALS[offset:]+GOALS[:offset]


def batch(binary, root, change, goals):
    costs, start = [], clock()

    def call(*args):
        with ExitStack() as stack:
            reply, cost = finish(launch(binary, root, stack, *args))
            costs.append(cost)
            return reply

    pub = call("publish", change)
    key = {n: row["digest"] for n, row in zip(sorted({0, change}), pub["owners"], strict=True)}
    check(all(sha(root/f"owner{i}.json") == digest for i, digest in key.items()), "local packet")
    provider = root/"origin/source.sqlite"
    source_before = sha(provider)
    prepared = clock()-start

    def network(arm, k):
        paused = arm == "pause"
        n = 0 if paused else change
        t = clock()
        with ExitStack() as stack:
            p = launch(binary, root, stack, "partial" if paused else "seed", n, key[n], k)
            msg = line(p)
            ports = msg["ports"]
            check(len(ports) == (1 if paused else 4) and len(set(ports)) == len(ports)
                  and all(0 < port < 65536 for port in ports), "ready sources")
            before = clock()-t
            result = call(arm, n, key[n], k, *ports)
            closed = clock()-t
            sent, cost = finish(p)
            costs.append(cost)
        return dict(service=sent, consumer=result, setup=msg["setup"], ns=[before, closed, clock()-t])

    items = []
    for k in goals:
        t = clock()
        trial = dict(goal=k)
        if k:
            trial["pause"] = network("pause", k)
            mark = clock()
            trial["examine"] = call("examine", 0, key[0], k)
            trial["examine_ns"] = clock()-mark
        trial["finish"] = network("finish", k)
        trial["delivery_ns"] = clock()-t
        items.append(trial)
        print(change, k, [trial["pause"]["consumer"]["cache"][1]] if k else [],
              round(trial["delivery_ns"]/1e9, 3), flush=True)
    peak = space(root)
    check(sha(provider) == source_before, "stable read-only origin")
    shutil.rmtree(root/"origin")
    for trial in items:
        k = trial["goal"]
        t = clock()
        trial["valid"] = call("valid", change, key[change], k)
        trial["expired"] = call("expired", change, key[change], k)
        trial["offline_ns"] = clock()-t
    check(all(sha(root/f"owner{i}.json") == digest for i, digest in key.items()), "retained pins")
    return dict(change=change, publish=pub, ready=prepared, cases=items, elapsed=clock()-start,
                boundary_bytes=peak, costs=costs)


def run(work, out, cache, temp):
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    fs = subprocess.check_output(["findmnt", "-T", temp, "-n", "-o", "FSTYPE"], text=True).strip()
    check(os.nice(0) == 10 and rust.startswith("rustc 1.95.0 ") and fs == "ext4", "host")
    support = helpers()
    for name, data in support.items():
        (work/name).write_bytes(data)
    shutil.copyfile(HERE/"pause.rs", work/"pause.rs")
    meta = dict(source=source_id(), snapshot=SNAP, rust=rust, nice=10, jobs=1, fs=fs,
                scripts={name: sha(HERE/name) for name in ("study.py", "pause.rs")},
                include={name: sha(work/name) for name in support})
    if not cache:
        compile_libs(ROOT, work)
        cache = work
    libs = libraries(cache)
    meta["libs"] = {k: sha(p) for k, p in libs.items()}
    binary = work/"pause"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cache/'target/release/deps'}"]
    for name in LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[work/"pause.rs", "-o", binary], check=True)
    meta["binary"] = sha(binary)
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for k in range(ROUNDS):
        group = []
        for change, goals in order(k):
            check(shutil.disk_usage(temp).free >= 1024**3 and
                  int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
                  >= 2*1024*1024, "capacity")
            with tempfile.TemporaryDirectory(dir=temp) as folder:
                row = batch(binary, Path(folder), change, goals)
            group.append(row)
        path = out/f"round-{k}.txt"
        path.write_bytes(base64.b64encode(zlib.compress(compact(group), 9))+b"\n")
        hashes[path.name] = sha(path)
    check(meta["libs"] == {k: sha(p) for k, p in libs.items()} and sha(binary) == meta["binary"]
          and helpers() == support, "build stability")
    meta["records"] = hashes
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for required in ("work", "out", "temp"):
        cli.add_argument("--"+required, required=True, type=Path)
    cli.add_argument("--cached", type=Path)
    args = cli.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    work = args.work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    (work/"tmp").mkdir(mode=0o700)
    os.environ.update(RUSTUP_TOOLCHAIN="1.95.0", CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true",
                      TMPDIR=str(work/"tmp"))
    run(work, args.out.resolve(), args.cached.resolve() if args.cached else None, args.temp.resolve())
