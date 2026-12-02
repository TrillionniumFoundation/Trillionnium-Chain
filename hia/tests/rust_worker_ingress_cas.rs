// Disposable exact Worker qualification; never journal authority.
#[cfg(test)] thread_local! {
    static HIA_CAS_ARMED: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static HIA_CAS_COMPETE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static HIA_CAS_DIGESTS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(test)]
fn hia_cas_fixture_mode() -> Option<String> {
    std::env::var("TRNM_TEST_ACK_PUBLISH").ok()
        .filter(|mode| matches!(mode.as_str(),"cas-capture"|"cas-native"))
}

#[cfg(test)]
pub(crate) fn hia_cas_locked_digest(raw:&[u8])->[u8;32]{
    use sha2::{Digest,Sha256};
    match hia_cas_fixture_mode().as_deref(){
        Some(mode) if HIA_CAS_ARMED.with(std::cell::Cell::get) && raw.len()<=4096 =>{
            HIA_CAS_DIGESTS.with(|count|count.set(count.get()+1));
            println!("HIA_ACK_PUB_IN {}",hex::encode(raw));
            if mode=="cas-native"{
                return crate::hia_ack_live_request("H",raw).try_into().unwrap();
            }
        }
        _=>{}
    }
    Sha256::digest(raw).into()
}

#[cfg(test)]
fn hia_cas_fixture_save(path:&std::path::Path, snapshot:&crate::IngressSnapshot)->Result<()>{
    if hia_cas_fixture_mode().is_none(){ return save_ingress_snapshot(path,snapshot); }
    if HIA_CAS_COMPETE.with(|once|once.replace(false)){
        // A legitimate later write after the old read/transition, before
        // the original replace takes its lock. Not a nested locked writer.
        let mut winner=load_ingress_snapshot(path)?;
        assert_eq!(winner.len(),2);
        assert_eq!(winner[0].text,"before-owned");
        winner[0].text="winner-owned".into();
        save_ingress_snapshot(path,&winner)?;
        println!("HIA_ACK_PUB_WIN {}",hex::encode(std::fs::read(path)?));
    }
    assert!(!HIA_CAS_ARMED.with(|armed|armed.replace(true)));
    let result=save_ingress_snapshot(path,snapshot);
    assert!(HIA_CAS_ARMED.with(|armed|armed.replace(false)));
    result
}

#[cfg(test)]
#[test]
fn hia_worker_original_ingress_cas_owner(){
    if hia_cas_fixture_mode().is_none(){return;}
    use crate::{load_ack_records,load_ingress_records,worker_journal,RC_OK};
    use sha2::{Digest,Sha256};
    fn row(task:u64,id:&str,status:&str,text:&str)->crate::MessageIngressRecord{
        serde_json::from_value(serde_json::json!({
            "request_id":id,"task_id":task,"channel":"test","user_id":"owner",
            "session_id":"test","text":text,"idempotency_key":id,
            "status":status,"created_at_unix_ms":1,"commit_tx_hash":"commit-old",
            "reveal_tx_hash":"reveal-old","resolution_code":"original",
            "verifier_status":"original"
        })).unwrap()
    }
    fn encode(rows:&[crate::MessageIngressRecord])->Vec<u8>{
        let mut bytes=Vec::new();
        for row in rows{serde_json::to_writer(&mut bytes,row).unwrap();bytes.push(b'\n');}
        bytes
    }
    let root=tempfile::tempdir().unwrap();
    for i in 0..2{
        let compete=i==1;
        let dir=root.path().join(i.to_string());std::fs::create_dir(&dir).unwrap();
        let ingress=dir.join("ingress.jsonl");
        let ack=dir.join("ack.jsonl");
        let event=dir.join("event.jsonl");
        let progress=dir.join("progress.jsonl");
        let task=91+i as u64;
        let mut initial=load_ingress_snapshot(&ingress).unwrap();
        initial.push(row(task,"target"," commit-queued\u{3000}","before-owned"));
        initial.push(row(task+100,"other","ASSIGNED","unrelated"));
        save_ingress_snapshot(&ingress,&initial).unwrap();
        let before=std::fs::read(&ingress).unwrap();
        assert_eq!(before,encode(&initial));
        let mut expected=initial.iter().cloned().collect::<Vec<_>>();
        if compete { expected[0].text="winner-owned".into(); }
        else {
            let entry=&mut expected[0];
            entry.status="REVEAL_SUBMITTED".into();
            entry.commit_tx_hash=Some("commit-current".into());
            entry.reveal_tx_hash=Some("reveal-current".into());
            entry.resolution_code=Some("idempotent_ok".into());
            entry.verifier_status=Some("accepted".into());
        }
        let want=encode(&expected);
        let rec=SubmissionRecord{ts_unix_ms:1,task_id:task,worker:"fixture".into(),nonce:Some(task),
            commit_hash:"fixture-commit".into(),result_hash:"fixture-reveal".into(),salt_hex:"fixture-salt".into(),
            commit_cmd:String::new(),reveal_cmd:String::new()};
        HIA_RESULTS.with(|pending|*pending.borrow_mut()=["commit-current","reveal-current"].into_iter()
            .map(|hash|AdapterExecResult{ok:true,rc:RC_OK,tx_hash:Some(hash.into()),terminal:true}).collect());
        HIA_CAS_COMPETE.with(|once|once.set(compete));
        let mut accepted=HashSet::new();
        let result=process_submission_record(&rec,&ingress,true,true,"private-owned-ack-fixture",0,0,1000,
            &ack,&event,&progress,"fixed-cas-run",||7,&mut accepted);
        HIA_RESULTS.with(|pending|assert!(pending.borrow().is_empty()));
        assert!(!HIA_CAS_COMPETE.with(std::cell::Cell::get));
        assert_eq!(HIA_CAS_DIGESTS.with(std::cell::Cell::get),i+1);
        let current=std::fs::read(&ingress).unwrap();
        assert_eq!(current,want);
        assert_ne!(current,before);
        assert_eq!(encode(&load_ingress_records(&ingress).unwrap()),want);
        let rows=load_ack_records(&ack).unwrap();
        assert_eq!(rows.len(),1);
        assert_eq!(rows[0].task_id,task);
        assert_eq!(rows[0].status,"accepted");
        assert_eq!(rows[0].commit_tx_hash.as_deref(),Some("commit-current"));
        assert_eq!(rows[0].reveal_tx_hash.as_deref(),Some("reveal-current"));
        assert_eq!(rows[0].reason_code.as_deref(),Some("idempotent_ok"));
        assert_eq!(rows[0].run_id.as_deref(),Some("fixed-cas-run"));
        let steps=worker_journal::read::<serde_json::Value>(&progress).unwrap();
        assert_eq!(steps[0]["state"],"processing");
        assert_eq!(steps[0]["task_id"],task);
        if compete{
            assert_eq!(result.unwrap_err().to_string(),"ingress snapshot changed; reload before retry");
            assert_eq!(steps.len(),1);
            assert!(!event.exists());
            assert!(accepted.is_empty());
        } else {
            assert!(matches!(result.unwrap(),FlushRecordOutcome::Processed));
            assert!(accepted.contains(&task));
            assert_eq!(steps.len(),2);
            assert_eq!(steps[1]["state"],"done");
            let events=worker_journal::read::<serde_json::Value>(&event).unwrap();
            assert_eq!(events.len(),1);
            assert_eq!(events[0]["event_type"],"ack_written");
            assert_eq!(events[0]["status"],"accepted");
            assert_eq!(events[0]["reason_code"],"idempotent_ok");
        }
        println!("HIA_ACK_PUB_OUT {i}:{}:{}",hex::encode(Sha256::digest(&before)),
                 hex::encode(Sha256::digest(&current)));
    }
}
