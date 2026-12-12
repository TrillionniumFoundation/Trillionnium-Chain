// Disposable exact Worker qualification; never journal authority.
#[cfg(test)] thread_local! {
    static HIA_CAS_ARMED: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static HIA_CAS_COMPETE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static HIA_CAS_DIGESTS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(test)]
fn hia_cas_fixture_mode() -> Option<String> {
    std::env::var("TRNM_TEST_ACK_PUBLISH").ok()
        .filter(|mode| matches!(mode.as_str(),"cas-capture"|"cas-native"|"compose-capture"|"compose-native"))
}

#[cfg(test)]
pub(crate) fn hia_cas_locked_digest(raw:&[u8])->[u8;32]{
    use sha2::{Digest,Sha256};
    match hia_cas_fixture_mode().as_deref(){
        Some(mode) if HIA_CAS_ARMED.with(std::cell::Cell::get) && raw.len()<=4096 =>{
            HIA_CAS_DIGESTS.with(|count|count.set(count.get()+1));
            println!("HIA_ACK_PUB_IN {}",hex::encode(raw));
            if matches!(mode,"cas-native"|"compose-native"){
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
    if !matches!(hia_cas_fixture_mode().as_deref(), Some("cas-capture"|"cas-native")) {return;}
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

#[cfg(test)]
fn hia_worker_real_child_mode()->bool{
    match std::env::var("TRNM_TEST_WORKER_OWNED_CHILD").as_deref(){
        Ok("hosted-v1")=>true,
        Err(std::env::VarError::NotPresent)=>false,
        _=>panic!("invalid fixed hosted child qualification mode"),
    }
}

#[cfg(test)]
#[test]
fn hia_worker_original_composed_flush_owner(){
    if !matches!(hia_cas_fixture_mode().as_deref(),Some("compose-capture"|"compose-native")){
        return;
    }
    use crate::{load_ack_records,load_ingress_records,worker_journal,RC_DUPLICATE,RC_OK};
    use sha2::{Digest,Sha256};
    let real=hia_worker_real_child_mode();
    let workspace=std::env::current_dir().unwrap();
    let root=if real{
        tempfile::Builder::new().prefix("owned-flush-run-").tempdir_in(&workspace).unwrap()
    }else{tempfile::tempdir().unwrap()};
    let first=if real {"beef5678"} else {"reveal-current"};
    for (i,reveal) in [Some(first),None].into_iter().enumerate(){
        let dir=root.path().join(i.to_string());std::fs::create_dir(&dir).unwrap();
        let (ingress,ack,event,progress)=(dir.join("ingress.jsonl"),dir.join("ack.jsonl"),
            dir.join("event.jsonl"),dir.join("progress.jsonl"));
        let task=109+i as u64;
        let (status,reason,next,progress_state)=if reveal.is_some(){
            ("accepted","idempotent_ok","REVEAL_SUBMITTED","done")
        }else{
            ("failed","missing_tx_hash_receipt","FAILED_SUBMISSION","failed")
        };
        let mut initial=load_ingress_snapshot(&ingress).unwrap();
        let row:crate::MessageIngressRecord=serde_json::from_value(serde_json::json!({
            "request_id":"owned-fixture","task_id":task,"channel":"test","user_id":"owner",
            "session_id":"test","text":"fixed","idempotency_key":"owned-fixture",
            "status":"commit queued","created_at_unix_ms":1,
            "resolution_code":"prior","verifier_status":"rejected",
            "commit_tx_hash":"before-replay-commit","reveal_tx_hash":"before-replay-reveal"
        })).unwrap();
        initial.push(row.clone());
        save_ingress_snapshot(&ingress,&initial).unwrap();
        let ingress_before=std::fs::read(&ingress).unwrap();
        append_ack(&ack,task,"failed",Some(" prior-opaque ".into()),Some("prior-reveal".into()),
            Some("prior-fixture".into()),Some("prior-run".into())).unwrap();
        let ack_before=std::fs::read(&ack).unwrap();
        let rec=SubmissionRecord{ts_unix_ms:1,task_id:task,worker:"fixture".into(),nonce:Some(task),
            commit_hash:"fixture-commit".into(),result_hash:"fixture-reveal".into(),salt_hex:"fixture-salt".into(),
            commit_cmd:String::new(),reveal_cmd:String::new()};
        let adapter=if real {
            let script=workspace.join("worker-owned-flush-fixture.py");
            assert!(script.is_file());
            for path in [&script,&dir] {
                assert!(path.is_absolute());
                assert!(path.to_str().unwrap().bytes().all(|b|
                    b.is_ascii_alphanumeric() || b"/_-.".contains(&b)));
            }
            format!("python3 -I -S -B {} {}",script.display(),dir.display())
        }else{
            HIA_RESULTS.with(|pending|*pending.borrow_mut()=vec![
                AdapterExecResult{ok:false,rc:RC_DUPLICATE,tx_hash:None,terminal:true},
                AdapterExecResult{ok:true,rc:RC_OK,tx_hash:reveal.map(ToOwned::to_owned),terminal:true},
            ]);
            "private-owned-ack-fixture".into()
        };
        let mut accepted=HashSet::new();
        let result=process_submission_record(&rec,&ingress,true,true,&adapter,0,0,1000,
            &ack,&event,&progress,"fixed-composed-run",||7,&mut accepted).unwrap();
        if real {
            assert_eq!(std::fs::read_to_string(dir.join("commit.entered")).unwrap(),
                        format!("commit {task} 9\n"));
            assert_eq!(std::fs::read_to_string(dir.join("reveal.entered")).unwrap(),
                        format!("reveal {task} 0\n"));
            println!("HIA_ACK_PUB_CHILD {task}:commit=1:reveal=1");
        }
        assert!(matches!(result,FlushRecordOutcome::Processed));
        HIA_RESULTS.with(|pending|assert!(pending.borrow().is_empty()));
        assert_eq!(HIA_CAS_DIGESTS.with(std::cell::Cell::get),i+1);
        assert_eq!(accepted.contains(&task),reveal.is_some());
        let ack_raw=std::fs::read(&ack).unwrap();
        assert!(ack_raw.starts_with(&ack_before));
        let rows=load_ack_records(&ack).unwrap();
        assert_eq!(rows.len(),2);
        let stored=&rows[1];
        assert_eq!(stored.task_id,task);
        assert_eq!(stored.status,status);
        assert_eq!(stored.reason_code.as_deref(),Some(reason));
        assert_eq!(stored.run_id.as_deref(),Some("fixed-composed-run"));
        assert_eq!(stored.commit_tx_hash.as_deref(),Some("prior-opaque"));
        assert_eq!(stored.reveal_tx_hash.as_deref(),reveal);

        let mut want=row;
        want.commit_tx_hash=stored.commit_tx_hash.clone();
        want.reveal_tx_hash=stored.reveal_tx_hash.clone();
        want.resolution_code=stored.reason_code.clone();
        want.verifier_status=Some(status.into());
        want.status=next.into();
        let mut wanted=serde_json::to_vec(&want).unwrap();
        wanted.push(b'\n');
        let current=std::fs::read(&ingress).unwrap();
        assert_eq!(current,wanted);
        assert_ne!(current,ingress_before);
        let closed=load_ingress_records(&ingress).unwrap();
        assert_eq!(closed.len(),1);
        assert_eq!(serde_json::to_value(&closed[0]).unwrap(),serde_json::to_value(want).unwrap());
        let events=worker_journal::read::<serde_json::Value>(&event).unwrap();
        assert_eq!(events.len(),1);
        assert_eq!(events[0]["task_id"],task);
        assert_eq!(events[0]["run_id"],"fixed-composed-run");
        assert_eq!(events[0]["event_type"],"ack_written");
        assert_eq!(events[0]["status"],status);
        assert_eq!(events[0]["reason_code"],reason);
        assert_eq!(events[0]["commit_rc"],RC_DUPLICATE);
        assert_eq!(events[0]["reveal_rc"],RC_OK);
        let steps=worker_journal::read::<serde_json::Value>(&progress).unwrap();
        assert_eq!(steps.len(),2);
        assert_eq!(steps[0]["state"],"processing");
        assert_eq!(steps[1]["state"],progress_state);
        assert_eq!(steps[1]["note"],reason);
        println!("HIA_ACK_PUB_OUT {i}:{status}:{reason}:{}:{}",
            hex::encode(Sha256::digest(ingress_before)),hex::encode(Sha256::digest(current)));
    }
}
