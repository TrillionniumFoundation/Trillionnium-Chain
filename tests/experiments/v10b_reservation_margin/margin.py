"""One new actual allocation policy at unchanged six and eight second budgets."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reserved_horizon"))
import horizon as c

BASE,previous,scaling=c.BASE,c.previous,c.scaling
check,digest=c.check,c.digest
PIN="917094ff6c827eeb2486290433f1ab739a3681ceec411132edc057e818bf1139"
STAGES={"smoke":c.STAGES["smoke"],"margin":c.STAGES["middle_cap"]}


def generate():
    raw=c.generate()
    check(digest(raw)==c.PIN,"prior long observer")
    text=raw.decode()
    def one(old,new):
        nonlocal text
        check(text.count(old)==1,old)
        text=text.replace(old,new)
    one("const ITEM_NS: u64 = 300_000_000;","const ITEM_NS: u64 = 500_000_000;")
    one("const REOPEN_NS: u64 = 300_000_000;","const REOPEN_NS: u64 = 500_000_000;")
    one("let mut bookings=Vec::new();","let mut bookings=Vec::new();\n    let mut checks=Vec::new();")
    one("let state=peer.read_active().unwrap();",
        "let state=peer.read_active().unwrap();\n        let read_done=ns(anchor);")
    one("assert_eq!(state.2,item.state);",
        "assert_eq!(state.2,item.state);\n        let equality_done=ns(anchor);")
    one("assert_eq!(root(&state.2).unwrap(),packet.header.state);",
        "assert_eq!(root(&state.2).unwrap(),packet.header.state);\n        let root_done=ns(anchor);")
    one("ledger(&state.2,h,size,&archive,cfg.genesis());",
        "ledger(&state.2,h,size,&archive,cfg.genesis());\n        let ledger_done=ns(anchor);")
    one("let view=View{height:h,tip:item.id,work:2*h,now,generation:h};",
        "let view=View{height:h,tip:item.id,work:2*h,now,generation:h};\n        let group_done=ns(anchor);")
    one("bookings.push((item.booking,cpu_ticks()));",
        "bookings.push((item.booking,cpu_ticks()));\n        checks.push([read_done,equality_done,root_done,ledger_done,group_done]);")
    one('"trace":trace,"bookings":bookings','"trace":trace,"bookings":bookings,"checks":checks')
    return text.encode()
