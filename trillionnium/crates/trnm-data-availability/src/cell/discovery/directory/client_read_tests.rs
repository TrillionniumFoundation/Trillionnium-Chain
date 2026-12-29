use super::*;

fn state(directory: &CellProviderDirectoryV1) -> (u64, u64, u64) {
    let state = directory.state.lock().unwrap();
    let (clock, revision) = metadata(&state.db, directory.context).unwrap();
    assert_eq!(revision, state.observed_revision);
    (clock, revision, state.db.total_changes())
}

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}

#[test]
fn same_request_reads_reuse_only_the_confirmed_second_and_revision() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("client");
    let (directory, first, next, now) = deadline_fixture::fixture(&path);
    let request = first.statement.request;
    let source = first.statement.endpoint.ip();
    first.verify_signature().unwrap();
    next.verify_signature().unwrap();
    let before = state(&directory).2;
    let mut reads = directory
        .begin_client_reads(request, now, deadline())
        .unwrap();
    assert_eq!(state(&directory), (now, 1, before + 1));
    assert!(reads.records(now).unwrap().is_empty());
    assert_eq!(state(&directory), (now, 1, before + 1));
    reads
        .accept_verified(&first, source, now, deadline())
        .unwrap();
    assert_eq!(state(&directory), (now, 2, before + 3));
    let raw = fs::read(&path).unwrap();
    assert_eq!(reads.records(now).unwrap(), std::slice::from_ref(&first));
    assert_eq!(fs::read(&path).unwrap(), raw);
    assert_eq!(state(&directory), (now, 2, before + 3));
    reads
        .accept_verified(&first, source, now, deadline())
        .unwrap();
    assert_eq!(state(&directory), (now, 3, before + 4));
    directory
        .accept_verified(&next, source, now, deadline())
        .unwrap();
    assert_eq!(state(&directory), (now, 4, before + 6));
    // Intervening revision. The same owner can no longer reuse the old receipt.
    assert_eq!(reads.records(now).unwrap(), std::slice::from_ref(&next));
    assert_eq!(state(&directory), (now, 5, before + 7));
    assert_eq!(reads.records(now + 1).unwrap(), std::slice::from_ref(&next));
    assert_eq!(state(&directory), (now + 1, 6, before + 8));
    assert!(reads.records(now).is_err());
    assert_eq!(state(&directory), (now + 1, 6, before + 8));
    drop(directory);
    let fresh = CellProviderDirectoryV1::open(&path, request.context).unwrap();
    assert_eq!(state(&fresh), (now + 1, 6, 0));
    let mut reads = fresh
        .begin_client_reads(request, now + 1, deadline())
        .unwrap();
    assert_eq!(reads.records(now + 1).unwrap(), [next]);
    assert_eq!(state(&fresh), (now + 1, 7, 1));
}

#[test]
fn same_request_reads_respect_readers_and_the_original_absolute_deadline() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("client");
    let (directory, first, _, now) = deadline_fixture::fixture(&path);
    let request = first.statement.request;
    let mut reads = directory
        .begin_client_reads(request, now, deadline())
        .unwrap();
    let before = state(&directory);
    let mut other = Connection::open(&path).unwrap();
    let reader = other.transaction().unwrap();
    assert_eq!(metadata(&reader, request.context).unwrap(), (now, 1));
    match reads.records(now) {
        Err(CellErrorV1::Invalid("discovery absolute deadline")) => (),
        Err(CellErrorV1::Sql(rusqlite::Error::SqliteFailure(code, _)))
            if code.code == rusqlite::ErrorCode::DatabaseBusy => {}
        other => panic!("reader must block the follow-up COMMIT: {other:?}"),
    }
    reader.rollback().unwrap();
    assert_eq!(state(&directory), before);
    assert!(reads.records(now).unwrap().is_empty());
    assert_eq!(state(&directory), before);
    assert!(matches!(
        directory.begin_client_reads(request, now, Instant::now()),
        Err(CellErrorV1::Invalid("discovery absolute deadline"))
    ));
    assert_eq!(state(&directory), before);
}

#[test]
fn local_snapshots_keep_owner_order_and_fresh_values_across_manifest_switches() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("directory");
    let (directory, first, next, now) = deadline_fixture::fixture(&path);
    let request = first.statement.request;
    let other = CellDiscoveryRequestV1 {
        manifest: [92; 32],
        ..request
    };
    let source = first.statement.endpoint.ip();
    let signed = |pin, seed| {
        let key = SigningKey::from_bytes(&[seed; 32]);
        CellProviderRecordV1::sign(
            CellProviderStatementV1 {
                request: pin,
                owner: key.verifying_key().to_bytes(),
                ..first.statement
            },
            &key,
        )
        .unwrap()
    };
    let publish = |row: &CellProviderRecordV1| {
        row.verify_signature().unwrap();
        directory
            .accept_verified(row, source, now, deadline())
            .unwrap();
    };
    let check = |d: &CellProviderDirectoryV1,
                 pin: CellDiscoveryRequestV1,
                 expected: &[CellProviderRecordV1]| {
        let before = state(d);
        let rows = d.records_for_reply(pin, now, deadline()).unwrap();
        assert_eq!(rows, expected);
        assert_eq!(state(d), before);
        // Read the committed bytes directly. Do not use the directory's statement cache.
        let db = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(metadata(&db, pin.context).unwrap(), (now, before.1));
        let mut query = db
            .prepare(
                "SELECT owner, wire FROM discovery_providers_v1 WHERE manifest=?1 ORDER BY owner",
            )
            .unwrap();
        let mut committed = query.query([pin.manifest.as_slice()]).unwrap();
        for row in expected {
            let stored = committed.next().unwrap().unwrap();
            assert_eq!(stored.get::<_, Vec<u8>>(0).unwrap(), row.statement.owner);
            assert_eq!(stored.get::<_, Vec<u8>>(1).unwrap(), row.encode());
        }
        assert!(committed.next().unwrap().is_none());
    };

    // An admission for the other manifest establishes a confirmed clock.
    let separate = [signed(other, 88)];
    publish(&separate[0]);
    let mut expected = Vec::new();
    check(&directory, request, &expected);
    for n in 0..MAX_MANIFEST {
        let row = if n == 0 {
            first.clone()
        } else {
            signed(request, 87 + u8::try_from(n).unwrap())
        };
        publish(&row);
        expected.push(row);
        expected.sort_by_key(|r| r.statement.owner);
        // The first extra owner also advertises the other manifest.
        check(&directory, other, &separate);
        check(&directory, request, &expected);
    }
    let before = state(&directory);
    publish(&first);
    assert_eq!(state(&directory), (now, before.1 + 1, before.2 + 1));
    check(&directory, request, &expected);
    publish(&next);
    assert_eq!(state(&directory), (now, before.1 + 2, before.2 + 3));
    let position = expected.iter().position(|r| r == &first).unwrap();
    expected[position] = next;
    check(&directory, request, &expected);
    check(&directory, other, &separate);
    drop(directory);
    let reopened = CellProviderDirectoryV1::open(&path, request.context).unwrap();
    check(&reopened, request, &expected);
    check(&reopened, other, &separate);
    assert_eq!(state(&reopened), (now, before.1 + 2, 0));
}
