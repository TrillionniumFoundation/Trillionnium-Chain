"""Rebuild old requests by walking the receiver's native parent links only."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_repeated_switch"))
import switch as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="4d79de9c61b6c3e47f72d145bca986847db33feedfa7d33911443a13bf66d85c"


def generate():
    data=v.generate()
    check(digest(data)==v.PIN,"previous test caller")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement")
        s=s.replace(a,b)
    change('let compact=std::env::args().nth(9).unwrap()=="window";',
           'let reuse=std::env::args().nth(9).unwrap()=="reuse";')
    change("""            let omit=if compact {batches.len()-7} else {0};
            for item in &batches[omit..] { retain_expected(&source,item,now,&mut pending); }""",
        """            assert_eq!(controls.len(),2);
            let lower=batches.len()-7;
            for (i,item) in batches[lower..].iter().enumerate() {
                if reuse && i<2 {
                    let j=1-i;
                    assert_eq!(h-item.height,5+j as u64);
                    let n=(loaded(h-5-j as u64)-loaded(base)-1) as usize;
                    assert_eq!(n,lower+i);
                    assert_eq!(item.queries,batches[n].queries);
                    pending.push(controls[j].clone());
                } else {
                    retain_expected(&source,item,now,&mut pending);
                }
            }
            assert_eq!(pending[0],controls[1]);
            assert_eq!(pending[1],controls[0]);""")
    change("base:u64,archive:&[(Hash,Vec<u8>)],\n                 compact:bool)",
           "base:u64,base_tip:Hash)")
    change("let omit=if compact {total-7} else {0};","let omit=total-7;")
    change('assert!(mode=="window" || mode=="full");\n    let compact=mode=="window";',
           'assert!(mode=="repeat" || mode=="reuse");\n    let base_tip=prior;')
    change("anchor,base,&archive,compact);","anchor,base,base_tip);")
    i=s.index("    // The test archive supplies")
    j=s.index("    assert_eq!(live.len(),omit);",i)
    s=s[:i]+"""    // No retained history map is passed to the owner recovery function.
    let mut cursor=node.read_active().unwrap().0;
    let mut fetched=0;
    let mut walked=0;
    for older in (base+1..=view.height).rev() {
        let stored=node.packet(cursor).unwrap();
        assert_eq!(stored.id().unwrap(),cursor);
        assert_eq!(stored.header.height,older);
        let bytes=stored.encode().unwrap().len();
        fetched+=bytes;
        walked+=1;
        if older<=base+16*window {
            scanned+=bytes;
            if (older-1)%16<10 {
                let item=collect_batch(&stored,cursor,2*older,2);
                for (tx,_) in &item.queries {assert!(done.insert(*tx));}
                live.push(item);
            } else {
                assert!(stored.transactions.is_empty());
            }
        }
        cursor=stored.header.parent;
    }
    assert_eq!(cursor,base_tip);
    live.reverse();
""" + s[j:]
    change('"historical_bytes":scanned','"historical_bytes":scanned,"read_total":fetched,"walked":walked')
    return s.encode()
