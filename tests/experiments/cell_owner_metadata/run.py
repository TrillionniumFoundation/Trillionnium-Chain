"""Five delivery methods with fresh local owner policy and native CPV4 readbacks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha512
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import zlib

from control import LOOP, MODES, check, compact, fetch_control, public, ticks

HERE = Path(__file__).resolve().parent
TYPED = HERE.parent / "cell_typed_inference"
sys.path.insert(0, str(TYPED))
spec = spec_from_file_location("earlier_inference", TYPED / "run.py")
native = module_from_spec(spec)
spec.loader.exec_module(native)
peers, digest = native.peers, native.digest


def execute(binary, directory, meter, action, owner, **options):
    query = compact(dict(owners=[owner], **options))
    process = subprocess.run([binary, action], cwd=directory, input=query,
                             stdout=subprocess.PIPE, check=True, timeout=40)
    meter[action] = [len(query), len(process.stdout)]
    return json.loads(process.stdout)


def seed(stack, binary, directory, file, costs):
    directory.mkdir()
    proc = subprocess.Popen([binary, "serve"], cwd=directory, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)
    stack.callback(peers.stop, proc)
    message = compact(dict(manifest=file["wire"].hex(), payload=file["data"].hex()))
    with proc.stdin:
        check(proc.stdin.write(message) == len(message), "seed setup")
    if not select.select([proc.stdout], [], [], 5)[0]:
        raise TimeoutError("seed startup")
    line = proc.stdout.readline()
    costs[0] += len(message)
    costs[1] += len(line)
    ready = json.loads(line)
    check(ready["id"] == file["key"].hex() and ready["magnet"] == file["magnet"], "source")
    return proc, ready


def issue(binary, where, owner, meter):
    path = where / "owner"
    path.mkdir(mode=0o700)
    n = owner["generation"]
    check(execute(binary, where, meter, "issue", owner) == dict(issued=n), "fresh authority")
    roster = (path / f"{n}.cpk").read_bytes()
    grant = (path / f"{n}.cpv").read_bytes()
    shutil.rmtree(path)
    return roster, grant


def install(where, owner, received, available):
    # Two independent files. The server starts from its own public object.
    start = ticks()
    (where / "publisher").mkdir(parents=True)
    server = public(owner)
    index = sha512(server).hexdigest()
    entry = where / "publisher" / index
    check(server == received, "same approved public dictionary")
    check(entry.write_bytes(server) == len(server), "publisher cache")
    check((where / "consumer").write_bytes(received) == len(received), "consumer cache")
    if not available:
        entry.unlink()
    return dict(object_bytes=len(received), key_chars=len(index), installed_bytes=len(server)*2,
                publisher_retained=entry.exists(), ns=ticks()-start)


def obtain(peer, binary, subdir, method, stage, owner, files, rate, origin=None, cache=None):
    subdir.mkdir()
    n = owner["generation"]
    if stage == "reuse":
        # Carry only the prior SQLite content store. Never copy an authority file.
        check(not (origin / "owner").exists(), "previous grant discarded")
        (origin / "receiver").rename(subdir / "cold")
    else:
        (subdir / ("receiver" if stage == "origin" else "cold")).mkdir()
    meters = dict(seed=[0, 0])
    cpk, cpv = issue(binary, subdir, owner, meters)
    seeds, jobs, mapping = {}, {}, {}
    with ExitStack() as stack:
        for file in files:
            topic = bytes.fromhex(file["magnet"][-64:])[:20]
            proc, ready = seed(stack, peer, subdir / topic.hex(), file, meters["seed"])
            seeds[topic.hex()] = ready
            jobs[topic.hex()] = proc
            mapping[topic] = ready["port"]
        scope = set(mapping.values())
        check(len(scope) == len(files), "unique TCP endpoints")
        udp = []
        while len(udp) < 2:
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((LOOP, 0))
            sock.settimeout(10)
            if sock.getsockname()[1] not in scope:
                udp.append(sock)
                scope.add(sock.getsockname()[1])
        ports = [u.getsockname()[1] for u in udp]
        started = ticks()
        metadata, roster, grant, wire, allowed, boot, report = fetch_control(
            method, owner, cpk, cpv, sorted(scope), ports[0], cache)
        path = subdir / "owner"
        path.mkdir(mode=0o700)
        for suffix, value in (("cpk", roster), ("cpv", grant)):
            check((path / f"{n}.{suffix}").write_bytes(value) == len(value), "credential delivery")
        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs_dht = [workers.submit(native.respond, udp[0], ports[1], mapping),
                        workers.submit(native.respond, udp[1], None, mapping)]
            result = execute(binary, subdir, meters, "transfer", metadata, cold=(stage != "origin"),
                             scope=allowed, bootstrap=boot,
                             operations=[secrets.token_hex(32) for _ in range(3)],
                             transactions=[secrets.token_hex(8) for _ in range(10)])
            elapsed = ticks() - started
            events = [future.result(timeout=10) for future in jobs_dht]
        for topic, proc in jobs.items():
            check(proc.wait(timeout=5) == 0, "source completion")
            line = proc.stdout.read()
            meters["seed"][1] += len(line)
            seeds[topic]["usage"] = json.loads(line)
    # A second independent native readback and typed load with the current session's delivery.
    if stage == "origin":
        forward = execute(binary, subdir, meters, "train", metadata, rate=rate)
    else:
        forward = execute(binary, subdir, meters, "cold", metadata)
    shutil.rmtree(path)
    observation = dict(mode=stage, udp=ports, seeds=seeds, events=events, report=result,
                       owner_json_bytes=len(compact(metadata)), control=report, ipc=meters,
                       typed=forward, ready_ns=elapsed)
    return observation, wire


def trial(peer, binary, directory, method, arm, first):
    rate, generation = {"normal": (2., 3), "small": (.125, 4)}[arm]
    files, parent = native.release(2)
    source = directory / "origin"
    initial, original = obtain(peer, binary, source, method, "origin", parent, files, rate)
    installed, cache = None, None
    if method in ("cache", "miss"):
        cache = directory / "dictionary"
        installed = install(cache, parent, original, method == "cache")
    files, child = native.release(generation, initial["typed"]["training"]["update"],
                                  bytes.fromhex(parent["root"]))
    order = ("cold", "reuse") if first == "cold" else ("reuse", "cold")
    runs = [initial]
    for stage in order:
        data = files if stage == "cold" else [files[2], files[4]]
        observed, _ = obtain(peer, binary, directory / stage, method, stage, child, data, rate,
                             source, cache if stage == "reuse" else None)
        runs.append(observed)
    return dict(method=method, arm=arm, installed=installed, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-owner-") as tmp:
        tree = Path(tmp)
        peer, binary, libraries = native.build(tree, args.cached_target)
        meta = dict(source=peers.MAIN, lock=digest(peers.ROOT / peers.LOCK), libraries=libraries,
                    probe={f: digest(HERE / f) for f in ("run.py", "control.py")},
                    typed={f: digest(TYPED / f) for f in (
                        "run.py", "model.py", "inference.rs", "forward.rs", "verify.py")},
                    previous={f: digest(native.BASE / f) for f in (
                        "run.py", "fixture.py", "retrieve.rs")},
                    native={f: digest(peers.ROOT / peers.CRATE / "src/cell" / f)
                            for f in (*native.SOURCE, "pq.rs")},
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    python=sys.version, zlib=zlib.ZLIB_RUNTIME_VERSION,
                    peer=digest(peer), inference=digest(binary), records={})
        for i, method in enumerate(MODES):
            out = args.out / f"{method}.jsonl"
            with out.open("x", encoding="ascii") as file:
                arms = ("normal", "small") if i % 2 == 0 else ("small", "normal")
                for j, arm in enumerate(arms):
                    first = ("cold", "reuse")[j]
                    with tempfile.TemporaryDirectory(dir=tree) as where:
                        row = trial(peer, binary, Path(where), method, arm, first)
                    print(compact(row).decode("ascii"), file=file, flush=True)
                    print(method, arm, first, "first", flush=True)
            meta["records"][out.name] = digest(out)
        check(digest(peer) == meta["peer"] and digest(binary) == meta["inference"], "probe change")
        with (args.out / "metadata.json").open("x", encoding="ascii") as file:
            print(json.dumps(meta, indent=2, sort_keys=True), file=file)


if __name__ == "__main__":
    main()
