// Included only in the standalone caller. The signature helper is generated
// from the same public M06 fixture, using an explicit next account sequence.
fn ordinary(cfg: &Config, state: &State, count: usize) -> Vec<Vec<u8>> {
    let first = nonce(state, 3);
    (0..count)
        .map(|i| {
            let mut payload = public(1).to_vec();
            payload.extend(1u64.to_le_bytes());
            let tx = signed_at(cfg, first + i as u64, 3, 1, payload);
            assert_eq!(tx.len(), 199);
            tx
        })
        .collect()
}

fn balances(state: &State) -> [u64; 3] {
    let account = |who| {
        state[&format!("account:{}", hex::encode(public(who)))]["balance"]
            .as_u64()
            .unwrap()
    };
    [account(3), account(1), nonce(state, 3) - 1]
}

fn audit_transfers(node: &Node, entries: &[(Hash, Hash, u64)], now: u64) -> [usize; 3] {
    let mut confirmed = 0;
    let mut count = 0;
    let mut batches = 0;
    for group in entries.chunks(64) {
        let keys: Vec<_> = group.iter().map(|&(tx, block, _)| (tx, block)).collect();
        let batch = node.confirmations(&keys, now).unwrap();
        assert_eq!(batch.ancestry_checked, 190);
        assert_eq!(batch.observations.len(), group.len());
        batches += 1;
        for (row, &(tx, block, height)) in batch.observations.iter().zip(group) {
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.included_height, height);
            assert_eq!(row.observed_height, 190);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.depth, Some(190 - height));
            assert_eq!(row.required_work_delta, format!("{:0128x}", 12));
            let delta = format!("{:0128x}", 2 * (190 - height));
            assert_eq!(row.work_delta, Some(delta));
            assert_eq!(row.confirmed, height <= 184);
            assert!(!row.finalized && !row.reorged && !row.execution_authority);
            confirmed += usize::from(row.confirmed);
            count += 1;
        }
    }
    [count, confirmed, batches]
}
