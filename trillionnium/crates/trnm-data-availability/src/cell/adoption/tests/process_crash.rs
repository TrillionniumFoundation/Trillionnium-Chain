//! Process death through the real TCA1 owner, followed by SQLite reopen.
//! This does not simulate host power loss or independent floor custody.
use super::*;
use std::{
    cell::RefCell,
    io::{Read, Write},
    os::unix::{
        fs::OpenOptionsExt,
        net::{UnixListener, UnixStream},
        process::ExitStatusExt,
    },
    path::Path,
    process::{Child, Command, Stdio},
    time::{Duration, Instant},
};

const CHILD_INPUT: &str = "TRNM_CELL_ADOPTION_CRASH_INPUT_V1";
const CHILD_CUT: &str = "TRNM_CELL_ADOPTION_CRASH_POINT_V1";
const CHILD_TEST: &str = "cell::adoption::tests::process_crash::decision_child";
const TIMEOUT: Duration = Duration::from_secs(30);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Cut {
    AfterDecisionInsert,
    BeforeCommit,
    AfterCommit,
}

impl Cut {
    fn name(self) -> &'static str {
        match self {
            Self::AfterDecisionInsert => "after-decision-insert",
            Self::BeforeCommit => "before-commit",
            Self::AfterCommit => "after-commit",
        }
    }

    fn parse(value: &str) -> Self {
        match value {
            "after-decision-insert" => Self::AfterDecisionInsert,
            "before-commit" => Self::BeforeCommit,
            "after-commit" => Self::AfterCommit,
            _ => panic!("unknown adoption crash point"),
        }
    }
}

thread_local! {
    static BARRIER: RefCell<Option<(Cut, UnixStream)>> = const { RefCell::new(None) };
}

/// Only the explicitly launched test child arms this thread-local barrier.
/// No production environment switch or replacement owner is introduced.
pub(super) fn pause_at(point: Cut) {
    BARRIER.with(|slot| {
        let mut slot = slot.borrow_mut();
        if slot.as_ref().is_some_and(|(armed, _)| *armed == point) {
            let (_, mut stream) = slot.take().unwrap();
            stream.write_all(point.name().as_bytes()).unwrap();
            let mut command = [0];
            stream.read_exact(&mut command).unwrap();
            assert_eq!(
                command, *b"C",
                "only an explicit parent continuation may release a cut"
            );
        }
    });
}

fn private_file(path: &Path, bytes: &[u8]) {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(bytes).unwrap();
    file.sync_all().unwrap();
}

struct CrashFixture {
    _directory: tempfile::TempDir,
    path: PathBuf,
    anchor: CellVersionManifestV1,
    candidate: CellVersionManifestV1,
    competitor: CellVersionManifestV1,
    policy: CellAdoptionPolicyV1,
    before: CellAdoptionSnapshotV1,
}

impl CrashFixture {
    fn new() -> Self {
        let mut f = setup();
        let before = bootstrap(&mut f);
        observe_next(&mut f);
        let competitor = successor(&f.store, &f.anchor, 82);
        f.owner
            .observe_candidate(
                &competitor,
                Some(f.anchor.commitment()),
                CellCandidateEvidenceV1::default(),
            )
            .unwrap();
        let parent = f.path.parent().unwrap();
        private_file(&parent.join("crash-anchor.tcv1"), &f.anchor.encode());
        private_file(&parent.join("crash-candidate.tcv1"), &f.candidate.encode());
        private_file(&parent.join("crash-before.tas1"), &before.encode());
        // The child starts as the only connection to this adoption database.
        // No destructor will run in the process killed by its parent.
        drop(f.owner);
        Self {
            _directory: f._directory,
            path: f.path,
            anchor: f.anchor,
            candidate: f.candidate,
            competitor,
            policy: f.policy,
            before,
        }
    }

    fn open(&self, floor: &CellAdoptionSnapshotV1) -> CellAdoptionOwnerV1 {
        CellAdoptionOwnerV1::open(&self.path, &self.policy, floor).unwrap()
    }

    fn retry(&self, owner: &mut CellAdoptionOwnerV1) -> CellAdoptionReceiptV1 {
        owner
            .decide(
                [2; 32],
                &self.before,
                CellAdoptionActionV1::Adopt,
                self.candidate.commitment(),
                [72; 64],
            )
            .unwrap()
    }

    fn journal_counts(&self) -> (u64, u64) {
        let connection = rusqlite::Connection::open_with_flags(
            &self.path,
            rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )
        .unwrap();
        connection
            .query_row(
                "SELECT count(*),coalesce(sum(request_id=?1),0) FROM adoption_decisions",
                rusqlite::params![[2u8; 32].as_slice()],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap()
    }

    fn paused_child(&self, cut: Cut) -> (ChildGuard, UnixStream) {
        let parent = self.path.parent().unwrap();
        let listener = UnixListener::bind(parent.join("crash-barrier.sock")).unwrap();
        listener.set_nonblocking(true).unwrap();
        let stderr = parent.join("crash-child.stderr");
        let mut child = ChildGuard {
            child: Command::new(std::env::current_exe().unwrap())
                .args([
                    "--exact",
                    CHILD_TEST,
                    "--ignored",
                    "--nocapture",
                    "--test-threads=1",
                ])
                .env(CHILD_INPUT, parent)
                .env(CHILD_CUT, cut.name())
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(fs::File::create(&stderr).unwrap())
                .spawn()
                .unwrap(),
            stderr,
        };
        let deadline = Instant::now() + TIMEOUT;
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {}
                Err(error) => panic!("adoption crash barrier accept: {error}"),
            }
            assert!(
                child.child.try_wait().unwrap().is_none(),
                "adoption child exited before barrier: {}",
                child.diagnostic()
            );
            assert!(
                Instant::now() < deadline,
                "adoption child barrier timeout: {}",
                child.diagnostic()
            );
            std::thread::sleep(Duration::from_millis(5));
        };
        stream.set_read_timeout(Some(TIMEOUT)).unwrap();
        let mut reached = vec![0; cut.name().len()];
        stream.read_exact(&mut reached).unwrap();
        assert_eq!(reached, cut.name().as_bytes());
        (child, stream)
    }
}

struct ChildGuard {
    child: Child,
    stderr: PathBuf,
}

impl ChildGuard {
    fn diagnostic(&self) -> String {
        fs::read_to_string(&self.stderr).unwrap_or_default()
    }

    fn wait_success(&mut self) {
        let deadline = Instant::now() + TIMEOUT;
        loop {
            if let Some(status) = self.child.try_wait().unwrap() {
                assert!(status.success(), "{}", self.diagnostic());
                return;
            }
            assert!(
                Instant::now() < deadline,
                "adoption child completion timeout: {}",
                self.diagnostic()
            );
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    fn kill_at(&mut self, cut: Cut) {
        self.child.kill().unwrap();
        let status = self.child.wait().unwrap();
        assert_eq!(
            status.signal(),
            Some(libc::SIGKILL),
            "{}",
            self.diagnostic()
        );
        eprintln!("TCA1 process cut={} signal=SIGKILL confirmed", cut.name());
    }
}

impl Drop for ChildGuard {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[test]
#[ignore = "subprocess entry point; run only through the process-crash tests"]
fn decision_child() {
    let parent = PathBuf::from(std::env::var_os(CHILD_INPUT).expect("explicit test child input"));
    let cut = Cut::parse(&std::env::var(CHILD_CUT).expect("explicit test child cut"));
    let anchor =
        CellVersionManifestV1::decode(&fs::read(parent.join("crash-anchor.tcv1")).unwrap())
            .unwrap();
    let candidate =
        CellVersionManifestV1::decode(&fs::read(parent.join("crash-candidate.tcv1")).unwrap())
            .unwrap();
    let before =
        CellAdoptionSnapshotV1::decode(&fs::read(parent.join("crash-before.tas1")).unwrap())
            .unwrap();
    let policy = CellAdoptionPolicyV1::new([1; 32], [2; 32], [3; 32], boundary(&anchor)).unwrap();
    let mut owner =
        CellAdoptionOwnerV1::open(&parent.join("adoption.sqlite"), &policy, &before).unwrap();
    let stream = UnixStream::connect(parent.join("crash-barrier.sock")).unwrap();
    stream.set_read_timeout(Some(TIMEOUT)).unwrap();
    BARRIER.with(|slot| *slot.borrow_mut() = Some((cut, stream)));
    let receipt = owner
        .decide(
            [2; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            candidate.commitment(),
            [72; 64],
        )
        .unwrap();
    BARRIER.with(|slot| assert!(slot.borrow().is_none(), "armed cut was not reached"));
    assert_eq!(receipt.after().revision(), 2);
    assert_eq!(owner.query_receipt([2; 32]).unwrap(), Some(receipt.clone()));
    assert_eq!(owner.snapshot().unwrap(), *receipt.after());
}

fn exercise(cut: Cut) {
    let f = CrashFixture::new();
    let (mut child, _barrier) = f.paused_child(cut);
    if cut != Cut::AfterCommit {
        let mut reader = f.open(&f.before);
        assert_eq!(reader.snapshot().unwrap(), f.before);
        assert_eq!(reader.query_receipt([2; 32]).unwrap(), None);
        assert_eq!(f.journal_counts(), (1, 0));
        assert!(reader
            .decide(
                [9; 32],
                &f.before,
                CellAdoptionActionV1::Adopt,
                f.competitor.commitment(),
                [79; 64],
            )
            .is_err());
        assert_eq!(reader.snapshot().unwrap(), f.before);
        assert!(
            fs::metadata(f.path.with_file_name("adoption.sqlite-journal"))
                .unwrap()
                .len()
                > 0
        );
    }
    child.kill_at(cut);

    let mut cold = f.open(&f.before);
    let observed = cold.snapshot().unwrap();
    // Query needs only the request ID, not the lost decision arguments.
    let queried = cold.query_receipt([2; 32]).unwrap();
    if cut == Cut::AfterCommit {
        assert_eq!(observed.revision(), 2);
        assert_eq!(observed.selected(), Some(f.candidate.commitment()));
        assert_eq!(queried.as_ref().unwrap().after(), &observed);
        assert_eq!(f.journal_counts(), (2, 1));
    } else {
        assert_eq!(observed, f.before);
        assert_eq!(queried, None);
        assert_eq!(f.journal_counts(), (1, 0));
    }
    assert_eq!(cold.query_receipt([99; 32]).unwrap(), None);
    assert_eq!(cold.snapshot().unwrap(), observed);
    let receipt = f.retry(&mut cold);
    if let Some(queried) = queried {
        assert_eq!(queried, receipt);
    }
    assert_eq!(receipt.before(), &f.before);
    assert_eq!(receipt.after().revision(), 2);
    assert_eq!(receipt.after().selected(), Some(f.candidate.commitment()));
    assert_eq!(cold.snapshot().unwrap(), *receipt.after());
    assert_eq!(f.journal_counts(), (2, 1));
    drop(cold);

    // A second cold reopen retains exact identity. Changed payload and a
    // competing stale parent cannot spend another revision.
    let mut cold = f.open(receipt.after());
    assert_eq!(cold.query_receipt([2; 32]).unwrap(), Some(receipt.clone()));
    assert_eq!(f.retry(&mut cold), receipt);
    assert!(cold
        .decide(
            [2; 32],
            &f.before,
            CellAdoptionActionV1::Adopt,
            f.candidate.commitment(),
            [73; 64],
        )
        .is_err());
    for expected in [&f.before, receipt.after()] {
        assert!(cold
            .decide(
                [3; 32],
                expected,
                CellAdoptionActionV1::Adopt,
                f.competitor.commitment(),
                [74; 64],
            )
            .is_err());
    }
    assert_eq!(cold.snapshot().unwrap(), *receipt.after());
    assert_eq!(f.journal_counts(), (2, 1));

    // Rollback is a new event, not truncation of operation history. A late
    // result lookup/retry cannot reactivate the older selection.
    let rolled_back = cold
        .decide(
            [4; 32],
            receipt.after(),
            CellAdoptionActionV1::Rollback,
            f.anchor.commitment(),
            [75; 64],
        )
        .unwrap();
    assert_eq!(rolled_back.after().revision(), 3);
    drop(cold);
    let mut cold = f.open(rolled_back.after());
    assert_eq!(cold.query_receipt([2; 32]).unwrap(), Some(receipt.clone()));
    assert_eq!(f.retry(&mut cold), receipt);
    assert_eq!(cold.snapshot().unwrap(), *rolled_back.after());
    assert_eq!(f.journal_counts(), (3, 1));
    let called = Cell::new(false);
    assert!(cold
        .with_selected_guard(receipt.after(), &f.candidate, &execution(), || {
            called.set(true);
            Ok(())
        })
        .is_err());
    assert!(!called.get());
    eprintln!(
        "TCA1 process cut={} cold-query=exact request-conflict=refused stale-parent=refused history-revision=3",
        cut.name()
    );
}

#[test]
fn sigkill_after_receipt_insert_preserves_atomic_selection_and_exact_retry() {
    exercise(Cut::AfterDecisionInsert);
}

#[test]
fn sigkill_before_commit_preserves_atomic_selection_and_exact_retry() {
    exercise(Cut::BeforeCommit);
}

#[test]
fn sigkill_after_commit_recovers_lost_ack_without_duplicate_or_reactivation() {
    exercise(Cut::AfterCommit);
}

#[test]
fn absent_receipt_during_inflight_insert_can_later_commit_under_the_same_id() {
    let f = CrashFixture::new();
    let (mut child, mut barrier) = f.paused_child(Cut::AfterDecisionInsert);
    let mut reader = f.open(&f.before);
    let absent = reader.query_receipt_view([2; 32]).unwrap();
    assert_eq!(absent.receipt(), None);
    assert_eq!(absent.observed_snapshot(), &f.before);
    assert_eq!(f.journal_counts(), (1, 0));

    // The original writer remains alive. None is not cancellation, and the
    // reader must retain request 2 instead of issuing a replacement identity.
    barrier.write_all(b"C").unwrap();
    child.wait_success();
    let committed_view = reader.query_receipt_view([2; 32]).unwrap();
    let committed = committed_view.receipt().unwrap().clone();
    assert_eq!(committed_view.observed_snapshot(), committed.after());
    // A view owns the exact lookup/floor pair from its read transaction.
    // Another process's later commit cannot mix a new floor into that pair.
    assert_eq!(absent.receipt(), None);
    assert_eq!(absent.observed_snapshot(), &f.before);
    assert_eq!(committed.before(), &f.before);
    assert_eq!(committed.after().revision(), 2);
    assert_eq!(committed.after().selected(), Some(f.candidate.commitment()));
    assert_eq!(f.retry(&mut reader), committed);
    assert_eq!(f.journal_counts(), (2, 1));
    drop(reader);
    let mut cold = f.open(committed.after());
    assert_eq!(cold.query_receipt([2; 32]).unwrap(), Some(committed));
    assert_eq!(f.journal_counts(), (2, 1));
    eprintln!("TCA1 in-flight query=None continuation=original-writer committed-query=Some same-request-id=true");
}
