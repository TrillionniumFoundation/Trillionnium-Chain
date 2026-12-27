"""Add new native observations at the current relative second without changing controls."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_wall_release"))
import shape as base
check,digest,BASE,previous,scaling=base.check,base.digest,base.BASE,base.previous,base.scaling
PIN="22246632114673206774b80e9bab551bfc42c5c7055cb0a961884857c8d53dcb"


def generate():
    data=base.generate()
    check(digest(data)==base.PIN,"paced producer")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement "+a[:72])
        s=s.replace(a,b)
    # Reuse all per-record equality assertions in the original observer.
    lo=s.index("    let x=node.confirmations(&batch.queries,view.now).unwrap();")
    hi=s.index("    records.push(json!([batch.height,view.height",lo)
    assertions=s[lo:hi].replace("    assert_eq!(encoded.as_slice(),expected[records.len()].as_slice());\n","")
    check("expected["not in assertions and "o.observed_now" in assertions,"fresh field checks")
    code="""static EXTRA:std::sync::Mutex<Vec<Value>>=std::sync::Mutex::new(Vec::new());
fn reread(role:&str,node:&Node,batch:&Batch,refview:&View,cfg:&Settings,base:u64,anchor:Instant) {
    let second=wall("read-start",refview.height,anchor)/1_000_000_000;
    let now=cfg.genesis_time()+10*base+second;
    assert!(refview.now<=now+120);
    let view=&View{height:refview.height,tip:refview.tip,now,work:refview.work,generation:refview.generation};
"""+assertions+"""    let label=digest(&encoded);
    wall("read-finish",view.height,anchor);
    EXTRA.lock().unwrap().push(json!([role,batch.height,view.height,view.now,
                      confirmed,x.observations.len(),encoded.len(),label]));
}
"""
    change("fn timeline(",code+"\nfn timeline(")
    actions=[
        ("check_response(&node,item,view,control,&mut statuses,cfg);",
            'reread("old",&node,item,view,cfg,base,anchor);'),
        ("check_response(&node,&item,view,control,&mut recovered,cfg);",
            'reread("new",&node,&item,view,cfg,base,anchor);'),
        ("check_response(retiring,&live[omit],view,control,&mut checked,cfg);",
            'reread("retiring",retiring,&live[omit],view,cfg,base,anchor);'),
        ("check_response(&peer,request,&view,&item.controls,&mut answers,cfg);",
            'reread("active",&peer,request,&view,cfg,base,anchor);'),
        ("rechecked.push(e);",
            'reread("source-reopened",&source,batch,&view,cfg,base,anchor);\n'
            '        reread("reader-reopened",&peer,batch,&view,cfg,base,anchor);')]
    for a,b in actions:
        change(a,a+"\n"+(" "* (16 if "request" in a else 8))+b)
    change('"clocks":*PAIRS.lock().unwrap()', '''"clocks":*PAIRS.lock().unwrap(),
          "elapsed_reads":*EXTRA.lock().unwrap()''')
    return s.encode()
