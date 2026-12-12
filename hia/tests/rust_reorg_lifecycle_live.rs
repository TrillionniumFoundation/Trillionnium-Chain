// This file is included only in the disposable original Node test module.
use std::io::{Read as LiveRead, Write as LiveWrite};
use std::process::{Child as LiveChild, Command as LiveCommand, Stdio as LiveStdio};
use std::sync::mpsc::{self as live_mpsc, Receiver as LiveRx, SyncSender as LiveTx};
use std::thread::{self as live_thread, JoinHandle as LiveJoin};

const LIVE_EXTENT: usize = 544;
type LiveAnswer = std::result::Result<Vec<u8>, &'static str>;
struct LifecycleExchange {
    child: LiveChild,
    io: Option<LiveJoin<()>>,
    input: Option<LiveTx<Vec<u8>>>,
    answer: LiveRx<LiveAnswer>,
    receipt: Option<&'static str>,
}

impl LifecycleExchange {
    fn start(mode: &str) -> Self {
        let mut child = LiveCommand::new(std::env::var_os("TRNM_TEST_REORG_PYTHON").unwrap())
            .args(["-B", "-m", "hia.tests.reorg_lifecycle_worker"])
            .arg(std::env::var_os("TRNM_TEST_REORG_BACKEND").unwrap())
            .arg(mode)
            .current_dir(std::env::var_os("TRNM_TEST_REORG_ROOT").unwrap())
            .stdin(LiveStdio::piped()).stdout(LiveStdio::piped()).stderr(LiveStdio::inherit())
            .spawn().unwrap();
        let mut input = child.stdin.take().unwrap();
        let mut output = child.stdout.take().unwrap();
        let (sender, request) = live_mpsc::sync_channel::<Vec<u8>>(1);
        let (response, answer) = live_mpsc::sync_channel::<LiveAnswer>(1);
        let io = live_thread::spawn(move || {
            let mut ready = [0u8; 4];
            if output.read_exact(&mut ready).is_err() || &ready != b"RCR0" {
                let _ = response.send(Err("boot"));
                return;
            }
            if response.send(Ok(ready.to_vec())).is_err() { return; }
            let Ok(bytes) = request.recv() else { return; };
            if input.write_all(&bytes).is_err() {
                let _ = response.send(Err("send"));
                return;
            }
            drop(input);
            let mut reply = Vec::new();
            match output.take((4 + 1 + LIVE_EXTENT + 1) as u64).read_to_end(&mut reply) {
                Ok(0) => { let _ = response.send(Err("eof")); }
                Ok(n) if n == 4 + 1 + LIVE_EXTENT => { let _ = response.send(Ok(reply)); }
                _ => { let _ = response.send(Err("wrong")); }
            }
        });
        let result = Self { child, io:Some(io), input:Some(sender), answer, receipt:None };
        assert_eq!(result.answer.recv_timeout(Duration::from_secs(60)).unwrap().unwrap(), b"RCR0");
        result
    }

    fn compare(&mut self, frame: Vec<u8>) -> bool {
        assert_eq!(frame.len(), LIVE_EXTENT);
        self.input.take().unwrap().send(frame.clone()).unwrap();
        let result = match self.answer.recv_timeout(Duration::from_secs(2)) {
            Ok(Ok(reply)) if &reply[..5] == b"RCR1\x00" && reply[5..] == frame => "ok",
            Ok(Ok(_)) => "wrong",
            Ok(Err(kind)) => kind,
            Err(live_mpsc::RecvTimeoutError::Timeout) => "timeout",
            Err(live_mpsc::RecvTimeoutError::Disconnected) => "eof",
        };
        self.receipt = Some(result);
        result == "ok"
    }
}

impl Drop for LifecycleExchange {
    fn drop(&mut self) {
        drop(self.input.take());
        if self.receipt == Some("timeout") || self.receipt.is_none() {
            let _ = self.child.kill();
        }
        let _ = self.child.wait();
        if let Some(io) = self.io.take() {
            let _ = io.join();
        }
    }
}

thread_local! {
    static LIVE_REORG: std::cell::RefCell<Option<LifecycleExchange>> = const { std::cell::RefCell::new(None) };
}

pub(super) fn compare_live_lifecycle(
    node: &Node,
    row: &Lifecycle,
    expected: &Reservation,
    outcome: u64,
    cursor: Option<u64>,
    reason: &str,
) -> Result<()> {
    if outcome != 2 {
        return Ok(());
    }
    LIVE_REORG.with(|active| {
        let mut active = active.borrow_mut();
        let Some(exchange) = active.as_mut() else { return Ok(()); };
        // Only the real cancellation owner's open SQLite transaction and its
        // already-written outcome may reach this native comparison.
        assert!(!node.db.is_autocommit());
        assert_eq!((row.outcome, row.cursor, row.reason.as_str()), (2, cursor, reason));
        let frame = binding_frame(row, expected, outcome, cursor, reason);
        ensure(exchange.compare(frame), "REORG_LIFECYCLE")
    })
}

#[test]
fn native_reorg_same_transaction_receipt_preserves_original_state() {
    let mode = std::env::var("TRNM_TEST_REORG_MODE").unwrap();
    assert!(matches!(mode.as_str(), "ok" | "wrong" | "eof" | "timeout"));
    let authenticated = std::env::var("TRNM_TEST_REORG_STORAGE").unwrap() == "authenticated";
    let dir = tempfile::tempdir().unwrap();
    let (mut node, target, _) = fixture(dir.path(), authenticated);
    let active = node.read_active().unwrap();
    let active_sql = active_sql_bytes(&node.db);
    let replay = retained_replay(&node.db);
    let mut visited = Vec::new();
    LIVE_REORG.with(|handle| *handle.borrow_mut() = Some(LifecycleExchange::start(&mode)));
    let err = node.activate_with_fault_and_progress(
        target.id().unwrap(),
        Some(&mut |point| {
            visited.push(point.to_owned());
            if point == "intent" {
                Err(Error::new(crate::ErrorCode::LegacyRequestDeadline))
            } else {
                Ok(())
            }
        }),
        &mut || Ok(()),
        None,
    ).unwrap_err();
    let mut exchange = LIVE_REORG.with(|handle| handle.borrow_mut().take().unwrap());
    assert_eq!(exchange.receipt, Some(mode.as_str()));
    let committed = mode == "ok";
    assert!(err.is(if committed { crate::ErrorCode::LegacyRequestDeadline } else { crate::ErrorCode::ReorgLifecycle }), "{err}");
    assert!(visited.iter().any(|x| x == "cancel-lifecycle-written"));
    assert_eq!(visited.iter().any(|x| x == "cancel-committed"), committed);
    assert!(node.db.is_autocommit());
    assert_eq!(node.read_active().unwrap(), active);
    assert_eq!(active_sql_bytes(&node.db), active_sql);
    assert_eq!(retained_replay(&node.db), replay);
    let expected = if committed { (2,2,Some(0),"REQUEST_DEADLINE".into()) }
                   else { (0,0,None,String::new()) };
    assert_eq!(row(&node), expected);
    let online_lifecycle = lifecycle_bytes(&node);
    let path = dir.path().join("native.sqlite");
    drop(node);
    let cold = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(active_sql_bytes(&cold), active_sql);
    assert_eq!(retained_replay(&cold), replay);
    assert_eq!(lifecycle_db_bytes(&cold), online_lifecycle);
    let done: u64 = cold.query_row(
        "SELECT done FROM reorg WHERE singleton=1", [], |result| result.get(0)
    ).unwrap();
    assert_eq!(done, expected.0);
    println!("HIA_LIVE_REORG {} {} {}", mode, if authenticated {"authenticated"} else {"legacy"}, done);
    // Close the owned test child normally; Drop kills only the timeout case.
    if mode != "timeout" { assert!(exchange.child.wait().unwrap().success()); }
}
