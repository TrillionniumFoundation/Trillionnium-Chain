// Exact independent original Rust ledger observations; no HIA calls.
use std::io::{self, Read, Write};
use std::panic::{AssertUnwindSafe, catch_unwind};

mod original {
    include!(env!("TRNM_M15_LEDGER_ORIGINAL"));
}
use original::{GrowthPolicy, Identity, Ledger};
use rusqlite::ffi;

fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    let mut raw=Vec::new();io::stdin().read_to_end(&mut raw).unwrap();
    assert!(raw.len().is_multiple_of(64));
    let mut out=io::stdout().lock();
    for row in raw.chunks_exact(64) {
        let mut v=[0u64;8];
        for (x,b) in v.iter_mut().zip(row.chunks_exact(8)) {
            *x=u64::from_le_bytes(b.try_into().unwrap());
        }
        let [policy,failed,events,ops,denied,endpoint,slot_tag,water]=v;
        let mut l=Ledger::with_policy(if policy==0 {GrowthPolicy::ExactV1} else {assert_eq!(policy,1);GrowthPolicy::Reserve64KiBV2});
        let first=l.reserve_open("native.sqlite",true).unwrap();
        assert_eq!(first,0);l.bind(first,Identity{dev:7,ino:41},0,0,true).unwrap();
        let retained=l.lifecycle[0].clone();l.lifecycle.resize(events.try_into().unwrap(),retained);
        l.operations=ops;l.denied=denied;
        if failed!=0 {l.failed=Some("arbitrary pre-existing original failure".into());l.first_failure_code=Some(ffi::SQLITE_NOMEM);}
        let slot=match slot_tag {0=>1,1=>0,2=>usize::MAX,_=>panic!("oracle observation")};
        if slot_tag==1 {l.slots[0].as_mut().unwrap().receipt.high_water_bytes=water;}
        else {assert_eq!(water,0);}
        let event_before=l.lifecycle.len();
        let result=catch_unwind(AssertUnwindSafe(||l.reserve_growth(slot,endpoint)));
        let (action,status)=match result {
            Err(_)=>(4,0),
            Ok(Ok(()))=>(5,0),
            Ok(Err(ffi::SQLITE_IOERR)) if failed!=0 =>(0,10),
            Ok(Err(ffi::SQLITE_IOERR)) if slot_tag==0 =>(3,10),
            Ok(Err(ffi::SQLITE_FULL)) if l.failed.as_deref()==Some("bounded lifecycle evidence capacity") =>(1,13),
            Ok(Err(ffi::SQLITE_FULL)) if l.failed.as_deref()==Some("pre-growth inode length cap") =>(2,13),
            other=>panic!("unexpected original receipt outcome {other:?}"),
        };
        let observed_water=if slot_tag==1 {l.slots[0].as_ref().unwrap().receipt.high_water_bytes} else {0};
        let (flags,requested)=if l.lifecycle.len()==event_before+1 {
            let event=l.lifecycle.last().unwrap();assert_eq!(event.action,"reserve-growth");
            event.requested_endpoint.map_or((1,0),|request|(3,request))
        } else {assert_eq!(l.lifecycle.len(),event_before);(0,0)};
        for word in [l.operations,l.denied,action,observed_water,flags,requested,status] {out.write_all(&word.to_le_bytes()).unwrap();}
    }
}
