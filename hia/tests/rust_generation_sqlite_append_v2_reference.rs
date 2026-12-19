use rusqlite::{Connection, OpenFlags};
use std::{
    env,
    io::{self, Read, Write},
    path::Path,
    time::Duration,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, FailureKindV2, FailureV2, NativeGenerationStoreV2,
};

fn checkpoint(path: &Path, restart: bool, mut output: impl Write) -> io::Result<()> {
    let db = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )
    .unwrap();
    let count: i64 = db
        .query_row("SELECT count(*) FROM sqlite_schema", [], |row| row.get(0))
        .unwrap();
    assert!(count > 0);
    let sql = if restart {
        db.busy_timeout(Duration::ZERO).unwrap();
        "PRAGMA wal_checkpoint(RESTART)"
    } else {
        "PRAGMA wal_checkpoint(PASSIVE)"
    };
    let observation: (i32, i32, i32) = db
        .query_row(sql, [], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
        .unwrap();
    for value in [observation.0, observation.1, observation.2] {
        output.write_all(&value.to_le_bytes())?;
    }
    output.flush()
}

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let file = args.next().unwrap();
    let mode = match args.next() {
        None => 0,
        Some(flag) if flag == "--hold" && args.next().is_none() => 1,
        Some(flag) if flag == "--cancel-once" && args.next().is_none() => 2,
        Some(flag) if flag == "--checkpoint" && args.next().is_none() => 3,
        Some(flag) if flag == "--cancel-then-fail" && args.next().is_none() => 4,
        Some(flag) if flag == "--restart-checkpoint" && args.next().is_none() => 5,
        Some(_) => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "unexpected flag",
            ));
        }
    };
    if mode == 3 || mode == 5 {
        return checkpoint(Path::new(&file), mode == 5, io::stdout().lock());
    }
    let cfg = ConfigurationV2 {
        network: [1; 32],
        parameters: [2; 32],
        genesis: [3; 32],
        max_records: 16,
    };
    let mut store = NativeGenerationStoreV2::open(Path::new(&file), cfg).unwrap();
    let point = store.recovery_checkpoint_v3().unwrap();
    let mut output = io::stdout().lock();
    output.write_all(&point.sequence.to_be_bytes())?;
    output.write_all(&point.root)?;
    if mode == 1 {
        output.flush()?;
        let mut release = [0];
        io::stdin().read_exact(&mut release)?;
        assert_eq!(release, [1]);
        assert_eq!(store.recovery_checkpoint_v3().unwrap(), point);
    } else if mode == 2 || mode == 4 {
        output.flush()?;
        let mut id = [0; 32];
        io::stdin().read_exact(&mut id)?;
        assert!(store.readback(id).unwrap().cancellation.is_none());
        store.cancel(id, [0x38; 32]).unwrap();
        assert_eq!(store.readback(id).unwrap().cancellation, Some([0x38; 32]));
        let mut after = store.recovery_checkpoint_v3().unwrap();
        assert_eq!(after.sequence, point.sequence + 1);
        assert_ne!(after.root, point.root);
        output.write_all(&after.sequence.to_be_bytes())?;
        output.write_all(&after.root)?;
        output.flush()?;
        if mode == 4 {
            let mut next = [0];
            io::stdin().read_exact(&mut next)?;
            assert_eq!(next, [2]);
            assert!(store.readback(id).unwrap().failure.is_none());
            let failure = FailureV2 {
                kind: FailureKindV2::Unknown,
                evidence_digest: [0x49; 32],
                consumed: None,
            };
            store.fail(id, failure.clone()).unwrap();
            assert_eq!(store.readback(id).unwrap().failure, Some(failure));
            let final_point = store.recovery_checkpoint_v3().unwrap();
            assert_eq!(final_point.sequence, after.sequence + 1);
            assert_ne!(final_point.root, after.root);
            output.write_all(&final_point.sequence.to_be_bytes())?;
            output.write_all(&final_point.root)?;
            output.flush()?;
            after = final_point;
        }
        let mut release = [0];
        io::stdin().read_exact(&mut release)?;
        assert_eq!(release, [1]);
        assert_eq!(store.recovery_checkpoint_v3().unwrap(), after);
    }
    Ok(())
}
