//! Real Unix custodian and disk TCA1 controls. Same-host test directories are
//! deliberately NOT evidence of independent operational fault-domain custody.
use super::*;
use crate::cell_adoption_floor_v1::{
    CellAdoptionFloorBindingErrorV1, CellAdoptionFloorBindingV1, PftAdoptionUseV1,
};
use std::{
    fs::{self, OpenOptions},
    io::{Read, Write},
    os::unix::{
        fs::PermissionsExt,
        net::{UnixListener, UnixStream},
        process::ExitStatusExt,
    },
    process::{Child, Command, Stdio},
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};
use trnm_checkpoint_store::cell_adoption_floor_v1::{
    read_cell_adoption_journal_checkpoint_v1, write_new_cell_adoption_journal_checkpoint_v1,
    CellAdoptionFloorAuthorityV1, CellAdoptionFloorNamespaceV1, CellAdoptionJournalCheckpointV1,
    UnixCellAdoptionFloorStoreV1,
};

pub(crate) struct TestFloor {
    pub binding: CellAdoptionFloorBindingV1,
    pub client: UnixCellAdoptionFloorStoreV1,
    namespace: CellAdoptionFloorNamespaceV1,
    child: Option<Child>,
    temp: tempfile::TempDir,
}
impl TestFloor {
    pub fn new(policy: &CellAdoptionPolicyV1) -> Self {
        let temp = tempfile::tempdir().unwrap();
        fs::set_permissions(temp.path(), fs::Permissions::from_mode(0o700)).unwrap();
        let root = temp.path().canonicalize().unwrap();
        let namespace = CellAdoptionFloorNamespaceV1::new([113; 32], policy.digest()).unwrap();
        let client = UnixCellAdoptionFloorStoreV1::new(root.join("floor.sock"))
            .unwrap()
            .with_timeout(Duration::from_secs(2));
        let binding = CellAdoptionFloorBindingV1::new(namespace, client.clone());
        let mut value = Self {
            binding,
            client,
            namespace,
            child: None,
            temp,
        };
        value.start(None);
        value
    }
    fn start(&mut self, pin: Option<CellAdoptionJournalCheckpointV1>) {
        assert!(self.child.is_none());
        let root = self.temp.path().canonicalize().unwrap();
        let mut command = Command::new(std::env::current_exe().unwrap());
        command
            .args([
                "--exact",
                "pft_fresh_current_tests::external_floor::checkpoint_child",
                "--ignored",
                "--nocapture",
            ])
            .env("TRNM_FLOOR_TEST_ROOT", &root)
            .env("TRNM_FLOOR_TEST_SCOPE", hex::encode(self.namespace.scope()))
            .env(
                "TRNM_FLOOR_TEST_POLICY",
                hex::encode(self.namespace.policy_digest()),
            );
        if let Some(pin) = pin {
            let path = root.join(format!("pin-{}.bin", pin.record_count()));
            write_new_cell_adoption_journal_checkpoint_v1(&path, pin).unwrap();
            command.env("TRNM_FLOOR_TEST_REOPEN", &path);
        }
        let log = OpenOptions::new()
            .create(true)
            .append(true)
            .open(root.join("child.log"))
            .unwrap();
        command
            .stdout(Stdio::from(log.try_clone().unwrap()))
            .stderr(Stdio::from(log));
        self.child = Some(command.spawn().unwrap());
        let deadline = Instant::now() + Duration::from_secs(10);
        loop {
            if self.client.journal_checkpoint().is_ok() {
                break;
            }
            if let Some(status) = self.child.as_mut().unwrap().try_wait().unwrap() {
                panic!(
                    "custodian exited {status}: {}",
                    fs::read_to_string(root.join("child.log")).unwrap()
                );
            }
            assert!(Instant::now() < deadline, "custodian readiness timeout");
            thread::sleep(Duration::from_millis(10));
        }
    }
    pub fn stop(&mut self) {
        if let Some(mut child) = self.child.take() {
            if child.try_wait().unwrap().is_none() {
                child.kill().unwrap();
            }
            child.wait().unwrap();
        }
    }
}
impl Drop for TestFloor {
    fn drop(&mut self) {
        self.stop();
    }
}

#[test]
#[ignore = "subprocess entry used by real custodian tests"]
fn checkpoint_child() {
    let root = PathBuf::from(std::env::var_os("TRNM_FLOOR_TEST_ROOT").expect("subprocess fixture"));
    let bytes = |key: &str| hex::decode(std::env::var(key).unwrap()).unwrap();
    let namespace = CellAdoptionFloorNamespaceV1::new(
        bytes("TRNM_FLOOR_TEST_SCOPE").try_into().unwrap(),
        bytes("TRNM_FLOOR_TEST_POLICY").try_into().unwrap(),
    )
    .unwrap();
    let owner = if let Some(path) = std::env::var_os("TRNM_FLOOR_TEST_REOPEN") {
        let pin = read_cell_adoption_journal_checkpoint_v1(PathBuf::from(path)).unwrap();
        assert_eq!(pin.namespace(), namespace);
        CellAdoptionFloorAuthorityV1::reopen(root.join("floor.log"), pin).unwrap()
    } else {
        CellAdoptionFloorAuthorityV1::register_new(root.join("floor.log"), namespace).unwrap()
    };
    owner.serve_unix(root.join("floor.sock")).unwrap();
}

#[test]
fn actual_tas1_roundtrip_and_exact_external_floor_cold_recovery() {
    let mut f = setup("readout");
    let initial = f.owner.snapshot().unwrap();
    assert_eq!(f.floor.binding.load_recovery_floor().unwrap(), initial);
    let current = select(&mut f);
    let actual = f
        .floor
        .client
        .load_checked(f.floor.namespace)
        .unwrap()
        .unwrap();
    assert_eq!(actual.encode_tas1(), current.encode());
    assert_eq!(
        CellAdoptionSnapshotV1::decode(&actual.encode_tas1()).unwrap(),
        current
    );
    let pin = f.floor.client.journal_checkpoint().unwrap();
    assert_eq!(pin.record_count(), 2);
    f.floor.stop();
    f.floor.start(Some(pin));
    let retained = f.floor.binding.load_recovery_floor().unwrap();
    drop(f.owner);
    f.owner = CellAdoptionOwnerV1::open(&f.path, &f.policy, &retained).unwrap();
    assert_eq!(f.owner.snapshot().unwrap(), current);
    assert_eq!(
        f.floor
            .binding
            .reconcile_committed(&mut f.owner, [111; 32])
            .unwrap(),
        current
    );
    assert_eq!(f.floor.client.journal_checkpoint().unwrap(), pin);
}

#[test]
fn committed_without_floor_confirmation_refuses_before_resource_callback() {
    let mut f = setup("readout");
    let before = f.owner.snapshot().unwrap();
    let after = f
        .owner
        .decide(
            [111; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            f.version.commitment(),
            [171; 64],
        )
        .unwrap()
        .after()
        .clone();
    let ex = exec();
    let mut callbacks = 0;
    let result = r::predict_selected_pft(
        use_selected_owner(&mut f, &after, &ex),
        b"{",
        b"{",
        &expectation("first"),
        || {
            callbacks += 1;
            true
        },
    );
    assert!(matches!(
        result,
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(
            CellAdoptionFloorBindingErrorV1::SnapshotMismatch
        ))
    ));
    assert_eq!(callbacks, 0);
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [111; 32])
        .unwrap();
    let output = r::predict_selected_pft(
        use_selected_owner(&mut f, &after, &ex),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true,
    )
    .unwrap();
    check(output.prediction(), "first");
}

#[test]
fn missing_or_offline_custody_never_enrolls_during_use() {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let mut empty = TestFloor::new(&f.policy);
    let choice = PftAdoptionUseV1 {
        selection: use_owner(&mut f, &selected, &ex),
        recovery: &empty.binding,
    };
    assert!(matches!(
        r::predict_selected_pft(choice, b"{", b"{", &expectation("first"), || panic!(
            "missing floor ran input/resource callback"
        )),
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(
            CellAdoptionFloorBindingErrorV1::NotEnrolled
        ))
    ));
    assert_eq!(empty.client.journal_checkpoint().unwrap().record_count(), 0);
    empty.stop();
    let choice = PftAdoptionUseV1 {
        selection: use_owner(&mut f, &selected, &ex),
        recovery: &empty.binding,
    };
    assert!(matches!(
        r::predict_selected_pft(choice, b"{", b"{", &expectation("first"), || panic!(
            "offline floor ran input/resource callback"
        )),
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(
            CellAdoptionFloorBindingErrorV1::Store(_)
        ))
    ));
}

fn wait_connection(listener: &UnixListener) -> UnixStream {
    listener.set_nonblocking(true).unwrap();
    let deadline = Instant::now() + Duration::from_secs(10);
    loop {
        match listener.accept() {
            Ok((stream, _)) => {
                stream
                    .set_read_timeout(Some(Duration::from_secs(5)))
                    .unwrap();
                return stream;
            }
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                assert!(Instant::now() < deadline, "writer process barrier timeout");
                thread::sleep(Duration::from_millis(10));
            }
            Err(error) => panic!("accept writer barrier: {error}"),
        }
    }
}

#[test]
#[ignore = "subprocess entry used by actual SIGKILL recovery controls"]
fn adoption_writer_child() {
    let database =
        PathBuf::from(std::env::var_os("TRNM_FLOOR_TEST_DATABASE").expect("writer fixture"));
    let socket = PathBuf::from(std::env::var_os("TRNM_FLOOR_TEST_SOCKET").unwrap());
    let control = PathBuf::from(std::env::var_os("TRNM_FLOOR_TEST_CONTROL").unwrap());
    let version = version("readout");
    let boundary =
        CellModelUpdateBoundaryV1::new(&version, vec![CellFileRoleV1::Base], exec(), 1_000_000, 64)
            .unwrap();
    let policy = CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], boundary).unwrap();
    let namespace = CellAdoptionFloorNamespaceV1::new([113; 32], policy.digest()).unwrap();
    let binding = CellAdoptionFloorBindingV1::new(
        namespace,
        UnixCellAdoptionFloorStoreV1::new(socket).unwrap(),
    );
    let floor = binding.load_recovery_floor().unwrap();
    let mut owner = CellAdoptionOwnerV1::open(&database, &policy, &floor).unwrap();
    let before = owner.snapshot().unwrap();
    owner
        .decide(
            [111; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            version.commitment(),
            [171; 64],
        )
        .unwrap();
    if std::env::var("TRNM_FLOOR_TEST_CONFIRM").unwrap() == "yes" {
        binding.reconcile_committed(&mut owner, [111; 32]).unwrap();
    }
    let mut stream = UnixStream::connect(control).unwrap();
    stream.write_all(b"R").unwrap();
    // The parent kills this process at the durable cut. No success response is
    // returned to the original operation caller, and no second ID is generated.
    stream
        .set_read_timeout(Some(Duration::from_secs(15)))
        .unwrap();
    let mut release = [0];
    stream.read_exact(&mut release).unwrap();
    panic!("kill control was unexpectedly released");
}

fn kill_then_recover(external_was_confirmed: bool) {
    let mut f = setup("readout");
    let old_database = fs::read(&f.path).unwrap();
    let control = f._temp.path().join("writer-control.sock");
    let listener = UnixListener::bind(&control).unwrap();
    let log = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(f._temp.path().join("writer.log"))
        .unwrap();
    let mut child = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "pft_fresh_current_tests::external_floor::adoption_writer_child",
            "--ignored",
            "--nocapture",
        ])
        .env("TRNM_FLOOR_TEST_DATABASE", &f.path)
        .env("TRNM_FLOOR_TEST_SOCKET", f.floor.client.socket_path())
        .env("TRNM_FLOOR_TEST_CONTROL", &control)
        .env(
            "TRNM_FLOOR_TEST_CONFIRM",
            if external_was_confirmed { "yes" } else { "no" },
        )
        .stdout(Stdio::from(log.try_clone().unwrap()))
        .stderr(Stdio::from(log))
        .spawn()
        .unwrap();
    let mut stream = wait_connection(&listener);
    let mut ready = [0];
    stream.read_exact(&mut ready).unwrap();
    assert_eq!(ready, *b"R");
    child.kill().unwrap();
    let status = child.wait().unwrap();
    assert_eq!(status.signal(), Some(9));
    let external = f.floor.binding.load_recovery_floor().unwrap();
    assert_eq!(external.revision(), u64::from(external_was_confirmed));
    drop(f.owner);
    f.owner = CellAdoptionOwnerV1::open(&f.path, &f.policy, &external).unwrap();
    let view = f.owner.query_receipt_view([111; 32]).unwrap();
    let after = view.receipt().unwrap().after().clone();
    assert_eq!(after.revision(), 1);
    assert_eq!(view.observed_snapshot(), &after);
    if !external_was_confirmed {
        let ex = exec();
        assert!(matches!(
            r::predict_selected_pft(
                use_selected_owner(&mut f, &after, &ex),
                b"{",
                b"{",
                &expectation("first"),
                || panic!("unconfirmed local commit entered consumer")
            ),
            Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(_))
        ));
    }
    assert_eq!(
        f.floor
            .binding
            .reconcile_committed(&mut f.owner, [111; 32])
            .unwrap(),
        after
    );
    let pin = f.floor.client.journal_checkpoint().unwrap();
    assert_eq!(pin.record_count(), 2);
    assert_eq!(
        f.floor
            .binding
            .reconcile_committed(&mut f.owner, [111; 32])
            .unwrap(),
        after
    );
    assert_eq!(f.floor.client.journal_checkpoint().unwrap(), pin);
    assert_eq!(f.owner.snapshot().unwrap(), after);
    let ex = exec();
    let output = r::predict_selected_pft(
        use_selected_owner(&mut f, &after, &ex),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true,
    )
    .unwrap();
    check(output.prediction(), "first");
    let rollback = f._temp.path().join("older-copy.sqlite");
    fs::write(&rollback, old_database).unwrap();
    fs::set_permissions(&rollback, fs::Permissions::from_mode(0o600)).unwrap();
    let retained = f.floor.binding.load_recovery_floor().unwrap();
    assert!(CellAdoptionOwnerV1::open(&rollback, &f.policy, &retained).is_err());
    println!("actual SIGKILL signal=9 external_confirmed_before_kill={external_was_confirmed} recovered_request=111 revision=1 custodian_records=2 duplicate_advances=0 older_copy_refused=true");
}
#[test]
fn sigkill_after_local_commit_before_external_floor_then_original_id_reconcile() {
    kill_then_recover(false);
}
#[test]
fn sigkill_after_external_commit_before_caller_reply_then_original_id_readback() {
    kill_then_recover(true);
}

fn copied_history_advance_before_return(resident: bool) {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let mut cache = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    if resident {
        cache
            .predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || true,
            )
            .unwrap();
        assert_eq!(cache.retained_weight_bytes(), 32);
    }
    let copy_root = tempfile::tempdir().unwrap();
    let copy = copy_root.path().join("copy.sqlite");
    fs::copy(&f.path, &copy).unwrap();
    fs::set_permissions(&copy, fs::Permissions::from_mode(0o600)).unwrap();
    let mut other = CellAdoptionOwnerV1::open(&copy, &f.policy, &selected).unwrap();
    let binding = f.floor.binding.clone();
    let before = selected.clone();
    let model = f.version.commitment();
    let (start, started) = mpsc::channel();
    let (done, completed) = mpsc::channel();
    let writer = thread::spawn(move || {
        started.recv_timeout(Duration::from_secs(5)).unwrap();
        let after = other
            .decide(
                [202; 32],
                &before,
                CellAdoptionActionV1::Retain,
                model,
                [203; 64],
            )
            .unwrap()
            .after()
            .clone();
        binding.reconcile_committed(&mut other, [202; 32]).unwrap();
        done.send(after).unwrap();
    });
    let mut once = false;
    let mut check_current = || {
        if !once {
            once = true;
            start.send(()).unwrap();
            let after = completed.recv_timeout(Duration::from_secs(5)).unwrap();
            assert_eq!(after.selected(), selected.selected());
            assert_eq!(after.revision(), 2);
        }
        true
    };
    let result = if resident {
        cache.predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            &mut check_current,
        )
    } else {
        r::predict_selected_pft(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            &mut check_current,
        )
    };
    writer.join().unwrap();
    assert!(matches!(
        result,
        Err(r::PftSelectedReadoutErrorV1::RecoveryFloor(
            CellAdoptionFloorBindingErrorV1::SnapshotMismatch
        ))
    ));
    assert_eq!(cache.retained_weight_bytes(), 0);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
    assert_eq!(f.floor.binding.load_recovery_floor().unwrap().revision(), 2);
    println!("copied-history real owner advanced same-model floor under original SQLite guard; resident={resident}; return refused=true");
}
#[test]
fn external_copy_advance_refuses_cold_readout_at_return() {
    copied_history_advance_before_return(false);
}
#[test]
fn external_copy_advance_refuses_resident_readout_and_clears_cache_at_return() {
    copied_history_advance_before_return(true);
}

fn copy_frame(source: &mut UnixStream, target: &mut UnixStream) {
    let mut header = [0; 4];
    source.read_exact(&mut header).unwrap();
    let length = u32::from_be_bytes(header) as usize;
    assert!((1..=4096).contains(&length));
    let mut body = vec![0; length];
    source.read_exact(&mut body).unwrap();
    target.write_all(&header).unwrap();
    target.write_all(&body).unwrap();
}
fn final_floor_io_outlives_original_deadline(resident: bool) {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let mut cache = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    if resident {
        cache
            .predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || true,
            )
            .unwrap();
    }
    let proxy_dir = tempfile::tempdir().unwrap();
    let proxy_path = proxy_dir.path().join("forward.sock");
    let listener = UnixListener::bind(&proxy_path).unwrap();
    let actual_socket = f.floor.client.socket_path().to_path_buf();
    let deadline = Instant::now() + Duration::from_millis(500);
    let proxy = thread::spawn(move || {
        for index in 0..2 {
            let mut incoming = wait_connection(&listener);
            let mut actual = UnixStream::connect(&actual_socket).unwrap();
            actual
                .set_read_timeout(Some(Duration::from_secs(2)))
                .unwrap();
            copy_frame(&mut incoming, &mut actual);
            let mut header = [0; 4];
            actual.read_exact(&mut header).unwrap();
            let length = u32::from_be_bytes(header) as usize;
            assert!((1..=4096).contains(&length));
            let mut response = vec![0; length];
            actual.read_exact(&mut response).unwrap();
            if index == 1 {
                // Preserve the actual custodian response. Only its delivery is
                // delayed across the original caller's real Instant deadline.
                thread::sleep(
                    deadline.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
                );
            }
            incoming.write_all(&header).unwrap();
            incoming.write_all(&response).unwrap();
        }
        2
    });
    let recovery = CellAdoptionFloorBindingV1::new(
        f.floor.binding.namespace(),
        UnixCellAdoptionFloorStoreV1::new(&proxy_path)
            .unwrap()
            .with_timeout(Duration::from_secs(2)),
    );
    let mut expired_check_observed = false;
    let mut original_check = || {
        let current = Instant::now() < deadline;
        expired_check_observed |= !current;
        current
    };
    let choice = PftAdoptionUseV1 {
        selection: use_owner(&mut f, &selected, &ex),
        recovery: &recovery,
    };
    let result = if resident {
        cache.predict_selected(
            choice,
            &candidate(),
            &features("first"),
            &expectation("first"),
            &mut original_check,
        )
    } else {
        r::predict_selected_pft(
            choice,
            &candidate(),
            &features("first"),
            &expectation("first"),
            &mut original_check,
        )
    };
    assert_eq!(proxy.join().unwrap(), 2);
    assert!(expired_check_observed);
    assert!(matches!(
        result,
        Err(r::PftSelectedReadoutErrorV1::Numeric(
            c::PftErrorV1::ResourceBoundary
        ))
    ));
    assert_eq!(cache.retained_weight_bytes(), 0);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
    assert_eq!(f.floor.binding.load_recovery_floor().unwrap(), selected);
    println!("actual custodian return delayed beyond original deadline; resident={resident}; original resource check refused=true");
}
#[test]
fn cold_readout_rechecks_original_resource_after_final_floor_io() {
    final_floor_io_outlives_original_deadline(false);
}
#[test]
fn resident_readout_rechecks_original_resource_after_final_floor_io() {
    final_floor_io_outlives_original_deadline(true);
}

mod two_host_v1;
