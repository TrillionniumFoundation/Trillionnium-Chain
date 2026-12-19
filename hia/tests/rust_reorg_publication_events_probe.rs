// Copied only into the disposable pinned original Cargo workspace.
pub(super) fn observe_native_publication_events(
    node: &Node,
    generation: u64,
    expected: &[(u64, u64, Hash)],
) -> Result<()> {
    assert!(!node.db.is_autocommit());
    type Row = (u64, u64, Vec<u8>);
    let read = || -> Result<Vec<Row>> {
        let mut sql = node.db.prepare(
            "SELECT ordinal,kind,block FROM events WHERE generation=? ORDER BY ordinal",
        )?;
        let rows = sql.query_map([generation], |row| Ok((row.get(0)?,row.get(1)?,row.get(2)?)))?
            .collect::<rusqlite::Result<_>>()?;
        Ok(rows)
    };
    let emit = |label: &str, status: u32, expected: &[(u64,u64,Hash)], actual: &[Row]| {
        if expected.len() > 64 || actual.len() > 64 ||
            actual.iter().any(|(_,_,id)| id.len() != 32) {
            return;
        }
        let mut wire = vec![expected.len() as u8, actual.len() as u8];
        for (ordinal, kind, id) in expected {
            wire.extend(ordinal.to_le_bytes());
            wire.extend(kind.to_le_bytes());
            wire.extend(id);
        }
        for (ordinal, kind, id) in actual {
            wire.extend(ordinal.to_le_bytes());
            wire.extend(kind.to_le_bytes());
            wire.extend(id);
        }
        println!("HIA_REORG_EVENTS {label} {status} {}", hex::encode(wire));
    };
    let observed = read()?;
    emit("real", 0, expected, &observed);
    if expected.len() != 3 {
        return Ok(());
    }
    // SQLite transaction-control invalidates the real retained read scope,
    // even for a rolled-back nested savepoint. Mutate only typed expectations;
    // the unchanged original query/check rereads genuine rows on this connection.
    for label in ["missing", "extra", "ordinal", "kind", "block"] {
        let mut changed = expected.to_vec();
        match label {
            "missing" => {
                let last = changed[2];
                changed.push((3, last.1, last.2));
            }
            "extra" => { changed.pop(); }
            "ordinal" => changed[2].0 = 4,
            "kind" => changed[1].1 = 1 - changed[1].1,
            "block" => changed[1].2 = [0; 32],
            _ => unreachable!(),
        }
        assert_eq!(
            node.check_events_with_progress(generation, &changed, &mut || Ok(()))
                .unwrap_err().to_string(),
            "REORG_EVENTS",
        );
        emit(label, 1, &changed, &observed);
    }
    assert_eq!(read()?, observed);
    node.check_events_with_progress(generation, expected, &mut || Ok(()))
}
