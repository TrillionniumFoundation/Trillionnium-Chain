// Test-only source included from the disposable pinned original Node.
use std::io::{Read as PublicationRead, Write as PublicationWrite};
use std::process::{Child as PublicationChild, Command as PublicationCommand, Stdio as PublicationStdio};
use std::sync::mpsc as publication_mpsc;
use std::thread as publication_thread;

const PUBLICATION_EXTENT: usize = 290;
struct PublicationExchange {
    child: PublicationChild,
    io: Option<publication_thread::JoinHandle<()>>,
    request: Option<publication_mpsc::SyncSender<Vec<u8>>>,
    reply: publication_mpsc::Receiver<Vec<u8>>,
    status: Option<u8>,
    reject: bool,
}

impl PublicationExchange {
    fn start(reject: bool) -> Self {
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
            if output.take((PUBLICATION_EXTENT + 6) as u64).read_to_end(&mut receipt).is_ok() {
                let _ = response.send(receipt);
            }
        });
        let handle = Self { child, io:Some(io), request:Some(request), reply, status:None, reject };
        assert_eq!(handle.reply.recv_timeout(std::time::Duration::from_secs(60)).unwrap(), b"PRE0");
        handle
    }

    fn query(&mut self, frame: Vec<u8>) -> Result<()> {
        assert_eq!(frame.len(), PUBLICATION_EXTENT);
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
        assert_eq!((expected.len(), actual.len()), (3, 3));
        let mut frame = vec![3,3];
        for (index, (ordinal, kind, id)) in expected.iter().enumerate() {
            frame.extend(ordinal.to_le_bytes());
            frame.extend(kind.to_le_bytes());
            let mut view = *id;
            if exchange.reject && index == 1 { view[0] ^= 1; }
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
    PUBLICATION_NATIVE.with(|hook| *hook.borrow_mut() = Some(PublicationExchange::start(reject)));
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
