"""Shape starts against the wall sample. Supply elapsed time to both native owners."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_observer_clocks"))
import dualtime as base
check,digest,BASE,previous,scaling=base.check,base.digest,base.BASE,base.previous,base.scaling
PIN="c8c3108391971ad347ff687ddbec4d2f70a29df0ecd4779b25c1794333f4e72c"


def generate():
    data=base.generate()
    check(digest(data)==base.PIN,"clock observer source")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement "+a[:72])
        s=s.replace(a,b)
    change("fn wall(mark:&str,height:u64,anchor:Instant) {",
           "fn wall(mark:&str,height:u64,anchor:Instant) -> u64 {")
    change("list.push(json!([mark,height,a,b,rel]));","""list.push(json!([mark,height,a,b,rel]));
    u64::try_from(rel).unwrap()""")
    change("""        let started=ns(anchor);
        assert!(started>=due);""","""        let threshold=(10*(h-base)).saturating_sub(120)*1_000_000_000;
        loop {
            let time=wall("release-test",h,anchor);
            if time>=threshold {break;}
            std::thread::sleep(Duration::from_nanos(threshold-time));
        }
        let started=ns(anchor);
        assert!(started>=due);""")
    for marker,call in (
        ("source-admit","tip=source.admit(&packet,now).unwrap();"),
        ("source-activate","assert_eq!(source.activate_observed(tip,now).unwrap(),tip);"),
        ("reader-admit","assert_eq!(peer.admit(&packet,now).unwrap(),item.id);"),
        ("reader-activate","assert_eq!(peer.activate_observed(item.id,now).unwrap(),item.id);"),
    ):
        tag='wall("'+marker+'-before",h,anchor)'
        change(tag+";\n        "+call,"let unit_now=cfg.genesis_time()+10*base+"+tag+
               "/1_000_000_000;\n        assert!(now<=unit_now+120);\n        "+
               call.replace(",now)",",unit_now)"))
    return s.encode()
