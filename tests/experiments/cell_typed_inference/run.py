"""Closed loopback inference with two matched local update workloads."""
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

from model import BASE, release, compact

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
        binary = tree / "inference"
        subprocess.run(cmd + [str(HERE / "inference.rs"), "-o", str(binary)], check=True)
        if hashes != {name:digest(path) for name,path in paths.items()}:
            raise ValueError("native dependency changed during build")
        return peer,binary,hashes
    example = tree / peers.CRATE / "examples/cell_inference"
    example.mkdir()
    shutil.copyfile(HERE / "inference.rs",example / "main.rs")
    shutil.copyfile(HERE / "forward.rs",example / "forward.rs")
    subprocess.run(["cargo","build","--release","--locked","--offline","-j","1",
                    "--target-dir",str(tree / "target"),"-p","trnm-data-availability",
                    "--example","cell_inference"],cwd=tree / "trillionnium",check=True)
    return peer,tree / "target/release/examples/cell_inference",None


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


def stage(binary,directory,action,owners,**options):
    message = compact(dict(owners=owners,**options))
    proc = subprocess.run([binary,action],cwd=directory,input=message,stdout=subprocess.PIPE,
                          check=True,timeout=40)
    return json.loads(proc.stdout)


def receive(peer,binary,directory,files,spec,mode):
    seeds, jobs, mapping = {}, {}, {}
    with ExitStack() as stack:
        for file in files:
            topic = bytes.fromhex(file["magnet"][-64:])[:20]
            proc, ready = peers.start_seed(stack,peer,directory/topic.hex(),file)
            seeds[topic.hex()] = ready
            jobs[topic.hex()] = proc
            mapping[topic] = ready["port"]
        scope = set(mapping.values())
        if len(scope)!=len(files):
            raise ValueError("distinct TCP endpoints and topics")
        udp=[]
        while len(udp)<2:
            endpoint=stack.enter_context(socket.socket(socket.AF_INET,socket.SOCK_DGRAM))
            endpoint.bind((LOOP,0))
            endpoint.settimeout(10)
            port=endpoint.getsockname()[1]
            if port not in scope:
                udp.append(endpoint)
                scope.add(port)
        ports=[u.getsockname()[1] for u in udp]
        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs_dht=[workers.submit(respond,udp[0],ports[1],mapping),
                      workers.submit(respond,udp[1],None,mapping)]
            result=stage(binary,directory,"transfer",[spec],cold=mode=="cold",
                         scope=sorted(scope),bootstrap=ports[0],
                         operations=[secrets.token_hex(32) for _ in range(3)],
                         transactions=[secrets.token_hex(8) for _ in range(10)])
            events=[future.result(timeout=10) for future in jobs_dht]
        for topic,proc in jobs.items():
            if proc.wait(timeout=5)!=0:
                raise RuntimeError("native seed failed")
            seeds[topic]["usage"]=json.loads(proc.stdout.read())
    for topic in seeds:
        shutil.rmtree(directory/topic)
    return dict(mode=mode,udp=ports,seeds=seeds,events=events,report=result,
                owner_json_bytes=len(compact(spec)))


def trial(peer,binary,directory,arm,first):
    for name in ("owner","cold","receiver","restored"):
        (directory/name).mkdir(mode=0o700)
    initial, parent=release(2)
    issued=[stage(binary,directory,"issue",[parent])]
    origin=receive(peer,binary,directory,initial,parent,"origin")
    rate,generation={"normal":(2.0,3),"small":(0.125,4)}[arm]
    learning=stage(binary,directory,"train",[parent],rate=rate)
    weights=learning["training"]["update"]
    # Construct the actual successor from the emitted native gradient step.
    child, candidate=release(generation,weights,bytes.fromhex(parent["root"]))
    issued.append(stage(binary,directory,"issue",[candidate]))
    # Explicitly map only the changed head and environment for the warm transfer.
    order = ["cold","reuse"] if first=="cold" else ["reuse","cold"]
    paired=[receive(peer,binary,directory,child if mode=="cold" else [child[2],child[4]],
                    candidate,mode) for mode in order]
    cold=stage(binary,directory,"cold",[candidate])
    live=stage(binary,directory,"compare",[parent,candidate])
    retained=stage(binary,directory,"retain",[parent,candidate])
    shutil.rmtree(directory/"cold")
    shutil.rmtree(directory/"receiver")
    restored=stage(binary,directory,"reopen",[parent,candidate])
    return dict(arm=arm,issued=issued,origin=origin,training=learning,paired=paired,cold=cold,
                live=live,retention=retained,restored=restored)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target",type=Path)
    parser.add_argument("--out",type=Path,required=True,help="new directory")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-inference-") as tmp:
        tree=Path(tmp)
        peer,binary,libraries=build(tree,args.cached_target)
        meta={"source":peers.MAIN,"lock":digest(peers.ROOT/peers.LOCK),"libraries":libraries,
              "probe":{f:digest(HERE/f) for f in ("run.py","model.py","inference.rs","forward.rs")},
              "previous":{f:digest(BASE/f) for f in ("run.py","fixture.py","retrieve.rs")},
              "native":{f:digest(peers.ROOT/peers.CRATE/"src/cell"/f) for f in SOURCE},
              "rustc":subprocess.check_output(["rustc","--version"],text=True).strip(),
              "peer":digest(peer),"inference":digest(binary),"records":{}}
        for i in range(4):
            order=["normal","small"] if i%2==0 else ["small","normal"]
            out=args.out/f"pair-{i+1}.jsonl"
            with out.open("x",encoding="utf-8") as f:
                for arm in order:
                    first="cold" if (i<2)==(arm=="normal") else "reuse"
                    with tempfile.TemporaryDirectory(dir=tree) as directory:
                        row=trial(peer,binary,Path(directory),arm,first)
                    print(compact(row).decode("ascii"),file=f,flush=True)
                    print(f"pair {i+1} {arm} {first} first",flush=True)
            meta["records"][out.name]=digest(out)
        if digest(peer)!=meta["peer"] or digest(binary)!=meta["inference"]:
            raise ValueError("probe changed")
        with (args.out/"metadata.json").open("x",encoding="utf-8") as f:
            print(json.dumps(meta,indent=2,sort_keys=True),file=f)


if __name__ == "__main__":
    main()
