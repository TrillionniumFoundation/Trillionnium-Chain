"""Exercise pinned Cell retrieval using native peers and two loopback UDP fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import secrets
import select
import shutil
import socket
import subprocess
import tempfile

from fixture import fixture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CRATE = Path("trillionnium/crates/trnm-data-availability")
MAIN = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
LOCK = Path("trillionnium/Cargo.lock")
SOURCES = ["bep52.rs", "bep52_peer.rs", "bep52_peer/dht.rs",
           "bep52_peer/dht/lookup.rs", "version.rs", "version_content.rs"]
BASELINE = "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4"
LOOP = "127.0.0.1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(tree, retained):
    binary = tree / "retrieve"
    if retained:
        deps = retained.resolve() / "release/deps"
        libs = {"trnm_data_availability": retained.resolve() / "tmp/libm09_0.rlib"}
        for name in ["serde_json", "hex"]:
            (libs[name],) = deps.glob(f"lib{name}-*.rlib")
        hashes = {k: digest(v) for k, v in libs.items()}
        if hashes["trnm_data_availability"] != BASELINE:
            raise ValueError("expected the unchanged baseline library from cell_contention_profiles")
        cmd = ["rustc", "--edition", "2021", "-C", "codegen-units=1", "-C", "opt-level=1",
               "-L", f"dependency={deps}"]
        for name, path in libs.items():
            cmd.extend(["--extern", f"{name}={path}"])
        subprocess.run(cmd + [str(HERE / "retrieve.rs"), "-o", str(binary)], check=True)
        if hashes != {k: digest(v) for k, v in libs.items()}:
            raise ValueError("library changed during build")
        return binary, hashes
    # The normal replay is one isolated Cargo example, with no patch or worktree writes.
    shutil.copytree(ROOT / "trillionnium/crates", tree / "trillionnium/crates",
                    ignore=shutil.ignore_patterns("target", ".git"))
    for p in (LOCK, Path("trillionnium/Cargo.toml"), Path("config/pon/work-profile-v1.json")):
        (tree / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / p, tree / p)
    with (tree / CRATE / "examples/loopback_retrieve.rs").open("xb") as out:
        out.write((HERE / "retrieve.rs").read_bytes())
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                    "--target-dir", str(tree / "target"), "-p", "trnm-data-availability",
                    "--example", "loopback_retrieve"], cwd=tree / "trillionnium", check=True)
    return tree / "target/release/examples/loopback_retrieve", None


def stop(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=2)
    p.stdout.close()


def start_seed(stack, binary, directory, file):
    directory.mkdir()
    proc = subprocess.Popen([binary, "serve"], cwd=directory, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    stack.callback(stop, proc)
    with proc.stdin:
        json.dump({"manifest": file["wire"].hex(), "payload": file["data"].hex()}, proc.stdin)
    if not select.select([proc.stdout], [], [], 5)[0]:
        raise TimeoutError("seed startup")
    ready = json.loads(proc.stdout.readline())
    if ready["id"] != file["key"].hex() or ready["magnet"] != file["magnet"]:
        raise ValueError("seed identity")
    return proc, ready


def compact(port):
    return socket.inet_aton(LOOP) + port.to_bytes(2, "big")


def respond(endpoint, next_port, mapping):
    # Strictly a fixture for three expected BEP43 read-only get_peers queries.
    prefix = b"d1:ad2:id20:" + bytes([99])*20 + b"9:info_hash20:"
    middle = b"e1:q9:get_peers2:roi1e1:t8:"
    events = []
    for _ in range(3):
        data, remote = endpoint.recvfrom(1200)
        topic = data[len(prefix):len(prefix)+20]
        tx = data[-15:-7]
        if remote[0] != LOOP or data != prefix + topic + middle + tx + b"1:y1:qe":
            raise ValueError("unexpected loopback request")
        port = mapping[topic]
        reply = b"d1:rd2:id20:" + bytes([31 if next_port else 32])*20
        if next_port:
            reply += b"5:nodes26:" + bytes([32])*20 + compact(next_port)
            reply += b"5:token1:t6:valuesl"
        else:
            reply += b"5:nodes0:5:token1:t6:valuesl6:" + compact(port)
        reply += b"ee1:t8:" + tx + b"1:y1:re"
        sent = endpoint.sendto(reply, remote)
        if sent != len(reply):
            raise OSError("partial UDP reply")
        events.append({"topic":topic.hex(), "target":next_port or port,
                       "rx":len(data), "tx":sent})
    return events


def fetch(binary, directory, owner, addresses=None):
    data = {"owner":owner, "operation":secrets.token_hex(32)}
    if addresses:
        data.update(addresses)
        data["transactions"] = [secrets.token_hex(8) for _ in range(4)]
    result = subprocess.run([binary, "retrieve"], cwd=directory, input=json.dumps(data),
                            text=True, stdout=subprocess.PIPE, check=True, timeout=15)
    return json.loads(result.stdout)


def trial(binary, tree, order):
    files, owners = fixture()
    client = tree / "client"
    client.mkdir()
    with ExitStack() as stack:
        processes, seeds, mapping = {}, {}, {}
        for name, file in files.items():
            proc, ready = start_seed(stack, binary, tree / name, file)
            processes[name], seeds[name] = proc, ready
            mapping[bytes.fromhex(file["magnet"][-64:])[:20]] = ready["port"]
        if len(mapping) != 3:
            raise ValueError("expected three distinct topics")
        scope = set(mapping.values())
        endpoints = []
        while len(endpoints) < 2:
            udp = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            udp.bind((LOOP, 0))
            udp.settimeout(8)
            if udp.getsockname()[1] not in scope:
                scope.add(udp.getsockname()[1])
                endpoints.append(udp)
        ports = [udp.getsockname()[1] for udp in endpoints]
        # The client receives an unordered permission set and a bootstrap, no topic -> TCP map.
        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(respond, endpoints[0], ports[1], mapping),
                    workers.submit(respond, endpoints[1], None, mapping)]
            live = [fetch(binary, client, owners[name], {"scope":sorted(scope),
                                                        "bootstrap":ports[0]}) for name in order]
            events = [job.result(timeout=10) for job in jobs]
        for name, proc in processes.items():
            if proc.wait(timeout=5) != 0:
                raise RuntimeError("native seed failed")
            seeds[name]["usage"] = json.loads(proc.stdout.read())
    # No live seeds or DHT responders during these two fresh client processes.
    for name in files:
        shutil.rmtree(tree / name)
    offline = [fetch(binary, client, owners[name]) for name in order]
    return dict(order=order, seeds=seeds, udp=ports, events=events, live=live, offline=offline)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new JSON record")
    parser.add_argument("--cached-target", type=Path, help="optional retained release library")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new output file")
    with tempfile.TemporaryDirectory(prefix="cell-dht-") as tmp:
        tree = Path(tmp)
        binary, libs = build(tree, args.cached_target)
        meta = {"base":MAIN, "lock":digest(ROOT / LOCK), "libraries":libs,
                "rustc":subprocess.check_output(["rustc", "--version"], text=True).strip(),
                "binary":digest(binary),
                "probe":{p:digest(HERE / p) for p in ("fixture.py","run.py","retrieve.rs")},
                "native":{p:digest(ROOT / CRATE / "src/cell" / p) for p in SOURCES}}
        rows = []
        for i, order in enumerate(["ab","ba"] * 3):
            with tempfile.TemporaryDirectory(dir=tree) as directory:
                rows.append(trial(binary, Path(directory), order))
            print(f"round {i+1} {order}", flush=True)
        if digest(binary) != meta["binary"]:
            raise ValueError("binary changed")
        with args.out.open("x", encoding="utf-8") as output:
            json.dump(dict(meta=meta, trials=rows), output, separators=(",",":"))
            print(file=output)


if __name__ == "__main__":
    main()
