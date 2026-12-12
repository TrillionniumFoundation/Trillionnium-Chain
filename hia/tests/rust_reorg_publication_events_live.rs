// Test-only source included from the disposable pinned original Node.
use std::io::{Read as PublicationRead, Write as PublicationWrite};
use std::process::{Child as PublicationChild, Command as PublicationCommand, Stdio as PublicationStdio};
use std::sync::mpsc as publication_mpsc;
use std::thread as publication_thread;

const PUBLICATION_EVENT_ROW: usize = 48;
const PUBLICATION_FENCE_LEN: usize = 216;
const PUBLICATION_MAX_EXTENT: usize = 2 + PUBLICATION_FENCE_LEN + 2 * 64 * PUBLICATION_EVENT_ROW;

#[derive(Clone, Copy)]
enum PublicationControl {
    Match,
    EventAt(usize),
    Fence,
}

impl PublicationControl {
    fn status(self) -> u8 {
        match self {
            Self::Match => 0,
            Self::EventAt(_) => 1,
            Self::Fence => 2,
        }
    }
}

struct PublicationSnapshot {
    db: Connection,
    facts: BTreeMap<String, Vec<Vec<String>>>,
}

impl PublicationSnapshot {
    fn begin(path: &std::path::Path) -> Self {
        let db = Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        db.execute_batch("BEGIN").unwrap();
        let facts = facts(&db);
        Self { db, facts }
    }

    fn unchanged(&self) {
        assert!(!self.db.is_autocommit());
        assert_eq!(facts(&self.db), self.facts);
    }
}
struct PublicationExchange {
    child: PublicationChild,
    io: Option<publication_thread::JoinHandle<()>>,
    request: Option<publication_mpsc::SyncSender<Vec<u8>>>,
    reply: publication_mpsc::Receiver<Vec<u8>>,
    status: Option<u8>,
    control: PublicationControl,
    native_fence: bool,
    event_count: usize,
    snapshot: Option<PublicationSnapshot>,
}

impl PublicationExchange {
    fn start(control: PublicationControl, native_fence: bool, event_count: usize,
             snapshot: Option<PublicationSnapshot>) -> Self {
        assert!((1..=64).contains(&event_count));
        match control {
            PublicationControl::Fence => assert!(native_fence),
            PublicationControl::EventAt(i) => assert!(i < event_count),
            PublicationControl::Match => {},
        }
        let mut child = PublicationCommand::new(std::env::var_os("TRNM_TEST_PUB_PYTHON").unwrap())
            .args(["-B", "-m", "hia.tests.reorg_publication_events_worker"])
            .arg(std::env::var_os("TRNM_TEST_PUB_BACKEND").unwrap())
            .arg(if native_fence { "fence" } else { "events" })
            .current_dir(std::env::var_os("TRNM_TEST_PUB_ROOT").unwrap())
            .stdin(PublicationStdio::piped()).stdout(PublicationStdio::piped())
            .stderr(PublicationStdio::inherit()).spawn().unwrap();
        let mut input = child.stdin.take().unwrap();
        let mut output = child.stdout.take().unwrap();
        let (request, pending) = publication_mpsc::sync_channel::<Vec<u8>>(1);
        let (response, reply) = publication_mpsc::sync_channel::<Vec<u8>>(1);
        let io = publication_thread::spawn(move || {
            let mut ready = [0u8; 4];
            if output.read_exact(&mut ready).is_err() || response.send(ready.to_vec()).is_err() {
                return;
            }
            let Ok(frame) = pending.recv() else { return; };
            if input.write_all(&frame).is_err() { return; }
            drop(input);
            let mut receipt = Vec::new();
            if output.take((PUBLICATION_MAX_EXTENT + 6) as u64).read_to_end(&mut receipt).is_ok() {
                let _ = response.send(receipt);
            }
        });
        let handle = Self { child, io:Some(io), request:Some(request), reply, status:None, control, native_fence, event_count, snapshot };
        assert_eq!(handle.reply.recv_timeout(std::time::Duration::from_secs(60)).unwrap(), b"PRE0");
        handle
    }

    fn query(&mut self, frame: Vec<u8>) -> Result<()> {
        let width = if self.native_fence { PUBLICATION_FENCE_LEN } else { 0 };
        assert_eq!(frame.len(), 2 + width + 2 * self.event_count * PUBLICATION_EVENT_ROW);
        self.request.take().unwrap().send(frame.clone()).map_err(|_|Error::from("HIA_PUBLICATION_SEND"))?;
        let receipt = self.reply.recv_timeout(std::time::Duration::from_secs(2))
            .map_err(|_| Error::from("HIA_PUBLICATION_TIMEOUT"))?;
        ensure(receipt.len() == 5 + frame.len(), "HIA_PUBLICATION_SHAPE")?;
        ensure(&receipt[..4] == b"PRE1" && receipt[5..] == frame, "HIA_PUBLICATION_BINDING")?;
        self.status = Some(receipt[4]);
        let code = if receipt[4] == 2 { "HIA_PUBLICATION_NATIVE_FENCE_REFUSAL" }
            else { "HIA_PUBLICATION_NATIVE_REFUSAL" };
        ensure(receipt[4] == 0, code).map_err(Error::local_integrity)
    }
}

impl Drop for PublicationExchange {
    fn drop(&mut self) {
        drop(self.request.take());
        if self.status.is_none() { let _ = self.child.kill(); }
        let _ = self.child.wait();
        if let Some(io) = self.io.take() { let _ = io.join(); }
    }
}

thread_local! {
    static PUBLICATION_NATIVE: std::cell::RefCell<Option<PublicationExchange>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn compare_live_publication_events(
    node: &Node, old: Hash, target: Hash, generation: u64, expected: &[(u64, u64, Hash)]
) -> Result<()> {
    PUBLICATION_NATIVE.with(|pending| {
        let mut slot = pending.borrow_mut();
        let Some(exchange) = slot.as_mut() else { return Ok(()); };
        assert!(!node.db.is_autocommit());
        let (active, active_gen) = node.active()?;
        let active_slot = node.slot()?;
        let (reorg_old, reorg_new, reorg_gen, cursor, done): ReorgRow = node.db.query_row(
            "SELECT old_tip,new_tip,generation,cursor,done FROM reorg WHERE singleton=1",
            [], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?, row.get(4)?)),
        )?;
        if !exchange.native_fence {
            assert_eq!((active, active_gen), (target, generation));
            assert_eq!(active_slot, generation);
            assert_eq!(done, 1);
        }
        let mut sql = node.db.prepare(
            "SELECT ordinal,kind,block FROM events WHERE generation=? ORDER BY ordinal",
        )?;
        let actual = sql.query_map([generation], |row| {
            Ok((row.get::<_,u64>(0)?, row.get::<_,u64>(1)?, row.get::<_,Vec<u8>>(2)?))
        })?.collect::<rusqlite::Result<Vec<_>>>()?;
        assert_eq!((expected.len(), actual.len()), (exchange.event_count, exchange.event_count));
        if let Some(snapshot) = exchange.snapshot.as_ref() {
            // The separate committed reader is still on the previous facts even
            // as the original writer has staged the new head and event rows.
            snapshot.unchanged();
        }
        let count = u8::try_from(exchange.event_count).unwrap();
        let mut frame = vec![count, count];
        if exchange.native_fence {
            assert_eq!((reorg_old.len(), reorg_new.len()), (32, 32));
            frame.extend(old);
            frame.extend(target);
            frame.extend(generation.to_le_bytes());
            let expected_cursor = u64::from(count);
            let typed_cursor = if matches!(exchange.control, PublicationControl::Fence) {
                expected_cursor + 1
            } else { expected_cursor };
            frame.extend(typed_cursor.to_le_bytes());
            frame.extend(active);
            frame.extend(active_gen.to_le_bytes());
            frame.extend(active_slot.to_le_bytes());
            frame.extend(reorg_old);
            frame.extend(reorg_new);
            frame.extend(reorg_gen.to_le_bytes());
            frame.extend(cursor.to_le_bytes());
            frame.extend(done.to_le_bytes());
            assert_eq!(frame.len(), 2 + PUBLICATION_FENCE_LEN);
        }
        for (index, (ordinal, kind, id)) in expected.iter().enumerate() {
            frame.extend(ordinal.to_le_bytes());
            frame.extend(kind.to_le_bytes());
            let mut view = *id;
            if matches!(exchange.control, PublicationControl::EventAt(i) if i == index) { view[0] ^= 1; }
            frame.extend(view);
        }
        for (ordinal, kind, id) in actual {
            assert_eq!(id.len(), 32);
            frame.extend(ordinal.to_le_bytes());
            frame.extend(kind.to_le_bytes());
            frame.extend(id);
        }
        exchange.query(frame)
    })
}

#[test]
fn native_reorg_publication_gate_preserves_cold_facts() {
    let mode = std::env::var("TRNM_TEST_PUB_MODE").unwrap();
    assert!(matches!(mode.as_str(), "ok" | "reject"));
    let reject = mode == "reject";
    let mut f = active_child();
    let old = f.node.read_active().unwrap();
    let old_slot = f.node.slot().unwrap();
    let genesis = f.node.settings.genesis();
    let right_packet = f.node.make_consensus_maintenance(
        genesis, vec![], development_public(9).unwrap(), 11, 4096
    ).unwrap();
    let right = f.node.admit(&right_packet, 100_000).unwrap();
    assert_ne!(old.0, right);
    let target_packet = packet(&f.node, right, 2);
    let target = f.node.admit(&target_packet, 100_000).unwrap();
    let checkpoint = f.node.activate_with_fault(target, Some(&mut |point| {
        if point == "before-publish" { return Err(Error::from("PUB_STAGED").local_integrity()); }
        Ok(())
    })).unwrap_err();
    assert_eq!(checkpoint.to_string(), "PUB_STAGED");
    assert_eq!(f.node.read_active().unwrap(), old);
    let before = facts(&f.node.db);
    PUBLICATION_NATIVE.with(|hook| *hook.borrow_mut() = Some(PublicationExchange::start(if reject { PublicationControl::EventAt(1) }
        else { PublicationControl::Match }, false, 3, None)));
    let outcome = f.node.recover();
    let mut exchange = PUBLICATION_NATIVE.with(|hook| hook.borrow_mut().take().unwrap());
    assert_eq!(exchange.status, Some(if reject {1} else {0}));
    assert!(exchange.child.wait().unwrap().success());
    assert!(f.node.db.is_autocommit());
    if reject {
        assert_eq!(outcome.unwrap_err().to_string(), "HIA_PUBLICATION_NATIVE_REFUSAL");
        assert_eq!(f.node.read_active().unwrap(), old);
        assert_eq!(facts(&f.node.db), before);
    } else {
        assert_eq!(outcome.unwrap(), target);
        let published = f.node.read_active().unwrap();
        assert_eq!((published.0, published.1, f.node.slot().unwrap()), (target, old.1+1, old.1+1));
    }
    let after = facts(&f.node.db);
    let path = f.directory.path().join("native.sqlite");
    drop(f.node);
    let cold = Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(facts(&cold), after);
    assert_eq!(facts(&cold) == before, reject);
    let (tip, generation, slot): (Vec<u8>, u64, u64) = cold.query_row(
        "SELECT tip,generation,state_slot FROM active WHERE singleton=1", [],
        |row| Ok((row.get(0)?,row.get(1)?,row.get(2)?))
    ).unwrap();
    let done: u64 = cold.query_row("SELECT done FROM reorg WHERE singleton=1", [], |row| row.get(0)).unwrap();
    assert_eq!((tip, generation, slot, done),
               if reject { (old.0.to_vec(), old.1, old_slot, 0) } else { (target.to_vec(), old.1+1, old.1+1, 1) });
    println!("HIA_LIVE_PUBLICATION {mode} {}", exchange.status.unwrap());
}


fn committed_publication_events(db: &Connection, generation: u64) -> Vec<(u64, u64, Vec<u8>)> {
    let mut sql = db.prepare(
        "SELECT ordinal,kind,block FROM events WHERE generation=? ORDER BY ordinal",
    ).unwrap();
    sql.query_map([generation], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
        .unwrap().collect::<rusqlite::Result<_>>().unwrap()
}

#[test]
fn native_reorg_publication_retries_exact_five_rows_after_veto() {
    let mut f = active_child();
    let common = f.node.read_active().unwrap().0;
    let left_child = packet(&f.node, common, 2);
    let left = f.node.admit(&left_child, 100_000).unwrap();
    let left_extension = packet(&f.node, left, 3);
    let left_tip = f.node.admit(&left_extension, 100_000).unwrap();
    f.node.activate_observed(left_tip, 100_000).unwrap();
    let old = f.node.read_active().unwrap();
    let old_slot = f.node.slot().unwrap();
    let generation = old.1 + 1;
    assert_eq!(old.0, left_tip);
    let right_child = f.node.make_consensus_maintenance(
        common, vec![], development_public(9).unwrap(), 21, 4096,
    ).unwrap();
    let right = f.node.admit(&right_child, 100_000).unwrap();
    assert_ne!(right, left);
    let right_extension = packet(&f.node, right, 3);
    let right_next = f.node.admit(&right_extension, 100_000).unwrap();
    let right_target = packet(&f.node, right_next, 4);
    let target = f.node.admit(&right_target, 100_000).unwrap();
    assert_ne!(common, f.node.settings.genesis());
    let expected: Vec<_> = [(0, left_tip), (0, left), (1, right), (1, right_next), (1, target)]
        .into_iter().enumerate().map(|(n, (kind, block))| (n as u64, kind, block.to_vec())).collect();
    let before_publication = f.node.activate_with_fault(target, Some(&mut |point| {
        if point == "before-publish" { return Err(Error::from("PUB_STAGED_FIVE").local_integrity()); }
        Ok(())
    })).unwrap_err();
    assert_eq!(before_publication.to_string(), "PUB_STAGED_FIVE");
    let path = f.directory.path().join("native.sqlite");
    let all_pending_facts = facts(&f.node.db);
    let previous_events = committed_publication_events(&f.node.db, old.1);
    assert!(!previous_events.is_empty());
    assert!(committed_publication_events(&f.node.db, generation).is_empty());

    // The failure is a typed comparison control; neither the SQL event rows
    // nor the original Node code are changed. Explicitly retry only this
    // isolated, independently confirmed rolled-back transaction.
    let native_fence = std::env::var_os("TRNM_TEST_PUB_NATIVE_FENCE").is_some();
    let interrupted_ack = std::env::var("TRNM_TEST_PUB_ACK").ok().as_deref() == Some("interrupt");
    assert!(!interrupted_ack || native_fence);
    let controls = if native_fence {
        vec![PublicationControl::Fence, PublicationControl::EventAt(3), PublicationControl::Match]
    } else { vec![PublicationControl::EventAt(3), PublicationControl::Match] };
    for control in controls {
        let snapshot = PublicationSnapshot::begin(&path);
        assert_eq!(snapshot.facts, all_pending_facts);
        PUBLICATION_NATIVE.with(|hook|
            *hook.borrow_mut() = Some(PublicationExchange::start(control, native_fence, expected.len(), Some(snapshot))));
        let mut receipt_cuts = 0;
        let outcome = if interrupted_ack && matches!(control, PublicationControl::Match) {
            // Exercise the original post-COMMIT fault fence, not a mock
            // receipt or a mutation of an original SQLite write.
            f.node.activate_with_fault(target, Some(&mut |point| {
                if point == "published" {
                    receipt_cuts += 1;
                    return Err(Error::from("PUB_COMMITTED_RESPONSE_INTERRUPTED").local_integrity());
                }
                Ok(())
            }))
        } else { f.node.recover() };
        let mut exchange = PUBLICATION_NATIVE.with(|hook| hook.borrow_mut().take().unwrap());
        let status = control.status();
        let reject = status != 0;
        assert_eq!(exchange.status, Some(status));
        assert!(exchange.child.wait().unwrap().success());
        assert!(f.node.db.is_autocommit());
        // A pinned WAL snapshot never advances by itself, even when a fresh
        // committed reader is already able to see the successful retry.
        exchange.snapshot.as_ref().unwrap().unchanged();
        let cold = Connection::open_with_flags(&path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(facts(&cold), facts(&f.node.db));
        assert_eq!(committed_publication_events(&cold, old.1), previous_events);
        let (tip, observed_generation, state_slot): (Vec<u8>, u64, u64) = cold.query_row(
            "SELECT tip,generation,state_slot FROM active WHERE singleton=1", [],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        ).unwrap();
        let done: u64 = cold.query_row("SELECT done FROM reorg WHERE singleton=1", [], |row| row.get(0)).unwrap();
        if reject {
            let expected_error = if status == 2 { "HIA_PUBLICATION_NATIVE_FENCE_REFUSAL" }
                else { "HIA_PUBLICATION_NATIVE_REFUSAL" };
            assert_eq!(outcome.unwrap_err().to_string(), expected_error);
            assert_eq!((tip, observed_generation, state_slot, done), (old.0.to_vec(), old.1, old_slot, 0));
            assert_eq!(facts(&cold), all_pending_facts);
            assert!(committed_publication_events(&cold, generation).is_empty());
        } else {
            if interrupted_ack {
                assert_eq!(receipt_cuts, 1);
                assert_eq!(outcome.unwrap_err().to_string(), "PUB_COMMITTED_RESPONSE_INTERRUPTED");
            } else {
                assert_eq!(outcome.unwrap(), target);
            }
            assert_eq!((tip, observed_generation, state_slot, done), (target.to_vec(), generation, generation, 1));
            assert_eq!(committed_publication_events(&cold, generation), expected);
            assert_ne!(facts(&cold), all_pending_facts);
        }
        println!("HIA_LIVE_PUBLICATION_FIVE {}", exchange.status.unwrap());
    }
    let after = facts(&f.node.db);
    if interrupted_ack {
        let digest = publication_facts_digest(&after);
        let directory = f.directory.keep();
        drop(f.node);
        // Only the separate original Rust process receives this temporary
        // path and typed test expectations. The native worker never does.
        let receipt = serde_json::json!({
            "directory": directory, "writer_pid": std::process::id(),
            "old": old.0, "target": target, "generation": generation,
            "previous_events": previous_events, "events": expected, "facts_digest": digest,
        });
        println!("HIA_LIVE_PUBLICATION_COLD_REQUEST {receipt}");
    } else {
        drop(f.node);
        let reopened = Connection::open_with_flags(&path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(facts(&reopened), after);
        assert_eq!(committed_publication_events(&reopened, generation), expected);
    }
}

fn publication_facts_digest(rows: &BTreeMap<String, Vec<Vec<String>>>) -> String {
    hex::encode(hash(
        b"HIA-NODE-PUBLICATION-COLD-RESTART-V1",
        &[&serde_json::to_vec(rows).unwrap()],
    ))
}

#[test]
fn native_reorg_publication_restart_after_interrupted_response() {
    let text = std::env::var("TRNM_TEST_PUB_COLD_REQUEST").unwrap();
    assert!(text.len() <= 4096);
    let request: serde_json::Value = serde_json::from_str(&text).unwrap();
    let directory = std::path::PathBuf::from(request["directory"].as_str().unwrap());
    let writer_pid = request["writer_pid"].as_u64().unwrap();
    assert_ne!(writer_pid, u64::from(std::process::id()));
    assert!(directory.is_absolute());
    assert!(std::env::var_os("TRNM_TEST_PUB_BACKEND").is_none());
    assert!(PUBLICATION_NATIVE.with(|slot| slot.borrow().is_none()));
    let old: Hash = serde_json::from_value(request["old"].clone()).unwrap();
    let target: Hash = serde_json::from_value(request["target"].clone()).unwrap();
    let generation = request["generation"].as_u64().unwrap();
    let expected: Vec<(u64, u64, Vec<u8>)> = serde_json::from_value(request["events"].clone()).unwrap();
    let previous = serde_json::from_value::<Vec<(u64, u64, Vec<u8>)>>(request["previous_events"].clone()).unwrap();
    let expected_digest = request["facts_digest"].as_str().unwrap();
    assert_eq!(expected.len(), 5);
    let path = directory.join("native.sqlite");
    let first = Connection::open_with_flags(&path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(publication_facts_digest(&facts(&first)), expected_digest);
    assert_eq!(committed_publication_events(&first, generation), expected);
    assert_eq!(committed_publication_events(&first, generation - 1), previous);
    drop(first);

    let settings = Settings::development_with_profiles(
        Some(1), "native-public-evaluation-dev-v1", continuity_v1::PROFILE,
    ).unwrap();
    let mut reopened = Node::open_with_authenticated_state(&directory, settings, 1).unwrap();
    let active_before_recover = reopened.read_active().unwrap();
    assert_eq!((active_before_recover.0, active_before_recover.1), (target, generation));
    assert_eq!(reopened.slot().unwrap(), generation);
    reopened.check_reorg_row(old, target, generation, 5, 1).unwrap();
    assert_eq!(reopened.recover().unwrap(), target);
    assert!(PUBLICATION_NATIVE.with(|slot| slot.borrow().is_none()));
    assert_eq!(reopened.read_active().unwrap(), active_before_recover);
    assert_eq!(publication_facts_digest(&facts(&reopened.db)), expected_digest);
    assert_eq!(committed_publication_events(&reopened.db, generation), expected);
    assert_eq!(committed_publication_events(&reopened.db, generation - 1), previous);
    println!("HIA_LIVE_PUBLICATION_REOPENED {}", std::process::id());
}
