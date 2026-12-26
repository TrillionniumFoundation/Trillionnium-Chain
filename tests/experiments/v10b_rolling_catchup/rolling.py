"""Generate the rolling-arrival observer from the directly measured catch-up caller."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_bootstrap_native"))
import native_observer as prior

BASE=prior.BASE
previous,scaling=prior.previous,prior.scaling
check,digest=prior.check,prior.digest
PIN="4d37e52c267fcc806841f5de07f61bd56ebbb0b2e064924cb2471319719666a7"
STAGES={"smoke":(16,32,0),"paced":(128,208,250_000_000),
        "steady":(128,144,10_000_000_000),"busy":(128,208,0),"edge":(128,208,61_985_919),
        "edge2":(128,208,61_985_919),"edge3":(128,208,61_985_919),
        "renew":(128,144,954_000_000),"renew2":(128,144,954_000_000)}


def generate():
    raw=prior.generate()
    check(digest(raw)==prior.PIN,"previous independent receiver")
    text=raw.decode()
    one=prior.c.replace
    text=one(text,"10*h.max(horizon-1)","10*horizon")
    text=one(text,"let lag=n-1;","let lag=n;")
    text=one(text,"    let mut release=0u64;",'''    let args:Vec<_>=std::env::args().collect();
    let last:u64=args[6].parse().unwrap();
    let cadence:u64=args[7].parse().unwrap();
    assert!(last>n && last<=208 && last%16==0 && size==256);
    let (send,recv)=sync_channel::<Live>((last-n) as usize);
    let settings=cfg.clone();
    let retained=archive.to_vec();''')
    text=one(text,'let mut node=open("joining",cfg,true,workers);','''let sender=std::thread::spawn(move || timeline(started,settings,size,n,last,cadence,send));
    let mut node=open("joining",cfg,true,workers);''')
    start=text.index("        if h==n {")
    stop=text.index("        let now=cfg.genesis_time()+10*h.max(lag);",start)
    text=text[:start]+text[stop:]
    start=text.index("    drop(node);",text.index("fn catchup("))
    text=text[:start]+'''    assert_eq!(responses.len(),2*batches.len());
    let tail=consume(node,cfg,started,n,last,size,retained,batches,observed,recv,sender);
    json!({"opened":opened,"rows":rows,"probes":probes,"bindings":bindings,"responses":responses,
           "cadence":cadence,"tail":tail})
}
'''
    return (text+(HERE/"stream.rs.in").read_text()).encode()
