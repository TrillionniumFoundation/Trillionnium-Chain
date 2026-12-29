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
