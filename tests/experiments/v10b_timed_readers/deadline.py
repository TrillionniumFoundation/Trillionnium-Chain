"""Generate three measured schedules with the same repeat confirmation queue."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_reader_overlap"))
import rollover as v
check,digest,BASE,previous,scaling=v.check,v.digest,v.BASE,v.previous,v.scaling
PIN="c9a128298dceb9b5ddd7ce4739f245a2590e124f4a001f05d2d7de5f51e58162"

QUEUE="""
#[derive(Default)]
struct Schedule {
    slots: Vec<(u64,u64,Batch)>,
    replies: Vec<Value>,
}

impl Schedule {
    fn enqueue(&mut self,ready:u64,group:&Batch) {
        for delay in [6u64,8] {
            self.slots.push((ready+delay*1_000_000_000,delay,group.clone()));
        }
        self.slots.sort_by_key(|(due,d,g)|(*due,*d,g.height));
    }
    fn wait(&self,anchor:Instant)->Option<Duration>{
        self.slots.first().map(|(due,_,_)|Duration::from_nanos(due.saturating_sub(ns(anchor))))
    }
    fn serve(&mut self,node:&Node,cfg:&Settings,view:&View,anchor:Instant,epoch:usize,old:bool) {
        let (due,delay,g)=self.slots.remove(0);
        let start=ns(anchor);
        assert!(start>=due);
        assert!(view.height>=g.height+6);
        let mut records=Vec::new();
        timed_read(node,&g,view,&mut records,cfg);
        assert!(records[0][3]==true);
        let end=ns(anchor);
        self.replies.push(json!([due,delay,epoch,old,start,end,records[0]]));
    }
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
    i=s.index("fn check_response(")
    j=s.index("fn catchup(",i)
    reader=s[i:j].replace("fn check_response(","fn timed_read(")
    reader=reader.replace("expected:&[Vec<u8>],","").replace(
        "    assert_eq!(encoded.as_slice(),expected[records.len()].as_slice());","")
    change("struct Batch {","#[derive(Clone)]\nstruct Batch {")
    change("struct View {","#[derive(Clone)]\nstruct View {")
    change("fn replace_owner(",reader+QUEUE+"\nfn replace_owner(")
    change("store:&mut String,copy:bool)","store:&mut String,copy:bool,serve:bool,q:&mut Schedule)")
    change("        let next=format!", """        let keeper=if serve {
            let config=cfg.clone();
            let fixed=view.clone();
            let mut queue=std::mem::take(q);
            let epoch=window as usize+1;
            let (done,finish)=std::sync::mpsc::channel::<()>();
            let task=std::thread::spawn(move || {
                while let Some(left)=queue.wait(anchor) {
                    if finish.recv_timeout(left).is_ok(){break;}
                    queue.serve(&node,&config,&fixed,anchor,epoch,true);
                }
                (node,queue)
            });
            (None,Some((done,task)))
        } else {
            (Some(node),None)
        };
        let next=format!""")
    change("(Some(node),size,fields[1].to_owned())","(Some(keeper),size,fields[1].to_owned())")
    change("    if let Some(retiring)=old.as_ref() {","""    let old=old.map(|(owner,worker)| {
        if let Some((done,task))=worker {
            let _=done.send(());
            let (node,pending)=task.join().unwrap();
            *q=pending;
            node
        } else {
            owner.unwrap()
        }
    });
    if let Some(retiring)=old.as_ref() {""")
    change('assert!(mode=="serial" || mode=="copy");',
        '''assert!(mode=="serial" || mode=="copy" || mode=="serve");
    let mut q=Schedule::default();''')
    change('base_tip,&mut store,mode=="copy");','base_tip,&mut store,mode!="serial",mode=="serve",&mut q);')
    change("        let item=rx.recv().unwrap();","""        let item=loop {
            if let Some(left)=q.wait(anchor) {
                if !left.is_zero(){
                    match rx.recv_timeout(left) {
                        Ok(item)=>break item,
                        Err(std::sync::mpsc::RecvTimeoutError::Disconnected)=>panic!("missing packet"),
                        Err(std::sync::mpsc::RecvTimeoutError::Timeout)=>{}
                    }
                }
                let view=View{tip:prior,height:h-1,work:2*(h-1),generation:h-1,
                              now:cfg.genesis_time()+10*(h-1)};
                q.serve(&peer,cfg,&view,anchor,switches.len()+1,false);
            } else {
                break rx.recv().unwrap();
            }
        };""")
    change("                    for (tx,_) in &request.queries { assert!(done.insert(*tx)); }",
        """                    for (tx,_) in &request.queries { assert!(done.insert(*tx)); }
                    q.enqueue(item.ready,request);""")
    change("    let expected=peer.read_active().unwrap();","""    let final_view=View{tip:prior,height:last,work:2*last,generation:last,
                        now:cfg.genesis_time()+10*last};
    while let Some(left)=q.wait(anchor){
        if !left.is_zero(){std::thread::sleep(left);}
        q.serve(&peer,cfg,&final_view,anchor,switches.len()+1,false);
    }
    assert_eq!(q.replies.len(),2*live.len());
    let replies_complete=ns(anchor);
    let expected=peer.read_active().unwrap();""")
    change('"checked":checked,"distinct":ids.len()', '''"checked":checked,"distinct":ids.len(),
          "requests":q.replies,"served":replies_complete''')
    return s.encode()
