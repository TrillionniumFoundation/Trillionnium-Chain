"""Measure the local native receipt group example with a fresh default Cargo test target."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from statistics import median
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
TREE = "30663bb31803fd1fe41c4e4a07c8b8626c3c54cd"  # 0dc71a7e:trillionnium
LOCK = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
TEST = "733aa817d0aa25a915576ab85acd50acc21166afbff526e54895c3ca0ec6b05c"
PROGRAM = BASE / "measure_native_confirmations.rs"
MODES = ("single", "body", "all")
VIEWS = ((64,False),(65,False),(128,False),(129,False),(129,True),(135,False))
ORDERS = [MODES[i:]+MODES[:i] for i in range(3)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def libraries(debug):
    # Cargo dependency fingerprints disambiguate multiple builds of e.g. serde_json.
    fingerprints = debug / ".fingerprint"
    candidates = []
    for file in fingerprints.glob("trnm-pon-node-*/lib-trnm_pon_node.json"):
        meta = json.loads(file.read_text())
        lib = debug / "deps" / ("libtrnm_pon_node-" + file.parent.name.split("-")[-1] + ".rlib")
        if json.loads(meta["features"]) == ["default"] and lib.is_file():
            candidates.append((lib, meta))
    require(len(candidates) == 1, "use a debug directory with one default-feature trnm-pon-node rlib")
    lib, meta = candidates[0]
    used = {"trnm_pon_node": lib}
    for _, name, _, number in meta["deps"]:
        if name not in {"trnm_crypto_primitives","hex","trnm_protocol","serde_json","rustix","tempfile"}:
            continue
        matches = [p for p in fingerprints.glob("*/lib-" + name)
                   if p.read_text() == number.to_bytes(8, "little").hex()]
        require(len(matches) == 1, "dependency fingerprint " + name)
        key = matches[0].parent.name.split("-")[-1]
        used[name] = debug / "deps" / f"lib{name}-{key}.rlib"
    require(len(used) == 7, "incomplete dependency set")
    return used


def run(options, scratch):
    root = options.chain.resolve()
    git = ["git","-C",str(root)]

    def head(path):
        return subprocess.check_output(git+["rev-parse",path],text=True).strip()

    def check_source():
        require(head("HEAD:trillionnium")==TREE, "unexpected native source tree")
        subprocess.run(git+["diff","--quiet","HEAD","--","trillionnium"],check=True)

    check_source()
    commit = head("HEAD")
    fixture = root/"trillionnium/crates/trnm-pon-node/tests/native_node.rs"
    require(sha(root/"trillionnium/Cargo.lock")==LOCK and sha(fixture)==TEST,
            "original lock and native fixture required")
    src = fixture.read_text()
    helpers = src[src.index("fn signed_transfer("):src.index("\nfn batch_fixture(")]+"\n"
    (scratch/"fixture.rs").write_text(helpers)
    shutil.copyfile(PROGRAM,scratch/"driver.rs")
    rustc = options.rustc.resolve()
    debug = options.debug.resolve()
    env = dict(HOME=str(scratch),TMPDIR=str(scratch),PATH=f"{rustc.parent}:/usr/bin:/bin",
               LD_LIBRARY_PATH=str(rustc.parent.parent/"lib"))
    version = subprocess.check_output([rustc,"--version"],env=env,text=True).strip()
    require(version=="rustc 1.95.0 (59807616e 2026-04-14)", "compiler")
    libs = libraries(debug)
    fence = "cargo:rustc-env=TRNM_SQLITE3_BUILD_FENCE=sqlite-3.54.1-normal-native-linux-layout-v4"
    require(any(fence in p.read_text().splitlines()
                for p in debug.glob("build/trnm-sqlite-io-boundary-*/output")),
            "native SQLite layout record missing")
    cmd = [rustc,"--edition=2021","-Dwarnings","-L",f"dependency={debug/'deps'}"]
    for name,path in sorted(libs.items()):
        cmd.extend(["--extern",f"{name}={path}"])
    cmd.extend(["driver.rs","-o","measure"])
    start = time.monotonic_ns()
    subprocess.run(cmd,cwd=scratch,env=env,check=True,timeout=120)
    compiled = time.monotonic_ns()
    runs = []
    for block,order in enumerate(ORDERS):
        for mode in order:
            t = time.monotonic_ns()
            result = subprocess.check_output([scratch/"measure",mode],cwd=scratch,
                                             env=env,timeout=180,text=True)
            duration = time.monotonic_ns()-t
            runs.append(dict(**json.loads(result),block=block,subprocess_ns=duration))
    end = time.monotonic_ns()
    check_source()
    require(head("HEAD")==commit,"source changed during measurement")
    return dict(runs=runs,commit=commit,native_tree=TREE,lock_sha256=LOCK,rustc=version,
                fixture_sha256=sha(fixture),driver_sha256=sha(PROGRAM),
                runner_sha256=sha(Path(__file__)),compile_ns=compiled-start,
                total_runs_ns=end-compiled,sqlite_build_record=fence,
                prebuilt_rlibs={p.name:sha(p) for p in libs.values()})


def verify(report):
    require(report["native_tree"]==TREE and report["lock_sha256"]==LOCK and
            report["fixture_sha256"]==TEST and report["driver_sha256"]==sha(PROGRAM) and
            report["runner_sha256"]==sha(Path(__file__)),"wrong source")
    runs = report["runs"]
    require([(r["block"],r["mode"]) for r in runs] ==
            [(i,m) for i,order in enumerate(ORDERS) for m in order],"rotation")
    require(sum(r["subprocess_ns"] for r in runs)<=report["total_runs_ns"],"outer clock")
    expected={}
    windows=answers=0
    memory=[]
    for run in runs:
        require(not run["production"] and not run["network_contact"] and
                run["clock"]==1_800_010_000 and run["lifecycle_ns"]<=run["subprocess_ns"] and
                sum(v["setup_ns"]+v["view_ns"] for v in run["views"])<=run["lifecycle_ns"],
                "lifecycle")
        mode=run["mode"]
        # Raw VmHWM samples can decrease slightly on Linux. Retain them in
        # source order and report their observed maximum, not a query delta.
        samples=[]
        previous=[]
        for (height,reopen),view in zip(VIEWS,run["views"],strict=True):
            require((height,reopen)==(view["height"],view["reopened"]),"view")
            rows=view["answers"]
            n=8 if height<129 else 12
            width={"single":1,"body":4,"all":n}[mode]
            require(len(rows)==n and view["generation"]==height and view["width"]==width,"group")
            anchor=(view["tip"],view["state_root"],rows)
            require(anchor==expected.setdefault(height,anchor),"mismatched independent view")
            ids=[(r["transaction"],r["included_block"]) for r in rows]
            require(len(set(ids))==n and ids[:len(previous)]==previous,"distinct ordered queries")
            previous=ids
            for i,r in enumerate(rows):
                included=(1,64,129)[i//4]
                require(r["observed_tip"]==view["tip"] and r["observed_height"]==height and
                        r["observed_now"]==run["clock"] and r["active_generation"]==height and
                        r["included_height"]==included and r["depth"]==height-included and
                        r["confirmed"]==(height-included>=6) and
                        not (r["reorged"] or r["execution_authority"] or r["finalized"]),"answer")
            groups=n//width
            checks=[view["first"]]+view["warm"]
            require(len(checks)==4 and sum(t["wall_ns"] for t in checks)+view["reference_ns"]
                    <=view["view_ns"],"measurement clock")
            for t in checks:
                require(t["link_queries"]==groups*((height+63)//64) and
                        t["checked_ancestors"]==groups*height and
                        t["header_trace_bytes"]==groups*height*350 and
                        t["bodies"]==(n if width==1 else n//4) and
                        t["progress_calls"]>=t["link_queries"],"read counters")
                samples.extend((t["prior_hwm_kib"],t["end_hwm_kib"]))
                require(min(t["prior_hwm_kib"],t["end_hwm_kib"],run["process_hwm_kib"])>0 and
                        min(t[k] for k in ("wall_ns","caller_cpu_ns","process_cpu_ns","run_queue_ns"))>=0,
                        "clock or memory")
                windows+=1
                answers+=n
        samples.append(run["process_hwm_kib"])
        memory.append(dict(mode=mode,block=run["block"],last_hwm_kib=samples[-1],
                           max_sampled_hwm_kib=max(samples),
                           downward_steps=sum(a>b for a,b in zip(samples,samples[1:]))))
    return dict(processes=len(runs),windows=windows,answers=answers,memory=memory,
                scenario_medians=[summary(runs,i) for i in range(len(VIEWS))])


def summary(runs,i):
    def values(mode):
        views=[r["views"][i] for r in runs if r["mode"]==mode]
        first=[v["first"] for v in views]
        warm=[t for v in views for t in v["warm"]]
        return dict(first_wall_ns=median(t["wall_ns"] for t in first),
                    **{"warm_"+key:median(t[key] for t in warm) for key in warm[0]})
    return dict(height=VIEWS[i][0],reopened=VIEWS[i][1],modes={m:values(m) for m in MODES})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",type=Path,help="verify a prior JSON report without running Cargo")
    parser.add_argument("--chain",type=Path,default=BASE.parent)
    parser.add_argument("--rustc",type=Path,default=os.getenv("RUSTC"))
    parser.add_argument("--debug",type=Path)
    args=parser.parse_args()
    if args.check:
        data=json.loads(args.check.read_text())
        checked=verify(data)
        require(checked==data["summary"],"summary differs")
        print(json.dumps(checked,indent=2))
    else:
        if not args.debug or not args.rustc:
            parser.error("--debug and --rustc (or RUSTC) are required for a native run")
        with tempfile.TemporaryDirectory(prefix="native_confirmations_") as temp:
            data=run(args,Path(temp).resolve())
        data["summary"]=verify(data)
        print(json.dumps(data,separators=(",",":")))
