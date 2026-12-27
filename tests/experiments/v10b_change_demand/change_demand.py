"""Add five local handoff requests to the otherwise unchanged timed caller."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_timed_readers"))
import deadline as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="1287651a79b7943247fe93e8ee0699c1481b3d544d3f0427acfaaee4fc41e68a"


def generate():
    data=v.generate()
    check(digest(data)==v.PIN,"prior service observer")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement")
        s=s.replace(a,b)
    change("        let verified=ns(anchor);", """        let verified=ns(anchor);
        if (h-base)%16==7 {
            let at=(loaded(h-6)-loaded(base)-1)as usize;
            let group=&live[at];
            assert_eq!(group.height,h-6);
            q.slots.push((verified,0,group.clone()));
            q.slots.sort_by_key(|(due,d,g)|(*due,*d,g.height));
        }""")
    change("assert_eq!(q.replies.len(),2*live.len());",
           "assert_eq!(q.replies.len(),2*live.len()+switches.len());")
    return s.encode()
