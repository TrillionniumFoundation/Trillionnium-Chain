"""Install a read-only diagnostic around existing API calls and measure separate extraction."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="ef2809a0805cbc6de91e546f5665427e926fae0a1089e0e36ea61b15bbe23464"
PATCHED={"trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs":
         "0b5c18ce89eabc6eba9696004e2c8619acad957d48e4906db28a49ea6beed3ff",
         "trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs":
         "0d7e03c4fd531984a1a63d6ed34113804b85546a752e02f1c4f02b9fecd3134d"}
STAGES={
    "smoke":(*h.STAGES["smoke"],1),
    "control":(*h.STAGES["middle_free"],0),
    "traced":(*h.STAGES["middle_free"],1),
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
        peer.dev_history_open(mode as u64,item.id,prior);
        let admit=ns(anchor);''')
    one("        let activate=ns(anchor);",'''        let first=peer.dev_history_done();
        let mid=snapshot(&peer,true);
        peer.dev_history_open(2*mode as u64,item.id,prior);
        let activate=ns(anchor);''')
    one("        let active=ns(anchor);",'''        let active=ns(anchor);
        let second=peer.dev_history_done();
        let after=snapshot(&peer,true);''')
    one("        bookings.push((item.booking,cpu_ticks()));",'''        bookings.push((item.booking,cpu_ticks()));
        let pools=[&before,&mid,&after].map(|s|s[72..].to_vec());
        meters.push((first,second,peak_kib(),crate::step(&before[..72],&mid[..72]),
                     crate::step(&mid[..72],&after[..72]),pools));''')
    one("    let checked=ns(anchor);",'''    let checked=ns(anchor);
    let checked_cpu=cpu_ticks();
    let start_extract=ns(anchor);
    let mut tips:Vec<Hash>=archive.iter().rev().map(|row|row.0).collect();
    tips.push(cfg.genesis());
    let extracts=peer.dev_history_extract(&tips);
    let extract_ns=ns(anchor)-start_extract;
    assert_eq!(peer.read_active().unwrap(),expected);''')
    one('"checked_cpu":cpu_ticks()', '"checked_cpu":checked_cpu,"extracts":extracts,"extract_ns":extract_ns')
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
