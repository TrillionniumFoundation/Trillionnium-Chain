// Append to existing test-only store::native_ancestry_tests overlay.
#[test]
fn private_native_auth_record_delta_root_drives_original_writer() {
    use super::native_authenticated::{adra_scoped, adra_tuple_scoped, AdraMode, AdraTrace, DtrLinked, AdrLinked};
    use super::native_authenticated::borrowed_auth_rows::{scoped as abr_scoped,Linked as AbrLinked};
    use sha2::{Digest,Sha256};
    let dtr = std::env::var_os("TRNM_TEST_DTR_WRITER_IMAGE").map(|p| DtrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_DTR_WRITER_SHA").unwrap()));
    let wrong_dtr = std::env::var_os("TRNM_TEST_DTR_WRITER_BAD").is_some();
    let abr = std::env::var_os("TRNM_TEST_DTR_WRITER_ABR_IMAGE").map(|p| AbrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_DTR_WRITER_ABR_SHA").unwrap()).unwrap());
    assert_eq!(dtr.is_some(),abr.is_some());
    let tuple_pin = || dtr.as_ref().map(|v| v.as_ref().cloned().map_err(|_| {
        Error::from("PRIVATE_AUTH_DTR_ARTIFACT").local_integrity()
    }));

    let linked = std::env::var_os("TRNM_TEST_LINKED_ADR1_IMAGE").map(|p| AdrLinked::open(
        Path::new(&p), &std::env::var("TRNM_TEST_LINKED_ADR1_SHA").unwrap()));
    let bad_linked = std::env::var_os("TRNM_TEST_LINKED_ADR1_BAD").is_some();
    let adr_pin = || linked.as_ref().map(|v| v.as_ref().cloned().map_err(|_| {
        Error::from("PRIVATE_AUTH_ADR1_ARTIFACT").local_integrity()
    }));
    let worker = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_IMAGE").is_some();
    let armed = worker || linked.is_some();
    if linked.is_some() {
        assert!(dtr.is_some());
        assert!(!worker && std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_PYTHON").is_none()
                       && std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_WORKER").is_none());
    }
    assert!(!bad_linked || linked.as_ref().unwrap().is_err());
    let bad_pin = std::env::var_os("TRNM_TEST_NODE_ADR_WRITER_BAD_PIN").is_some();
    assert!(!wrong_dtr || (armed && dtr.as_ref().unwrap().is_err()));
    let settings = Settings::development(Some(1)).unwrap();
    let open = |path: &Path|
        Node::open_with_authenticated_state_and_fault(path, settings.clone(), 1, None).unwrap();
    let old_path = tempfile::tempdir().unwrap();
    let test_path = tempfile::tempdir().unwrap();
    let mut old = open(old_path.path());
    let mut held = open(test_path.path());
    let anchor = old.read_active().unwrap();
    let tables = |node: &Node| owner_publication_tables(&node.db, true);
    let initial = tables(&old);
    assert_eq!(tables(&held), initial);
    let packet = make(&old, anchor.0, 1, 0, vec![transfer(&old)]);
    let block = packet.id().unwrap();
    let candidate_mode = if armed { AdraMode::Native } else { AdraMode::Original };
    for checkpoint in [1, 2] {
        let admit = |node: &mut Node, mode| {
            adra_tuple_scoped(mode,tuple_pin(),adr_pin(), || {
                node.admit_work_checked_with_progress(
                    WorkCheckedPacket::verify(packet.clone()).unwrap(), 100_000,
                    &|point| {
                        if point == ExecutionProgress::BeforeDurableCommit
                            && AdraTrace::at_stage(checkpoint) {
                            return Err("PUBLIC_REQUEST_CANCELLED".into());
                        }
                        Ok(())
                    },
                )
            })
        };
        // A bad pin cannot reach final progress, so test that separately below.
        if (bad_pin || wrong_dtr || bad_linked) && checkpoint == 2 { break; }
        let (rust, rust_trace) = admit(&mut old, AdraMode::Original);
        let (candidate, trace) = admit(&mut held, candidate_mode);
        let rust_err = rust.unwrap_err().to_string();
        assert_eq!(rust_err, "PUBLIC_REQUEST_CANCELLED");
        assert_eq!(candidate.unwrap_err().to_string(), rust_err);
        assert_eq!(rust_trace.callbacks, checkpoint);
        assert_eq!(trace.callbacks, checkpoint);
        assert_eq!(trace.carrier_calls, usize::from(armed && checkpoint == 2));
        assert_eq!(trace.linked_adr_calls,usize::from(linked.is_some() && checkpoint == 2));
        assert_eq!(trace.tuple_rows.len(), if dtr.is_some() && checkpoint == 2 {trace.row_count} else {0});
        assert_eq!(tables(&old), initial);
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&old.db, block).is_err());
        assert!(super::native_authenticated::load(&held.db, block).is_err());
    }
    drop(held);
    let mut held = open(test_path.path());
    assert_eq!(tables(&held), initial);
    assert_eq!(held.read_active().unwrap(), anchor);
    if bad_pin || wrong_dtr || bad_linked {
        let (result, trace) = adra_tuple_scoped(candidate_mode, tuple_pin(),adr_pin(), || held.admit(&packet, 100_000));
        let expected = if wrong_dtr {"PRIVATE_AUTH_DTR_ARTIFACT"} else if bad_linked {
            "PRIVATE_AUTH_ADR1_ARTIFACT"
        } else {"PRIVATE_NATIVE_AUTH_DELTA_ROOT_PROTOCOL"};
        assert_eq!(result.unwrap_err().to_string(),expected);
        assert_eq!((trace.callbacks, trace.carrier_calls), (1,usize::from(!wrong_dtr)));
        assert_eq!(trace.linked_adr_calls,0);
        if wrong_dtr { assert!(trace.tuple_rows.is_empty()); }
        if bad_linked { assert_eq!(trace.tuple_rows.len(),trace.row_count); }
        assert_eq!(tables(&held), initial);
        assert!(super::native_authenticated::load(&held.db, block).is_err());
        drop(held);
        let mut held = open(test_path.path());
        assert_eq!(tables(&held), initial);
        assert_eq!(held.admit(&packet, 100_000).unwrap(), block);
        println!("HIA_AUTH_ADR_WRITER {}",if wrong_dtr {"dtr-bad-pin-rollback-cold-original-retry"} else if bad_linked {"adr1-linked-bad-pin-rollback-cold-original-retry"} else {"bad-pin-rollback-cold-original-retry"});
        return;
    }
    let (reference, reference_trace) = adra_scoped(AdraMode::Original, || old.admit(&packet, 100_000));
    let mut candidate = || adra_tuple_scoped(candidate_mode,tuple_pin(),adr_pin(),|| held.admit(&packet,100_000));
    let ((result,candidate_trace),abr_trace) = if let Some(abr) = abr.as_ref() {
        let (value,trace) = abr_scoped(Some(abr),candidate);
        (value,Some(trace))
    } else {(candidate(),None)};
    assert_eq!(reference.unwrap(), block);
    assert_eq!(result.unwrap(), block);
    assert_eq!((reference_trace.callbacks, candidate_trace.callbacks), (2, 2));
    assert_eq!(candidate_trace.carrier_calls, usize::from(armed));
    assert_eq!(candidate_trace.linked_adr_calls,usize::from(linked.is_some()));
    let original_record = super::native_authenticated::load(&old.db, block).unwrap();
    let candidate_record = super::native_authenticated::load(&held.db, block).unwrap();
    assert_eq!(candidate_record, original_record);
    if armed {
        assert!(candidate_trace.row_count > 0);
        assert_eq!(candidate_trace.root, Some(original_record.delta_root));
    }
    assert_eq!(original_record.delta_count as usize, reference_trace.row_count);
    assert_eq!(candidate_record.delta_count as usize, candidate_trace.row_count);
    if let Some(trace) = abr_trace {
        let old_rows = super::native_authenticated::deltas(&old.db,block).unwrap();
        assert_eq!(trace.rows,old_rows);
        assert_eq!(trace.native_calls,old_rows.len()+1);
        assert_eq!(trace.done,Some(old_rows.len()));
        let old_preimage: Vec<Hash> = old_rows.iter().map(|row| {
            Sha256::digest(super::canonical(row).unwrap()).into()
        }).collect();
        assert_eq!(candidate_trace.tuple_rows,old_preimage);
    }
    let wanted = old.state_at(block).unwrap();
    assert_eq!(held.state_at(block).unwrap(), wanted);
    assert_eq!(tables(&old), tables(&held));
    drop(old);
    drop(held);
    let old = open(old_path.path());
    let held = open(test_path.path());
    assert_eq!(tables(&old), tables(&held));
    assert_eq!(old.read_active().unwrap(), held.read_active().unwrap());
    assert_eq!(held.state_at(block).unwrap(), wanted);
    super::native_authenticated::verify_state(&held.db, &settings, block, &wanted, &mut || Ok(())).unwrap();
    super::native_authenticated::verify_history(&held.db, &settings, block, &mut || Ok(())).unwrap();
    println!("HIA_AUTH_ADR_WRITER {}",if linked.is_some() {"exact-abr-dtr-adr-linked-record-cold"} else if dtr.is_some() {"exact-abr-dtr-adr-record-cold"} else {"exact-durable-record-early-late-cancel-cold"});
}

#[test]
fn private_native_auth_frontier_writes_more_than_eight_original_deltas() {
    use super::native_authenticated::{adra_scoped, AdraMode, AdraTrace, frontier_scoped,FrontierLinked,FrontierTrace};
    let transfers = match std::env::var("TRNM_TEST_AUTH_FRONTIER_TRANSFERS").as_deref() {
        Err(std::env::VarError::NotPresent) => 9_u64,
        Ok("256") => 256_u64,
        _ => panic!("not a fixed original frontier fixture"),
    };
    let source = std::env::var_os("TRNM_TEST_AUTH_FRONTIER_IMAGE").unwrap();
    let expected = std::env::var("TRNM_TEST_AUTH_FRONTIER_SHA").unwrap();
    let fixed = FrontierLinked::open(Path::new(&source),&expected).unwrap();
    let settings=Settings::development(Some(1)).unwrap();
    let open=|p:&Path| Node::open_with_authenticated_state_and_fault(p,settings.clone(),1,None).unwrap();
    let original_dir=tempfile::tempdir().unwrap();
    let held_dir=tempfile::tempdir().unwrap();
    let mut old=open(original_dir.path());
    let mut held=open(held_dir.path());
    let sender=development_public(0).unwrap();
    let first=old.next_nonce(sender).unwrap();
    let signer=signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY",&[&0_u64.to_le_bytes()]))).unwrap();
    let recipients:Vec<Hash>=(4..4+transfers).map(|index|development_public(index).unwrap()).collect();
    let txs=recipients.iter().enumerate().map(|(index,recipient)| {
        let mut payload=recipient.to_vec();
        payload.extend(1_u64.to_le_bytes());
        let mut tx=Envelope{network:old.settings().network(),sender,
            nonce:first.checked_add(index as u64).unwrap(),expiry:1000,fee_limit:1_000_000,
            tag:1,payload,signature:[0;64]};
        tx.signature=hex::decode(sign_hex(&signer,&tx.signing_digest().unwrap())).unwrap().try_into().unwrap();
        tx.encode().unwrap()
    }).collect();
    let anchor=old.read_active().unwrap();
    let tables=|node:&Node|owner_publication_tables(&node.db,true);
    let before=tables(&held);
    assert_eq!(tables(&old),before);
    let packet=make(&old,anchor.0,1,0,txs);
    let id=packet.id().unwrap();
    assert_eq!(old.admit(&packet,100_000).unwrap(),id);
    let original=super::native_authenticated::deltas(&old.db,id).unwrap();
    assert!(original.len() >= transfers as usize);
    assert!((9..512).contains(&original.len()));
    let original_callbacks = 2 + original.len()/256;
    assert_eq!(original_callbacks,if transfers==9 {2} else {3});
    for recipient in recipients {
        let key=format!("account:{}",hex::encode(recipient));
        assert_eq!(original.iter().filter(|(k,before,after)|k==&key && before.is_none() && after.is_some()).count(),1);
    }
    for checkpoint in 1..=original_callbacks {
        // The independent cold-oracle owner uses the original hash path,
        // not the stream fixture. Take the same cancellation there first.
        let old_cut_dir=tempfile::tempdir().unwrap();
        let mut old_cut=open(old_cut_dir.path());
        assert_eq!(tables(&old_cut),before);
        let (old_cancelled,old_trace)=adra_scoped(AdraMode::Original,|| {
            old_cut.admit_work_checked_with_progress(
                WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point|{
                    if point==ExecutionProgress::BeforeDurableCommit && AdraTrace::at_stage(checkpoint) {
                        return Err("PUBLIC_REQUEST_CANCELLED".into());
                    }
                    Ok(())
                },
            )
        });
        assert_eq!(old_cancelled.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(old_trace.callbacks,checkpoint);
        assert_eq!(old_trace.carrier_calls,0);
        assert_eq!(tables(&old_cut),before);
        assert!(super::native_authenticated::load(&old_cut.db,id).is_err());
        drop(old_cut);
        let old_cut=open(old_cut_dir.path());
        assert_eq!(tables(&old_cut),before);
        assert_eq!(old_cut.read_active().unwrap(),anchor);
        assert!(super::native_authenticated::load(&old_cut.db,id).is_err());
        let (cancelled,trace)=frontier_scoped(Ok(fixed.clone()),||held.admit_work_checked_with_progress(
            WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point|{
            if point==ExecutionProgress::BeforeDurableCommit && FrontierTrace::at_callback(checkpoint){
                return Err("PUBLIC_REQUEST_CANCELLED".into());
            }
            Ok(())
        }));
        assert_eq!(cancelled.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(trace.callbacks,checkpoint);
        let wanted=if checkpoint==1 {[0,0,0]}
                   else if checkpoint==original_callbacks {[1,original.len(),1]}
                   else {[1,(checkpoint-1)*256,0]};
        assert_eq!(trace.calls,wanted);
        assert_eq!(tables(&held),before);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
        drop(held);
        held=open(held_dir.path());
        assert_eq!(tables(&held),before);
        assert_eq!(held.read_active().unwrap(),anchor);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
    }
    // Same original entrypoint as the old success, exact real signed block.
    let (applied,trace)=frontier_scoped(Ok(fixed),||held.admit(&packet,100_000));
    assert_eq!(applied.unwrap(),id);
    assert_eq!((trace.callbacks,trace.calls),(original_callbacks,[1,original.len(),1]));
    assert_eq!(tables(&held),tables(&old));
    let state=old.state_at(id).unwrap();
    let record=super::native_authenticated::load(&old.db,id).unwrap();
    assert_eq!(super::native_authenticated::load(&held.db,id).unwrap(),record);
    drop(old);
    drop(held);
    let old=open(original_dir.path());
    let held=open(held_dir.path());
    assert_eq!(tables(&held),tables(&old));
    assert_eq!(super::native_authenticated::deltas(&held.db,id).unwrap(),original);
    assert_eq!(super::native_authenticated::load(&held.db,id).unwrap(),record);
    assert_eq!(held.state_at(id).unwrap(),state);
    super::native_authenticated::verify_state(&held.db,&settings,id,&state,&mut||Ok(())).unwrap();
    super::native_authenticated::verify_history(&held.db,&settings,id,&mut||Ok(())).unwrap();
    let marker=if transfers==9 {"frontier-original-nine-transfer-cold"}
               else {"frontier-original-256-transfer-cold-after-256"};
    println!("HIA_AUTH_ADR_WRITER {marker}");
}

#[test]
fn private_native_auth_dtr2_signed_h1_streams_a_real_wide_row() {
    use super::native_authenticated::{frontier_wide_scoped,FrontierLinked,FrontierTrace,Dtr2Linked};
    use trnm_crypto_primitives::qualified_work_task::verify_development_admission;
    use trnm_protocol::qualified_work_task::{TaskPurpose,SIGNED_TASK_BYTES};
    let env=|k:&str|std::env::var(k).unwrap();
    let frontier=FrontierLinked::open(Path::new(&env("TRNM_TEST_AUTH_FRONTIER_IMAGE")),
        &env("TRNM_TEST_AUTH_FRONTIER_SHA")).unwrap();
    let wide=Dtr2Linked::open(Path::new(&env("TRNM_TEST_WIDE_DTR2_IMAGE")),&env("TRNM_TEST_WIDE_DTR2_SHA"));
    let wrong=std::env::var_os("TRNM_TEST_WIDE_DTR2_BAD").is_some();
    assert_eq!(wide.is_err(),wrong);
    let fresh_wide=||Some(wide.as_ref().cloned().map_err(|_|Error::from("PRIVATE_AUTH_DTR2_ARTIFACT").local_integrity()));

    // Exact real development-only height-one registration from
    // native_authenticated_signed_qualified_output_is_in_final_commitment.
    let settings=Settings::development_with_profiles(Some(1),"legacy-first-two-v3",SIGNED_TASK_PROFILE).unwrap();
    let bootstrap=settings.bootstrap_task_statement().unwrap();
    let (bootstrap_model,bootstrap_input,_,_)=settings.bootstrap_task_material().unwrap();
    let model:Vec<u8>=(0..4096u32).flat_map(|i|((i*11+7)%97).to_le_bytes()).collect();
    let input:Vec<u8>=(0..4096u32).flat_map(|i|((i*17+5)%101).to_le_bytes()).collect();
    let signed=settings.development_task_manifest(1,TaskPurpose::InferenceContraction,&model,&input,1,100,2).unwrap();
    let wire=signed.encode().unwrap();
    assert_eq!(wire.len(),SIGNED_TASK_BYTES);
    let raw=wire.to_vec();
    let sender=development_public(0).unwrap();
    let signer=signing_key_from_hex(&hex::encode(hash(b"DEV-ONLY-KEY",&[&0_u64.to_le_bytes()]))).unwrap();
    let mut tx=Envelope{network:settings.network(),sender,nonce:1,expiry:2000,fee_limit:1_000_000,
        tag:13,payload:raw.clone(),signature:[0;64]};
    tx.signature=hex::decode(sign_hex(&signer,&tx.signing_digest().unwrap())).unwrap().try_into().unwrap();
    let (a,b)=derive_matrices(&bootstrap_model,&bootstrap_input).unwrap();
    let context=settings.qualified_task_context(bootstrap.manifest.demand_id,1).unwrap();
    let permit=verify_development_admission(&bootstrap.encode().unwrap(),
        TaskMaterial{model:&bootstrap_model,input:&bootstrap_input,a:&a,b:&b},&context).unwrap();
    let open=|p:&Path|Node::open_with_authenticated_state(p,settings.clone(),1).unwrap();
    let old_dir=tempfile::tempdir().unwrap();
    let held_dir=tempfile::tempdir().unwrap();
    let mut old=open(old_dir.path());
    let mut held=open(held_dir.path());
    let packet=old.make_with_task(settings.genesis(),vec![tx.encode().unwrap()],
        development_public(3).unwrap(),11,4096,&permit,
        TaskMaterial{model:&bootstrap_model,input:&bootstrap_input,a:&a,b:&b}).unwrap();
    let id=packet.id().unwrap();
    let tables=|n:&Node|owner_publication_tables(&n.db,true);
    let initial=tables(&held);
    assert_eq!(tables(&old),initial);
    assert_eq!(old.admit(&packet,100_000).unwrap(),id);
    let rows=super::native_authenticated::deltas(&old.db,id).unwrap();
    assert!((1..256).contains(&rows.len()));
    let key=format!("work:{}",hex::encode(signed.manifest.matrix_task));
    let row=rows.iter().find(|(k,_,_)|k==&key).unwrap();
    assert!(row.1.is_none());
    let after:serde_json::Value=serde_json::from_slice(row.2.as_ref().unwrap()).unwrap();
    assert_eq!(after["manifest"].as_str().unwrap(),hex::encode(&raw));
    let extent=super::canonical(row).unwrap().len();
    assert!((4097..=33736).contains(&extent));
    let wide_count=rows.iter().filter(|r|super::canonical(r).unwrap().len()>4096).count();

    for cut in if wrong {1..=1} else {1..=2} {
        let (rejected,trace)=frontier_wide_scoped(Ok(frontier.clone()),fresh_wide(),|| {
            held.admit_work_checked_with_progress(WorkCheckedPacket::verify(packet.clone()).unwrap(),
                100_000,&|point|{
                    if point==ExecutionProgress::BeforeDurableCommit && FrontierTrace::at_callback(cut) {
                        return Err("PUBLIC_REQUEST_CANCELLED".into());
                    }
                    Ok(())
                })
        });
        assert_eq!(rejected.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(trace.callbacks,cut);
        assert_eq!(trace.calls,if cut==1 {[0,0,0]} else {[1,rows.len(),1]});
        assert_eq!(trace.wide_rows,if cut==1 {0} else {wide_count});
        assert_eq!(tables(&held),initial);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
    }
    let (result,trace)=frontier_wide_scoped(Ok(frontier),fresh_wide(),||held.admit(&packet,100_000));
    if wrong {
        assert_eq!(result.unwrap_err().to_string(),"PRIVATE_AUTH_DTR2_ARTIFACT");
        assert_eq!((trace.callbacks,trace.calls,trace.wide_rows),(1,[0,0,0],0));
        assert!(super::native_authenticated::load(&held.db,id).is_err());
        drop(held);
        let held=open(held_dir.path());
        assert_eq!(tables(&held),initial);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
        println!("HIA_AUTH_ADR_WRITER dtr2-signed-h1-bad-pin-cold");
        return;
    }
    assert_eq!(result.unwrap(),id);
    assert_eq!((trace.callbacks,trace.calls,trace.wide_rows),(2,[1,rows.len(),1],wide_count));
    let state=old.state_at(id).unwrap();
    let record=super::native_authenticated::load(&old.db,id).unwrap();
    assert_eq!(super::native_authenticated::load(&held.db,id).unwrap(),record);
    assert_eq!(tables(&held),tables(&old));
    drop(old);drop(held);
    let old=open(old_dir.path());let held=open(held_dir.path());
    assert_eq!(tables(&held),tables(&old));
    let cold=super::native_authenticated::deltas(&held.db,id).unwrap();
    assert_eq!(cold,rows);
    assert_eq!(super::canonical(cold.iter().find(|(k,_,_)|k==&key).unwrap()).unwrap().len(),extent);
    assert_eq!(held.state_at(id).unwrap(),state);
    assert_eq!(super::native_authenticated::load(&held.db,id).unwrap(),record);
    super::native_authenticated::verify_state(&held.db,&settings,id,&state,&mut||Ok(())).unwrap();
    super::native_authenticated::verify_history(&held.db,&settings,id,&mut||Ok(())).unwrap();
    println!("HIA_AUTH_ADR_WRITER dtr2-signed-h1-wide-cold {extent}");
}
