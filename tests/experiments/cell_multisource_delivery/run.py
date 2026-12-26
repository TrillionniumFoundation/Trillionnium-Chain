"""Matched direct and staged BEP52 member delivery against one trusted release."""
import argparse
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import itertools
import json
from pathlib import Path
import resource
import secrets
import shutil
import subprocess
import tempfile

from materials import BASE, check, compact, release

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("loopback", BASE / "run.py")
peers = module_from_spec(spec)
spec.loader.exec_module(peers)
digest = peers.digest
SOURCES = ("bep52.rs", "bep52_peer.rs", "pq.rs", "pq/content.rs", "version.rs",
           "version_content.rs", "store.rs", "cache_wal.rs", "cache_budget.rs",
           "release_snapshot.rs", "residency.rs", "residency/tensor.rs",
           "residency/release_selection.rs", "tensor.rs")
MODES = ("direct", "serial", "parallel")


def build(tree, target):
    peer, previous = peers.build(tree, target)
    if target:
        deps = target.resolve() / "release/deps"
        paths = {"trnm_data_availability": target.resolve() / "tmp/libm09_0.rlib"}
        for name in ("serde_json", "hex", "zeroize", "trnm_crypto_primitives", "trnm_protocol", "rustix"):
            (paths[name],) = deps.glob(f"lib{name}-*.rlib")
        for name, version in (("sha2", "0.10.9"), ("getrandom", "0.2.17")):
            (paths[name],) = [p for p in deps.glob(f"lib{name}-*.rlib")
                              if f"{name}-{version}/" in (deps / (p.stem[3:]+".d")).read_text()]
        hashes = {k: digest(p) for k, p in paths.items()}
        check(all(hashes[name] == v for name, v in previous.items()), "native library agreement")
        cmd = ["rustc", "--edition", "2021", "-C", "codegen-units=1", "-C", "opt-level=1",
               "-L", f"dependency={deps}"]
        for name, path in paths.items():
            cmd.extend(["--extern", f"{name}={path}"])
        binary = tree / "delivery"
        subprocess.run(cmd + [str(HERE / "probe.rs"), "-o", str(binary)], check=True)
        check(hashes == {k: digest(p) for k, p in paths.items()}, "library changed")
        return peer, binary, hashes
    dest = tree / peers.CRATE / "examples/large_member_delivery.rs"
    shutil.copyfile(HERE / "probe.rs", dest)
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                    "--target-dir", str(tree / "target"), "-p", "trnm-data-availability",
                    "--example", "large_member_delivery"], cwd=tree / "trillionnium", check=True)
    return peer, tree / "target/release/examples/large_member_delivery", None


def cpu_us():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((usage.ru_utime + usage.ru_stime)*1e6)


def call(binary, where, command, packet):
    response = subprocess.check_output([binary, command], cwd=where, input=packet, timeout=35)
    return json.loads(response)


def collect(peer, binary, work, mode, files, owner, parent=None, base=None):
    work.mkdir(mode=0o700)
    (work / "owner").mkdir(mode=0o700)
    (work / "receiver").mkdir(mode=0o700)
    if base is not None:
        shutil.copyfile(base, work / "receiver/cas.sqlite")
        check(digest(base) == digest(work / "receiver/cas.sqlite"), "warm input image")
    n = owner["generation"]
    probe = compact(dict(owner=owner))
    check(call(binary, work, "issue", probe) == dict(issued=n), "development issuer")
    roster = work / f"owner/{n}.cpk"
    auth = work / f"owner/{n}.cpv"
    pins = [roster.stat().st_size, auth.stat().st_size, digest(roster), digest(auth)]
    ports, records, workers = [0]*5, [], []
    provided = (1, 2, 4) if base is not None else range(5)
    cpu_before = cpu_us()
    with ExitStack() as stack:
        for i in provided:
            proc, ready = peers.start_seed(stack, peer, work / f"seed-{i}", files[i])
            check(ready["port"] not in ports, "distinct endpoints")
            ports[i] = ready["port"]
            records.append([i, ready])
            workers.append(proc)
        check(len({j.pid for j in workers}) == len(workers), "separate processes")
        request = dict(owner=owner, mode=mode, ports=ports,
                       operations=[secrets.token_hex(32) for _ in range(5)])
        if parent:
            raw = bytes.fromhex(parent["content"])
            request.update(parent=raw[8:8+int.from_bytes(raw[4:8], "big")].hex(),
                           parent_pin=parent["tcv1"])
        message = compact(request)
        report = call(binary, work, "fetch", message)
        cpu_after_receiver = cpu_us()
        for record, proc in zip(records, workers, strict=True):
            check(proc.wait(timeout=10) == 0, "source exit")
            record.append(json.loads(proc.stdout.read()))
    cpu_done = cpu_us()
    for i in provided:
        shutil.rmtree(work / f"seed-{i}")
    for dirpath in work.glob("member-*"):
        shutil.rmtree(dirpath)
    check(set(p.name for p in work.iterdir()) == {"receiver", "owner"}, "source cleanup")
    reopened = call(binary, work, "reopen", probe)
    check(reopened["typed"] == report["typed"], "same typed release after all providers exit")
    return dict(mode=mode, warm=base is not None, seeds=records, report=report, reopen=reopened,
                receiver_input=len(message), owner_files=pins,
                child_cpu_us=[cpu_after_receiver-cpu_before, cpu_done-cpu_after_receiver])


def cycle(peer, binary, where, old, new, order, index):
    previous = where / "old"
    origin = collect(peer, binary, previous, "direct", *old)
    state = call(binary, previous, "checkpoint", b"{}")
    check(state == origin["reopen"]["state"], "checkpoint inventory")
    base = previous / "receiver/cas.sqlite"
    wal = base.parent / "cas.sqlite-wal"
    check(not wal.exists() or wal.stat().st_size == 0, "complete origin checkpoint")
    shutil.rmtree(previous / "owner")
    baseline = digest(base)
    tests = []
    for j, method in enumerate(order):
        stages = (False, True) if (index+j) % 2 == 0 else (True, False)
        for warm in stages:
            directory = where / "sample"
            result = collect(peer, binary, directory, method, *new, old[1], base if warm else None)
            tests.append(result)
            shutil.rmtree(directory)
            check(digest(base) == baseline, "source image unchanged")
            print(index, method, "warm" if warm else "cold", flush=True)
    return dict(origin=origin, tests=tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-multi-") as tmp:
        tree = Path(tmp)
        peer, binary, libraries = build(tree, args.cached_target)
        meta = dict(source=peers.MAIN, lock=digest(peers.ROOT / peers.LOCK), libraries=libraries,
                    probe={f: digest(HERE / f) for f in ("run.py", "materials.py", "probe.rs")},
                    previous={f: digest(BASE / f) for f in ("run.py", "fixture.py", "retrieve.rs")},
                    native={f: digest(peers.ROOT / peers.CRATE / "src/cell" / f) for f in SOURCES},
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    peer=digest(peer), receiver=digest(binary), records={})
        old = release(2)
        new = release(3, bytes.fromhex(old[1]["root"]))
        for i, order in enumerate(itertools.permutations(MODES)):
            with tempfile.TemporaryDirectory(dir=tree) as where:
                block = cycle(peer, binary, Path(where), old, new, order, i)
            path = args.out / f"cycle-{i+1}.json"
            with path.open("xb") as file:
                file.write(compact(block)+b"\n")
            meta["records"][path.name] = digest(path)
        check(digest(peer) == meta["peer"] and digest(binary) == meta["receiver"], "probe changed")
        with (args.out / "metadata.json").open("x", encoding="ascii") as out:
            print(json.dumps(meta, indent=2, sort_keys=True), file=out)


if __name__ == "__main__":
    main()
