// Wrapped only around the separate candidate clone's ordinary flush call.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum WorkerFlushVerdict {
    Accepted,
    MissingReceipt,
    CommitRejected,
    DeterministicRejected,
    Transient,
}

#[derive(Clone, Copy)]
struct WorkerFlushEvidence([bool; 6]);

impl WorkerFlushEvidence {
    fn original(self) -> WorkerFlushVerdict {
        let [commit,reveal,commit_hash,reveal_hash,commit_terminal,reveal_terminal]=self.0;
        if commit && reveal && commit_hash && reveal_hash {
            WorkerFlushVerdict::Accepted
        } else if commit && reveal && (!commit_hash || !reveal_hash) {
            WorkerFlushVerdict::MissingReceipt
        } else if !commit && commit_terminal {
            WorkerFlushVerdict::CommitRejected
        } else if commit_terminal || reveal_terminal {
            WorkerFlushVerdict::DeterministicRejected
        } else { WorkerFlushVerdict::Transient }
    }
}

#[cfg(test)]
impl WorkerFlushVerdict {
    fn from_shadow(frame: [u8; 5])->Option<Self> {
        if frame[1..]!=[0;4] { return None; }
        match frame[0] {
            0=>Some(Self::Accepted),1=>Some(Self::MissingReceipt),
            2=>Some(Self::CommitRejected),3=>Some(Self::DeterministicRejected),
            4=>Some(Self::Transient),_=>None,
        }
    }
}

fn worker_flush_verdict(evidence:WorkerFlushEvidence)->WorkerFlushVerdict {
    let original=evidence.original();
    #[cfg(test)]
    worker_flush_verdict_shadow::observe(evidence,original);
    original // Output is always the original Rust verdict, not a shadow result.
}

#[cfg(test)]
mod worker_flush_verdict_shadow {
    use super::{WorkerFlushEvidence,WorkerFlushVerdict};
    type FixedObserver=fn([u8;6])->Option<[u8;5]>;
    #[derive(Clone,Copy,Debug,Eq,PartialEq)]
    pub(super) enum Receipt{Equal,Unavailable,Invalid,Different}
    thread_local!{
        static ACTIVE:std::cell::Cell<Option<FixedObserver>>=const{std::cell::Cell::new(None)};
        static RECEIPT:std::cell::Cell<Option<Receipt>>=const{std::cell::Cell::new(None)};
    }
    pub(super) fn observe(evidence:WorkerFlushEvidence,old:WorkerFlushVerdict) {
        let Some(check)=ACTIVE.with(std::cell::Cell::get) else{return;};
        let marker=match check(evidence.0.map(u8::from)){
            None=>Receipt::Unavailable,
            Some(frame)=>match WorkerFlushVerdict::from_shadow(frame){
                Some(v) if v==old=>Receipt::Equal,
                Some(_)=>Receipt::Different,
                None=>Receipt::Invalid,
            }
        };
        RECEIPT.with(|value|value.set(Some(marker)));
    }
    pub(super) fn scoped<T>(check:FixedObserver,ordinary:impl FnOnce()->T)->(T,Option<Receipt>){
        ACTIVE.with(|value|{assert!(value.get().is_none());value.set(Some(check));});
        struct Reset;
        impl Drop for Reset {
            fn drop(&mut self){
                ACTIVE.with(|value|value.set(None));
                RECEIPT.with(|value|value.set(None));
            }
        }
        let _reset=Reset;
        let value=ordinary();
        (value,RECEIPT.with(std::cell::Cell::get))
    }
}

#[cfg(test)]
#[test]
fn worker_flush_candidate_shadow_cannot_select_ack(){
    use worker_flush_verdict_shadow::{scoped,Receipt};
    let directory=tempfile::tempdir().unwrap();
    let path=directory.path().join("ack.jsonl");
    let commit=AdapterExecResult{ok:true,rc:0,tx_hash:Some("commit-owned".into()),terminal:true};
    let reveal=AdapterExecResult{ok:true,rc:0,tx_hash:None,terminal:true};
    let run=||classify_flush_ack(&commit,&reveal,&path,90).unwrap();
    let expected=run();
    assert_eq!(expected.0,"failed");
    assert_eq!(expected.1,"missing_tx_hash_receipt");
    for (observer,receipt) in [
        ((|bits|{assert_eq!(bits,[1,1,1,0,1,1]);Some([1,0,0,0,0])})
            as fn([u8;6])->Option<[u8;5]>,Receipt::Equal),
        (|_|Some([0,0,0,0,0]),Receipt::Different),
        (|_|Some([20,0,0,0,0]),Receipt::Invalid),
        (|_|Some([1,1,0,0,0]),Receipt::Invalid),
        (|_|None,Receipt::Unavailable),
    ]{
        let (ordinary,seen)=scoped(observer,run);
        assert_eq!(ordinary,expected);
        assert_eq!(seen,Some(receipt));
    }
    assert!(!path.exists());
}
