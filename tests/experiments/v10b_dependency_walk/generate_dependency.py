"""Add a fixed-snapshot series only after the last ordinary confirmation and restart."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as h

BASE,previous,scaling=h.BASE,h.previous,h.scaling
check,digest=h.check,h.digest
PIN="d8966486f2d1c2f5b2101dd1be8e4af3b564f9514e9b2092cbed883a9c193f8b"
PATCHED={"trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs":
         "5305e387226b3275724f84ccd69c38ef924f8d84022bb50bc91b5b79b38150cb"}
STAGES={
    "smoke":(*h.STAGES["smoke"],0),
    "long":(*h.STAGES["middle_free"],0),
}


def generate():
    raw=h.generate()
    check(digest(raw)==h.PIN,"prior external driver")
    text=raw.decode()
    def one(old,new):
        nonlocal text
        check(text.count(old)==1,old)
        text=text.replace(old,new)
    one("    let checked=ns(anchor);",'''    let checked=ns(anchor);
    let checked_cpu=cpu_ticks();
    let walk_start=ns(anchor);
    let (walks,dependencies)=peer.dev_dep_walks(|| snapshot(&peer,true));
    let walk_ns=ns(anchor)-walk_start;
    assert_eq!(peer.read_active().unwrap(),expected);''')
    one('"checked_cpu":cpu_ticks()', '"checked_cpu":checked_cpu,"walks":walks,"walk_ns":walk_ns')
    one('"trace":trace,"bookings":bookings','"trace":trace,"dependencies":dependencies,"peak":peak_kib(),"bookings":bookings')
    return (text+"""
fn peak_kib()->u64 {
    let status=std::fs::read_to_string("/proc/self/status").unwrap();
    let line=status.lines().find_map(|l| l.strip_prefix("VmHWM:")).unwrap();
    let size:u64=line.split_whitespace().next().unwrap().parse().unwrap();
    assert!(size>0 && size<2*1024*1024);
    size
}
""").encode()
