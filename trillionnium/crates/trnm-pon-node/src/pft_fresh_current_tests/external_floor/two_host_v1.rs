//! Test-only protocol control through concrete product owners and Unix client.
//! External entry requires an explicitly provisioned custodian; no auto reset.
use super::*;

fn fixture_policy() -> CellAdoptionPolicyV1 {
    let v = version("readout");
    let b = CellModelUpdateBoundaryV1::new(&v, vec![CellFileRoleV1::Base], exec(), 1_000_000, 64)
        .unwrap();
    CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], b).unwrap()
}
#[test]
#[ignore = "read-only descriptor for the coordinated external experiment"]
fn external_fixture_descriptor() {
    println!(
        "FLOOR_TWOHOST_DESCRIPTOR={}",
        serde_json::json!({
            "schema":"trnm-cell-floor-twohost-fixture-v1",
            "scope_hex":hex::encode([113;32]),
            "policy_hex":hex::encode(fixture_policy().digest()),
            "original_request_id_hex":hex::encode([111;32]),
            "fresh_namespace_required":true,
            "automatic_remote_registration":false
        })
    );
}

struct OwnedWriter(Option<Child>);
impl Drop for OwnedWriter {
    fn drop(&mut self) {
        if let Some(mut c) = self.0.take() {
            if c.try_wait().unwrap().is_none() {
                c.kill().unwrap();
            }
            c.wait().unwrap();
        }
    }
}
fn new_evidence(p: &std::path::Path, b: &[u8]) {
    let mut f = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(p)
        .unwrap();
    fs::set_permissions(p, fs::Permissions::from_mode(0o600)).unwrap();
    f.write_all(b).unwrap();
    f.sync_all().unwrap();
}
fn replace_closed_fixture(p: &std::path::Path, b: &[u8]) {
    // Deliberate rollback injection. Committed bytes are retained separately.
    let mut f = OpenOptions::new()
        .write(true)
        .truncate(true)
        .open(p)
        .unwrap();
    f.write_all(b).unwrap();
    f.sync_all().unwrap();
}
fn remote_choice<'a>(
    o: &'a mut CellAdoptionOwnerV1,
    s: &'a CellAdoptionSnapshotV1,
    e: &'a CellExecutionBoundaryV1,
    b: &'a CellAdoptionFloorBindingV1,
) -> PftAdoptionUseV1<'a> {
    PftAdoptionUseV1 {
        selection: CellAdoptionUseV1 {
            owner: o,
            snapshot: s,
            execution: e,
        },
        recovery: b,
    }
}
fn wait_operator(listener: &UnixListener) -> UnixStream {
    listener.set_nonblocking(true).unwrap();
    let deadline = Instant::now() + Duration::from_secs(120);
    loop {
        match listener.accept() {
            Ok((s, _)) => return s,
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => {
                assert!(
                    Instant::now() < deadline,
                    "operator disconnect control timeout"
                );
                thread::sleep(Duration::from_millis(25));
            }
            Err(e) => panic!("operator control accept: {e}"),
        }
    }
}

fn exercise_external(root: &std::path::Path, socket: &std::path::Path) {
    // An uncertain prior run cannot be silently reset or reused.
    fs::create_dir(root).unwrap();
    fs::set_permissions(root, fs::Permissions::from_mode(0o700)).unwrap();
    let policy = fixture_policy();
    let version = version("readout");
    let ns = CellAdoptionFloorNamespaceV1::new([113; 32], policy.digest()).unwrap();
    let client = UnixCellAdoptionFloorStoreV1::new(socket)
        .unwrap()
        .with_timeout(Duration::from_secs(3));
    assert_eq!(client.load_checked(ns).unwrap(), None);
    let binding = CellAdoptionFloorBindingV1::new(ns, client.clone());
    let database = root.join("adoption.sqlite");
    let mut owner = CellAdoptionOwnerV1::create(&database, &policy).unwrap();
    owner
        .observe_candidate(&version, None, CellCandidateEvidenceV1::default())
        .unwrap();
    binding.enroll_initial(&mut owner).unwrap();
    assert_eq!(binding.load_recovery_floor().unwrap().revision(), 0);
    let old = fs::read(&database).unwrap();
    new_evidence(&root.join("before-commit.sqlite"), &old);

    let wc = root.join("writer.sock");
    let listener = UnixListener::bind(&wc).unwrap();
    let log = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(root.join("writer.log"))
        .unwrap();
    let child = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "pft_fresh_current_tests::external_floor::adoption_writer_child",
            "--ignored",
            "--nocapture",
        ])
        .env("TRNM_FLOOR_TEST_DATABASE", &database)
        .env("TRNM_FLOOR_TEST_SOCKET", socket)
        .env("TRNM_FLOOR_TEST_CONTROL", &wc)
        .env("TRNM_FLOOR_TEST_CONFIRM", "yes")
        .stdout(Stdio::from(log.try_clone().unwrap()))
        .stderr(Stdio::from(log))
        .spawn()
        .unwrap();
    let writer_pid = child.id();
    let mut writer = OwnedWriter(Some(child));
    let mut control = wait_connection(&listener);
    let mut ready = [0];
    control.read_exact(&mut ready).unwrap();
    assert_eq!(ready, *b"R");
    let c = writer.0.as_mut().unwrap();
    c.kill().unwrap();
    assert_eq!(c.wait().unwrap().signal(), Some(9));
    drop(writer.0.take());

    let retained = binding.load_recovery_floor().unwrap();
    assert_eq!(retained.revision(), 1);
    drop(owner);
    owner = CellAdoptionOwnerV1::open(&database, &policy, &retained).unwrap();
    let view = owner.query_receipt_view([111; 32]).unwrap();
    assert_eq!(view.receipt().unwrap().after(), &retained);
    assert_eq!(view.observed_snapshot(), &retained);
    let pin = client.journal_checkpoint().unwrap();
    assert_eq!(pin.record_count(), 2);
    assert_eq!(
        binding.reconcile_committed(&mut owner, [111; 32]).unwrap(),
        retained
    );
    assert_eq!(client.journal_checkpoint().unwrap(), pin);

    let committed = fs::read(&database).unwrap();
    new_evidence(&root.join("after-commit.sqlite"), &committed);
    drop(owner);
    replace_closed_fixture(&database, &old);
    assert!(CellAdoptionOwnerV1::open(&database, &policy, &retained).is_err());
    assert_eq!(binding.load_recovery_floor().unwrap(), retained);
    assert_eq!(client.journal_checkpoint().unwrap(), pin);
    replace_closed_fixture(&database, &committed);
    owner = CellAdoptionOwnerV1::open(&database, &policy, &retained).unwrap();

    let ex = exec();
    let out = r::predict_selected_pft(
        remote_choice(&mut owner, &retained, &ex, &binding),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true,
    )
    .unwrap();
    check(out.prediction(), "first");
    let mut resident = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    resident
        .predict_selected(
            remote_choice(&mut owner, &retained, &ex, &binding),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true,
        )
        .unwrap();
    assert_eq!(resident.retained_weight_bytes(), 32);
    write_new_cell_adoption_journal_checkpoint_v1(root.join("retained-pin.bin"), pin).unwrap();
    assert_eq!(client.journal_checkpoint().unwrap(), pin);

    let operator = root.join("operator.sock");
    let listener = UnixListener::bind(&operator).unwrap();
    let phase = serde_json::json!({
        "schema":"trnm-cell-floor-twohost-phase-v1","phase":"ready-to-disconnect-owned-forward",
        "client_socket":socket,"operator_control_socket":operator,
        "scope_hex":hex::encode(ns.scope()),"policy_hex":hex::encode(ns.policy_digest()),
        "writer_pid":writer_pid,"writer_signal":9,
        "original_request_id_hex":hex::encode([111;32]),"recovered_revision":retained.revision(),
        "custodian_record_count":pin.record_count(),"custodian_journal_root_hex":hex::encode(pin.root()),
        "same_id_reconcile_did_not_append":true,"in_place_old_database_refused":true,
        "restored_committed_database_reopened":true,"actual_selected_readout_before_disconnect":true,
        "host_independence_requires_operator_evidence":true
    });
    new_evidence(
        &root.join("ready.json"),
        &serde_json::to_vec_pretty(&phase).unwrap(),
    );
    println!("FLOOR_TWOHOST_READY={phase}");
    let mut control = wait_operator(&listener);
    control
        .set_read_timeout(Some(Duration::from_secs(10)))
        .unwrap();
    let mut action = [0];
    control.read_exact(&mut action).unwrap();
    assert_eq!(
        action, *b"D",
        "close only the owned forwarding path before D"
    );

    let mut callbacks = 0;
    let cold = r::predict_selected_pft(
        remote_choice(&mut owner, &retained, &ex, &binding),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || {
            callbacks += 1;
            true
        },
    );
    assert!(matches!(
        cold,
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(_))
    ));
    let warm = resident.predict_selected(
        remote_choice(&mut owner, &retained, &ex, &binding),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || {
            callbacks += 1;
            true
        },
    );
    assert!(matches!(
        warm,
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(_))
    ));
    assert_eq!(callbacks, 0);
    assert_eq!(resident.retained_weight_bytes(), 0);
    assert_eq!(owner.snapshot().unwrap(), retained);
    let result = serde_json::json!({
        "schema":"trnm-cell-floor-twohost-result-v1","result":"PASS","actual_local_sigkill":true,
        "original_id_cold_receipt":true,"in_place_old_database_refused":true,
        "custodian_floor_unchanged_by_local_rollback":true,"cold_and_resident_disconnect_refused":true,
        "resource_callbacks_after_disconnect":callbacks,"resident_retained_weight_bytes":0,
        "host_independence_requires_operator_evidence":true,
        "final_use_authority":false,"payment_authority":false
    });
    new_evidence(
        &root.join("result.json"),
        &serde_json::to_vec_pretty(&result).unwrap(),
    );
    println!("FLOOR_TWOHOST_RESULT={result}");
}

#[test]
#[ignore = "requires explicitly provisioned external custodian and forwarding control"]
fn external_custodian_sigkill_rollback_and_disconnect() {
    let root = PathBuf::from(
        std::env::var_os("TRNM_FLOOR_TWOHOST_ROOT").expect("absent private run leaf"),
    );
    let socket = PathBuf::from(
        std::env::var_os("TRNM_FLOOR_TWOHOST_SOCKET").expect("explicit forwarded socket"),
    );
    exercise_external(&root, &socket);
}
#[test]
fn local_rehearsal_of_external_orchestration() {
    let mut floor = TestFloor::new(&fixture_policy());
    let socket = floor.client.socket_path().to_path_buf();
    let parent = tempfile::tempdir().unwrap();
    let root = parent.path().join("protocol");
    let other = root.clone();
    let controller = thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(120);
        while !other.join("ready.json").exists() {
            assert!(Instant::now() < deadline, "rehearsal ready timeout");
            thread::sleep(Duration::from_millis(10));
        }
        floor.stop(); // Actual owned custodian process, not a simulated error.
        let mut s = UnixStream::connect(other.join("operator.sock")).unwrap();
        s.write_all(b"D").unwrap();
    });
    exercise_external(&root, &socket);
    controller.join().unwrap();
    let result: serde_json::Value =
        serde_json::from_slice(&fs::read(root.join("result.json")).unwrap()).unwrap();
    assert_eq!(result["result"], "PASS");
    println!("local rehearsal only; separate hosts not demonstrated by this run");
}
