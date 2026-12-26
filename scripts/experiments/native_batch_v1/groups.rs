use super::*;
use std::time::Instant;

#[test]
fn finite_group_rotation() {
    const N: u64 = 256;
    let pairs = [
        (8_usize, 1_usize),
        (8, 8),
        (16, 1),
        (16, 16),
        (32, 1),
        (32, 16),
        (64, 1),
        (64, 16),
    ];
    let settings = Settings::development_with_profiles(None, POLICY, PROFILE).unwrap();
    let raws = (1..=N)
        .map(|i| transfer(&settings, 0, i, 1, 1))
        .collect::<Vec<_>>();
    assert!(raws.iter().all(|x| x.len() == 199));
    let stream = hex::encode(hash(b"local-batch-observed-stream", &[&raws.concat()]));
    for round in 0..8 {
        for (slot, offset) in [0, 1, 7, 2, 6, 3, 5, 4].into_iter().enumerate() {
            let (width, group) = pairs[(round + offset) % 8];
            let dir = tempfile::tempdir().unwrap();
            let policy = limits(width, width * 199);
            let mut node = Node::open(dir.path(), settings.clone(), 2).unwrap();
            node.enable_local_mempool(policy.clone()).unwrap();
            let initial = node.read_active().unwrap().2;
            let mut wire_bytes = 0;
            let mut proof_bytes = 0;
            let mut stage = vec![];
            let mut submit_ns = 0;
            let mut peak = 0;
            let start = Instant::now();
            for chunk in raws.chunks_exact(width) {
                let before = Instant::now();
                for batch in chunk.chunks_exact(group) {
                    let receipt = if group == 1 {
                        node.pool_submit(batch[0].clone()).unwrap()
                    } else {
                        node.pool_submit_bundle(batch.to_vec()).unwrap()
                    };
                    assert!(!receipt.duplicate);
                }
                submit_ns += before.elapsed().as_nanos();
                let s = node.pool_status_snapshot().unwrap();
                assert_eq!(s.retained_records, width);
                assert_eq!(s.retained_bytes, 199 * width);
                peak = peak.max(s.retained_bytes);
                let stamp = Instant::now();
                let id = mine_batch(&mut node, &settings);
                let packet = node.packet(id).unwrap();
                assert_eq!(&packet.transactions, chunk);
                wire_bytes += packet.encode().unwrap().len();
                proof_bytes += packet.proof.len();
                assert_eq!(node.active().unwrap().0, id);
                stage.push(stamp.elapsed().as_nanos());
            }
            let elapsed_ns = start.elapsed().as_nanos();
            let last = node.active().unwrap();
            let status = node.pool_status().unwrap();
            assert_eq!(status.retained_records, width);
            assert_eq!(status.gc.evicted_records, N - width as u64);
            assert_eq!(status.gc.evicted_groups, (N - width as u64) / group as u64);
            assert_eq!(status.local_removals, 0);
            drop(node);
            let reopen = Instant::now();
            let mut node = Node::open(dir.path(), settings.clone(), 1).unwrap();
            node.enable_local_mempool(policy).unwrap();
            assert_eq!(node.active().unwrap(), last);
            assert_eq!(
                node.next_nonce(development_public(0).unwrap()).unwrap(),
                N + 1
            );
            let state = node.read_active().unwrap().2;
            for (who, change) in [(0, -(N as i64) * 300), (1, N as i64)] {
                let account = format!("account:{}", hex::encode(development_public(who).unwrap()));
                assert_eq!(
                    state[&account]["balance"].as_i64().unwrap(),
                    initial[&account]["balance"].as_i64().unwrap() + change
                );
            }
            let reopen_ns = reopen.elapsed().as_nanos();
            println!(
                "GROUPOBS{}",
                serde_json::json!({
                    "round":round, "slot":slot, "width":width, "group":group, "count":N, "stream":stream,
                    "tip":hex::encode(last.0), "bytes":wire_bytes, "proof":proof_bytes,
                    "peak_raw":peak, "elapsed_ns":elapsed_ns, "submit_ns":submit_ns,
                    "stage_ns":stage, "reopen_and_check_ns":reopen_ns
                })
            );
        }
    }
}
