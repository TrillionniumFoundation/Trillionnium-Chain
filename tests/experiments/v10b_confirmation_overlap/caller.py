"""Build only a standalone observer against the verified prebuilt candidate libraries."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"v10b_history_scaling"
sys.path.insert(0,str(BASE))
import run as scaling
import verify as previous

check,digest=scaling.check,scaling.digest
PARENT="57ad6f875a4f9786bc88541c82842f0ae6b23bc33dba1971d98ecb42016c1fc2"
PIN="d3f0253b920563ccdd463e7ade2b4e03ca28f0c4051f5005fa444666956ca824"
MODES=("direct","queued","paired")


def replace(text,old,new,count=1):
    check(text.count(old)==count,"caller site "+old)
    return text.replace(old,new)


def generate():
    raw=scaling.generated(previous.OLD)
    check(digest(raw)==PARENT,"original replay caller")
    s=raw.decode()
    s=replace(s,"fn observe(nodes: (&Node, &Node),",
              "fn observe(timers:&mut Vec<[u64;8]>, phase:u64, nodes: (&Node, &Peer),")
    i=s.index("    let start = Instant::now();\n    let x = nodes.0.confirmations(")
    j=s.index("    let encoded = serde_json::to_vec(&x)",i)
    s=s[:i]+(HERE/"read.rs.in").read_text()+s[j:]
    s=replace(s,"let size: u64 = args[1]", "let mode=args[6].as_str();\n    let mut timers=Vec::new();\n    let size: u64 = args[1]")
    s=replace(s,'open("peer", &cfg, !auth, workers)',"Peer::new(&cfg,!auth,workers,mode)",2)
    s=replace(s,'open("peer",&cfg,true,workers)',"Peer::new(&cfg,true,workers,mode)")
    s=replace(s,"counters(if auth { &a } else { &b })","if auth { counters(&a) } else { b.call(|n| counters(n)) }",2)
    s=replace(s,"counters(&b)","b.call(|n| counters(n))",2)
    s=replace(s,"b.expected_target(tip).unwrap()","b.call(move |n| n.expected_target(tip).unwrap())")
    s=replace(s,"snapshot(&b,probing)","b.call(move |n|snapshot(n,probing))",3)
    s=replace(s,"b.admit(&peer, now).unwrap()","b.call(move |n|n.admit(&peer,now).unwrap())")
    s=replace(s,"b.activate_observed(tip, now).unwrap()","b.call(move |n|n.activate_observed(tip,now).unwrap())")
    s=replace(s,"b.read_active().unwrap()","b.call(|n|n.read_active().unwrap())",2)
    s=replace(s,"for node in [&a, &b] {","let generation=expected.1;\n    let recovered=move |node:&Node| {")
    s=replace(s,"    }\n    let restored = ns(t);","""    };
    recovered(&a);
    b.call(move |n| recovered(n));
    let restored = ns(t);""")
    s=replace(s,"generation: expected.1,","generation,")
    s=replace(s,"observe((&a, &b), &cfg, entry","observe(&mut timers,0,(&a, &b), &cfg, entry")
    s=replace(s,"observe((&a, &b), &cfg, item","observe(&mut timers,1,(&a, &b), &cfg, item")
    s=replace(s,'"history":{"batch":size','"mode":mode,"timers":timers,\n            "history":{"batch":size')
    return (s+"\n"+(HERE/"owner.rs.in").read_text()).encode()


def plans(smoke):
    if smoke:
        for i,mode in enumerate(MODES):
            yield 64,16,0,i,mode
        return
    # In each load each mode occupies every position once. The other load
    # reverses each triplet, balancing adjacent transitions across both loads.
    for r in range(3):
        for b in ((64,256) if r!=1 else (256,64)):
            modes=MODES[r:]+MODES[:r]
            for slot,mode in enumerate(modes if b==64 else reversed(modes)):
                yield b,128,r,slot,mode
