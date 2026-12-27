"""Render an external native observer for delivery of exact historical replies."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reader_overlap"))
import rollover as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="efdc31f9970310ae3c9a9ec25743883801fd4b0b520b0db50255c6ad1005f42a"

RECEIPTS="""
struct Frozen {
    origin:u64,
    tip:Hash,
    ready:u64,
    sent:u64,
    payload:Vec<u8>,
    record:Value,
}

#[derive(Default)]
struct Delivery {
    pending: Vec<(u64,u64,std::sync::Arc<Frozen>)>,
    replies: Vec<Value>,
}

impl Delivery {
    fn add(&mut self,entry:Frozen) {
        let arc=std::sync::Arc::new(entry);
        for delay in [6u64,8] {
            self.pending.push((arc.ready+delay*1_000_000_000,delay,arc.clone()));
        }
        self.pending.sort_by_key(|(due,d,g)|(*due,*d,g.origin));
    }
    fn wait(&self,anchor:Instant)->Option<Duration>{
        self.pending.first().map(|(due,_,_)|Duration::from_nanos(due.saturating_sub(ns(anchor))))
    }
    fn deliver(&mut self,anchor:Instant) {
        let (due,delay,g)=self.pending.remove(0);
        let start=ns(anchor);
        assert!(start>=due && start>=g.sent);
        let output=g.payload.clone();
        let fingerprint=digest(&output);
        assert_eq!(output.len() as u64,g.record[5].as_u64().unwrap());
        assert_eq!(g.record[0],g.origin);
        assert_eq!(g.record[1],g.origin+6);
        assert_eq!(g.record[3],true);
        assert_eq!(fingerprint,g.record[6].as_str().unwrap());
        assert_eq!(output.as_slice(),g.payload.as_slice());
        let end=ns(anchor);
        self.replies.push(json!([due,delay,g.sent,hex::encode(g.tip),start,end,g.record]));
    }
    fn finish(mut self,anchor:Instant)->Vec<Value>{
        while let Some(left)=self.wait(anchor){
            if !left.is_zero(){std::thread::sleep(left);}
            self.deliver(anchor);
        }
        self.replies
    }
}

fn background(rx:std::sync::mpsc::Receiver<Frozen>,anchor:Instant)->Vec<Value>{
    use std::sync::mpsc::{TryRecvError,RecvTimeoutError};
    let mut q=Delivery::default();
    loop {
        match rx.try_recv(){
            Ok(g)=>{q.add(g);continue;},
            Err(TryRecvError::Disconnected)=>break,
            Err(TryRecvError::Empty)=>{}
        }
        if let Some(left)=q.wait(anchor) {
            if left.is_zero(){q.deliver(anchor);continue;}
            match rx.recv_timeout(left) {
                Ok(g)=>q.add(g),
                Err(RecvTimeoutError::Disconnected)=>break,
                Err(RecvTimeoutError::Timeout)=>q.deliver(anchor)
            }
        } else {
            match rx.recv(){Ok(g)=>q.add(g),Err(_)=>break}
        }
    }
    q.finish(anchor)
}
"""


def generate():
    data=v.generate()
    check(digest(data)==v.PIN,"overlap source")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement "+a[:40])
        s=s.replace(a,b)
    change("records:&mut Vec<Value>,cfg:&Settings) {","records:&mut Vec<Value>,cfg:&Settings) -> Vec<u8> {")
    change("encoded.len(),digest(&encoded)]));\n}\n\nfn catchup(",
           "encoded.len(),digest(&encoded)]));\n    encoded\n}\n\nfn catchup(")
    change("fn replace_owner(",RECEIPTS+"\nfn replace_owner(")
    change('assert!(mode=="serial" || mode=="copy");',
        '''assert!(mode=="inline" || mode=="worker");
    let mut schedule=Delivery::default();
    let (queue,consumer)=std::sync::mpsc::sync_channel::<Frozen>(2);
    let worker=if mode=="worker" {
        Some(std::thread::spawn(move || background(consumer,anchor)))
    } else {None};''')
    change('base_tip,&mut store,mode=="copy");','base_tip,&mut store,true);')
    change("        let item=rx.recv().unwrap();","""        let item=loop {
            if let Some(left)=schedule.wait(anchor) {
                if !left.is_zero(){
                    match rx.recv_timeout(left) {
                        Ok(item)=>break item,
                        Err(std::sync::mpsc::RecvTimeoutError::Disconnected)=>panic!("missing packet"),
                        Err(std::sync::mpsc::RecvTimeoutError::Timeout)=>{}
                    }
                }
                schedule.deliver(anchor);
            } else {
                break rx.recv().unwrap();
            }
        };""")
    change("        let mut answers=Vec::new();\n        for depth",
           "        let mut frozen=None;\n        let mut answers=Vec::new();\n        for depth")
    change("                check_response(&peer,request,&view,&item.controls,&mut answers,cfg);",
           "                let payload=check_response(&peer,request,&view,&item.controls,&mut answers,cfg);")
    change("                    for (tx,_) in &request.queries { assert!(done.insert(*tx)); }",
        """                    frozen=Some((request.height,payload,answers.last().unwrap().clone()));
                    for (tx,_) in &request.queries { assert!(done.insert(*tx)); }""")
    change("        let verified=ns(anchor);","""        let verified=ns(anchor);
        if let Some((origin,payload,record))=frozen {
            let entry=Frozen{origin,tip:item.id,ready:item.ready,sent:ns(anchor),payload,record};
            if worker.is_some(){queue.send(entry).unwrap();}else{schedule.add(entry);}
        }""")
    change("    let expected=peer.read_active().unwrap();","""    drop(queue);
    let replies=if let Some(hand)=worker{hand.join().unwrap()}else{schedule.finish(anchor)};
    assert_eq!(replies.len(),2*live.len());
    let replies_complete=ns(anchor);
    let expected=peer.read_active().unwrap();""")
    change('"checked":checked,"distinct":ids.len()', '''"checked":checked,"distinct":ids.len(),
          "requests":replies,"served":replies_complete''')
    return s.encode()
