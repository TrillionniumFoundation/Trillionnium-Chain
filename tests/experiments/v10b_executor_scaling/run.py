"""Build only the external caller, given one successful Cargo release artifact stream."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

from verify import HERE, check, sha, verify_folder, verify_trial, LIBS, PIN, REV

SOURCE = "trillionnium/crates/trnm-mvcc-fee/src/"
FLAGS = ["--edition=2021","-C","opt-level=3","-C","codegen-units=1","-C","overflow-checks=yes",
         "-C","debug-assertions=yes","-C","debuginfo=0"]


def helpers(root):
    check(sha(HERE/"pins.json")==PIN, "input manifest")
    pin = json.loads((HERE/"pins.json").read_bytes())
    check(pin["revision"]==REV and all(sha(root/p)==v for p,v in pin["inputs"].items()),
          "selected candidate source files")
    base = root/SOURCE
    primary = (base/"repeated_sender_tests.rs").read_text()
    more = (base/"pon_executor/account_conflict_tests.rs").read_text()
    # Use only the original development fixture and ordinary transfer helpers.
    return (primary[primary.index("fn fixture("):primary.index("pub(super) fn full_speculation_reference")]
            +more[more.index("fn account("):more.index("fn fixture(")]
            +more[more.index("fn signed("):more.index("fn compare(")]).encode()


def select(stream, root):
    records = []
    for line in stream.read_bytes().splitlines():
        if line.strip():
            records.append(json.loads(line))
    check(records and records[-1].get("reason")=="build-finished"
          and records[-1].get("success") is True,"successful Cargo build required")
    files = {name:{} for name in [*LIBS,"rustix"]}
    for rec in records:
        if rec.get("reason") != "compiler-artifact":
            continue
        name = rec["target"]["name"]
        if name not in files or rec["profile"]["test"]:
            continue
        if name=="rustix" and "time" not in rec["features"]:
            continue
        for raw in rec["filenames"]:
            path = Path(raw)
            if path.suffix==".rlib" and path.is_file():
                files[name][path.resolve()] = rec
    m06 = "trnm_mvcc_fee"
    check(len(files[m06])==1, "exactly one M06 release artifact")
    lib, info = next(iter(files[m06].items()))
    profile = info["profile"]
    check(profile["opt_level"]=="3" and info["features"]==["default"],"M06 release default")
    check(Path(info["manifest_path"]).resolve()==(root/SOURCE).parent/"Cargo.toml",
          "Cargo artifact belongs to supplied source root")
    deps = lib.parent if lib.parent.name=="deps" else lib.parent/"deps"
    check(deps.parent.name=="release", "release directory")
    selected = {}
    for name, choices in files.items():
        keep = [p for p in choices if p.parent in (deps,deps.parent)]
        unique = {sha(p):p for p in keep}
        if name=="rustix" and len(unique)!=1:
            continue
        check(len(unique)==1, "one Cargo-selected library required for "+name)
        selected[name] = next(iter(unique.values()))
    return selected, deps, profile


def execute(args):
    check(sys.platform=="linux","Linux only")
    root, out = args.root.resolve(),args.out.resolve()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"], cwd=root, check=True)
    code = helpers(root)
    rustc = os.environ.get("RUSTC","rustc")
    version = subprocess.check_output([rustc,"--version"],cwd=root,text=True).strip()
    check(version.startswith("rustc 1.95.0 "), "pinned Rust compiler")
    selected, deps, profile = select(args.cargo_json,root)
    libs = {name:sha(path) for name,path in selected.items()}
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="m06-scale-") as trial:
        work = Path(trial)
        (work/"helpers.rs").write_bytes(code)
        (work/"observer.rs").write_bytes((HERE/"observer.rs").read_bytes())
        exe = work/"observe"
        cmd = [rustc,*FLAGS,"-L","dependency="+str(deps)]
        if "rustix" in selected:
            cmd += ["--cfg","with_clock"]
        for name, path in selected.items():
            cmd += ["--extern", f"{name}={path}"]
        subprocess.run([*cmd,"observer.rs","-o",exe],cwd=work,check=True)
        meta = dict(revision=REV,rustc=version,flags=FLAGS,profile=profile,linked=libs,
                    binary=sha(exe),helpers=sha(work/"helpers.rs"),cargo_json=sha(args.cargo_json),
                    scripts={k:sha(HERE/k) for k in ("run.py","pins.json","observer.rs","verify.py")},
                    runs=[])
        for process in range(5):
            check(sha(exe)==meta["binary"],"caller changed")
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            clock = time.perf_counter_ns()
            result = subprocess.run([exe,str(process)],cwd=work,stdin=subprocess.DEVNULL,
                                    capture_output=True,timeout=480)
            elapsed = time.perf_counter_ns()-clock
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = round(1e9*(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime))
            if result.stderr:
                sys.stderr.buffer.write(result.stderr)
            check(result.returncode==0 and not result.stderr,"native execution failed")
            dest = out/f"run-{process}.jsonl"
            dest.write_bytes(result.stdout)
            record = dict(process=process,stdout=sha(dest),wall_ns=elapsed,process_cpu_ns=cpu,
                          exit=0,stderr_bytes=0)
            verify_trial(result.stdout,record,"rustix" in selected)
            meta["runs"].append(record)
            print("complete",process,round(elapsed/1e9,3),flush=True)
        check(code==helpers(root) and sha(exe)==meta["binary"] and
              libs=={name:sha(path) for name,path in selected.items()}, "inputs changed")
        (out/"receipt.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
        print(json.dumps(verify_folder(out),indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,required=True)
    cli.add_argument("--cargo-json",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    execute(cli.parse_args())
