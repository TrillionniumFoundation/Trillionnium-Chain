"""Cross-process native BEP52 reads, explicit recovery and reading after source removal."""
import argparse
import base64
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
FAN = HERE.parent/"cell_bep52_fanout"
sys.path.insert(0, str(FAN))
import runner as fan
from probe import LIBS, SNAP, ROOT, check, compact, sha, compile_libs, libraries, source_id

ROUNDS = 6
MODES = ["fresh", "anchor", "pool"]
clock = time.monotonic_ns


def order(k):
    offset = k % 3
    modes = MODES[offset:]+MODES[:offset]
    if k >= 3:
        modes.reverse()
    return modes


def subset():
    check(sha(FAN/"runner.py") == "ddcab72c4204293d84330742f36b770d19dee86689b6daf56ff5e06931cc5edf"
          and sha(FAN/"fanout.rs") == "c5058a941cb9447cfbae8570b40f45d4009d4a8052709ee851165150e12bb196", "public helpers")
    raw = (FAN/"fanout.rs").read_text()
    return {"fixture.rs": fan.helpers(), "application.rs":
            (raw[raw.index('include!("fixture.rs")'):raw.index("fn distribute(")] +
             raw[raw.index("fn prefill("):raw.index("struct Shared")]).encode()}


def launch(binary, root, stack, *args):
    p = subprocess.Popen([binary, *map(str, args)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=root)
    def stop():
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdout.close()
        p.stdin.close()
    stack.callback(stop)
    return p


def line(p):
    check(select.select([p.stdout], [], [], 36)[0], "worker response deadline")
    return json.loads(p.stdout.readline())


def go(p):
    check(p.stdin.write(b"go\n") == 3, "barrier")
    p.stdin.flush()


def finish(p):
    reply = line(p)
    pid, status, usage = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    check(pid == p.pid and p.returncode == 0 and p.stdout.read() == b"", "normal worker exit")
    return reply, [round(1e6*(usage.ru_utime+usage.ru_stime)), usage.ru_maxrss]


def space(root):
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())


def wave(binary, root, digest, indices, mode, phase):
    start = clock()
    offline = phase == 2
    check(indices and (root/"origin").exists() != offline, "provider state")
    servers, readers, results, cpu = [], [], [], []
    with ExitStack() as stack:
        anchor = None
        if mode == "anchor":
            anchor = launch(binary, root, stack, "hold")
            held = line(anchor)
        for slot in indices:
            ports = 0
            if not offline:
                srv = launch(binary, root, stack, "serve", digest, slot, mode)
                ready = line(srv)
                ports = ready["port"]
                servers.append(srv)
            else:
                ready = None
            rx = launch(binary, root, stack, "read", digest, slot, ports, phase)
            readers.append(rx)
            results.append(dict(slot=slot, seed=ready, initial=line(rx)["ready"]))
        check(len(set(p.pid for p in [*servers, *readers])) == len(servers)+len(readers), "distinct processes")
        issued = clock()
        for child in readers:
            go(child)
        for child in servers:
            check(line(child) == {"accepted": True}, "accepted local socket")
        before = clock()
        base = time.time_ns()
        for child in servers:
            go(child)
        for i, child in enumerate(servers):
            receipt, metrics = finish(child)
            cpu.append(metrics)
            receipt["clock"] = [None if t is None else t-base for t in receipt["clock"]]
            results[i]["service"] = receipt
        after = time.time_ns()-base
        joined = clock()
        for item, child in zip(results, readers, strict=True):
            item["result"], metrics = finish(child)
            cpu.append(metrics)
        if anchor:
            go(anchor)
            final, metrics = finish(anchor)
            check(final == held, "read-only anchor")
            cpu.append(metrics)
        end = clock()
    return dict(phase=phase, mode=mode, results=results, anchor=held if anchor else None, costs=cpu,
                wall=after, ns=[issued-start, before-issued, joined-before, end-joined, end-start])


def run_batch(binary, root, prefix, mode):
    start = clock()
    with ExitStack() as stack:
        publisher = launch(binary, root, stack, "publish", prefix)
        receipt, cost = finish(publisher)
    owner = root/"owner.json"
    seed = root/"origin/base.sqlite"
    digest = receipt["digest"]
    check(not (root/"publisher").exists() and sha(owner) == digest, "closed publisher")
    storage, origin_hash = [space(root)], sha(seed)
    published = clock()-start
    attempts = [wave(binary, root, digest, list(range(4)), mode, 0)]
    first = clock()-start
    storage.append(space(root))
    missing = [r["slot"] for r in attempts[0]["results"] if r["result"]["status"] == "unavailable"]
    if missing:
        attempts.append(wave(binary, root, digest, missing, "pool", 1))
    obtained = clock()-start
    storage.append(space(root))
    check(sha(seed) == origin_hash, "stable read-only source")
    shutil.rmtree(root/"origin")
    attempts.append(wave(binary, root, digest, list(range(4)), "offline", 2))
    end = clock()-start
    check(sha(owner) == digest, "retained local declaration")
    storage.append(space(root))
    return dict(prefix=prefix, mode=mode, published=receipt, publisher_cost=cost, storage=storage,
                waves=attempts, ns=[published, first, obtained, end])


def run(work, out, cache, temp):
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(os.nice(0) == 10 and rust.startswith("rustc 1.95.0 "), "host")
    fs = subprocess.check_output(["findmnt", "-T", temp, "-n", "-o", "FSTYPE"], text=True).strip()
    check(fs == "ext4", "persistent ext4 test directory")
    support = subset()
    for n, src in support.items():
        (work/n).write_bytes(src)
    shutil.copyfile(HERE/"worker.rs", work/"worker.rs")
    meta = dict(source=source_id(), snapshot=SNAP, rust=rust, nice=10, jobs=1, fs=fs,
                scripts={name: sha(HERE/name) for name in ("launcher.py", "worker.rs")},
                include={name: sha(work/name) for name in support})
    if not cache:
        compile_libs(ROOT, work)
        cache = work
    libs = libraries(cache)
    meta["libs"] = {k: sha(p) for k, p in libs.items()}
    binary = work/"worker"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cache/'target/release/deps'}"]
    for name in LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[work/"worker.rs", "-o", binary], check=True)
    meta["binary"] = sha(binary)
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
    check(meta["libs"] == {k: sha(p) for k, p in libs.items()} and sha(binary) == meta["binary"]
          and subset() == support, "build stability")
    meta["records"] = hashes
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for required in ("work", "out", "temp"):
        parser.add_argument("--"+required, type=Path, required=True)
    parser.add_argument("--cached", type=Path)
    args = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    w = args.work.resolve()
    w.mkdir(parents=True, mode=0o700, exist_ok=False)
    (w/"tmp").mkdir(mode=0o700)
    os.environ.update(RUSTUP_TOOLCHAIN="1.95.0", CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true",
                      TMPDIR=str(w/"tmp"))
    run(w, args.out.resolve(), args.cached.resolve() if args.cached else None, args.temp.resolve())
