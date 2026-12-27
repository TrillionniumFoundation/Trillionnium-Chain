"""Place a real owner close and readback inside the original rolling development caller."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_rolling_catchup"))
import rolling as stream
check,digest=stream.check,stream.digest
BASE,previous,scaling=stream.BASE,stream.previous,stream.scaling
PIN="8d4120375cdeae41e30e0555c88984813bb8cf2a7ea5c14706906639f86cb5c8"


def generate():
    data=stream.generate()
    check(digest(data)==stream.PIN,"rolling control")
    s=data.decode()
    a=s.index("    let started=Instant::now();",s.index("fn catchup("))
    b=s.index("    for (idx,(id,bytes)) in archive.iter().enumerate() {",a)
    c=s.index("    let bindings=counters(&node);",b)
    z=s.index("    assert_eq!(observed.len()",c)
    prefix=s[b:c].replace("in archive.iter().enumerate()","in archive.iter().enumerate().take(cut as usize)")
    suffix=s[b:c].replace("in archive.iter().enumerate()","in archive.iter().enumerate().skip(cut as usize)")
    controls=s[c:z]
    sealed=controls.replace("[n,0,n,0,0]","[cut,0,cut,0,0]")
    live=controls.replace("[n,0,n,0,0]","[n-cut,0,n-cut,0,0]")
    first=s[:a]+'''    let cut:u64=args[8].parse().unwrap();
    assert!(cut>0 && cut<=n);
    let primed=Instant::now();
    let mut node=open("joining",cfg,true,workers);
    let started=primed;
    let initial=counters(&node);
    let prime_open=ns(started);
'''+prefix+sealed+'''    assert_eq!(observed.len() as u64,size*loaded(cut.saturating_sub(6)));
    let prime_bindings=bindings;
    let delivered=responses.len();
    drop(node);
    let prime_closed=ns(primed);
'''
    reopen='''    let live_open=ns(started);
    let mut prior_id=cfg.genesis();
    let mut score=0u64;
    for (idx,(id,bytes)) in archive.iter().take(cut as usize).enumerate() {
        let packet=node.packet(*id).unwrap();
        assert_eq!(packet.encode().unwrap(),*bytes);
        assert_eq!(packet.id().unwrap(),*id);
        assert_eq!(packet.header.parent,prior_id);
        assert_eq!(packet.header.height,idx as u64+1);
        assert_eq!(packet.header.timestamp,cfg.genesis_time()+10*packet.header.height);
        score+=number(&consensus::required_work(packet.header.target).unwrap().bytes());
        prior_id=*id;
    }
    assert_eq!((prior_id,score),(tip,work));
    let state=node.read_active().unwrap();
    assert_eq!(state,states[cut as usize-1]);
    let stats=node.stats().unwrap();
    assert_eq!(stats["production_activation"],false);
    assert_eq!(stats["tip"],hex::encode(tip));
    assert_eq!(stats["height"],cut);
    assert_eq!(number(&hex::decode(stats["chainwork_hex"].as_str().unwrap()).unwrap()),work);
    ledger(&state.2,cut,size,&archive[..cut as usize-1],cfg.genesis());
'''
    final=s[z:].replace('json!({"opened":opened,"rows":rows',
                '''json!({"opened":opened,"rows":rows,
           "prior":[cut,prime_open,prime_closed,delivered as u64,live_open],
           "previous_bindings":prime_bindings''')
    return (first+s[a:b].replace("    let initial=counters(&node);",reopen+"    let initial=counters(&node);")
            +suffix+live+final).encode()
