"""Inject read-only attribution into the held-out observer and choose the packet view."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="2f8ccf9beb18b198be55212c07e5855e374b29456b2ef34929c5c23f175d5ff4"
PATCHED={"trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs":
         "17ddc80e52ce2c4f281b6eb8e7aff4f808ea3cfc4383754b114c42b6cf1eae7d"}

# Include an independent reparse at every applicable step in the shadow.
STAGES={
    "smoke":(*h.STAGES["smoke"],2),
    "shadow":(*h.STAGES["middle_free"],2),
    "dense_plain":(*h.STAGES["middle_free"],0),
    "dense_view":(*h.STAGES["middle_free"],1),
    "wider_view":(*h.STAGES["short_bound"],1),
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
        assert_eq!(peer.dev_borrow_packet(mode),[0;5]);
        let admit=ns(anchor);''')
    one("        let activate=ns(anchor);",'''        let first=peer.dev_borrow_packet(mode);
        let mid=snapshot(&peer,true);
        let activate=ns(anchor);''')
    one("        let active=ns(anchor);",'''        let active=ns(anchor);
        let second=peer.dev_borrow_packet(0);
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
