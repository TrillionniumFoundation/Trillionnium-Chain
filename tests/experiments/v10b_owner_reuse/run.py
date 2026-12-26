"""Use the pinned two-owner caller and a single unmodified V10b Node library."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
REPLAY=HERE.parent/"v10b_node_replay"
SCRIPTS=("run.py","probes.rs.in")
ORIGINAL={
    "run.py":"7262a1330a729d06db1ad93a3f575c0f2eafb7f8c8c6f2f56884ea183df334a3",
    "observer.rs":"d13e5055696163a1b924a7f75de3a5103a57f8c5322fe9bf5c5fb2683ef384dd",
    "transfers.rs":"f069fa706fce5350fa98e98894a0912f68b2f916f70e64e89f322c96d3b00d3b",
    "pins.json":"ddc9aa81692e491548cbe4dc0a5fb6982267a0b4515a658a18e40941b78d1d7b"}
HISTORIES={64:"04ee8bba4f43e2dea72bccede9f543231980f791cc6302360ef6b7b8ae816e26",
           256:"11721c6e498d2c28d19205565914f1921b820f690cc811a00e8385ba13842652"}
HISTORY=("record_bytes_observed record_hits record_computations packet_bytes_observed packet_hits "
         "packet_computations delta_rows_observed delta_payload_bytes_observed delta_leaf_hits "
         "delta_leaf_computations execution_parent_active_candidates execution_parent_historical_candidates "
         "execution_parent_checked_apply execution_parent_rebuilt_tree execution_parent_full_root").split()
ROOTS=("complete_hits complete_computations exact_root_hits calculations material_uses cold_roots "
       "derived_checked_apply derived_rebuilt_tree derived_full_root actual_changed_keys "
       "original_error_fallbacks partition_inputs_observed partition_roots_reused partition_roots_computed").split()
DECODE="calls exact_hits original_decodes".split()
STAGES=("record packet delta verify_state verify_history publish read_active state_at execute admission "
        "activation complete_commitment complete_state_root account_graph persisted_state_root execution_parent_binding").split()
SITES="admission_persistence atomic reorg_step reorg_termination".split()


def check(flag,label):
    if not flag:
        raise ValueError(label)


def digest(blob):
    return sha256(blob).hexdigest()


def load_original(folder):
    check({p:digest((folder/p).read_bytes()) for p in ORIGINAL}==ORIGINAL,"original caller inputs")
    spec=importlib.util.spec_from_file_location("replay_runner",folder/"run.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generated(folder):
    src=(folder/"observer.rs").read_text()
    substitutions=[
        ("let initial = counters(", """let arm:usize=args[4].parse().unwrap();
    assert!(!auth && workers==8 && arm<4);
    let restart=arm>=2;
    let probing=arm%2==1;
    let mut probes=Vec::new();
    let mut carried=[0u64;5];
    let mut initial = counters("""),
        ("let now = cfg.genesis_time() + 10 * h;", """let mut reopen_ns=0;
        if restart && h>1 {
            let old=counters(&b);
            for i in 0..5 {
                carried[i]+=old[i].checked_sub(initial[i]).unwrap();
            }
            let tick=Instant::now();
            drop(b);
            b=open("peer",&cfg,true,workers);
            reopen_ns=ns(tick);
            initial=counters(&b);
        }
        let now = cfg.genesis_time() + 10 * h;"""),
        ("let codec = ns(t);", """let codec = ns(t);
        let tick=Instant::now();
        let before=snapshot(&b,probing);
        let mut probe_ns=ns(tick);"""),
        ("let remote_admit = ns(t);", """let remote_admit = ns(t);
        let tick=Instant::now();
        let admitted=snapshot(&b,probing);
        probe_ns+=ns(tick);"""),
        ("let remote_activate = ns(t);", """let remote_activate = ns(t);
        let tick=Instant::now();
        let active=snapshot(&b,probing);
        probe_ns+=ns(tick);
        probes.push((reopen_ns,probe_ns,step(&before,&admitted),step(&admitted,&active)));"""),
        ("end[i].checked_sub(initial[i]).unwrap()", "carried[i]+end[i].checked_sub(initial[i]).unwrap()"),
        ('"sample":{"producer":args[3]', '"sample":{"arm":arm,"probes":probes,"producer":args[3]')]
    for target,replacement in substitutions:
        check(src.count(target)==1,"single insertion")
        src=src.replace(target,replacement)
    definitions=[f"const {k}: &[&str] = &{json.dumps(v)};" for k,v in
                 zip(("HISTORY","ROOTS","DECODE","STAGES","SITES"),(HISTORY,ROOTS,DECODE,STAGES,SITES))]
    return (src+"\n"+"\n".join(definitions)+"\n"+(HERE/"probes.rs.in").read_text()).encode()


def order(replay,g):
    return (64,256)[(g+g//2)%2],replay.ORDER[g//2]


def main(args):
    check(sys.platform=="linux","Linux")
    folder=args.source.resolve()
    prior=load_original(folder)
    pin=prior.sources()["candidate"]
    root=args.root.resolve()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    scripts={k:prior.sha(HERE/k) for k in SCRIPTS}
    code=generated(folder)
    with tempfile.TemporaryDirectory(prefix="node-local-reuse-") as wd:
        tmp=Path(wd)
        (tmp/"transfers.rs").write_bytes((folder/"transfers.rs").read_bytes())
        (tmp/"observer.rs").write_bytes(code)
        # The original build routine copies these two generated caller inputs only.
        prior.HERE=tmp
        exe,build,libs=prior.build(root,args.cargo_json.resolve(),tmp/"build",pin)
        meta=dict(scripts=scripts,caller=digest(code),build=build,flags=prior.FLAGS,runs=[])
        for g in range(8):
            n,arms=order(prior,g)
            group=[]
            for arm in arms:
                check(prior.sha(exe)==build["binary"],"executable")
                with tempfile.TemporaryDirectory(dir=tmp) as db:
                    t=resource.getrusage(resource.RUSAGE_CHILDREN)
                    tick=time.perf_counter_ns()
                    p=subprocess.run([exe,str(n),"8","legacy",str(arm)],cwd=db,timeout=300,capture_output=True,
                        stdin=subprocess.DEVNULL,env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"})
                    wall=time.perf_counter_ns()-tick
                    q=resource.getrusage(resource.RUSAGE_CHILDREN)
                cpu=round(1e9*(q.ru_utime+q.ru_stime-t.ru_utime-t.ru_stime))
                if p.stderr:
                    sys.stderr.buffer.write(p.stderr)
                check(p.returncode==0 and not p.stderr,"native replay")
                result=json.loads(p.stdout)
                check(prior.compact(result)==p.stdout and digest(prior.compact(result["history"]))==HISTORIES[n],
                      "exact previous history and responses")
                s=result["sample"]
                check(s["arm"]==arm and s["confirmed"]==10*n,"complete calls")
                group.append(s)
                meta["runs"].append(dict(group=g,arm=arm,batch=n,workers=8,producer="legacy",
                                         stdout=digest(p.stdout),wall_ns=wall,cpu_ns=cpu,exit=0,stderr_bytes=0))
                print(g,n,arm,round(wall/1e9,3),flush=True)
            (out/f"group-{g}.json").write_bytes(prior.compact(group))
        prior.preflight(root,pin)
        check({k:prior.sha(v) for k,v in libs.items()}==build["linked"] and scripts==
              {k:prior.sha(HERE/k) for k in SCRIPTS} and code==generated(folder),"stable build inputs")
        load_original(folder)
        (out/"receipt.json").write_bytes(prior.compact(meta))
        print("recorded",len(meta["runs"]),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ("source","root","cargo-json","out"):
        parser.add_argument("--"+flag,type=Path,required=True)
    main(parser.parse_args())
