// Test-only source included from the disposable pinned original Node.
use std::io::{Read as PublicationRead, Write as PublicationWrite};
use std::process::{Child as PublicationChild, Command as PublicationCommand, Stdio as PublicationStdio};
use std::sync::mpsc as publication_mpsc;
use std::thread as publication_thread;

const PUBLICATION_EVENT_ROW: usize = 48;
const PUBLICATION_MAX_EXTENT: usize = 2 + 2 * 64 * PUBLICATION_EVENT_ROW;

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
    reject_at: Option<usize>,
    event_count: usize,
    snapshot: Option<PublicationSnapshot>,
}

impl PublicationExchange {
    fn start(reject_at: Option<usize>, event_count: usize, snapshot: Option<PublicationSnapshot>) -> Self {
        assert!((1..=64).contains(&event_count) && reject_at.is_none_or(|i| i < event_count));
        let mut child = PublicationCommand::new(std::env::var_os("TRNM_TEST_PUB_PYTHON").unwrap())
            .args(["-B", "-m", "hia.tests.reorg_publication_events_worker"])
            .arg(std::env::var_os("TRNM_TEST_PUB_BACKEND").unwrap())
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
        let handle = Self { child, io:Some(io), request:Some(request), reply, status:None, reject_at, event_count, snapshot };
        assert_eq!(handle.reply.recv_timeout(std::time::Duration::from_secs(60)).unwrap(), b"PRE0");
        handle
    }

    fn query(&mut self, frame: Vec<u8>) -> Result<()> {
        assert_eq!(frame.len(), 2 + 2 * self.event_count * PUBLICATION_EVENT_ROW);
        self.request.take().unwrap().send(frame.clone()).map_err(|_|Error::from("HIA_PUBLICATION_SEND"))?;
        let receipt = self.reply.recv_timeout(std::time::Duration::from_secs(2))
            .map_err(|_| Error::from("HIA_PUBLICATION_TIMEOUT"))?;
        ensure(receipt.len() == 5 + frame.len(), "HIA_PUBLICATION_SHAPE")?;
        ensure(&receipt[..4] == b"PRE1" && receipt[5..] == frame, "HIA_PUBLICATION_BINDING")?;
        self.status = Some(receipt[4]);
        ensure(receipt[4] == 0, "HIA_PUBLICATION_NATIVE_REFUSAL").map_err(Error::local_integrity)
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
    node: &Node, target: Hash, generation: u64, expected: &[(u64, u64, Hash)]
) -> Result<()> {
    PUBLICATION_NATIVE.with(|pending| {
        let mut slot = pending.borrow_mut();
        let Some(exchange) = slot.as_mut() else { return Ok(()); };
        assert!(!node.db.is_autocommit());
        assert_eq!(node.active()?, (target, generation));
        assert_eq!(node.slot()?, generation);
        let done: u64 = node.db.query_row("SELECT done FROM reorg WHERE singleton=1", [], |r| r.get(0))?;
        assert_eq!(done, 1);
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
        for (index, (ordinal, kind, id)) in expected.iter().enumerate() {
            frame.extend(ordinal.to_le_bytes());
            frame.extend(kind.to_le_bytes());
            let mut view = *id;
            if exchange.reject_at == Some(index) { view[0] ^= 1; }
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
    PUBLICATION_NATIVE.with(|hook| *hook.borrow_mut() = Some(PublicationExchange::start(reject.then_some(1), 3, None)));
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
    for reject_at in [Some(3), None] {
        let snapshot = PublicationSnapshot::begin(&path);
        assert_eq!(snapshot.facts, all_pending_facts);
        PUBLICATION_NATIVE.with(|hook|
            *hook.borrow_mut() = Some(PublicationExchange::start(reject_at, expected.len(), Some(snapshot))));
        let outcome = f.node.recover();
        let mut exchange = PUBLICATION_NATIVE.with(|hook| hook.borrow_mut().take().unwrap());
        let reject = reject_at.is_some();
        assert_eq!(exchange.status, Some(u8::from(reject)));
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
            assert_eq!(outcome.unwrap_err().to_string(), "HIA_PUBLICATION_NATIVE_REFUSAL");
            assert_eq!((tip, observed_generation, state_slot, done), (old.0.to_vec(), old.1, old_slot, 0));
            assert_eq!(facts(&cold), all_pending_facts);
            assert!(committed_publication_events(&cold, generation).is_empty());
        } else {
            assert_eq!(outcome.unwrap(), target);
            assert_eq!((tip, observed_generation, state_slot, done), (target.to_vec(), generation, generation, 1));
            assert_eq!(committed_publication_events(&cold, generation), expected);
            assert_ne!(facts(&cold), all_pending_facts);
        }
        println!("HIA_LIVE_PUBLICATION_FIVE {}", exchange.status.unwrap());
    }
    let after = facts(&f.node.db);
    drop(f.node);
    let reopened = Connection::open_with_flags(&path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(facts(&reopened), after);
    assert_eq!(committed_publication_events(&reopened, generation), expected);
}
