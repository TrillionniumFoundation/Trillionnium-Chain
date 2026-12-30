use super::*;
use sha2::Sha512;
use std::{os::unix::fs::PermissionsExt, sync::mpsc, thread};

fn namespace() -> CellAdoptionFloorNamespaceV1 {
    CellAdoptionFloorNamespaceV1::new([3; 32], [5; 64]).unwrap()
}
fn floor(revision: u64) -> CellAdoptionFloorV1 {
    let ns = namespace();
    let mut bytes = b"TAS1".to_vec();
    bytes.extend(ns.policy_digest());
    bytes.extend(revision.to_be_bytes());
    bytes.push(0);
    let history: [u8; 64] = if revision == 0 {
        let mut hash = Sha512::new();
        hash.update(b"TRNM/Cell/LocalAdoptionInitial/v1\0");
        hash.update(ns.policy_digest());
        hash.finalize().into()
    } else {
        [revision as u8 + 10; 64]
    };
    bytes.extend(history);
    CellAdoptionFloorV1::from_tas1(ns, &bytes).unwrap()
}
fn directory() -> tempfile::TempDir {
    let tmp = tempfile::tempdir().unwrap();
    fs::set_permissions(tmp.path(), fs::Permissions::from_mode(0o700)).unwrap();
    tmp
}

#[test]
fn exact_cas_requires_explicit_initial_and_monotonic_complete_snapshot() {
    let dir = directory();
    let mut owner =
        CellAdoptionFloorAuthorityV1::register_new(dir.path().join("floor.log"), namespace())
            .unwrap();
    assert_eq!(owner.load_checked().unwrap(), None);
    assert!(owner.compare_and_advance_checked(None, floor(1)).is_err());
    owner.compare_and_advance_checked(None, floor(0)).unwrap();
    assert!(owner.compare_and_advance_checked(None, floor(0)).is_err());
    owner
        .compare_and_advance_checked(Some(floor(0)), floor(1))
        .unwrap();
    assert!(owner
        .compare_and_advance_checked(Some(floor(0)), floor(2))
        .is_err());
    assert!(owner
        .compare_and_advance_checked(Some(floor(1)), floor(3))
        .is_err());
    let mut changed = floor(1).encode_tas1();
    changed[77] ^= 1;
    let changed = CellAdoptionFloorV1::from_tas1(namespace(), &changed).unwrap();
    assert!(owner
        .compare_and_advance_checked(Some(changed), floor(2))
        .is_err());
    assert_eq!(owner.load_checked().unwrap(), Some(floor(1)));
    assert_eq!(owner.journal_checkpoint().unwrap().record_count(), 2);
}
#[test]
fn exact_full_pin_reopens_but_unknown_newer_or_older_tail_refuses() {
    let dir = directory();
    let path = dir.path().join("floor.log");
    let mut owner = CellAdoptionFloorAuthorityV1::register_new(&path, namespace()).unwrap();
    owner.compare_and_advance_checked(None, floor(0)).unwrap();
    let old_pin = owner.journal_checkpoint().unwrap();
    let old_log = fs::read(&path).unwrap();
    let head = sidecar_path_v2(&path, "head-cell-adoption-v1").unwrap();
    let old_head = fs::read(&head).unwrap();
    owner
        .compare_and_advance_checked(Some(floor(0)), floor(1))
        .unwrap();
    let pin = owner.journal_checkpoint().unwrap();
    drop(owner);
    assert!(CellAdoptionFloorAuthorityV1::reopen(&path, old_pin).is_err());
    let owner = CellAdoptionFloorAuthorityV1::reopen(&path, pin).unwrap();
    assert_eq!(owner.load_checked().unwrap(), Some(floor(1)));
    drop(owner);
    fs::write(&path, old_log).unwrap();
    fs::write(&head, old_head).unwrap();
    assert!(CellAdoptionFloorAuthorityV1::reopen(&path, pin).is_err());
}
#[test]
fn empty_namespace_is_bound_and_cannot_be_implicitly_reenrolled() {
    let dir = directory();
    let path = dir.path().join("floor.log");
    let owner = CellAdoptionFloorAuthorityV1::register_new(&path, namespace()).unwrap();
    let pin = owner.journal_checkpoint().unwrap();
    drop(owner);
    assert!(CellAdoptionFloorAuthorityV1::register_new(&path, namespace()).is_err());
    let other = CellAdoptionFloorNamespaceV1::new([4; 32], [5; 64]).unwrap();
    let wrong = CellAdoptionJournalCheckpointV1 {
        namespace: other,
        count: 0,
        root: CheckpointProfile::Adoption(other).initial_hash(),
    };
    assert!(CellAdoptionFloorAuthorityV1::reopen(&path, wrong).is_err());
    let owner = CellAdoptionFloorAuthorityV1::reopen(&path, pin).unwrap();
    assert_eq!(owner.load_checked().unwrap(), None);
}
#[test]
fn missing_existing_storage_never_recreates_from_a_pin() {
    let dir = directory();
    let path = dir.path().join("floor.log");
    let owner = CellAdoptionFloorAuthorityV1::register_new(&path, namespace()).unwrap();
    let pin = owner.journal_checkpoint().unwrap();
    drop(owner);
    fs::remove_file(&path).unwrap();
    assert!(CellAdoptionFloorAuthorityV1::reopen(&path, pin).is_err());
    assert!(!path.exists());
}
#[test]
fn live_same_inode_header_rewrite_refuses_cached_value() {
    let dir = directory();
    let path = dir.path().join("floor.log");
    let mut owner = CellAdoptionFloorAuthorityV1::register_new(&path, namespace()).unwrap();
    owner.compare_and_advance_checked(None, floor(0)).unwrap();
    let mut bytes = fs::read(&path).unwrap();
    bytes[16] ^= 1;
    fs::write(&path, bytes).unwrap();
    assert!(owner.load_checked().is_err());
    assert!(owner
        .compare_and_advance_checked(Some(floor(0)), floor(1))
        .is_err());
    assert!(owner.journal_checkpoint().is_err());
}

#[test]
fn floor_pin_and_node_pin_are_disjoint_exact_formats_and_exports_are_create_only() {
    let dir = directory();
    let floor =
        CellAdoptionFloorAuthorityV1::register_new(dir.path().join("floor.log"), namespace())
            .unwrap();
    let node = ExternalCheckpointAuthorityV2::register_new(dir.path().join("node.log")).unwrap();
    let fp = floor.journal_checkpoint().unwrap();
    let np = node.journal_checkpoint_v1().unwrap();
    assert!(
        CellAdoptionJournalCheckpointV1::decode_canonical_exact(&np.encode_canonical()).is_err()
    );
    assert!(ExternalJournalCheckpointV1::decode_canonical_exact(&fp.encode_canonical()).is_err());
    let path = dir.path().join("retained.bin");
    write_new_cell_adoption_journal_checkpoint_v1(&path, fp).unwrap();
    assert_eq!(read_cell_adoption_journal_checkpoint_v1(&path).unwrap(), fp);
    assert!(write_new_cell_adoption_journal_checkpoint_v1(&path, fp).is_err());
    let mut trailing = fp.encode_canonical().to_vec();
    trailing.push(0);
    fs::write(&path, trailing).unwrap();
    assert!(read_cell_adoption_journal_checkpoint_v1(&path).is_err());
}
fn server(
    requests: usize,
) -> (
    tempfile::TempDir,
    UnixCellAdoptionFloorStoreV1,
    thread::JoinHandle<CellAdoptionFloorAuthorityV1>,
) {
    let dir = directory();
    let socket = dir.path().join("floor.sock");
    let mut authority =
        CellAdoptionFloorAuthorityV1::register_new(dir.path().join("floor.log"), namespace())
            .unwrap();
    let client = UnixCellAdoptionFloorStoreV1::new(&socket).unwrap();
    let (ready, started) = mpsc::channel();
    let handle = thread::spawn(move || {
        let bound = socket_owner_v1::SocketOwnerV1::bind(&socket).unwrap();
        ready.send(()).unwrap();
        for incoming in bound.listener().incoming().take(requests) {
            if let Err(error) = authority
                .inner
                .handle_connection_v2(incoming.unwrap(), &bound)
            {
                assert!(
                    matches!(
                        error,
                        ExternalCheckpointAuthorityErrorV2::Protocol(_)
                            | ExternalCheckpointAuthorityErrorV2::Io { .. }
                    ),
                    "{error}"
                );
            }
        }
        authority
    });
    started.recv_timeout(Duration::from_secs(5)).unwrap();
    (dir, client, handle)
}
#[test]
fn concrete_unix_client_roundtrip_and_v2_protocol_separation() {
    let (_dir, client, handle) = server(8);
    assert_eq!(client.load_checked(namespace()).unwrap(), None);
    assert!(client.compare_and_advance_checked(None, floor(1)).is_err());
    client.compare_and_advance_checked(None, floor(0)).unwrap();
    assert_eq!(client.load_checked(namespace()).unwrap(), Some(floor(0)));
    client
        .compare_and_advance_checked(Some(floor(0)), floor(1))
        .unwrap();
    assert!(client
        .compare_and_advance_checked(Some(floor(0)), floor(1))
        .is_err());
    assert_eq!(client.journal_checkpoint().unwrap().record_count(), 2);
    let old = UnixExternalCheckpointStoreV2::new(client.socket_path()).unwrap();
    assert!(old.load_checked(namespace().scope()).is_err());
    let owner = handle.join().unwrap();
    assert_eq!(owner.load_checked().unwrap(), Some(floor(1)));
}
#[test]
fn dropped_cas_ack_is_resolved_by_real_fresh_load_without_second_append() {
    let (_dir, client, handle) = server(3);
    let mut raw = UnixStream::connect(client.socket_path()).unwrap();
    write_frame_v2(
        &mut raw,
        &encode_request(Request::Compare(Box::new((None, floor(0))))),
    )
    .unwrap();
    drop(raw);
    assert_eq!(client.load_checked(namespace()).unwrap(), Some(floor(0)));
    assert_eq!(client.journal_checkpoint().unwrap().record_count(), 1);
    let owner = handle.join().unwrap();
    assert_eq!(owner.journal_checkpoint().unwrap().record_count(), 1);
}
#[test]
fn configured_scope_policy_refuses_cross_namespace_client() {
    let (_dir, client, handle) = server(2);
    let wrong = CellAdoptionFloorNamespaceV1::new([9; 32], [5; 64]).unwrap();
    assert!(client.load_checked(wrong).is_err());
    assert_eq!(client.load_checked(namespace()).unwrap(), None);
    assert_eq!(
        handle
            .join()
            .unwrap()
            .journal_checkpoint()
            .unwrap()
            .record_count(),
        0
    );
}
