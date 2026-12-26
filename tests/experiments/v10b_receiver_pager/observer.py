"""Pin the four-arm workload, aggregate diagnostics and preserve all validation."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="6284f182da482cca11908c0b28e941b2dbf24957344ed2d02f7e058542bd46ab"

# Baseline first at the dense schedule. Reverse order at the second spacing.
STAGES={
    "smoke_default":(*h.STAGES["smoke"],0),
    "smoke_large":(*h.STAGES["smoke"],1),
    "dense_default":(*h.STAGES["middle_free"],0),
    "dense_large":(*h.STAGES["middle_free"],1),
    "wider_large":(*h.STAGES["short_bound"],1),
    "wider_default":(*h.STAGES["short_bound"],0),
    "repeat_large":(*h.STAGES["middle_free"],1),
    "repeat_default":(*h.STAGES["middle_free"],0),
}


def generate():
    raw=h.generate()
    check(digest(raw)==h.PIN,"prior long-horizon observer")
    text=raw.decode()
    def one(old,new):
        nonlocal text
        check(text.count(old)==1,old)
        text=text.replace(old,new)
    one("        Node::open_with_authenticated_state(Path::new(path), cfg.clone(), workers).unwrap()",
        '''        let node=Node::open_with_authenticated_state(Path::new(path), cfg.clone(), workers).unwrap();
        if path=="joining" {
            node.dev_reserve_main_pager(large_pager()).unwrap();
        }
        node''')
    one("    let initial=counters(&node);","    let first_pager=pager(&node);\n    let initial=counters(&node);")
    one('"first_cpu":first_cpu,','"first_pager":first_pager,"first_cpu":first_cpu,')
    one("    let mut bookings=Vec::new();","    let mut bookings=Vec::new();\n    let mut meters=Vec::new();")
    one("        let admit=ns(anchor);",'''        let first=pager(&peer);
        let before=snapshot(&peer,true);
        let admit=ns(anchor);''')
    one("        let activate=ns(anchor);","        let mid=snapshot(&peer,true);\n        let activate=ns(anchor);")
    one("        let active=ns(anchor);","        let active=ns(anchor);\n        let after=snapshot(&peer,true);")
    one("        let verified=ns(anchor);","        let second=pager(&peer);\n        let verified=ns(anchor);")
    one("        let committed=ns(anchor);",'''        let third=if checkpoint(h,base,step) {Some(pager(&peer))} else {None};
        let committed=ns(anchor);''')
    one("        bookings.push((item.booking,cpu_ticks()));",'''        bookings.push((item.booking,cpu_ticks()));
        let pools=[&before,&mid,&after].map(|s|s[72..].to_vec());
        meters.push((first,second,third,crate::step(&before[..72],&mid[..72]),
                     crate::step(&mid[..72],&after[..72]),pools));''')
    one("    let checked=ns(anchor);","    let end_pager=pager(&peer);\n    let checked=ns(anchor);")
    one('"trace":trace,"bookings":bookings','"trace":trace,"meters":meters,"end_pager":end_pager,"bookings":bookings')
    return (text+"\n"+(HERE/"snapshot.rs.in").read_text()).encode()
PATCHED={
    "trillionnium/crates/trnm-pon-node/src/store.rs":
    "78f840a4f798199c233fe68bafa8f134db3149f473713fc20685e7ce8bfa3375",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs":
    "84e5d7086f119ce5fd4b7a5bdd6a01edd62df6ca03d2693b5c01acdd53b1a5db",
}
