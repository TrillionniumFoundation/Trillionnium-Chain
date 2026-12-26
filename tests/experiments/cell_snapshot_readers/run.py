"""Pinned native retrieval, durable retention, snapshot selection and concurrent readers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile

from materials import BASE, material

HERE = Path(__file__).resolve().parent
SPEC = spec_from_file_location("native_peers", BASE / "run.py")
peers = module_from_spec(SPEC)
SPEC.loader.exec_module(peers)
digest = peers.digest
LOOP = "127.0.0.1"
SOURCE = ("pq/content.rs", "version_retention/owner.rs", "version_retention/inventory.rs",
          "residency.rs", "residency/release_selection.rs", "release_snapshot.rs",
          "residency/tensor.rs", "tensor.rs", *peers.SOURCES)


def build(tree, retained):
    peer, libs = peers.build(tree, retained)
    if retained:
        deps = retained.resolve() / "release/deps"
        paths = {"trnm_data_availability":retained.resolve() / "tmp/libm09_0.rlib"}
        for name in ("serde_json","hex","zeroize","trnm_crypto_primitives","trnm_protocol"):
            (paths[name],) = deps.glob(f"lib{name}-*.rlib")
        for name, version in [("sha2","0.10.9"),("getrandom","0.2.17")]:
            (paths[name],) = [p for p in deps.glob(f"lib{name}-*.rlib")
                              if f"{name}-{version}/" in (deps / (p.stem[3:] + ".d")).read_text()]
        hashes = {name:digest(path) for name,path in paths.items()}
        if any(hashes[name] != v for name,v in libs.items()):
            raise ValueError("different native peers and clients")
        cmd = ["rustc","--edition","2021","-C","codegen-units=1","-C","opt-level=1",
               "-L",f"dependency={deps}"]
        for name, path in paths.items():
            cmd.extend(["--extern", f"{name}={path}"])
        binary = tree / "snapshot"
        subprocess.run(cmd + [str(HERE / "snapshot.rs"), "-o", str(binary)], check=True)
        if hashes != {name:digest(path) for name,path in paths.items()}:
            raise ValueError("native dependency changed during build")
        return peer,binary,hashes
    example = tree / peers.CRATE / "examples/snapshot_readers"
    example.mkdir()
    shutil.copyfile(HERE / "snapshot.rs",example / "main.rs")
    shutil.copyfile(HERE / "readers.rs",example / "readers.rs")
    subprocess.run(["cargo","build","--release","--locked","--offline","-j","1",
                    "--target-dir",str(tree / "target"),"-p","trnm-data-availability",
                    "--example","snapshot_readers"],cwd=tree / "trillionnium",check=True)
    return peer,tree / "target/release/examples/snapshot_readers",None


def respond(udp, next_port, mapping):
    prefix = b"d1:ad2:id20:" + bytes([99])*20 + b"9:info_hash20:"
    events = []
    for _ in range(len(mapping)):
        data, sender = udp.recvfrom(1200)
        topic = data[len(prefix):len(prefix)+20]
        tx = data[-15:-7]
        if sender[0] != LOOP or data != prefix + topic + b"e1:q9:get_peers2:roi1e1:t8:" + tx + b"1:y1:qe":
            raise ValueError("unexpected loopback datagram")
        port = mapping[topic]
        reply = b"d1:rd2:id20:" + bytes([31 if next_port else 32])*20
        if next_port:
            reply += b"5:nodes26:" + bytes([32])*20 + peers.compact(next_port)
            reply += b"5:token1:t6:valuesl"
        else:
            reply += b"5:nodes0:5:token1:t6:valuesl6:" + peers.compact(port)
        reply += b"ee1:t8:" + tx + b"1:y1:re"
        sent = udp.sendto(reply,sender)
        if sent != len(reply):
            raise OSError("partial UDP response")
        events.append([topic.hex(),next_port or port,len(data),sent])
    return events


def trial(peer,binary,directory,order):
    files, owners = zip(*(material(name) for name in order))
    for name in ("owner","receiver","restored","survivor"):
        (directory / name).mkdir(mode=0o700)

    def stage(action, **options):
        proc = subprocess.run([binary,action],cwd=directory,input=json.dumps(dict(owners=owners,**options)),
                              text=True,stdout=subprocess.PIPE,check=True,timeout=35)
        return json.loads(proc.stdout)

    issued = stage("issue")
    seeds, jobs, mapping = {}, {}, {}
    with ExitStack() as stack:
        for file in [*files[0].values(),files[1]["model"],files[1]["env"]]:
            topic = bytes.fromhex(file["magnet"][-64:])[:20]
            proc, ready = peers.start_seed(stack,peer,directory/topic.hex(),file)
            seeds[topic.hex()] = ready
            jobs[topic.hex()] = proc
            mapping[topic] = ready["port"]
        endpoints = []
        scope = set(mapping.values())
        if len(scope) != 5:
            raise ValueError("five independent topics and TCP endpoints required")
        while len(endpoints) < 2:
            udp = stack.enter_context(socket.socket(socket.AF_INET,socket.SOCK_DGRAM))
            udp.bind((LOOP,0))
            udp.settimeout(10)
            if udp.getsockname()[1] not in scope:
                endpoints.append(udp)
                scope.add(udp.getsockname()[1])
        ports = [e.getsockname()[1] for e in endpoints]
        with ThreadPoolExecutor(max_workers=2) as workers:
            pending = [workers.submit(respond,endpoints[0],ports[1],mapping),
                       workers.submit(respond,endpoints[1],None,mapping)]
            incoming = [stage("transfer",index=i,scope=sorted(scope),bootstrap=ports[0],
                              operations=[secrets.token_hex(32) for _ in range(2)],
                              transactions=[secrets.token_hex(8) for _ in range(6)]) for i in range(2)]
            events = [future.result(timeout=12) for future in pending]
        for topic, proc in jobs.items():
            if proc.wait(timeout=5):
                raise RuntimeError("native seed failed")
            seeds[topic]["usage"] = json.loads(proc.stdout.read())
    for topic in seeds:
        shutil.rmtree(directory/topic)
    retained = stage("retain")
    shutil.rmtree(directory/"receiver")
    reopened = stage("reopen")
    return dict(order=order,issued=issued,seeds=seeds,udp=ports,events=events,transfers=incoming,
                retained=retained,reopened=reopened)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target",type=Path)
    parser.add_argument("--out",type=Path,required=True,help="new directory")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="snapshot-") as tmp:
        tree = Path(tmp)
        peer,binary,libraries = build(tree,args.cached_target)
        meta = {"source":peers.MAIN,"lock":digest(peers.ROOT / peers.LOCK),"libraries":libraries,
                "probe":{f:digest(HERE / f) for f in ("run.py","materials.py","snapshot.rs","readers.rs")},
                "previous":{f:digest(BASE / f) for f in ("run.py","fixture.py","retrieve.rs")},
                "native":{f:digest(peers.ROOT / peers.CRATE / "src/cell" / f) for f in SOURCE},
                "rustc":subprocess.check_output(["rustc","--version"],text=True).strip(),
                "peer":digest(peer),"snapshot":digest(binary),"records":{}}
        for i, order in enumerate(["ab","ba"]*3):
            with tempfile.TemporaryDirectory(dir=tree) as directory:
                row = trial(peer,binary,Path(directory),order)
            out = args.out / f"pair-{1+i//2}.jsonl"
            with out.open("a",encoding="utf-8") as stream:
                print(json.dumps(row,separators=(",",":")),file=stream)
            meta["records"][out.name] = digest(out)
            print(f"round {i+1} {order}",flush=True)
        if digest(peer) != meta["peer"] or digest(binary) != meta["snapshot"]:
            raise ValueError("probe changed")
        with (args.out/"metadata.json").open("x",encoding="utf-8") as stream:
            print(json.dumps(meta,indent=2,sort_keys=True),file=stream)


if __name__ == "__main__":
    main()
