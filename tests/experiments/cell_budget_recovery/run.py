"""Interruption and recovery across the native Cell version and budget owners."""
import argparse
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile

from journal import snapshot
from build import HERE, AREA, ROOT, PINS, library, link, observe, pins, probe, require, sha, stage

BACKENDS = ("authenticated", "growth")
MARKS = (["preflight"] + ["open", "reserve"] * 4 + ["catalog"] +
         ["intent"] * 4 + ["copy", "member_receipt"] * 3 + ["catalog_ack"] +
         ["member_confirm"] * 3 + ["outer_receipt"])


def run_case(plain, observer, backend, cut, instrumented_control=False):
    require(backend in BACKENDS and 0 <= cut <= len(MARKS), "case")
    with tempfile.TemporaryDirectory(prefix="version-budget-") as tmp:
        root = Path(tmp)
        owner = root / "state"
        owner.mkdir()

        def step(bin_path, action, index=0, interrupted=False):
            p = subprocess.run([bin_path, action, backend, str(index)], cwd=owner,
                               capture_output=True, text=True, timeout=120)
            require(p.returncode == (91 if interrupted else 0),
                    (backend, cut, action, p.returncode, p.stderr[-1250:]))
            events = [s for s in p.stderr.splitlines() if s.startswith("observed ")]
            count = (index if interrupted else len(MARKS)) if bin_path == observer else 0
            require(events == [f"observed {i+1} {k}" for i,k in enumerate(MARKS[:count])],
                    ("wrong checkpoint", backend, cut, action, events))
            if interrupted:
                require(p.stdout == "", "early receipt")
                return dict(index=index, stage=MARKS[index-1], exit=p.returncode)
            return json.loads(p.stdout)

        setup = step(plain,"prepare")
        pinned = {p: sha((owner / p).read_bytes()) for p in ["tasks.json","prefix","plan","contract"]}
        result = dict(backend=backend, cut=cut, setup=setup)
        if cut == 0:
            result["direct"] = step(observer if instrumented_control else plain,"attempt")
        else:
            result["exit"] = step(observer,"attempt",cut,True)
        # Once a complete copy is possible, remove the publisher before any
        # retry. Missing or partial objects require explicit new sponsorship.
        result["persisted"] = snapshot(owner)
        source = owner / "source"
        if cut == 0 or cut >= 19:
            shutil.rmtree(source)
        elif cut >= 11:
            source.rename(root / "detached")
        result["retry"] = step(plain,"retry")
        if "error" in result["retry"]["outcome"]:
            require((root/"detached").exists(), ("unexpected failure", result))
            (root / "detached").rename(source)
            result["restored_retry"] = step(plain,"retry")
            require("error" in result["restored_retry"]["outcome"], "ordinary retry reissued copy")
            require(result["restored_retry"]["before"] == result["restored_retry"]["after"]
                    == result["retry"]["after"], "repeat changed accounts or target")
            result["repair"] = step(plain,"repair")
        if source.exists():
            shutil.rmtree(source)
        result["offline"] = step(plain,"offline")
        result["final"] = snapshot(owner)
        require(pinned == {p: sha((owner / p).read_bytes()) for p in pinned}, "changed metadata")
        return result


def provenance():
    pins()
    return {"inputs":{str(k):v for k,v in PINS.items()},
            "instrumented":sha(observe()), "probe":sha(probe()),
            "scripts":{n:sha((HERE/n).read_bytes()) for n in ["build.py","run.py","checkpoint.rs","driver.rs","journal.py","verify.py"]}}


def measure(work, binaries, meta, out):
    from verify import validate
    out.mkdir()
    plain, observer = binaries
    require(plain != observer and sha(plain.read_bytes()) != sha(observer.read_bytes()), "build pair")
    data = dict(files={}, provenance=provenance(), metadata=meta, schema=1, production=False,
                binaries={p.name:sha(p.read_bytes()) for p in binaries})
    for backend in BACKENDS:
        for cut in range(26):
            row = run_case(plain, observer, backend, cut)
            validate(row,backend,cut)
            if cut == 0:
                require(row == run_case(plain,observer,backend,0,True), "control diverged")
            path = out / f"{backend}-{cut//5}.jsonl"
            with path.open("a") as f:
                f.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            data["files"][path.name]=sha(path.read_bytes())
            print(backend,cut,flush=True)
    require(data["provenance"]==provenance(), "changed inputs")
    require(data["binaries"]=={p.name:sha(p.read_bytes()) for p in binaries}, "binary changed")
    (out/"metadata.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")


def compile_one(work, observed, offline):
    libs = library(work, observed, offline)
    name = "instrumented" if observed else "control"
    binary = link(work, libs, probe(), name)
    return binary, {n:{k:v for k,v in lib.items() if k!="path"} for n,lib in libs.items()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args=p.parse_args()
    require(not args.out.exists(), "use a fresh output directory")
    with tempfile.TemporaryDirectory(prefix="version-budget-build-") as scratch:
        work = Path(scratch) / "checkout"
        stage(work)
        observed, a = compile_one(work,True,args.offline)
        plain, b = compile_one(work,False,args.offline)
        require((work/AREA/"version.rs").read_bytes() == (ROOT/AREA/"version.rs").read_bytes(),
                "control source")
        meta={"rustc":subprocess.check_output([os.environ.get("RUSTC","rustc"),"-V"],text=True).strip(),
              "instrumented":a,"control":b}
        measure(work,(plain, observed),meta,args.out)


if __name__=="__main__":
    main()
