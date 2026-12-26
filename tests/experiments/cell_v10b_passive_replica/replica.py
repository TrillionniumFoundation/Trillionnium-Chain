"""Destination-side public static-file receipt and separate cold owner observations."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
REV = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
DEPS = {"trnm_data_availability": "4d5d6dc2a5571777", "hex":"51762e6a7918e424", "serde_json":"dc4507fcf5b79aaf"}
ORDER = [("ingest","014"),("restore","014"),("ingest","5"),("restore","0145"),
         ("ingest","23"),("restore","0123"),("restore","012345")]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def compile_receiver(a, work):
    root = a.candidate.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh"], cwd=root, check=True)
    def command(*args):
        return subprocess.check_output(args, cwd=root, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    require(command("git","rev-parse","HEAD").decode().strip() == REV, "desktop revision")
    rust = command("rustc","--version").decode().strip()
    require(rust.startswith("rustc 1.95.0 "), "compiler")
    sources = {}
    for name in ("erasure.rs","erasure/provider.rs","erasure/retained_plan.rs","erasure/retained_plan/file.rs",
                 "erasure/custody.rs","version_content.rs","version_content_closure_v3.rs"):
        n = "trillionnium/crates/trnm-data-availability/src/cell/"+name
        data = (root/n).read_bytes()
        require(data == command("git","show","HEAD:"+n), "tracked receiver "+n)
        sources[name] = sha(data)
    src = (HERE/"receiver.rs").read_bytes()
    deps = a.deps.resolve()
    libs = {n:deps/f"lib{n}-{v}.rlib" for n,v in DEPS.items()}
    if a.cargo:
        libs = {}
        for line in a.cargo.read_text().splitlines():
            item = json.loads(line)
            if item["reason"] == "compiler-artifact" and item["target"]["name"] in DEPS:
                for f in map(Path, item["filenames"]):
                    if f.parent.resolve() == deps and f.suffix == ".rlib":
                        require(libs.setdefault(item["target"]["name"], f) == f, "unique dependency")
        require(set(libs) == set(DEPS), "all three receiver libraries")
    work.mkdir(mode=0o700)
    (work/"receiver.rs").write_bytes(src)
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
           "-Coverflow-checks=yes","-L",f"dependency={deps}","receiver.rs","-o","consumer"]
    for n, path in sorted(libs.items()):
        cmd += ["--extern", f"{n}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    return dict(receiver=REV, compiler=rust, sources=sources,
                library={f.name:sha(f.read_bytes()) for f in libs.values()},
                driver=sha(src), binary=sha((work/"consumer").read_bytes()))


def run(a):
    received, work = a.received.resolve(), a.work.resolve()
    proof = compile_receiver(a, work)
    anchor = (HERE/"owner.json").read_bytes()
    require((received/"owner.json").read_bytes() == anchor, "independent development roster")
    proof["owner"] = sha(anchor)
    inventory = json.loads(anchor)["inventory"]
    proof["files"] = {}
    proof["steps"] = []
    with tempfile.TemporaryDirectory(dir=a.temp) as directory:
        base = Path(directory)
        (base/"owner.json").write_bytes(anchor)

        def install(name):
            text = (received/(name+".txt")).read_bytes()
            packed = base64.b64decode(text, validate=True)
            raw = zlib.decompress(packed)
            row = [len(raw), sha(raw), len(packed), sha(packed), len(text), sha(text)]
            require(row == inventory[name] and name not in proof["files"], "single exact transfer "+name)
            proof["files"][name] = row
            (base/name).write_bytes(raw)

        for name in ("plan-7.crp1","parent","packed"):
            install(name)
        for action, digits in ORDER:
            if action == "ingest":
                for i in digits:
                    install("s"+i)
            require(not (base/"receiver.sqlite").exists(), "cold consumer")
            result = subprocess.run([work/"consumer", action, digits], check=True, cwd=base,
                                    stdout=subprocess.PIPE, timeout=120)
            observed = json.loads(result.stdout)
            if action == "ingest":
                for i in digits:
                    (base/("s"+i)).unlink()
            for file in base.glob("receiver.sqlite*"):
                file.unlink()
            proof["steps"].append([action,digits,observed])
            print(action, digits, observed["record"].get("codec"), flush=True)
    require(proof["files"] == inventory, "complete inventory")
    with a.out.open("x") as f:
        f.write(json.dumps(proof,sort_keys=True,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("candidate","deps","work","received","out"):
        p.add_argument("--"+field,type=Path,required=True)
    p.add_argument("--temp",type=Path,default=Path("/tmp"))
    p.add_argument("--cargo",type=Path)
    run(p.parse_args())
