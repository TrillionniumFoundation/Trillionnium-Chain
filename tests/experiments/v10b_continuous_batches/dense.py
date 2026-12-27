"""Keep the six end-of-service successors. Fill all interior live slots."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_wall_confirmations"))
import query as base
check,digest,BASE,previous,scaling=base.check,base.digest,base.BASE,base.previous,base.scaling
PIN="a70b5e1295656d4c226ab2c63bb9f58f804af2885c4aab2f12b333ad40bdb353"


def generate():
    data=base.generate()
    check(digest(data)==base.PIN,"fresh observation source")
    s=data.decode()
    def change(a,b,n=1):
        nonlocal s
        check(s.count(a)==n,"exact source shape "+a[:72])
        s=s.replace(a,b)
    change("fn loaded(h:u64)->u64 { 10*(h/16)+(h%16).min(10) }",
"""static LIVE_END: std::sync::OnceLock<u64> = std::sync::OnceLock::new();
fn loaded(h:u64)->u64 {
    if h<=128 {return 10*(h/16)+(h%16).min(10);}
    80 + h.min(*LIVE_END.get().unwrap()-6)-128
}
fn carries(h:u64)->bool { loaded(h)>loaded(h-1) }""")
    change("assert!(arm==1 && [16,32,64,128].contains(&horizon));",
           """assert!(arm==1 && horizon==128);
    let limit:u64=args[6].parse().unwrap();
    assert!(limit==160 || limit==208);
    LIVE_END.set(limit).unwrap();""")
    change("if (h-1)%16<10 {size} else {0}", "if carries(h) {size} else {0}",2)
    change("if h-depth>base && (h-depth-1)%16<10 {","if h-depth>base && carries(h-depth) {",2)
    change("let total=window as usize*10+7;","let total=window as usize*16+7;")
    change("if (older-1)%16<10 {","if carries(older) {")
    change("assert_eq!(height,base+1+16*(n/10)+n%10);","assert_eq!(height,base+1+n);")
    return s.encode()
