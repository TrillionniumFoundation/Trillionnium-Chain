"""Run repeated 16-height transfer cycles against the unchanged V10b development Node."""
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
BASE=HERE.parent/"v10b_node_replay"
OWNER=HERE.parent/"v10b_owner_reuse"
SOURCES={"run.py":"ebf953413bd0a3be4544c2714916c1133d1e955bb0992f425d3851fafd844f78",
         "probes.rs.in":"21eee3a40bb4520e780209f7813d826dd6abdc4dbea428915ef86663a2f93d17"}
ORDER=(64,256,256,64)
LENGTHS=(16,32,64,128)
# Fixed before any long run. Compare every held-out height and aggregate by cycle.
MODEL={
    "packet_admission":"2*prefix+5*previous+4*current",
    "packet_activation":"prefix+2*current",
    "delta_admission":"2*prefix+5*previous+3*current",
    "delta_activation":"prefix+2*current",
    "packet_misses":"same recurrence on unretained indicators plus one admission miss if retained",
    "retention":"first packet charge minus observed length fixes overhead, entry and byte caps, no eviction",
    "record_calls":"admission 16 at genesis transition, then 4*h+17. Activation 2*h+4",
    "timing":"OLS on heights 2..16 separately by process. Shared height slope and two intercepts by load",
    "timing_stages":["verify_history","publish","receiver"],
    "holdout":"17 through final height. Compare sums per nonoverlapping 16-height cycle without refitting"
}


def check(value,reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def load():
    check({n:digest((OWNER/n).read_bytes()) for n in SOURCES}==SOURCES,"original observation code")
    spec=importlib.util.spec_from_file_location("unchanged_owner",OWNER/"run.py")
    owner=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    prior=owner.load_original(BASE)
    for n,stamp in owner.HISTORIES.items():
        check(prior.sha(BASE/f"observations/history-{n}.json")==stamp,"previous prefix")
    return owner,prior


def generated(owner):
    text=owner.generated(BASE).decode()
    # Each cycle has ten populated heights and six confirmation heights.
    replacements=[
        ("fn ledger(state:", """fn loaded(h:u64)->u64 { 10*(h/16)+(h%16).min(10) }
fn ledger(state:"""),
        ("fn ledger(state: &State, h: u64, count: u64)",
         "fn ledger(state: &State, h: u64, count: u64, archive:&[(Hash,Vec<u8>)], genesis:Hash)"),
        ("ledger(&x.2, h, size);","ledger(&x.2,h,size,&archive,cfg.genesis());"),
        ("h.min(10) * count","loaded(h) * count"),
        ("""        h as usize
    );
}""", """        h.min(20) as usize
    );
    let miner_key=development_public(77).unwrap();
    let miner=hex::encode(miner_key);
    let owner=format!("account:{miner}");
    let released=h.saturating_sub(20);
    let expected=1000*released+299*count*loaded(released);
    if released>0 {
        assert_eq!(state[&owner],json!({"balance":expected,"nonce":0}));
    } else {
        assert!(!state.contains_key(&owner));
    }
    assert_eq!(archive.len() as u64,h-1);
    for source in released+1..=h {
        let parent=if source==1 { genesis } else { archive[(source-2) as usize].0 };
        let key=hash(b"reward",&[&parent,&source.to_le_bytes(),&miner_key]);
        let name=format!("reward:{}",hex::encode(key));
        let amount=1000+299*count*(loaded(source)-loaded(source-1));
        assert_eq!(state[&name],json!({"owner":miner,"maturity":source+20,"amount":amount}));
    }
}"""),
        ("let restart=arm>=2;", """let horizon:u64=args[5].parse().unwrap();
    assert!(arm==1 && [16,32,64,128].contains(&horizon));
    let restart=arm>=2;"""),
        ("1..=16u64","1..=horizon"),
        ("if h <= 10", "if (h-1)%16 < 10"),
        ("(h - 1) * size","loaded(h-1) * size"),
        ("h - lag <= 10","(h-lag-1)%16 < 10"),
        ("(h - lag - 1) as usize","loaded(h-lag-1) as usize"),
        ("size * 10","size * loaded(horizon)"),
        ("cfg.genesis_time() + 160","cfg.genesis_time() + 10*horizon"),
        ('stats["height"], 16','stats["height"], horizon'),
        ("height: 16,","height: horizon,"),
        ("assert!(!values.contains(&u64::MAX));", """assert_eq!(values.len(),72);
    for name in ["records","packets","deltas"] {
        let status=&v[name];
        assert_eq!(status["entry_limit"],64);
        assert_eq!(status["charge_limit_bytes"],4*1024*1024);
        values.push(status["entries"].as_u64().unwrap());
        values.push(status["retained_software_charge_bytes"].as_u64().unwrap());
    }
    assert!(!values.contains(&u64::MAX));"""),
        ("probes.push((reopen_ns,probe_ns,step(&before,&admitted),step(&admitted,&active)));",
         """let pool=[&before,&admitted,&active].map(|v| v[72..].to_vec());
        probes.push((reopen_ns,probe_ns,step(&before[..72],&admitted[..72]),
                     step(&admitted[..72],&active[..72]),pool));""")
    ]
    for old,new in replacements:
        check(text.count(old)==1,"single caller substitution "+old)
        text=text.replace(old,new)
    return text.encode()


def retained(prior,hist):
    old=json.loads((BASE/f"observations/history-{hist['batch']}.json").read_bytes())
    check({k:v for k,v in hist.items() if k not in ("blocks","final")}==
          {k:v for k,v in old.items() if k not in ("blocks","final")},"prior configuration")
    check(hist["blocks"][:16]==old["blocks"],"all prior packet and query records")


def main(args):
    check(sys.platform=="linux","Linux")
    owner,prior=load()
    root=args.root.resolve()
    script=prior.sha(HERE/"run.py")
    pin=prior.sources()["candidate"]
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    caller=generated(owner)
    def write(name,x):
        b=prior.compact(x)
        check(len(b)<200_000,"bounded individual output")
        (out/name).write_bytes(b)
    with tempfile.TemporaryDirectory(prefix="node-history-") as wd:
        temp=Path(wd)
        (temp/"transfers.rs").write_bytes((BASE/"transfers.rs").read_bytes())
        (temp/"observer.rs").write_bytes(caller)
        prior.HERE=temp
        exe,build,libs=prior.build(root,args.cargo_json.resolve(),temp/"build",pin)
        meta=dict(script=script,caller=digest(caller),build=build,flags=prior.FLAGS,
                  model=MODEL,height=args.height,runs=[])
        for index,n in enumerate(ORDER):
            check(prior.sha(exe)==build["binary"],"same program")
            print("begin",index,n,args.height,flush=True)
            with tempfile.TemporaryDirectory(dir=temp) as db:
                t=resource.getrusage(resource.RUSAGE_CHILDREN)
                tick=time.perf_counter_ns()
                p=subprocess.run([exe,str(n),"8","legacy","1",str(args.height)],cwd=db,timeout=600,
                                 capture_output=True,stdin=subprocess.DEVNULL,
                                 env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"})
                wall=time.perf_counter_ns()-tick
                u=resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu=round(1e9*(u.ru_utime+u.ru_stime-t.ru_utime-t.ru_stime))
            if p.stderr:
                sys.stderr.buffer.write(p.stderr)
            check(p.returncode==0 and not p.stderr,"native replay")
            result=json.loads(p.stdout)
            check(prior.compact(result)==p.stdout,"canonical stdout")
            hist,s=result["history"],result["sample"]
            retained(prior,hist)
            check(len(hist["blocks"])==len(s["rows"])==args.height and
                  s["confirmed"]==10*n*(args.height//16),"complete checks")
            name=f"history-{n}.json"
            if (out/name).exists():
                check((out/name).read_bytes()==prior.compact(hist),"same history, targets and answers")
            else:
                write(name,hist)
            write(f"sample-{index}.json",s)
            meta["runs"].append(dict(index=index,batch=n,stdout=digest(p.stdout),wall_ns=wall,
                                     cpu_ns=cpu,exit=0,stderr_bytes=0))
            print("end",index,n,round(wall/1e9,3),flush=True)
        prior.preflight(root,pin)
        check({k:prior.sha(v) for k,v in libs.items()}==build["linked"] and
              prior.sha(HERE/"run.py")==script and caller==generated(load()[0]),"stable inputs")
        write("receipt.json",meta)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ("root","cargo-json","out"):
        parser.add_argument("--"+flag,type=Path,required=True)
    parser.add_argument("--height",type=int,default=128,choices=LENGTHS)
    main(parser.parse_args())
