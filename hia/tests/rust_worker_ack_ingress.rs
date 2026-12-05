// Disposable Worker qualification only; never a production ingress owner.
#[cfg(test)]
fn hia_worker_ingress_transition(current: &str, to: trnm_types::RequestStatus) -> Result<String> {
    use trnm_types::RequestStatus;
    let Ok(mode)=std::env::var("TRNM_TEST_ACK_PUBLISH") else {
        return transition_request_status(current,to);
    };
    if !matches!(mode.as_str(),"ingress-capture"|"ingress-native"|"cas-capture"|"cas-native"|"compose-capture"|"compose-native") {
        return transition_request_status(current,to);
    }
    if current.len()>64 {
        println!("HIA_ACK_PUB_FALLBACK {}",current.len());
        return transition_request_status(current,to);
    }
    let target=match to {
        RequestStatus::RevealSubmitted=>3, RequestStatus::Rejected=>4,
        RequestStatus::FailedSubmission=>6, _=>panic!("non-flush target"),
    };
    fn request(op:u8,from:u8,to:u8,text:&str)->Vec<u8>{
        let mut raw=b"RQS1".to_vec();
        raw.extend([op,from,to,0]); raw.extend((text.len() as u64).to_le_bytes());
        raw.extend(text.as_bytes());
        println!("HIA_ACK_PUB_IN {}",hex::encode(&raw));
        raw
    }
    fn code(value:RequestStatus)->u8 {
        match value {
            RequestStatus::Open=>0, RequestStatus::Assigned=>1, RequestStatus::CommitQueued=>2,
            RequestStatus::RevealSubmitted=>3, RequestStatus::Rejected=>4,
            RequestStatus::FailedAdapter=>5, RequestStatus::FailedSubmission=>6,
        }
    }
    fn result(raw:&[u8])->(u64,u8,&str) {
        assert_eq!(&raw[..8],b"RQSR0001");
        let word=|at:usize|u64::from_le_bytes(raw[at..at+8].try_into().unwrap());
        let total=64+word(40)+word(48)+word(56);
        assert_eq!(total as usize,raw.len());
        let display=std::str::from_utf8(&raw[64..64+word(40) as usize]).unwrap();
        (word(8),u8::try_from(word(16)).unwrap(),display)
    }
    let parse=request(0,0,0,current);
    if matches!(mode.as_str(),"ingress-capture"|"cas-capture"|"compose-capture") {
        let original=transition_request_status(current,to);
        if let Ok(from)=RequestStatus::parse(current) {request(2,code(from),target,"");}
        return original;
    }
    let parsed=crate::hia_ack_live_request("I",&parse);
    let (kind,from,display)=result(&parsed);
    if kind==1 { return Err(anyhow::anyhow!("{}",display)); }
    assert_eq!(kind,0);
    assert!(from<=6);
    let evaluated=crate::hia_ack_live_request("I",&request(2,from,target,""));
    let (kind,got_from,display)=result(&evaluated);
    assert_eq!(got_from,from);
    match kind {
        0=>Ok(display.to_owned()),
        2=>Err(anyhow::anyhow!("{}",display)),
        _=>panic!("invalid bounded native ingress transition variant"),
    }
}

#[cfg(test)]
#[test]
fn hia_worker_original_ack_ingress_owner() {
    if !matches!(std::env::var("TRNM_TEST_ACK_PUBLISH").as_deref(),
        Ok("ingress-capture"|"ingress-native")) { return; }
    use crate::{load_ack_records, load_ingress_records, worker_journal, RC_OK, RC_NONCE_REJECTED};
    use sha2::{Digest,Sha256};
    fn row(task:u64,id:&str,status:&str)->crate::MessageIngressRecord{
        serde_json::from_value(serde_json::json!({
            "request_id":id,"task_id":task,"channel":"test","user_id":"owner",
            "session_id":"test","text":"normal fixture","idempotency_key":id,
            "status":status,"created_at_unix_ms":1,"commit_tx_hash":"commit-old",
            "reveal_tx_hash":"reveal-old","resolution_code":"original",
            "verifier_status":"original"
        })).unwrap()
    }
    let root=tempfile::tempdir().unwrap();
    let oversized=" ".repeat(65)+"commit-queued";
    let cases=[
        ("accepted","idempotent_ok","REVEAL_SUBMITTED","commit-queued",
            Some("  commit queued\u{3000}"),None),
        ("rejected","commit_rejected_skip_reveal","REJECTED","commit queued",None,None),
        ("failed","missing_tx_hash_receipt","FAILED_SUBMISSION","COMMIT_QUEUED",None,None),
        ("accepted","idempotent_ok","REVEAL_SUBMITTED","commit-queued",Some("REJECTED"),
            Some("illegal request status transition: REJECTED -> REVEAL_SUBMITTED (code=RequestStateInvalidTransition)")),
        ("accepted","idempotent_ok","REVEAL_SUBMITTED","unfamiliar",None,
            Some("unknown request state: unfamiliar")),
        ("accepted","idempotent_ok","REVEAL_SUBMITTED",oversized.as_str(),None,None),
    ];
    for (i,(status,reason,next,initial,second,error)) in cases.into_iter().enumerate(){
        let dir=root.path().join(i.to_string()); std::fs::create_dir(&dir).unwrap();
        let ingress=dir.join("ingress.jsonl");
        let ack=dir.join("ack.jsonl");
        let event=dir.join("event.jsonl");
        let progress=dir.join("progress.jsonl");
        let task=70+i as u64;
        let mut snapshot=load_ingress_snapshot(&ingress).unwrap();
        snapshot.push(row(task,"first",initial));
        snapshot.push(row(task+100,"other","ASSIGNED"));
        if let Some(state)=second {snapshot.push(row(task,"second",state));}
        save_ingress_snapshot(&ingress,&snapshot).unwrap();
        let before=std::fs::read(&ingress).unwrap();
        let unrelated=serde_json::to_value(&snapshot[1]).unwrap();
        let rec=SubmissionRecord{ts_unix_ms:1,task_id:task,worker:"fixture".into(),nonce:Some(task),
            commit_hash:"fixture-commit".into(),result_hash:"fixture-reveal".into(),salt_hex:"fixture-salt".into(),
            commit_cmd:String::new(),reveal_cmd:String::new()};
        let c=(status!="rejected").then(||"commit-current".to_owned());
        let r=(status=="accepted").then(||"reveal-current".to_owned());
        let mut outcomes=vec![AdapterExecResult{ok:status!="rejected",
            rc:if status=="rejected"{RC_NONCE_REJECTED}else{RC_OK},tx_hash:c.clone(),terminal:true}];
        if status!="rejected" { outcomes.push(AdapterExecResult{ok:true,rc:RC_OK,tx_hash:r.clone(),terminal:true}); }
        HIA_RESULTS.with(|pending|*pending.borrow_mut()=outcomes);
        let mut acked=HashSet::new();
        let action=process_submission_record(&rec,&ingress,true,true,"private-owned-ack-fixture",0,0,1000,
            &ack,&event,&progress,"fixed-ingress-run",||7,&mut acked);
        HIA_RESULTS.with(|pending|assert!(pending.borrow().is_empty()));
        let rows=load_ack_records(&ack).unwrap();
        assert_eq!(rows.len(),1);
        assert_eq!(rows[0].task_id,task);
        assert_eq!(rows[0].status,status);
        assert_eq!(rows[0].reason_code.as_deref(),Some(reason));
        assert_eq!(rows[0].commit_tx_hash,c);
        assert_eq!(rows[0].reveal_tx_hash,r);
        assert_eq!(acked.contains(&task),error.is_none()&&status=="accepted");
        let raw=std::fs::read(&ingress).unwrap();
        let steps=worker_journal::read::<serde_json::Value>(&progress).unwrap();
        assert_eq!(steps[0]["state"],"processing");
        if let Some(err)=error{
            assert_eq!(action.unwrap_err().to_string(),err);
            assert_eq!(raw,before); // ACK is already durable; only ingress did not replace.
            assert_eq!(steps.len(),1);
            assert!(!event.exists());
        } else {
            assert!(matches!(action.unwrap(),FlushRecordOutcome::Processed));
            let closed=load_ingress_records(&ingress).unwrap();
            assert_eq!(closed.len(),snapshot.len());
            assert_eq!(serde_json::to_value(&closed[1]).unwrap(),unrelated);
            let mut expected=Vec::new();
            for original in snapshot.iter(){
                let mut row=original.clone();
                if row.task_id==task{
                    row.status=next.into();
                    row.commit_tx_hash=c.clone();
                    row.reveal_tx_hash=r.clone();
                    row.verifier_status=Some(status.into());
                    row.resolution_code=Some(reason.into());
                }
                serde_json::to_writer(&mut expected,&row).unwrap();
                expected.push(b'\n');
            }
            assert_eq!(raw,expected);
            assert_eq!(steps.len(),2);
            let final_state=match status{"accepted"=>"done","rejected"=>"rejected",_=>"failed"};
            assert_eq!(steps[1]["state"],final_state);
            let events=worker_journal::read::<serde_json::Value>(&event).unwrap();
            assert_eq!(events.len(),1);
            assert_eq!(events[0]["event_type"],"ack_written");
            assert_eq!(events[0]["status"],status);
            assert_eq!(events[0]["reason_code"],reason);
        }
        println!("HIA_ACK_PUB_OUT {i}:{status}:{reason}:{}:{}",
            hex::encode(Sha256::digest(raw)),error.unwrap_or("-"));
    }
}
