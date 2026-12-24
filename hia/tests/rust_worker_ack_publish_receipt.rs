// Test-only leaf appended to the exact frozen flush owner.
#[cfg(test)] thread_local! {
    static HIA_RESULTS: std::cell::RefCell<Vec<AdapterExecResult>> =
        const { std::cell::RefCell::new(Vec::new()) };
}
#[cfg(test)]
fn hia_ack_fixture_run(adapter:&str,args:&[String],retries:u32,backoff:u64,timeout:std::time::Duration)->Result<AdapterExecResult>{
    if std::env::var_os("TRNM_TEST_ACK_PUBLISH").is_none(){
        return run_adapter_with_retry_bounded(adapter,args,retries,backoff,timeout);
    }
    if hia_worker_real_child_mode() {
        assert!(std::env::var("TRNM_TEST_ACK_PUBLISH").is_ok_and(|mode|
            matches!(mode.as_str(),"compose-capture"|"compose-native")));
        HIA_RESULTS.with(|p|assert!(p.borrow().is_empty()));
        let (program,base)=crate::parse_command_spec(adapter)?;
        assert_eq!(program,"python3");
        assert_eq!(base.len(),5);
        assert_eq!(&base[..3],&["-I","-S","-B"]);
        assert!(std::path::Path::new(&base[3]).ends_with("worker-owned-flush-fixture.py"));
        assert!(std::path::Path::new(&base[4]).is_absolute());
        return run_adapter_with_retry_bounded(adapter,args,retries,backoff,timeout);
    }
    assert_eq!(adapter,"private-owned-ack-fixture");
    HIA_RESULTS.with(|p| {
        let mut p=p.borrow_mut();
        assert_eq!(args[0],if args.len()==5{"commit"}else{"reveal"});
        assert!(!p.is_empty());
        Ok(p.remove(0))
    })
}
#[cfg(test)]
fn hia_ack_publish_stage(current:Option<String>,prior:Option<String>,rc:i32)->Option<String>{
    let Ok(mode)=std::env::var("TRNM_TEST_ACK_PUBLISH") else{return stage_tx_hash_for_ack(current,prior,rc);};
    if mode.starts_with("verdict-") || mode.starts_with("ingress-") || mode.starts_with("cas-"){return stage_tx_hash_for_ack(current,prior,rc);}
    let mut choose=vec![0]; choose.extend(rc.to_le_bytes());
    choose.extend([u8::from(current.is_some()),u8::from(prior.is_some())]);
    fn report(raw:&[u8]){println!("HIA_ACK_PUB_IN {}",hex::encode(raw));}
    fn prior_request(value:&str)->Option<Vec<u8>>{
        if value.len()>8192 { println!("HIA_ACK_PUB_FALLBACK {}",value.len());return None; }
        let mut raw=vec![1];raw.extend_from_slice(value.as_bytes());report(&raw);Some(raw)
    }
    report(&choose);
    if matches!(mode.as_str(),"capture"|"compose-capture"){
        if current.is_none() && is_idempotent_duplicate_ok(rc){
            if let Some(ref old)=prior {prior_request(old);}
        }
        return stage_tx_hash_for_ack(current,prior,rc);
    }
    assert!(matches!(mode.as_str(),"native"|"compose-native"));
    let choice=crate::hia_ack_live_request("P",&choose);
    assert_eq!(&choice[1..],&[0,0,0,0]);
    match choice[0] {
        0=>None,
        1=>Some(current.expect("original current receipt")),
        2=>{
            let old=prior.expect("original previous receipt");
            let Some(raw)=prior_request(&old) else {
                return stage_tx_hash_for_ack(current,Some(old),rc);
            };
            let out=crate::hia_ack_live_request("P",&raw);
            let start=u16::from_le_bytes(out[1..3].try_into().unwrap()) as usize;
            let n=u16::from_le_bytes(out[3..5].try_into().unwrap()) as usize;
            if out[0]==0 {assert_eq!((start,n),(0,0));None}
            else {assert_eq!(out[0],3);assert!(n>0);Some(old.get(start..start.checked_add(n).unwrap()).unwrap().to_owned())}
        }
        _=>panic!("invalid private publication selection"),
    }
}
#[cfg(test)]
fn hia_ack_fixture_verdict(flags:[bool;6])->Option<u8>{
    let raw=flags.map(u8::from);
    match std::env::var("TRNM_TEST_ACK_PUBLISH").as_deref() {
        Ok("verdict-capture"|"compose-capture")=>{println!("HIA_ACK_PUB_IN {}",hex::encode(raw));None}
        Ok("verdict-native"|"compose-native")=>{
            println!("HIA_ACK_PUB_IN {}",hex::encode(raw));
            let answer=crate::hia_ack_live_request("V",&raw);
            assert!(answer[0]<=4);
            assert_eq!(&answer[1..],&[0,0,0,0]);
            Some(answer[0])
        }
        _=>None,
    }
}
#[cfg(test)]
#[test]
fn hia_worker_original_ack_publication_owner(){
    let Ok(mode)=std::env::var("TRNM_TEST_ACK_PUBLISH") else{return;};
    assert!(matches!(mode.as_str(),"capture"|"native"|"verdict-capture"|"verdict-native"));
    let verdict=mode.starts_with("verdict-");
    use crate::{load_ack_records,worker_journal,RC_DUPLICATE,RC_OK};
    use sha2::{Digest,Sha256};
    fn fixed(rc:i32, hash:Option<&str>)->AdapterExecResult{
        AdapterExecResult{ok:rc==RC_OK,rc,tx_hash:hash.map(ToOwned::to_owned),terminal:rc!=7}
    }
    let scratch=tempfile::tempdir().unwrap();
    let large="x".repeat(8193);
    let cases=[
      (RC_DUPLICATE,None,"  prior opaque  ",RC_OK,Some("fresh reveal"),"older reveal",
       "accepted","idempotent_ok",Some("prior opaque"),Some("fresh reveal")),
      (RC_OK,Some("fresh commit"),"old commit",RC_DUPLICATE,None,"  prior reveal  ",
       "accepted","idempotent_ok",Some("fresh commit"),Some("prior reveal")),
      (RC_OK,Some("fresh commit"),"old commit",RC_OK,None,"older reveal",
       "failed","missing_tx_hash_receipt",Some("fresh commit"),None),
      (RC_DUPLICATE,None,large.as_str(),RC_OK,Some("fresh reveal"),"prior reveal",
       "accepted","idempotent_ok",Some(large.as_str()),Some("fresh reveal")),
      (8,None,"prior commit",8,None,"prior reveal",
       "rejected","commit_rejected_skip_reveal",None,None),
      (RC_OK,Some("fresh commit"),"old commit",8,None,"prior reveal",
       "rejected","deterministic_rejection",Some("fresh commit"),None),
      (RC_OK,Some("transient commit"),"prior commit",7,None,"prior reveal",
       "failed","retry_exhausted_or_transient",Some("transient commit"),None)
    ];
    for (i,(rc_c,live_c,old_c,rc_r,live_r,old_r,status,reason,want_c,want_r)) in cases.into_iter().take(if verdict {7} else {4}).enumerate(){
      let rec=SubmissionRecord{ts_unix_ms:1,task_id:40+i as u64,worker:"fixture".into(),nonce:Some(43),
        commit_hash:"fixture-commit".into(),result_hash:"fixture-reveal".into(),salt_hex:"fixture-salt".into(),
        commit_cmd:String::new(),reveal_cmd:String::new()};
      let ack=scratch.path().join(format!("ack-{i}.jsonl"));
      let progress=scratch.path().join(format!("progress-{i}.jsonl"));
      let event=scratch.path().join(format!("event-{i}.jsonl"));
      let ingress=scratch.path().join("unused-ingress.jsonl");
      append_ack(&ack,rec.task_id,"failed",Some(old_c.into()),Some(old_r.into()),Some("prior-only".into()),Some("earlier".into())).unwrap();
      let mut commit=fixed(rc_c,live_c);
      if i==6 {commit.terminal=false;}
      let mut results=vec![commit];
      if rc_c==RC_OK || rc_c==RC_DUPLICATE {results.push(fixed(rc_r,live_r));}
      HIA_RESULTS.with(|pending| *pending.borrow_mut()=results);
      let mut acknowledged=HashSet::new();
      let outcome=process_submission_record(&rec,&ingress,false,true,"private-owned-ack-fixture",0,0,1000,
          &ack,&event,&progress,"fixed-publish-run",||7,&mut acknowledged).unwrap();
      assert!(matches!(outcome,FlushRecordOutcome::Processed));
      HIA_RESULTS.with(|pending| assert!(pending.borrow().is_empty()));
      let records=load_ack_records(&ack).unwrap();
      assert_eq!(records.len(),2);
      let current=&records[1];
      assert_eq!(current.task_id,rec.task_id);
      assert_eq!(current.status,status);
      assert_eq!(current.reason_code.as_deref(),Some(reason));
      assert_eq!(current.run_id.as_deref(),Some("fixed-publish-run"));
      assert_eq!(current.commit_tx_hash.as_deref(),want_c);
      assert_eq!(current.reveal_tx_hash.as_deref(),want_r);
      assert_eq!(acknowledged.contains(&rec.task_id),status=="accepted");
      let events=worker_journal::read::<serde_json::Value>(&event).unwrap();
      assert_eq!(events.len(),1);
      assert_eq!(events[0]["event_type"],"ack_written");
      assert_eq!(events[0]["reason_code"],reason);
      assert_eq!(events[0]["status"],status);
      let progress=worker_journal::read::<serde_json::Value>(&progress).unwrap();
      assert_eq!(progress.len(),2);
      assert_eq!(progress[0]["state"],"processing");
      assert_eq!(progress[1]["state"],match status {"accepted"=>"done","rejected"=>"rejected",_=>"failed"});
      assert_eq!(progress[1]["note"],reason);
      println!("HIA_ACK_PUB_OUT {i}:{status}:{reason}:{}:{}",
        hex::encode(Sha256::digest(current.commit_tx_hash.as_deref().unwrap_or("").as_bytes())),
        hex::encode(Sha256::digest(current.reveal_tx_hash.as_deref().unwrap_or("").as_bytes())));
    }
}
