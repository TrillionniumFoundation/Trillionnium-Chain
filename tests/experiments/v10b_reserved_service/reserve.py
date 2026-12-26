"""Construct an external observer. The native implementations and original archive are read only."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_rolling_catchup"))
import rolling as c

BASE,previous,scaling=c.BASE,c.previous,c.scaling
check,digest=c.check,c.digest
PIN="8b1c5a1f12faa0d9419d17ad8929e06e9af2973791479689f3839a69d32cbd89"

# Initial prefix, final height, planned start spacing, enforce reserved queue, epoch two uses v2.
STAGES={
    "smoke":(16,48,0,1,1),
    "rapid":(128,288,61_985_919,0,1),
    "rapid_cap":(128,288,61_985_919,1,1),
    "clear":(128,288,250_000_000,0,1),
    "clear_cap":(128,288,250_000_000,1,1),
    "middle":(128,288,160_000_000,1,1),
    "same_version":(128,288,61_985_919,1,0),
    "contract":(128,288,268_867_925,0,1),
}


def generate():
    src=c.generate()
    check(c.digest(src)==c.PIN,"rolling reference")
    text=src.decode()
    def one(old,new):
        nonlocal text
        check(text.count(old)==1,old)
        text=text.replace(old,new)
    one("last<=208","last<=288")
    one("    let settings=cfg.clone();",'''    let stride=if n==16 {16u64} else {80};
    let gate=args[8]=="1";
    let upgrade=args[9]=="1";
    assert_eq!(last,n+2*stride);
    let (sent,ack)=std::sync::mpsc::channel::<u64>();
    let mut credits=Credits{acked:n,ack,base:n,step:stride,gate};
    let settings=cfg.clone();''')
    one("    let started=Instant::now();\n    let sender","    let first_cpu=cpu_ticks();\n    let started=Instant::now();\n    let sender")
    one("settings,size,n,last,cadence,send)","settings,size,n,last,cadence,send,&mut credits)")
    one("    let tail=consume(","    let prefix_cpu=cpu_ticks();\n    let tail=consume(")
    one("observed,recv,sender);","observed,recv,sender,sent,stride,upgrade);")
    one('"cadence":cadence,"tail":tail','"first_cpu":first_cpu,"prefix_cpu":prefix_cpu,"cadence":cadence,"gate":gate,"upgrade":upgrade,"tail":tail')
    one("    started: u64,","    booking:[u64;6],\n    started: u64,")
    one("cadence:u64,send:SyncSender<Live>)","cadence:u64,send:SyncSender<Live>,credits:&mut Credits)")
    one("        let started=ns(anchor);","        let booking=credits.reserve(anchor,h,due);\n        let started=ns(anchor);")
    one("if h==base+7 {\n            for item in &batches {","if checkpoint(h,base,credits.step) {\n            for item in &batches[batches.len()-7..] {")
    one("Live{id:tip,raw,state,started","Live{id:tip,raw,state,booking,started")
    one("control:&[Vec<u8>],anchor:Instant)","control:&[Vec<u8>],anchor:Instant,epoch:u64,version:u64)")
    one("let bytes=serde_json::to_vec(&(view.tip,view.height,saved)).unwrap();",'''let body=(view.tip,view.height,saved);
    let bytes=match version {
        1 => serde_json::to_vec(&(1u64,epoch,body)).unwrap(),
        2 => serde_json::to_vec(&json!({"schema":2,"epoch":epoch,"previous":epoch-1,"body":body})).unwrap(),
        _ => unreachable!(),
    };''')
    one("let (id,h,rows):(Hash,u64,Vec<Saved>)=serde_json::from_slice(&data).unwrap();",'''type Body=(Hash,u64,Vec<Saved>);
    let (id,h,rows):Body=match version {
        1 => {
            let (v,e,b):(u64,u64,Body)=serde_json::from_slice(&data).unwrap();
            assert_eq!((v,e),(1,epoch));
            b
        }
        2 => {
            let obj:Value=serde_json::from_slice(&data).unwrap();
            assert_eq!(obj.as_object().unwrap().len(),4);
            assert_eq!(obj["schema"],2);
            assert_eq!(obj["epoch"],epoch);
            assert_eq!(obj["previous"],epoch-1);
            serde_json::from_value(obj["body"].clone()).unwrap()
        }
        _ => unreachable!(),
    };''')
    one('"tag":tag,"before":statuses','"tag":tag,"epoch":epoch,"version":version,"before":statuses')
    one("sender:std::thread::JoinHandle<()>)","sender:std::thread::JoinHandle<()>,sent:std::sync::mpsc::Sender<u64>,step:u64,upgrade:bool)")
    one("let mut progress=Value::Null;","let mut progress=Vec::new();\n    let mut bookings=Vec::new();")
    one('''        if h==base+7 {
            (peer,progress)=replace_owner(peer,cfg,&mut live,&mut done,&view,&item.pending,anchor);
        }''','''        if checkpoint(h,base,step) {
            let epoch=progress.len() as u64+1;
            let version=if upgrade {epoch} else {1};
            let (node,p)=handover(peer,cfg,&mut live,&mut done,&view,&item.pending,anchor,epoch,version);
            progress.push(p);
            peer=node;
        }''')
    one("        trace.push(json!([h,",'''        let _=sent.send(h);
        bookings.push((item.booking,cpu_ticks()));
        trace.push(json!([h,''')
    one('''    sender.join().unwrap();''','''    sender.join().unwrap();
    assert_eq!(progress.len(),2);''')
    one('"trace":trace,"progress":progress','"trace":trace,"bookings":bookings,"progress":progress,"checked_cpu":cpu_ticks()')
    return (text+"\n"+(HERE/"credits.rs.in").read_text()).encode()
