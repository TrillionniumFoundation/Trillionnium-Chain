#[path = "consumer.rs"]
mod consumer;
use consumer::{select, validate, RetainedGroup};

#[test]
fn ordered_groups_are_never_split_or_skipped_after_first_overflow() {
    let ids = [[1; 32], [2; 32], [3; 32], [4; 32]];
    let groups = [
        RetainedGroup {
            id: &ids[0],
            state: 2,
            rows: vec![b"ignored"],
        },
        RetainedGroup {
            id: &ids[1],
            state: 0,
            rows: vec![b"abc", b"d"],
        },
        RetainedGroup {
            id: &ids[2],
            state: 0,
            rows: vec![b"longer"],
        },
        RetainedGroup {
            id: &ids[3],
            state: 0,
            rows: vec![b"z"],
        },
    ];
    let empty = select(&groups, 1, 99).unwrap();
    assert!(empty.groups.is_empty() && empty.transactions.is_empty());
    let exact = select(&groups, 4, 4).unwrap();
    assert_eq!(exact.groups, vec![ids[1]]);
    assert_eq!(exact.transactions, vec![b"abc".to_vec(), b"d".to_vec()]);
    let stopped = select(&groups, 4, 5).unwrap();
    assert_eq!(stopped, exact);
    let full = select(&groups, 4, 11).unwrap();
    assert_eq!(full.groups, vec![ids[1], ids[2], ids[3]]);
}

#[test]
fn all_identifiers_and_transaction_boundaries_and_bytes_are_bound() {
    let ids = [[1; 32], [2; 32]];
    let groups = [
        RetainedGroup {
            id: &ids[0],
            state: 0,
            rows: vec![b"ab", b"c"],
        },
        RetainedGroup {
            id: &ids[1],
            state: 0,
            rows: vec![b"def"],
        },
    ];
    let actual = select(&groups, 256, 524288).unwrap();
    assert_eq!(
        validate(&groups, &actual.groups, &actual.transactions),
        Ok(())
    );
    assert_eq!(validate(&groups, &[], &[]), Ok(()));
    assert_eq!(
        validate(&groups, &[ids[1], ids[0]], &actual.transactions),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(&groups, &actual.groups, &[b"abc".to_vec(), b"def".to_vec()]),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(
            &groups,
            &actual.groups,
            &[b"aB".to_vec(), b"c".to_vec(), b"def".to_vec()]
        ),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(&groups, &actual.groups, &[]),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(&groups, &[ids[0]], &[b"ab".to_vec(), b"c".to_vec()]),
        Ok(())
    );
}

#[test]
fn original_limit_refusals_and_native_contract_fail_closed() {
    let id = [1; 32];
    let valid = [RetainedGroup {
        id: &id,
        state: 0,
        rows: vec![b"a"],
    }];
    for (r, b) in [
        (0, 1),
        (257, 1),
        (1, 0),
        (1, 524289),
        (usize::MAX, usize::MAX),
    ] {
        assert_eq!(select(&valid, r, b), Err("POOL_BATCH_LIMIT"));
    }
    let invalid = [RetainedGroup {
        id: &id,
        state: 4,
        rows: vec![b"a"],
    }];
    assert_eq!(select(&invalid, 0, 1), Err("POOL_BATCH_LIMIT"));
    assert_eq!(select(&invalid, 1, 1), Err("POOL_BATCH_NATIVE_CONTRACT"));
    let empty_rows = [RetainedGroup {
        id: &id,
        state: 0,
        rows: Vec::new(),
    }];
    assert_eq!(select(&empty_rows, 1, 1), Err("POOL_BATCH_NATIVE_CONTRACT"));
    let oversized = vec![0; 2049];
    let wide_rows = [RetainedGroup {
        id: &id,
        state: 0,
        rows: vec![&oversized],
    }];
    assert_eq!(select(&wide_rows, 1, 1), Err("POOL_BATCH_NATIVE_CONTRACT"));
    assert_eq!(
        validate(&valid, &[[1; 32]; 257], &[]),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(&valid, &[id], &[oversized]),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        validate(&valid, &[id], &[Vec::new()]),
        Err("POOL_BATCH_BINDING")
    );
    assert_eq!(
        select(&[], 1, 1).unwrap().transactions,
        Vec::<Vec<u8>>::new()
    );
}

#[test]
fn maximum_retained_bytes_and_final_byte_recheck_use_native_static_abi() {
    let ids: Vec<[u8; 32]> = (0u8..16).map(|n| [n; 32]).collect();
    let rows: Vec<Vec<u8>> = (0..256).map(|n| vec![(n % 256) as u8; 2048]).collect();
    let groups: Vec<RetainedGroup<'_>> = ids
        .iter()
        .enumerate()
        .map(|(n, id)| RetainedGroup {
            id,
            state: 0,
            rows: rows[n * 16..(n + 1) * 16]
                .iter()
                .map(Vec::as_slice)
                .collect(),
        })
        .collect();
    let actual = select(&groups, 256, 524288).unwrap();
    assert_eq!(actual.groups, ids);
    assert_eq!(actual.transactions, rows);
    assert_eq!(
        validate(&groups, &actual.groups, &actual.transactions),
        Ok(())
    );
    let mut changed = actual.transactions;
    changed[255][2047] ^= 1;
    assert_eq!(
        validate(&groups, &actual.groups, &changed),
        Err("POOL_BATCH_BINDING")
    );
}
