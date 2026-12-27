//! A fresh process and a private set of seven roots for each build.
use rusqlite::OpenFlags;
use trnm_sqlite_io_boundary::{NativeIoOwner, FILE_BYTES, OBJECTS_PER_ROOT, ROOT_COUNT};

fn main() {
    assert_eq!((ROOT_COUNT, OBJECTS_PER_ROOT, FILE_BYTES), (7, 3, 16 * 1024 * 1024));
    let base = std::env::current_dir().unwrap();
    let owner = NativeIoOwner::create(std::array::from_fn(|i| base.join(format!("root-{i}"))))
        .expect("ordinary qualified SQLite owner");
    let flags = OpenFlags::SQLITE_OPEN_READ_WRITE
        | OpenFlags::SQLITE_OPEN_CREATE
        | OpenFlags::SQLITE_OPEN_NO_MUTEX;
    let mut results = Vec::new();
    for i in 0..ROOT_COUNT {
        let lease = owner.lease(i).unwrap();
        let path = lease.directory().join("native.sqlite");
        let mut db = lease.open(&path, flags).unwrap();
        let mode: String = db
            .query_row("PRAGMA journal_mode=WAL", [], |r| r.get(0))
            .unwrap();
        assert_eq!(mode, "wal");
        db.execute_batch(
            "PRAGMA synchronous=FULL; CREATE TABLE ledger (id INTEGER PRIMARY KEY, amount INTEGER);",
        )
        .unwrap();
        let sync: i64 = db
            .query_row("PRAGMA synchronous", [], |r| r.get(0))
            .unwrap();
        assert_eq!(sync, 2);
        let value = 11 * (i as i64 + 1);
        let tx = db.transaction().unwrap();
        assert_eq!(tx.execute("INSERT INTO ledger VALUES(1,?1)", [value]).unwrap(), 1);
        tx.commit().unwrap();
        let tx = db.transaction().unwrap();
        assert_eq!(tx.execute("UPDATE ledger SET amount=amount+1", []).unwrap(), 1);
        tx.rollback().unwrap();
        drop(db);
        lease.check().unwrap();
        let read = lease.open(&path, flags).unwrap();
        let values: (i64, i64) = read
            .query_row("SELECT COUNT(*),SUM(amount) FROM ledger", [], |r| {
                Ok((r.get(0)?, r.get(1)?))
            })
            .unwrap();
        assert_eq!(values, (1, value));
        let health: String = read
            .query_row("PRAGMA integrity_check", [], |r| r.get(0))
            .unwrap();
        assert_eq!(health, "ok");
        drop(read);
        lease.check().unwrap();
        let r = lease.receipt().unwrap();
        assert!(!r.failed && r.first_failure.is_none() && r.first_failure_sqlite_code.is_none());
        assert_eq!(r.quarantined_actual_states, 0);
        assert!(r.objects.iter().all(|o| o.handles == 0
            && o.pending_opens == 0
            && o.shm_references == 0
            && o.actual_last_bytes <= FILE_BYTES));
        results.push([i as i64, values.0, values.1, sync]);
    }
    assert_eq!(owner.receipts().unwrap().len(), ROOT_COUNT);
    println!("{results:?}");
}
