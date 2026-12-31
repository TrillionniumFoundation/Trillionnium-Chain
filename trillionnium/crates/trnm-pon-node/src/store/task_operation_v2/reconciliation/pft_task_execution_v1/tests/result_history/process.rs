//! Real process cuts on either side of the original Node WAL COMMIT.
use super::*;
use std::{
    fs::OpenOptions,
    io::Read,
    os::unix::{net::UnixListener, process::ExitStatusExt},
    process::{Child, Command, Stdio},
    thread,
    time::{Duration, Instant},
};

struct KillOnDrop(Child);
impl Drop for KillOnDrop {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
#[ignore = "real child entry for the result COMMIT cut controls"]
fn native_pft_result_child() {
    use crate::cell_adoption_floor_v1::CellAdoptionFloorBindingV1;
    use trnm_checkpoint_store::cell_adoption_floor_v1::{
        CellAdoptionFloorNamespaceV1, UnixCellAdoptionFloorStoreV1,
    };
    let root =
        PathBuf::from(std::env::var_os("TRNM_PFT_RESULT_NODE_ROOT").expect("process fixture"));
    let adoption = PathBuf::from(std::env::var_os("TRNM_PFT_RESULT_ADOPTION").unwrap());
    let socket = PathBuf::from(std::env::var_os("TRNM_PFT_RESULT_FLOOR_SOCKET").unwrap());
    let settings = Settings::development_with_funded_service_contract_v1(
        Some(1),
        "native-public-evaluation-dev-v1",
        continuity_v1::PROFILE,
    )
    .unwrap();
    let mut node = Node::open(&root.join("node"), settings, 1).unwrap();
    let mut journal =
        NativeTaskOperationStoreV2::open(&root.join("journal.sqlite"), configuration(&node))
            .unwrap();
    let version = version();
    let execution = execution();
    let boundary = CellModelUpdateBoundaryV1::new(
        &version,
        vec![CellFileRoleV1::Base],
        execution.clone(),
        1_000_000,
        64,
    )
    .unwrap();
    let policy = CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], boundary).unwrap();
    let namespace = CellAdoptionFloorNamespaceV1::new([113; 32], policy.digest()).unwrap();
    let recovery = CellAdoptionFloorBindingV1::new(
        namespace,
        UnixCellAdoptionFloorStoreV1::new(socket).unwrap(),
    );
    let snapshot = recovery.load_recovery_floor().unwrap();
    let mut owner = CellAdoptionOwnerV1::open(&adoption, &policy, &snapshot).unwrap();
    let request =
        NativePftTaskRequestV1::new(version.commitment(), execution.clone(), expectations())
            .unwrap();
    let choice = PftAdoptionUseV1 {
        selection: CellAdoptionUseV1 {
            owner: &mut owner,
            snapshot: &snapshot,
            execution: &execution,
        },
        recovery: &recovery,
    };
    let result = node.execute_selected_pft_task_recorded_v1(
        &mut journal,
        [31; 32],
        &request,
        choice,
        &candidate(),
        &features(),
        || true,
    );
    panic!("child escaped the selected COMMIT barrier: {result:?}");
}

fn run_cut(point: &str, expected_phase: u8, durable: bool) {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let control = f._directory.path().join("result-control.sock");
    let listener = UnixListener::bind(&control).unwrap();
    listener.set_nonblocking(true).unwrap();
    let log_path = f._directory.path().join("result-child.log");
    let log = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&log_path)
        .unwrap();
    let exact = format!(
        "{}::native_pft_result_child",
        module_path!().split_once("::").unwrap().1
    );
    // Release the original exclusive writer lease. No test bypasses that lease.
    drop(f.node);
    let mut child = KillOnDrop(
        Command::new(std::env::current_exe().unwrap())
            .args(["--exact", &exact, "--ignored", "--nocapture"])
            .env("TRNM_PFT_RESULT_NODE_ROOT", f._directory.path())
            .env(
                "TRNM_PFT_RESULT_ADOPTION",
                selection._directory.path().join("adoption.sqlite"),
            )
            .env(
                "TRNM_PFT_RESULT_FLOOR_SOCKET",
                selection.floor.client.socket_path(),
            )
            .env("TRNM_PFT_RESULT_CONTROL", &control)
            .env("TRNM_PFT_RESULT_CRASH_CUT", point)
            .stdout(Stdio::from(log.try_clone().unwrap()))
            .stderr(Stdio::from(log))
            .spawn()
            .unwrap(),
    );
    let deadline = Instant::now() + Duration::from_secs(15);
    let mut stream = loop {
        match listener.accept() {
            Ok((stream, _)) => break stream,
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                if let Some(status) = child.0.try_wait().unwrap() {
                    panic!(
                        "result child exited {status}: {}",
                        std::fs::read_to_string(&log_path).unwrap()
                    );
                }
                assert!(
                    Instant::now() < deadline,
                    "result barrier timeout: {}",
                    std::fs::read_to_string(&log_path).unwrap()
                );
                thread::sleep(Duration::from_millis(10));
            }
            Err(error) => panic!("result control listener: {error}"),
        }
    };
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut phase = [0];
    stream.read_exact(&mut phase).unwrap();
    assert_eq!(phase[0], expected_phase);
    let begun = f.journal.snapshot(claim).unwrap().begun.unwrap();
    assert!(begun.new_execution);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    // An independent real SQLite reader observes either both committed rows or
    // neither. The notification socket carries no result bytes for recovery.
    let read = rusqlite::Connection::open(f.node_path.join("native.sqlite")).unwrap();
    let count:usize=read.query_row(
        "SELECT count(*) FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v1:*'",[],|r|r.get(0),
    ).unwrap();
    assert_eq!(count, if durable { 2 } else { 0 });
    let observed: Option<Vec<u8>> = if durable {
        Some(
            read.query_row(
                "SELECT value FROM metadata WHERE key=?1",
                [format!("{PREFIX}{}", hex::encode(claim))],
                |r| r.get(0),
            )
            .unwrap(),
        )
    } else {
        None
    };
    drop(read);
    child.0.kill().unwrap();
    assert_eq!(child.0.wait().unwrap().signal(), Some(9));
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    drop(f.journal);
    f.journal = NativeTaskOperationStoreV2::open(&f.journal_path, configuration(&f.node)).unwrap();
    assert_eq!(f.journal.snapshot(claim).unwrap().begun, Some(begun));
    let checkpoint = f.journal.checkpoint().unwrap();
    let view = f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap();
    assert_eq!(view.result().is_some(), durable);
    if let Some(original) = &observed {
        assert_eq!(view.result().unwrap().measurement_preimage(), original);
        assert_eq!(view.result().unwrap().output_le_bytes(), oracle());
    }
    selection.floor.stop();
    let retry = f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("a killed result writer was dispatched again"),
        )
        .unwrap();
    match (durable, retry) {
        (true, NativePftRecordedTaskOutcomeV1::Recovered(value)) => {
            assert_eq!(value.measurement_preimage(), observed.unwrap());
        }
        (false, NativePftRecordedTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)) => {}
        (_, other) => panic!("wrong cold result at {point}: {other:?}"),
    }
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
    println!("actual New -> numeric PFT -> {point} -> SIGKILL=9 -> cold owners; durable_result={durable}; repeat_dispatch=0; costs/Complete/pay absent");
}

#[test]
fn sigkill_before_result_commit_recovers_pending_without_recompute() {
    run_cut("before-commit", b'B', false);
}
#[test]
fn sigkill_after_result_commit_before_ack_recovers_exact_history() {
    run_cut("after-commit", b'A', true);
}
