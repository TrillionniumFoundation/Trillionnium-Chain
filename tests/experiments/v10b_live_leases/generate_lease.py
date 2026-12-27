"""Measure the original and leased reader only in live reader admission and activation."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="bcdc2206ecff2a688e3a65acd5dd82a2a37430f8c8c3aa7261eb40cf6d3d1b7a"
PATCHED={"trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs":
         "d70c08a0ef6395872a52cf2f13dad01932642afdde889df689e42ad07ffe72f2"}

STAGES={
    "smoke_native":(*h.STAGES["smoke"],1),
    "smoke_leased":(*h.STAGES["smoke"],2),
    "dense_native":(*h.STAGES["middle_free"],1),
    "dense_leased":(*h.STAGES["middle_free"],2),
    "wider_leased":(*h.STAGES["short_bound"],2),
    "wider_native":(*h.STAGES["short_bound"],1),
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
        assert_eq!(peer.dev_lease_mode(mode),[0;11]);
        let admit=ns(anchor);''')
    one("        let activate=ns(anchor);",'''        let first=peer.dev_lease_mode(mode);
        let mid=snapshot(&peer,true);
        let activate=ns(anchor);''')
    one("        let active=ns(anchor);",'''        let active=ns(anchor);
        let second=peer.dev_lease_mode(0);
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
