//! Adapter checks over test-only immutable observations. Real signed/SQLite
//! callers are exercised separately by tests/local_mempool.rs in both profiles.
use super::*;
use serde_json::json;

fn row(sender: u8, nonce: u64, expiry: u64, bytes: usize) -> Row {
    Row {
        digest: [sender; 32],
        sender: [sender; 32],
        nonce,
        expiry,
        raw: vec![sender; bytes],
    }
}

fn group(id: u8, status: PoolState, rows: Vec<Row>) -> Group {
    Group {
        id: [id; 32],
        status,
        reason: String::new(),
        rows,
    }
}

fn selected_indices(
    groups: &[Group],
    state: &State,
    max_records: usize,
    max_bytes: usize,
) -> Result<Vec<usize>> {
    let limits = PoolLimits {
        max_records,
        max_bytes,
        max_group_members: max_records.min(16),
        critical_reserve: 0,
        max_removals: 16,
        preview_miner: [9; 32],
    };
    let raws = vec![vec![9; 199]];
    Node::pool_terminal_evictions(TerminalGcInput {
        groups,
        raws: &raws,
        total: 199,
        limits: &limits,
        retained: groups.iter().map(|group| group.rows.len()).sum(),
        bytes: groups
            .iter()
            .flat_map(|group| &group.rows)
            .map(|row| row.raw.len())
            .sum(),
        height: 10,
        state,
    })
    .map(|selected| {
        selected
            .into_iter()
            .map(|chosen| {
                groups
                    .iter()
                    .position(|group| std::ptr::eq(group, chosen))
                    .unwrap()
            })
            .collect()
    })
}

#[test]
fn selected_batch_adapter_stops_at_first_whole_group_overflow() {
    let groups = || {
        vec![
            group(
                1,
                PoolState::Queued,
                vec![row(1, 1, 20, 10), row(2, 1, 20, 20)],
            ),
            group(2, PoolState::Queued, vec![row(3, 1, 20, 5)]),
        ]
    };
    let records = Node::pool_select_retained(groups(), 1, 100).unwrap();
    assert!(records.ids.is_empty() && records.raws.is_empty());
    let bytes = Node::pool_select_retained(groups(), 256, 29).unwrap();
    assert!(bytes.ids.is_empty() && bytes.raws.is_empty());
    let exact = Node::pool_select_retained(groups(), 2, 30).unwrap();
    assert_eq!(exact.ids, vec![[1; 32]]);
    assert_eq!(exact.raws, vec![vec![1; 10], vec![2; 20]]);
}

#[test]
fn selected_binding_adapter_checks_every_identifier_and_raw_byte() {
    let groups = vec![
        group(4, PoolState::Blocked, vec![row(4, 1, 20, 3)]),
        group(
            1,
            PoolState::Queued,
            vec![row(1, 1, 20, 10), row(2, 1, 20, 20)],
        ),
        group(2, PoolState::Queued, vec![row(3, 1, 20, 5)]),
    ];
    let batch = PoolBatch {
        parent: [1; 32],
        generation: 1,
        context: [2; 32],
        preview_miner: [3; 32],
        transactions: vec![vec![1; 10], vec![2; 20]],
        groups: vec![[1; 32]],
        typed_gate_admissions: 2,
    };
    assert_eq!(
        Node::pool_bind_retained(&groups, &batch).unwrap(),
        batch.transactions
    );
    for at in 0..32 {
        let mut altered = batch.clone();
        altered.groups[0][at] ^= 1;
        assert_eq!(
            Node::pool_bind_retained(&groups, &altered)
                .unwrap_err()
                .to_string(),
            "POOL_BATCH_BINDING"
        );
    }
    for transaction in 0..batch.transactions.len() {
        for at in 0..batch.transactions[transaction].len() {
            let mut altered = batch.clone();
            altered.transactions[transaction][at] ^= 1;
            assert_eq!(
                Node::pool_bind_retained(&groups, &altered)
                    .unwrap_err()
                    .to_string(),
                "POOL_BATCH_BINDING"
            );
        }
    }
    let mut altered = batch.clone();
    altered.transactions.reverse();
    assert_eq!(
        Node::pool_bind_retained(&groups, &altered)
            .unwrap_err()
            .to_string(),
        "POOL_BATCH_BINDING"
    );
    altered.transactions.clear();
    altered.groups.clear();
    assert!(Node::pool_bind_retained(&groups, &altered)
        .unwrap()
        .is_empty());
}

#[test]
fn terminal_nonce_errors_are_delayed_through_original_short_circuits() {
    let mut state = State::new();
    state.insert(
        format!("account:{}", hex::encode([1; 32])),
        json!({"nonce": 1}),
    );
    state.insert(
        format!("account:{}", hex::encode([2; 32])),
        json!({"nonce": "invalid"}),
    );
    let error = || group(2, PoolState::SequenceConsumed, vec![row(2, 1, 20, 199)]);
    // Enough capacity means the original loop never exposes the failed read.
    assert_eq!(
        selected_indices(&[error()], &state, 2, 1000).unwrap(),
        Vec::<usize>::new()
    );
    // Expiry short-circuits the invalid nonce of this row.
    let expired = group(2, PoolState::Expired, vec![row(2, 1, 9, 199)]);
    assert_eq!(
        selected_indices(&[expired], &state, 1, 1000).unwrap(),
        vec![0]
    );
    // State skipping occurs before a row's nonce result is inspected.
    let queued = group(2, PoolState::Queued, vec![row(2, 1, 20, 199)]);
    assert_eq!(
        selected_indices(&[queued], &state, 1, 1000)
            .unwrap_err()
            .to_string(),
        "POOL_RECORD_LIMIT"
    );
    // The first eviction already creates enough space; later failures stay data.
    let consumed = group(1, PoolState::SequenceConsumed, vec![row(1, 1, 20, 199)]);
    assert_eq!(
        selected_indices(&[consumed, error()], &state, 2, 1000).unwrap(),
        vec![0]
    );
    // collect<Result<Vec<_>>> evaluates the later error even after a false row.
    let mixed = group(
        3,
        PoolState::SequenceConsumed,
        vec![row(1, 2, 20, 199), row(2, 1, 20, 199)],
    );
    assert_eq!(
        selected_indices(&[mixed], &state, 2, 1000)
            .unwrap_err()
            .to_string(),
        "STATE_NONCE"
    );
}

#[test]
fn terminal_capacity_refusals_preserve_record_before_byte_order() {
    let state = State::new();
    let queued = || group(1, PoolState::Queued, vec![row(1, 1, 20, 199)]);
    assert_eq!(
        selected_indices(&[queued()], &state, 1, 199)
            .unwrap_err()
            .to_string(),
        "POOL_RECORD_LIMIT"
    );
    assert_eq!(
        selected_indices(&[queued()], &state, 2, 199)
            .unwrap_err()
            .to_string(),
        "POOL_BYTE_LIMIT"
    );
}
