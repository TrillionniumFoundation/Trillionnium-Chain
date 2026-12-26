"""Collect a single complete-workspace test build, preserving earlier sparse-check refusal."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import textwrap
import zlib

REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
FLOW = ".github/workflows/pon-original-workspace-large-state-cpu.yml"
DIGEST = "14b8b62e87d45c5258bd243ac1a484a6d9f549bff17994228c50faedf810b6f7"
BLOCKS = {
    "build": "Build the original complete workspace in the unchanged test profile",
    "native-a": "Execute both original test-profile CPU selectors and reactor-exit controls",
    "semantic-b": "Execute selected arithmetic canonical and reorg semantic controls",
    "scale-a": "Observe fixed touched owners across actual account and history growth",
    "elf-a": "Recheck the same test ELF after success or failure",
    "m06-a": "Recheck the same M06 test ELF after success or failure"}
ENV = ("CI","CARGO_BUILD_JOBS","CARGO_INCREMENTAL","RUST_TEST_THREADS",
       "TRNM_PQ_OPENSSL_VERSION","TRNM_PQ_OPENSSL_SHA256","OPENSSL_STATIC")
SCALE = "growth-scale"
SEM = "semantic-controls"
COUNTERS = ("build-input-check","build","build-artifact-check","binary-before","test-step",
            SEM+"/registry-check",SEM+"/semantic-step","binary-after","m06-binary-after")
HISTORY = "evidence/workspace-semantic-registry-20261106/node-registry.log.gz"


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def steps(source):
    data = (source / FLOW).read_bytes()
    need(sha(data) == DIGEST, "workflow")
    script = {}
    for key, name in BLOCKS.items():
        section = data.decode().split("    - name: "+name+"\n",1)[1].split("\n    - name:",1)[0]
        body = section.split("      run: |",1)[1].split("\n",1)[1].split("\n      id: ",1)[0]
        script[key] = textwrap.dedent(body)
    return script


def seal(p):
    data = p.read_bytes()
    need(not any(s in data for s in [b"/home/", b"/tmp/", b"-----BEGIN", b"/Users",
                                     b"/workspace/", b"Bearer"+b" ", b"github"+b"_pat_"]), "path")
    return dict(size=len(data), sha256=sha(data),
                data=base64.b64encode(zlib.compress(data,9)).decode())


def read(p):
    return json.loads(p.read_bytes())


def usage(directory, stem):
    text = (directory/(stem+".resources.txt")).read_text()
    rss = text.split("Maximum resident set size (kbytes): ")[1].splitlines()[0]
    wall = text.split("(h:mm:ss or m:ss): ")[1].splitlines()[0]
    return {"peak_kib":int(rss),"elapsed":wall}


def run(d,stem,name,codes,crate="node",group=None):
    return dict(test=name, crate=crate, group=group, codes=[int(i) for i in codes],
                gate=read(d/(stem+".execution.json")), usage=usage(d,stem), log=seal(d/(stem+".log")))


def table(directory, semantic=False):
    rows = []
    for i, line in enumerate((directory/"test-exits.tsv").read_text().splitlines()[1:],1):
        tokens = line.split("\t")
        name, *codes = tokens[-4:]
        stem = name.split("::")[-1]
        if semantic:
            crate, group = tokens[:2]
            rows.append(run(directory,f"{i:02d}-{crate}-{stem}",name,codes,crate,group))
        else:
            rows.append(run(directory,stem,name,codes))
    return rows


def collect(root,t):
    def git(*args):
        return subprocess.check_output(["git",*args],text=True,cwd=root).strip()
    need(git("rev-parse","HEAD") == REV and not git("status","--porcelain"), "source")
    steps_sha = {}
    for key, body in steps(root).items():
        need((t/(key+".sh")).read_text() == body, key)
        steps_sha[key] = sha(body.encode())
    need(digest(t/"semantic-a.sh") == steps_sha["semantic-b"], "same retry script")
    c = t/SEM
    earlier = t/(SEM+"-sparse")
    err = (earlier/"registry-check.stderr").read_text()
    need("FileNotFoundError" in err and HISTORY in err and not (earlier/"selected-tests.tsv").exists(),
         "initial no selection")
    refusal = {"missing":HISTORY,"registry":int((earlier/"registry-check.exit").read_text()),
               "semantic":int((earlier/"semantic-step.exit").read_text()),
               "restored_blob":git("rev-parse","HEAD:"+HISTORY)}
    need(git("hash-object","--no-filters",HISTORY) == refusal["restored_blob"],"registry source")
    binaries = {}
    for crate,tag in [("node","binary"),("m06","m06-binary")]:
        b = read(t/(tag+".json"))
        art = b["artifact"]
        exe = Path(art["executable"])
        need(digest(exe) == b["sha256"],"ELF")
        checks = [t/(tag+".sha256"),c/(crate+"-binary-before.sha256"),t/(tag+"-after.sha256")]
        need(all(p.read_text().split()[0] == b["sha256"] for p in checks), "identity")
        binaries[crate] = dict(features=art["features"],profile=art["profile"],sha256=b["sha256"])
    dependency = read(t/"m06-binary.json")["dependency_artifact"]["profile"]
    build = read(t/"build-command.json")
    allowed = set(ENV)|{"CARGO_HOME","CARGO_TARGET_DIR","OPENSSL_CONF","TRNM_PQ_OPENSSL",
                         "OPENSSL_DIR","OPENSSL_MODULES"}
    need(not any(v for k,v in build["environment"].items() if k not in allowed), "overrides")
    bench = dict(argv=build["argv"],environment={k:build["environment"][k] for k in ENV},
                 artifacts=digest(t/"build.jsonl"), usage=usage(t,"build"),
                 compiler=(t/"rustc.txt").read_text().splitlines()[0], binaries=binaries,
                 m06_dependency=dependency, gate=read(t/"build-artifact-check.json"))
    registries = {k:seal(c/(k+"-registry.log")) for k in binaries}
    for k in binaries:
        need(digest(earlier/(k+"-registry.log")) == registries[k]["sha256"],"retry registry")
    exits = {name:int((t/(name+".exit")).read_text()) for name in COUNTERS}
    rosters = {k:(c/(k+"-exits.tsv")).read_text().splitlines()[1:] for k in ["elf-before","registry"]}
    codes = dict(line.split("=") for line in (t/"growth-scale.exits.txt").read_text().splitlines())
    name = read(t/"growth-scale.execution.json")["test"]
    scale = run(t,SCALE,name,codes.values())
    scale["checks"] = list(codes)
    controls = (t/"growth-scale.reader-controls.log").read_text()
    need(re.search(r"Ran 48 tests in .+s\s+OK\s*$", controls), "reader suite")
    scale["reader_tests"] = 48
    series = {f.name:seal(f) for f in sorted((t/SCALE).glob("*.jsonl"))}
    need(not git("status","--porcelain"),"clean end")
    return {"workspace.json":dict(commit=REV, workflow=DIGEST, steps=steps_sha, build=bench,
                    early_refusal=refusal, exits=exits, cpu=table(t), hosted=False, production=False),
            "semantics.json":dict(selection=read(c/"registry-check.json"),registries=registries,
                     prechecks=rosters,tests=table(c,True)),
            "scale.json":dict(observation=read(t/"growth-scale.readback.json"),series=series,run=scale)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("receipts",type=Path)
    p.add_argument("output",type=Path)
    args = p.parse_args()
    for name, rows in collect(args.source.resolve(),args.receipts).items():
        with (args.output/name).open("x") as f:
            print(json.dumps(rows,sort_keys=True,separators=(",",":")),file=f)
