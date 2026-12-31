use super::*;

#[test]
fn receipt_query_cold_readback_preserves_current_selection_and_revision() {
    let mut f = setup();
    assert!(f.owner.query_receipt([1; 32]).unwrap().is_none());
    let first = bootstrap(&mut f);
    let original = f.owner.query_receipt([1; 32]).unwrap().unwrap();
    assert_eq!(original.after(), &first);
    observe_next(&mut f);
    let second = f
        .owner
        .decide(
            [2; 32],
            &first,
            CellAdoptionActionV1::Adopt,
            f.candidate.commitment(),
            [72; 64],
        )
        .unwrap()
        .after()
        .clone();
    drop(f.owner);
    let mut cold = CellAdoptionOwnerV1::open(&f.path, &f.policy, &second).unwrap();
    let view = cold.query_receipt_view([1; 32]).unwrap();
    assert_eq!(view.receipt(), Some(&original));
    assert_eq!(view.observed_snapshot(), &second);
    assert!(cold.query_receipt([99; 32]).unwrap().is_none());
    assert!(cold.query_receipt([0; 32]).is_err());
    assert_eq!(cold.snapshot().unwrap(), second);
}

#[test]
#[cfg(unix)]
fn receipt_query_live_owner_checks_policy_history_and_file_lease_before_absence() {
    use std::os::unix::fs::PermissionsExt;

    for fault in 0..3 {
        let mut f = setup();
        bootstrap(&mut f);
        match fault {
            0 => {
                let connection = rusqlite::Connection::open(&f.path).unwrap();
                let mut policy: Vec<u8> = connection
                    .query_row("SELECT policy FROM adoption_state", [], |r| r.get(0))
                    .unwrap();
                policy[4] ^= 1;
                connection
                    .execute(
                        "UPDATE adoption_state SET policy=?1 WHERE singleton=1",
                        rusqlite::params![policy],
                    )
                    .unwrap();
            }
            1 => {
                let connection = rusqlite::Connection::open(&f.path).unwrap();
                connection
                    .execute(
                        "UPDATE adoption_decisions SET request_id=?1 WHERE revision=1",
                        rusqlite::params![[99u8; 32].as_slice()],
                    )
                    .unwrap();
            }
            _ => {
                let old = f.path.with_extension("replaced.sqlite");
                fs::rename(&f.path, &old).unwrap();
                fs::copy(&old, &f.path).unwrap();
                fs::set_permissions(&f.path, fs::Permissions::from_mode(0o600)).unwrap();
            }
        }
        // A missing identity must not disguise damaged authority/history or
        // an invalid file lease as a successful "not found" response.
        assert!(f.owner.query_receipt([88; 32]).is_err(), "fault {fault}");
    }
}

#[test]
fn both_known_and_unknown_receipt_queries_retain_the_freshly_audited_floor() {
    for request in [[1; 32], [99; 32]] {
        let mut f = setup();
        let first = bootstrap(&mut f);
        observe_next(&mut f);
        let mut other = CellAdoptionOwnerV1::open(&f.path, &f.policy, &first).unwrap();
        other
            .decide(
                [2; 32],
                &first,
                CellAdoptionActionV1::Adopt,
                f.candidate.commitment(),
                [72; 64],
            )
            .unwrap();
        drop(other);

        // f.owner has only observed revision 1. Do not call snapshot() here:
        // query_receipt itself must remember the newly audited revision 2.
        let found = f.owner.query_receipt(request).unwrap();
        assert_eq!(found.is_some(), request == [1; 32]);

        // Restore a self-consistent prefix in the SAME inode. This is a
        // recovery/tampering injection, not a supported SQL mutation API.
        let mut connection = rusqlite::Connection::open(&f.path).unwrap();
        let transaction = connection.transaction().unwrap();
        transaction
            .execute("DELETE FROM adoption_decisions WHERE revision>1", [])
            .unwrap();
        transaction
            .execute(
                "UPDATE adoption_state SET snapshot=?1 WHERE singleton=1",
                rusqlite::params![first.encode()],
            )
            .unwrap();
        transaction.commit().unwrap();
        drop(connection);
        assert!(matches!(
            f.owner.query_receipt(request),
            Err(CellErrorV1::Invalid(
                "adoption state/recovery floor mismatch"
            ))
        ));
    }
}
