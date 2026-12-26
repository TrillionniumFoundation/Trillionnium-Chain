"""Transport a synthetic cross-version metadata projection through real TCQ3."""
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

import codec

HERE = Path(__file__).resolve().parent
L = Path(os.environ.get("CELL_LOOPBACK", HERE.parent/"cell_v10b_shard_loopback"))
sys.path.insert(0, str(L))
import run_loop
from run_loop import prev, cases, arguments, require, sha, short, source, libraries, FLAGS, ALL


def support(root):
    files = run_loop.support(root)
    data = files.pop("bridge.rs")
    require(sha(data) == "f9e587cb5c0886745a40abed8952c47f6bd99e0f5de8762b6c9bffff4bce2241",
            "TCQ adapter")
    src = data.decode()
    src = src[src.index('include!("previous.rs")'):].replace("fn main()", "fn data_action()")
    line = 'let (f, _, _) = restore(&Path::new("meta").join(kind), &args[tag])?;'
    require(src.count(line) == 2, "both physical selectors")
    src = src.replace(line, 'if scope()!="all" && scope()!=tag {continue;} '+line)
    src = src.replace("max_connections: 8,", "max_connections: published.len() as u64,")
    src = src.replace("max_requests: 8 * frames,", "max_requests: published.len() as u64 * frames,")
    files["data_path.rs"] = src.encode()
    old = files["previous.rs"].decode()
    key = 'if fill && tag == "child" {'
    require(old.count(key) == 1, "partial release selection")
    old = old.replace(key, 'if !fill && scope()=="child" && tag=="parent"{continue;} '+key)
    files["previous.rs"] = old.encode()
    files["carrier.rs"] = (HERE/"carrier.rs").read_bytes()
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
    cmd = ["rustc", *FLAGS, "carrier.rs", "-L", f"dependency={deps}", "-o", "carrier"]
    for name, path in sorted(libs.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return {"source": ident, "libs": {p.name: sha(p.read_bytes()) for p in libs.values()},
            "runner": sha(Path(__file__).read_bytes()), "codec": sha(Path(codec.__file__).read_bytes()),
            "encoder": zlib.ZLIB_RUNTIME_VERSION, "binary": sha((work/"carrier").read_bytes()),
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
            return subprocess.Popen([work/"carrier", act, str(selection), "13", *extra], cwd=root,
                                    env=dict(os.environ, TMPDIR=str(root), DEV_PHASE=intent), stdout=subprocess.PIPE,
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

        intent = 'all'
        bootstrap = []
        for action, mask in (("start", 63), ("retain", 63), ("fill", 15), ("fill", 30)):
            (origin/"receiver").mkdir()
            bootstrap.append(local(origin, action, mask))
            shutil.rmtree(origin/"receiver")
        dump(out, receipt, "publication.txt", bootstrap)

        examples = {}

        def phase(mode, parent, consumer):
            nonlocal intent
            intent = "parent" if parent else "child"
            before = cpu()
            began = time.monotonic_ns()
            switches = ("TCQ3", "true")
            ports = [None]*6
            endpoints = []
            service = []
            with tempfile.TemporaryDirectory(dir=temp) as path:
                stage = Path(path)
                try:
                    for slot in codec.SLOTS:
                        folder = stage/str(slot)
                        folder.mkdir()
                        proc = start(origin, "serve", slot, *switches, folder)
                        endpoints.append((slot, proc))
                    for slot, proc in endpoints:
                        ack = json.loads(proc.stdout.readline())
                        require(ack["slot"] == slot and 0 < ack["port"] <= 65535, "Ready")
                        ports[slot] = ack["port"]
                    ready = time.monotonic_ns()-began
                    names = codec.paths(parent)
                    files = [(origin/n).read_bytes() for n in names[:6]]
                    for j in codec.jobs(parent):
                        for s in codec.SLOTS:
                            files.append((stage/str(s)/f"{j}-{s}.csp").read_bytes())
                    encode_at = time.monotonic_ns()
                    packet = codec.encode(mode, parent, files)
                    encode_ns = time.monotonic_ns()-encode_at
                    (stage/"packet").write_bytes(packet)
                    courier = start(origin, "offer", 0, stage)
                    try:
                        announcement = json.loads(courier.stdout.readline())
                        received = local(consumer, "receive", 0, short(announcement), intent+".bin")
                    finally:
                        sent = finish(courier)
                    decoded_at = time.monotonic_ns()
                    incoming = (consumer/(intent+".bin")).read_bytes()
                    catalog = json.loads((consumer/"catalog.json").read_bytes())
                    reuse = parent and mode in ("reuse", "zreuse")
                    prior = [(consumer/n).read_bytes() for n in codec.paths(False)[6:10]] if reuse else []
                    original = codec.decode(incoming, catalog, prior)
                    decode_ns = time.monotonic_ns()-decoded_at
                    for name, data in zip(names, original, strict=True):
                        target = consumer/name
                        target.parent.mkdir(exist_ok=True, parents=True)
                        require(not target.exists(), "fresh metadata")
                        target.write_bytes(data)
                    require(incoming == packet and original == files, "exact control reconstruction")
                    if mode in ("raw", "zraw", "zreuse"):
                        key = mode+"-"+intent
                        b = base64.b64encode(packet).decode()
                        require(examples.setdefault(key, b) == b, "stable packet")
                    control = dict(ready=ready, encode=encode_ns, decode=decode_ns, offer=sent,
                                   receive=received, done=time.monotonic_ns()-began,
                                   files=[sha(d) for d in original], digest=sha(incoming))
                    fetch = local(consumer, "fetch", ALL, *switches, short(ports))
                finally:
                    errors = []
                    for slot, proc in endpoints:
                        try:
                            service.append(finish(proc))
                        except Exception as e:
                            errors.append(str(e))
                    if errors:
                        raise RuntimeError(errors)
                delivered = time.monotonic_ns()-began
            require(not (consumer/"stores").exists(), "consumer only")
            raw = consumer/"receiver"
            raw.mkdir()
            load = local(consumer, "load", ALL)
            read = local(consumer, "open", ALL)
            elapsed = time.monotonic_ns()-began
            ticks = cpu()-before
            shutil.rmtree(raw)
            return dict(control=control, sources=service, delivered=delivered, fetch=fetch,
                        load=load, read=read, ns=elapsed, cpu_us=ticks)

        def select(mode):
            nonlocal intent
            with tempfile.TemporaryDirectory(dir=temp) as path:
                root = Path(path)
                for n in ("args.json", "catalog.json"):
                    shutil.copyfile(origin/n, root/n)
                base = prev.directory_bytes(root)
                child = phase(mode, False, root)
                parent = phase(mode, True, root)
                intent = "all"
                began = time.monotonic_ns()
                (root/"receiver").mkdir()
                fetch = local(root, "fetch", ALL, "TCQ3", "true", short([None]*6))
                load = local(root, "load", ALL)
                read = local(root, "open", ALL)
                return dict(mode=mode, base=base, child=child, parent=parent,
                            replay=dict(fetch=fetch, load=load, read=read, ns=time.monotonic_ns()-began))

        modes = codec.MODES
        for i in range(1 if args.smoke else 5):
            cohort = []
            for mode in modes[i:]+modes[:i]:
                result = select(mode)
                print(i, mode, [(result[k]["control"]["offer"]["cells"],
                                 round(result[k]["ns"]/1e6, 2)) for k in ("child", "parent")], flush=True)
                cohort.append(result)
            dump(out, receipt, f"round-{i}.txt", cohort)
        dump(out, receipt, "vectors.txt", examples)
    (out/"metadata.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for item in ("candidate", "deps", "work", "out"):
        p.add_argument("--"+item, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    p.add_argument("--cargo", type=Path)
    p.add_argument("--smoke", action="store_true")
    run(p.parse_args())
