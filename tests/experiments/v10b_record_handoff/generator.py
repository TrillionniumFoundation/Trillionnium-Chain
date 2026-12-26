"""Inject read-only attribution into the held-out observer and choose the single-hop codec."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="0dbc5c30fe6996a2073c80b73b1c103583a145fe8675841931a0c21d34070cb4"
PATCHED={"trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs":
         "e71b0f60f3ac30d72b2ce8f84afc0e7fc4fc19606cf8e11e8bc756a95e3ef18b"}

# Include an independent reparse at every applicable step in the shadow.
STAGES={
    "smoke":(*h.STAGES["smoke"],2),
    "shadow":(*h.STAGES["middle_free"],2),
    "dense_plain":(*h.STAGES["middle_free"],0),
    "dense_carry":(*h.STAGES["middle_free"],1),
    "wider_carry":(*h.STAGES["short_bound"],1),
    "wider_plain":(*h.STAGES["short_bound"],0),
}


def generate():
    raw=h.generate()
    check(digest(raw)==h.PIN,"prior external driver")
    text=raw.decode()
    def one(old,new):
        nonlocal text
        check(text.count(old)==1,old)
        text=text.replace(old,new)
    one("    let mut bookings=Vec::new();",'''    let mut bookings=Vec::new();
    let mut meters=Vec::new();
    let mode:u8=std::env::args().nth(10).unwrap().parse().unwrap();''')
    one("        let admit=ns(anchor);",'''        let before=snapshot(&peer,true);
        assert_eq!(peer.dev_adjacent_read_mode(mode),[0;5]);
        let admit=ns(anchor);''')
    one("        let activate=ns(anchor);",'''        let first=peer.dev_adjacent_read_mode(mode);
        let mid=snapshot(&peer,true);
        let activate=ns(anchor);''')
    one("        let active=ns(anchor);",'''        let active=ns(anchor);
        let second=peer.dev_adjacent_read_mode(0);
        let after=snapshot(&peer,true);''')
    one("        bookings.push((item.booking,cpu_ticks()));",'''        bookings.push((item.booking,cpu_ticks()));
        let pools=[&before,&mid,&after].map(|s|s[72..].to_vec());
        meters.push((first,second,peak_kib(),crate::step(&before[..72],&mid[..72]),
                     crate::step(&mid[..72],&after[..72]),pools));''')
    one('"trace":trace,"bookings":bookings','"trace":trace,"meters":meters,"peak":peak_kib(),"bookings":bookings')
    return (text+"""
fn peak_kib()->u64 {
    let status=std::fs::read_to_string("/proc/self/status").unwrap();
    let line=status.lines().find_map(|l| l.strip_prefix("VmHWM:")).unwrap();
    let size:u64=line.split_whitespace().next().unwrap().parse().unwrap();
    assert!(size>0 && size<2*1024*1024);
    size
}
""").encode()
