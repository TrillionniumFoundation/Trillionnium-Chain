"""Generate external wall/monotonic samples on the unmodified V10b libraries."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reader_overlap"))
import rollover as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="913d48c2c0d78cb7e529cff241c89bf9f56e6d7131dd3ccdd5fc6ffe838f0dc2"

CLOCKS="""
use std::time::SystemTime;
static PAIRS:std::sync::Mutex<Vec<Value>>=std::sync::Mutex::new(Vec::new());
static ORIGIN:std::sync::OnceLock<SystemTime>=std::sync::OnceLock::new();
fn wall(mark:&str,height:u64,anchor:Instant) {
    let mut list=PAIRS.lock().unwrap();
    let a=ns(anchor);
    let at=SystemTime::now();
    let b=ns(anchor);
    let origin=*ORIGIN.get_or_init(||at);
    let rel:i64=match at.duration_since(origin) {
        Ok(d)=>d.as_nanos().try_into().unwrap(),
        Err(e)=>-i64::try_from(e.duration().as_nanos()).unwrap()
    };
    list.push(json!([mark,height,a,b,rel]));
}
"""


def generate():
    data=v.generate()
    check(digest(data)==v.PIN,"overlap source")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement "+a[:72])
        s=s.replace(a,b)
    change("fn timeline(",CLOCKS+"\nfn timeline(")
    line="    let sender=std::thread::spawn(move || timeline(started,settings,size,n,last,cadence,send));"
    change(line,'    wall("begin",n,started);\n'+line)
    def wrap(line,key,h="h",indent=8):
        text=" "*indent+line
        change(text,(" "*indent+f'wall("{key}-before",{h},anchor);\n'+text+"\n"+
                     " "*indent+f'wall("{key}-after",{h},anchor);'))
    wrap("tip=source.admit(&packet,now).unwrap();","source-admit")
    wrap("assert_eq!(source.activate_observed(tip,now).unwrap(),tip);","source-activate")
    wrap("assert_eq!(peer.admit(&packet,now).unwrap(),item.id);","reader-admit")
    wrap("assert_eq!(peer.activate_observed(item.id,now).unwrap(),item.id);","reader-activate")
    wrap("check_response(&peer,request,&view,&item.controls,&mut answers,cfg);",
         "answer",indent=16)
    wrap("let node=open(store,cfg,true,8);","open-change","view.height",4)
    wrap("check_response(retiring,&live[omit],view,control,&mut checked,cfg);",
         "last-old","view.height")
    wrap('let source=open("producer",cfg,false,8);',"source-reopen","last",4)
    wrap('let peer=open(&store,cfg,true,8);',"reader-reopen","last",4)
    change("    let qualify=ns(anchor);",'    wall("new-verified",view.height,anchor);\n    let qualify=ns(anchor);')
    change("    let checked=ns(anchor);",'    wall("final-recheck",last,anchor);\n    let checked=ns(anchor);')
    change('"checked":checked,"distinct":ids.len()', '''"checked":checked,"distinct":ids.len(),
          "clocks":*PAIRS.lock().unwrap()''')
    return s.encode()
