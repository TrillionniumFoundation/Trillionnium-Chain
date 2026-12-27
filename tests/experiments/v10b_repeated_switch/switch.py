"""Five clean handovers while producing new blocks. Use the existing native store."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_retained_stream"))
import rolling_store as retained
check,digest=retained.check,retained.digest
BASE,previous,scaling=retained.BASE,retained.previous,retained.scaling
PIN="ecc9203d2796eff8f44c42097fc6000382746f29c8e876c12a0f389207646c89"


def generate():
    data=retained.generate()
    check(digest(data)==retained.PIN,"retained caller")
    s=data.decode()
    def change(old,new,count=1):
        nonlocal s
        check(s.count(old)==count,"unique source "+old)
        s=s.replace(old,new)
    change("    let mut source=open(\"producer\",&cfg,false,8);",
       """    let compact=std::env::args().nth(9).unwrap()=="window";
    let mut source=open("producer",&cfg,false,8);""")
    change("if h==base+7 {","if (h-base)%16==7 {",2)
    change("for item in &batches { retain_expected(&source,item,now,&mut pending); }",
        """let omit=if compact {batches.len()-7} else {0};
            for item in &batches[omit..] { retain_expected(&source,item,now,&mut pending); }""")
    change("view:&View,control:&[Vec<u8>],anchor:Instant) -> (Node,Value)",
        """view:&View,control:&[Vec<u8>],anchor:Instant,base:u64,archive:&[(Hash,Vec<u8>)],
                 compact:bool) -> (Node,Value)""")
    change("""    assert_eq!(live.len(),7);
    assert_eq!(control.len(),live.len());
    assert_eq!(done.len(),live[0].queries.len());""","""    let window=(view.height-base)/16;
    let total=window as usize*10+7;
    let omit=if compact {total-7} else {0};
    assert_eq!(live.len(),total);
    assert_eq!(control.len(),total-omit);
    assert_eq!(done.len(),(total-6)*live[0].queries.len());
    let committed=digest(&serde_json::to_vec(&done).unwrap());""")
    change("for (index,item) in live.iter().enumerate() {","for (index,item) in live[omit..].iter().enumerate() {")
    change("assert_eq!(statuses[index][3],index==0);","assert_eq!(statuses[index][3],index+omit<total-6);")
    change("done.contains(tx)==(index==0)","done.contains(tx)==(index+omit<total-6)")
    change("&(view.tip,view.height,saved)","&(view.tip,view.height,&committed,saved)")
    change("let (id,h,rows):(Hash,u64,Vec<Saved>)=","let (id,h,seal,rows):(Hash,u64,String,Vec<Saved>)=")
    change("""    let mut recovered=Vec::new();
    for (i,(height,including_work,unit,queries,body)) in rows.into_iter().enumerate() {
        assert_eq!(height,h-6+i as u64);""","""    assert_eq!(seal,committed);
    let mut scanned=0;
    // The test archive supplies the block identifiers and an independent byte comparison.
    // Rebuild omitted batches from actual packets on the reopened receiver.
    if compact {
        for older in base+1..=base+16*window {
            let (block,raw)=&archive[older as usize-1];
            let stored=node.packet(*block).unwrap();
            assert_eq!(stored.encode().unwrap(),*raw);
            assert_eq!(stored.id().unwrap(),*block);
            assert_eq!(stored.header.height,older);
            assert_eq!(stored.header.parent,archive[older as usize-2].0);
            scanned+=raw.len();
            if (older-1)%16<10 {
                let item=collect_batch(&stored,*block,2*older,2);
                for (tx,_) in &item.queries {assert!(done.insert(*tx));}
                live.push(item);
            } else {
                assert!(stored.transactions.is_empty());
            }
        }
    }
    assert_eq!(live.len(),omit);
    let rebuilt=ns(anchor);
    let mut recovered=Vec::new();
    for (i,(height,including_work,unit,queries,body)) in rows.into_iter().enumerate() {
        let n=(i+omit) as u64;
        assert_eq!(height,base+1+16*(n/10)+n%10);""")
    change("    assert_eq!(done.len(),live[0].queries.len());",
        """    assert_eq!(done.len(),(total-6)*live[0].queries.len());
    assert_eq!(live.len(),total);
    assert_eq!(digest(&serde_json::to_vec(&done).unwrap()),committed);""")
    change('"tag":tag,"before":statuses,"after":recovered',
        '''"tag":tag,"before":statuses,"after":recovered,"committed":committed,
                 "height":h,"restored":rebuilt,"historical_bytes":scanned,"omitted":omit''')
    change("let mut progress=Value::Null;",'''let mut switches=Vec::new();
    let mode=std::env::args().nth(9).unwrap();
    assert!(mode=="window" || mode=="full");
    let compact=mode=="window";''')
    change('''            (peer,progress)=replace_owner(peer,cfg,&mut live,&mut done,&view,&item.pending,anchor);''',
        '''            let progress;
            (peer,progress)=replace_owner(peer,cfg,&mut live,&mut done,&view,&item.pending,
                                          anchor,base,&archive,compact);
            switches.push(progress);''')
    change('"progress":progress,"closed":closed',
        '"progress":switches[0],"switches":switches,"mode":mode,"closed":closed')
    return s.encode()
