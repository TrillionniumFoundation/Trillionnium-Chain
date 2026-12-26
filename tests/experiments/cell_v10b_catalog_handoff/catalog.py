"""Compile and observe the ordinary native TCA3 + CRP1 handoff on a fresh development chain."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
JOINT = Path(os.environ.get("CELL_JOINT", HERE.parent/"cell_v10b_joint_handoff"))
sys.path.insert(0, str(JOINT))
import joint
from joint import sha, short, require, ARTIFACTS, collect
from fixture import cases, arguments, num, g, coded


def support(root):
    require(sha((JOINT/"joint.py").read_bytes()) ==
            "2fd2b8c9e2a927dbeaf7971bfac5c5755a773eca163209baea0e7c9d5aa310f3", "previous helpers")
    v = joint.support(root)
    text = v["accounts.rs"].decode().replace("joint-six-paid-v1", "native-two-catalog-v1")
    v["accounts.rs"] = text.encode()
    del v["joint.rs"]
    v["catalog.rs"] = (HERE/"catalog.rs").read_bytes()
    return v


def provenance(root):
    meta = joint.provenance(root)
    for crate, files in (("trnm-pon-node/src/store/storage_service",
                          ("version.rs", "shard/plan.rs")),
                         ("trnm-data-availability/src/cell",
                          ("version_retention.rs", "version_retention/catalog.rs", "version_retention/owner.rs",
                           "version_retention/inventory.rs", "version_retention/codec.rs",
                           "erasure/retained_plan.rs", "erasure/retained_plan/file.rs"))):
        for relative in files:
            n = "trillionnium/crates/"+crate+"/"+relative
            data = (root/n).read_bytes()
            require(subprocess.check_output(["git", "show", "HEAD:"+n], cwd=root,
                                            env=dict(os.environ, GIT_NO_LAZY_FETCH="1")) == data, n)
            meta["owner_sources"][n] = sha(data)
    return meta


def build(a, work):
    root = a.candidate.resolve()
    deps = a.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    meta = provenance(root)
    rustc = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(rustc.startswith("rustc 1.95.0 "), "toolchain")
    libs = {n: deps/f"lib{n}-{v}.rlib" for n, v in ARTIFACTS.items()}
    if a.cargo:
        libs = collect(a.cargo, deps)
    work.mkdir(mode=0o700)
    files = support(root)
    for k,v in files.items():
        (work/k).write_bytes(v)
    meta["helpers"] = {k:sha(v) for k,v in files.items()}
    cmd = ["rustc", "--edition=2021", "-Copt-level=1", "-Ccodegen-units=1", "-Cdebuginfo=0",
           "-Cstrip=debuginfo", "-Coverflow-checks=yes", "catalog.rs",
           "-L", f"dependency={deps}", "-o", "observe"]
    for name, path in sorted(libs.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    meta.update(rustc=rustc, deps={path.name: sha(path.read_bytes()) for path in libs.values()},
                files={n: sha((HERE/n).read_bytes()) for n in ("catalog.rs", "catalog.py")},
                binary=sha((work/"observe").read_bytes()), trials={}, smoke=a.smoke)
    return meta



def fixture(root):
    table = cases()
    jobs = sorted(set(job for x in table.values() for job in x["jobs"]))
    p = arguments(table)
    versions = sorted(bytes.fromhex(x["pins"]["version"]) for x in table.values())
    receipt = {}
    for generation, start, end in ((7, 20, 100), (8, 98, 110)):
        raw = b"".join(x+num(start, 8)+num(end, 8) for x in versions)
        receipt[str(generation)] = g(b"RetainedVersions/v1", num(4, 8), num(2, 2), raw).hex()
    data = dict(parent=p["parent"], child=p["child"], proof=p["proof"], windows=receipt,
                codes=[coded(job) for job in jobs])
    (root/"roster.json").write_text(short(data))
    for kind in ("parent", "packed"):
        (root/kind).write_bytes(table[kind]["tcv2"])
    (root/"seeds").mkdir()
    for j, (_, _, raw) in enumerate(jobs):
        (root/"seeds"/str(j)).write_bytes(raw)


STAGES = ("fund", "store", "old", "handoff", "resume", "both", "switch",
          "active", "retire", "pay", "final", "reopen")


def run(a):
    work, out = a.work.resolve(), a.out.resolve()
    out.mkdir(mode=0o700)
    meta = build(a, work)
    with tempfile.TemporaryDirectory(dir=a.temp) as home:
        root = Path(home)
        fixture(root)
        for step in (("fund", "store", "pilot") if a.smoke else STAGES):
            if step in ("old", "pilot"):
                shutil.rmtree(root/"seeds")
            if (root/"scratch").exists():
                shutil.rmtree(root/"scratch")
            (root/"scratch").mkdir()
            result = subprocess.run([work/"observe", step], check=True, cwd=root,
                                    stdout=subprocess.PIPE, timeout=270)
            sample = json.loads(result.stdout)
            print(step, sum(f.stat().st_size for f in root.rglob("*") if f.is_file()),
                  sample["end"], flush=True)
            data = base64.b64encode(zlib.compress(short(sample).encode(), 9))+b"\n"
            name = step+".txt"
            meta["trials"][name] = sha(data)
            (out/name).write_bytes(data)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "out", "candidate", "deps"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--cargo", type=Path)
    parser.add_argument("--temp", type=Path, default=Path("/tmp"))
    parser.add_argument("--smoke", action="store_true")
    run(parser.parse_args())
