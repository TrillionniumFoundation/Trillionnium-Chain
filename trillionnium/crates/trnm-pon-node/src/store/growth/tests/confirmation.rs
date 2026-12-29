//! Actual PNP2 admission into an independent native receiver, then confirmation.
use super::*;

#[test]
fn growth_confirmation_reaches_independent_native_receiver_and_cold_reopen() {
    let producer_dir = tempfile::tempdir().unwrap();
    let receiver_dir = tempfile::tempdir().unwrap();
    let settings = settings();
    let mut producer =
        Node::open_with_permanent_account_growth_v2(producer_dir.path(), settings.clone()).unwrap();
    let transaction = transfer(&settings, 0, 1, public(100), 1000);
    let transaction_id = hash(b"tx-id", &[&transaction]);
    let mut tip = settings.genesis();
    let mut packets = Vec::new();
    for height in 1..=7 {
        let packet = make(
            &producer,
            tip,
            if height == 1 {
                vec![transaction.clone()]
            } else {
                vec![]
            },
        );
        tip = producer.admit_growth(&packet, 100_000).unwrap();
        packets.push(packet);
    }
    let mut receiver =
        Node::open_with_permanent_account_growth_v2(receiver_dir.path(), settings.clone()).unwrap();
    for packet in &packets {
        let id = receiver.admit_growth(packet, 100_000).unwrap();
        receiver.activate(id).unwrap();
    }
    let included = packets[0].id().unwrap();
    let before = rows(&receiver.db);
    let result = receiver
        .confirmation(transaction_id, included, 100_000)
        .unwrap();
    assert!(result.confirmed);
    assert_eq!(result.depth, Some(6));
    assert!(!result.reorged && !result.finalized && !result.execution_authority);
    assert_eq!(rows(&receiver.db), before);
    drop(receiver);
    let reopened =
        Node::open_with_permanent_account_growth_v2(receiver_dir.path(), settings).unwrap();
    let after = reopened
        .confirmation(transaction_id, included, 100_000)
        .unwrap();
    assert_eq!(
        serde_json::to_value(result).unwrap(),
        serde_json::to_value(after).unwrap()
    );
    assert_eq!(rows(&reopened.db), before);
}

fn confirmed_growth_fixture(
    two_transactions: bool,
) -> (tempfile::TempDir, Settings, Node, Hash, Vec<Hash>) {
    let dir = tempfile::tempdir().unwrap();
    let settings = settings();
    let mut node =
        Node::open_with_permanent_account_growth_v2(dir.path(), settings.clone()).unwrap();
    let mut transactions = vec![transfer(&settings, 0, 1, public(100), 1000)];
    if two_transactions {
        transactions.push(transfer(&settings, 1, 1, public(101), 1000));
    }
    let ids = transactions
        .iter()
        .map(|raw| hash(b"tx-id", &[raw]))
        .collect();
    let packet = make(&node, settings.genesis(), transactions);
    let included = admit(&mut node, &packet);
    let mut tip = included;
    for _ in 0..6 {
        let packet = make(&node, tip, vec![]);
        tip = admit(&mut node, &packet);
    }
    (dir, settings, node, included, ids)
}

#[test]
fn growth_confirmation_batch_shares_body_and_rejects_missing_or_duplicate_membership() {
    let (_dir, settings, node, included, ids) = confirmed_growth_fixture(true);
    let before = rows(&node.db);
    let queries = [(ids[0], included), (ids[1], included)];
    let bodies = AtomicUsize::new(0);
    let batch = node
        .growth_confirmations_with_progress(&queries, 100_000, &|point| {
            if let GrowthProgress::ConfirmationBody { index } = point {
                assert_eq!(index, bodies.fetch_add(1, Ordering::SeqCst));
            }
            Ok(())
        })
        .unwrap();
    assert_eq!(bodies.load(Ordering::SeqCst), 1);
    assert_eq!(batch.distinct_bodies_checked, 1);
    assert_eq!(batch.ancestry_checked, 7);
    assert_eq!(batch.observations.len(), 2);
    assert!(batch.observations.iter().all(|result| result.confirmed
        && result.depth == Some(6)
        && !result.finalized
        && !result.execution_authority));
    assert_eq!(
        node.confirmations(&[], 100_000).unwrap_err().to_string(),
        "CONFIRMATION_LIMIT"
    );
    assert_eq!(
        node.confirmations(&[queries[0]; 257], 100_000)
            .unwrap_err()
            .to_string(),
        "CONFIRMATION_LIMIT"
    );
    assert_eq!(
        node.confirmations(&[queries[0], queries[0]], 100_000)
            .unwrap_err()
            .to_string(),
        "DUPLICATE_QUERY"
    );
    assert_eq!(
        node.confirmations(&[queries[0], ([99; 32], included)], 100_000)
            .unwrap_err()
            .to_string(),
        "MEMBERSHIP"
    );
    assert_eq!(
        node.confirmation(ids[0], settings.genesis(), 100_000)
            .unwrap_err()
            .to_string(),
        "GENESIS_HAS_NO_PACKET"
    );
    assert_eq!(
        node.confirmations_with_progress(&queries, 100_000, &mut |_| Ok(()))
            .unwrap_err()
            .to_string(),
        "GROWTH_USE_CONFIRMATION_PROGRESS"
    );
    assert_eq!(rows(&node.db), before);
    assert!(node.db.is_autocommit());
}

#[test]
fn growth_confirmation_cancellation_keeps_native_work_execution_and_snapshot_boundaries() {
    let (_dir, _settings, node, included, ids) = confirmed_growth_fixture(false);
    let before = rows(&node.db);
    for stage in ["entry", "work", "execution", "ancestry", "terminal"] {
        let reached = AtomicBool::new(false);
        let error = node
            .growth_confirmations_with_progress(&[(ids[0], included)], 100_000, &|point| {
                let stop = matches!(
                    (stage, point),
                    ("entry", GrowthProgress::BeforeObservation)
                        | ("work", GrowthProgress::Work(_))
                        | ("execution", GrowthProgress::Execution(_))
                        | (
                            "ancestry",
                            GrowthProgress::ConfirmationAncestor { index: 3 }
                        )
                        | ("terminal", GrowthProgress::ObservationReady)
                );
                if stop {
                    reached.store(true, Ordering::SeqCst);
                    Err("CONFIRMATION_CANCELLED".into())
                } else {
                    Ok(())
                }
            })
            .unwrap_err();
        assert!(
            reached.load(Ordering::SeqCst),
            "missing real {stage} checkpoint"
        );
        assert_eq!(error.to_string(), "CONFIRMATION_CANCELLED", "{stage}");
        assert!(node.db.is_autocommit(), "{stage} retained its snapshot");
        assert_eq!(rows(&node.db), before, "{stage} wrote native state");
    }
    assert!(
        node.confirmation(ids[0], included, 100_000)
            .unwrap()
            .confirmed
    );
}

#[test]
fn growth_confirmation_rechecks_future_ancestor_even_when_tip_and_old_clock_pass() {
    let dir = tempfile::tempdir().unwrap();
    let settings = settings();
    let mut node =
        Node::open_with_permanent_account_growth_v2(dir.path(), settings.clone()).unwrap();
    let transaction = transfer(&settings, 0, 1, public(100), 1000);
    let transaction_id = hash(b"tx-id", &[&transaction]);
    let mut tip = settings.genesis();
    let mut included = tip;
    for height in 1..=15 {
        let timestamp = match height {
            13 => 1000,
            14 => 122,
            15 => 123,
            _ => 1 + height * 10,
        };
        let packet = node
            .make_growth_consensus_maintenance(
                tip,
                if height == 1 {
                    vec![transaction.clone()]
                } else {
                    vec![]
                },
                public(3),
                timestamp,
                4096,
            )
            .unwrap();
        tip = node.admit_growth(&packet, 2000).unwrap();
        if height == 1 {
            included = tip;
        }
    }
    assert_eq!(
        node.growth_packet(tip).unwrap().header.ledger.timestamp,
        123
    );
    let before = rows(&node.db);
    assert_eq!(
        node.activate_observed(tip, 200).unwrap_err().to_string(),
        "TIME_DEFERRED"
    );
    assert_eq!(rows(&node.db), before);
    assert_eq!(node.activate_observed(tip, 2000).unwrap(), tip);
    assert!(
        node.confirmation(transaction_id, included, 2000)
            .unwrap()
            .confirmed
    );
    let before = rows(&node.db);
    for observed_now in [200, 879] {
        assert_eq!(
            node.check_observed_history(tip, observed_now)
                .unwrap_err()
                .to_string(),
            "TIME_DEFERRED"
        );
        assert_eq!(
            node.activate_observed(tip, observed_now)
                .unwrap_err()
                .to_string(),
            "TIME_DEFERRED"
        );
        assert_eq!(
            node.confirmation(transaction_id, included, observed_now)
                .unwrap_err()
                .to_string(),
            "TIME_DEFERRED"
        );
    }
    // Inclusive future-skew boundary, not merely a much later successful clock.
    assert!(
        node.confirmation(transaction_id, included, 880)
            .unwrap()
            .confirmed
    );
    assert_eq!(rows(&node.db), before);
    drop(node);
    let reopened = Node::open_with_permanent_account_growth_v2(dir.path(), settings).unwrap();
    assert_eq!(
        reopened
            .confirmation(transaction_id, included, 879)
            .unwrap_err()
            .to_string(),
        "TIME_DEFERRED"
    );
    assert!(
        reopened
            .confirmation(transaction_id, included, 880)
            .unwrap()
            .confirmed
    );
}

#[test]
fn growth_confirmation_uses_required_work_after_legal_difficulty_decrease() {
    let dir = tempfile::tempdir().unwrap();
    let settings = settings();
    let mut node =
        Node::open_with_permanent_account_growth_v2(dir.path(), settings.clone()).unwrap();
    let transaction = transfer(&settings, 0, 1, public(100), 1000);
    let transaction_id = hash(b"tx-id", &[&transaction]);
    let mut tip = settings.genesis();
    let mut included = tip;
    let mut included_work = None;
    for height in 1..=37 {
        let timestamp = if height <= 15 {
            1 + height
        } else if height <= 31 {
            161 + (height - 16) * 40
        } else {
            761 + (height - 31) * 10
        };
        let packet = node
            .make_growth_consensus_maintenance(
                tip,
                if height == 31 {
                    vec![transaction.clone()]
                } else {
                    vec![]
                },
                public(3),
                timestamp,
                4096,
            )
            .unwrap();
        tip = node.admit_growth(&packet, 100_000).unwrap();
        node.activate_observed(tip, 100_000).unwrap();
        if height == 31 {
            included = tip;
            included_work = Some(consensus::required_work(packet.header.ledger.target).unwrap());
        }
    }
    let result = node
        .confirmation(transaction_id, included, 100_000)
        .unwrap();
    assert_eq!(result.depth, Some(6));
    assert!(!result.confirmed && !result.reorged);
    assert_eq!(
        result.required_work_delta,
        hex::encode(included_work.unwrap().mul_small(6).unwrap().bytes())
    );
    let delta = node
        .record(tip)
        .unwrap()
        .work
        .checked_sub(node.record(included).unwrap().work)
        .unwrap();
    assert_eq!(result.work_delta, Some(hex::encode(delta.bytes())));
    assert!(delta < included_work.unwrap().mul_small(6).unwrap());
    assert!(!result.finalized && !result.execution_authority);
}

#[test]
fn growth_confirmation_tracks_actual_reorg_and_re_adoption_without_rewriting_history() {
    let (dir, settings, mut node, included, ids) = confirmed_growth_fixture(false);
    let original_tip = node.active().unwrap().0;
    let mut fork = settings.genesis();
    for _ in 0..8 {
        let height = node.record(fork).unwrap().height + 1;
        let packet = node
            .make_growth_consensus_maintenance(fork, vec![], public(4), 1 + height * 10, 4096)
            .unwrap();
        fork = node.admit_growth(&packet, 100_000).unwrap();
    }
    assert_eq!(node.activate_observed(fork, 100_000).unwrap(), fork);
    let before = rows(&node.db);
    let result = node.confirmation(ids[0], included, 100_000).unwrap();
    assert!(result.reorged && !result.confirmed);
    assert_eq!(result.depth, None);
    assert_eq!(result.work_delta, None);
    assert_eq!(rows(&node.db), before);
    let mut restored = original_tip;
    for _ in 0..2 {
        let packet = make(&node, restored, vec![]);
        restored = node.admit_growth(&packet, 100_000).unwrap();
    }
    assert_eq!(node.activate_observed(restored, 100_000).unwrap(), restored);
    let confirmed = node.confirmation(ids[0], included, 100_000).unwrap();
    assert!(confirmed.confirmed && !confirmed.reorged);
    assert_eq!(confirmed.depth, Some(8));
    let before = rows(&node.db);
    drop(node);
    let reopened = Node::open_with_permanent_account_growth_v2(dir.path(), settings).unwrap();
    assert_eq!(
        serde_json::to_value(reopened.confirmation(ids[0], included, 100_000).unwrap()).unwrap(),
        serde_json::to_value(confirmed).unwrap()
    );
    assert_eq!(rows(&reopened.db), before);
}

#[test]
fn growth_confirmation_replays_included_work_even_with_unchanged_header_and_trace() {
    let (_dir, _settings, node, included, ids) = confirmed_growth_fixture(false);
    let original = node.growth_packet(included).unwrap();
    let raw = original.encode().unwrap();
    let mut changed = original.clone();
    let at = changed.proof.len() - 33;
    changed.proof[at] ^= 1;
    assert_eq!(changed.id().unwrap(), included);
    node.db
        .execute(
            "UPDATE blocks SET packet=? WHERE id=?",
            params![changed.encode().unwrap(), included.as_slice()],
        )
        .unwrap();
    let before = rows(&node.db);
    let error = node.confirmation(ids[0], included, 100_000).unwrap_err();
    assert!(error.to_string().starts_with("WORK:"), "{error}");
    assert_eq!(rows(&node.db), before);
    assert!(node.db.is_autocommit());
    node.db
        .execute(
            "UPDATE blocks SET packet=? WHERE id=?",
            params![raw, included.as_slice()],
        )
        .unwrap();
    assert!(
        node.confirmation(ids[0], included, 100_000)
            .unwrap()
            .confirmed
    );
}

#[test]
fn growth_confirmation_refuses_foreign_wal_commits_hidden_inside_the_read_snapshot() {
    let (dir, settings, mut node, included, ids) = confirmed_growth_fixture(false);
    for stage in ["entry", "ancestry", "terminal"] {
        let before = rows(&node.db);
        let fired = AtomicBool::new(false);
        let database = dir.path().join("native.sqlite");
        let error = node
            .growth_confirmations_with_progress(&[(ids[0], included)], 100_000, &|point| {
                let trigger = matches!(
                    (stage, point),
                    ("entry", GrowthProgress::BeforeObservation)
                        | (
                            "ancestry",
                            GrowthProgress::ConfirmationAncestor { index: 0 }
                        )
                        | ("terminal", GrowthProgress::ObservationReady)
                );
                if trigger && !fired.swap(true, Ordering::SeqCst) {
                    let foreign = Connection::open(&database).unwrap();
                    // Two actual foreign commits restore original row values.
                    // A stable snapshot cannot make their storage epoch current.
                    foreign
                        .execute(
                            "UPDATE blocks SET height=height+1 WHERE id=?",
                            [included.as_slice()],
                        )
                        .unwrap();
                    foreign
                        .execute(
                            "UPDATE blocks SET height=height-1 WHERE id=?",
                            [included.as_slice()],
                        )
                        .unwrap();
                }
                Ok(())
            })
            .unwrap_err();
        assert!(fired.load(Ordering::SeqCst), "missing {stage} callback");
        assert_eq!(error.to_string(), "GROWTH_STORAGE_EPOCH_CHANGED", "{stage}");
        assert!(error.requires_owner_stop());
        assert!(node.db.is_autocommit());
        assert_eq!(rows(&node.db), before);
        drop(node);
        node = Node::open_with_permanent_account_growth_v2(dir.path(), settings.clone()).unwrap();
        assert!(
            node.confirmation(ids[0], included, 100_000)
                .unwrap()
                .confirmed
        );
    }
}

#[test]
fn growth_reopen_preserves_batch_at_observed_boundary() {
    let cfg = settings();
    let skew = cfg.limit("future_skew_seconds").unwrap();
    let dir = tempfile::tempdir().unwrap();
    let open = || Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap();
    let mut node = open();
    let mut active = node.active().unwrap();
    assert_eq!(active, (cfg.genesis(), 0));
    let mut requested = Vec::new();
    let mut timestamps = Vec::new();
    let mut at = 0_u64;
    for height in 1..=7_u64 {
        let transactions = match height {
            1 => vec![transfer(&cfg, 0, 1, public(1), 1)],
            7 => vec![transfer(&cfg, 0, 2, public(1), 1)],
            _ => Vec::new(),
        };
        let packet = node
            .make_growth_consensus_maintenance(
                active.0,
                transactions,
                public(3),
                990 + height * 10,
                4096,
            )
            .unwrap();
        let id = packet.id().unwrap();
        let timestamp = packet.header.ledger.timestamp;
        timestamps.push(timestamp);
        at = at.max(timestamp.checked_sub(skew).unwrap());
        assert_eq!(at + skew, timestamp);
        assert_eq!(node.admit_growth(&packet, at).unwrap(), id);
        assert_eq!(node.active().unwrap(), active);
        assert_eq!(node.activate_observed(id, at).unwrap(), id);
        active = (id, active.1 + 1);
        assert_eq!(node.active().unwrap(), active);
        for raw in &packet.transactions {
            requested.push((hash(b"tx-id", &[raw]), id));
        }
    }

    assert_eq!(requested.len(), 2);
    requested.reverse();
    let stored = rows(&node.db);
    let read = |node: &Node, now: u64| {
        node.check_observed_history(active.0, now).unwrap();
        let bodies = std::sync::Mutex::new(Vec::new());
        let ancestors = std::sync::Mutex::new(Vec::new());
        let batch = node
            .growth_confirmations_with_progress(&requested, now, &|point| {
                match point {
                    GrowthProgress::ConfirmationBody { index } => {
                        bodies.lock().unwrap().push(index)
                    }
                    GrowthProgress::ConfirmationAncestor { index } => {
                        ancestors.lock().unwrap().push(index);
                    }
                    _ => {}
                }
                Ok(())
            })
            .unwrap();
        let bodies = bodies.into_inner().unwrap();
        let ancestors = ancestors.into_inner().unwrap();
        assert_eq!(bodies, [0, 1]);
        assert_eq!(ancestors, [0, 1, 2, 3, 4, 5, 6, 7]);
        assert_eq!(batch.ancestry_checked, 7);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.observations.len(), requested.len());
        for (index, &(tx, block)) in requested.iter().enumerate() {
            let row = &batch.observations[index];
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.observed_tip, hex::encode(active.0));
            assert_eq!(row.active_generation, active.1);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.depth, Some([0_u64, 6][index]));
            assert_eq!(row.confirmed, index == 1);
            assert!(!row.reorged && !row.finalized && !row.execution_authority);
            let scalar = node.confirmation(tx, block, now).unwrap();
            assert_eq!(json!(scalar), json!(row));
        }
        assert_eq!(node.active().unwrap(), active);
        assert_eq!(rows(&node.db), stored);
        json!({"batch": batch, "bodies": bodies, "ancestors": ancestors})
    };

    let before = read(&node, at);
    drop(node);
    let mut node = open();
    assert_eq!(node.active().unwrap(), active);
    assert_eq!(rows(&node.db), stored);
    assert_eq!(node.recover().unwrap(), active.0);
    assert_eq!(rows(&node.db), stored);
    assert_eq!(node.active().unwrap(), active);
    let after = read(&node, at);
    assert_eq!(before, after);
    let later = at.checked_add(1).unwrap();
    let next = read(&node, later);
    let mut projected = next.clone();
    for row in projected["batch"]["observations"].as_array_mut().unwrap() {
        row["observed_now"] = json!(at);
    }
    assert_eq!(projected, before);
    let record = json!({
        "schema": "local-growth-reopen-v1", "skew": skew, "timestamps": timestamps,
        "at": at, "later": later, "tip": hex::encode(active.0), "generation": active.1,
        "before": before, "after": after, "next": next
    });
    println!("PON_GROWTH_REOPEN {record}");
}

#[test]
fn growth_clock_batch_tracks_explicit_and_cold_recovery_across_branches() {
    let cfg = settings();
    let skew = cfg.limit("future_skew_seconds").unwrap();
    let dir = tempfile::tempdir().unwrap();
    let open = || Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap();
    let mut node = open();
    let genesis = cfg.genesis();
    let txs = [
        transfer(&cfg, 0, 1, public(100), 1000),
        transfer(&cfg, 1, 1, public(101), 1000),
    ];
    let mut admissions = Vec::new();
    let mut append = |node: &mut Node, parent: Hash, branch: usize, timestamp: u64| {
        let transactions = if parent == genesis {
            vec![txs[branch].clone()]
        } else {
            Vec::new()
        };
        let miner = public([3, 4][branch]);
        let packet = node
            .make_growth_consensus_maintenance(parent, transactions, miner, timestamp, 4096)
            .unwrap();
        let header = &packet.header.ledger;
        let now = header.timestamp.checked_sub(skew).unwrap();
        let active = node.active().unwrap();
        let id = node.admit_growth(&packet, now).unwrap();
        assert_eq!(id, packet.id().unwrap());
        assert_eq!(node.active().unwrap(), active);
        admissions.push(json!({
            "id": hex::encode(id), "parent": hex::encode(header.parent), "height": header.height,
            "timestamp": header.timestamp, "now": now, "generation": active.1
        }));
        (id, now)
    };

    let a1 = append(&mut node, genesis, 0, 1000);
    let mut a = a1;
    for timestamp in [1010, 1020, 1030, 1040, 1050, 1060] {
        a = append(&mut node, a.0, 0, timestamp);
    }
    assert_eq!(node.activate_observed(a.0, a.1).unwrap(), a.0);
    let b1 = append(&mut node, genesis, 1, 1060);
    assert_eq!(a.1, b1.1);
    let queries = [
        (hash(b"tx-id", &[&txs[0]]), a1.0),
        (hash(b"tx-id", &[&txs[1]]), b1.0),
    ];
    let read = |node: &Node, tip: Hash, generation: u64, now: u64| {
        let (height, events) = match generation {
            1 => (7, (7, 7)),
            2 => (8, (22, 15)),
            3 => (9, (39, 17)),
            _ => unreachable!(),
        };
        let stored = rows(&node.db);
        assert_eq!(node.active().unwrap(), (tip, generation));
        node.check_observed_history(tip, now).unwrap();
        let batch = node.confirmations(&queries, now).unwrap();
        assert_eq!(batch.ancestry_checked, height);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.observations.len(), 2);
        for (index, &(tx, block)) in queries.iter().enumerate() {
            let row = &batch.observations[index];
            let present = index == usize::from(generation == 2);
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.included_height, 1);
            assert_eq!(row.observed_tip, hex::encode(tip));
            assert_eq!(row.observed_height, height);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.depth, present.then_some(height - 1));
            assert_eq!(row.work_delta.is_some(), present);
            assert_eq!(row.confirmed, present);
            assert_eq!(row.reorged, !present);
            assert!(!row.finalized && !row.execution_authority);
        }
        let journal = collected_cold_journal(node).unwrap();
        assert_eq!(journal, events);
        assert_eq!(node.active().unwrap(), (tip, generation));
        assert_eq!(rows(&node.db), stored);
        json!({"batch": batch, "journal": journal})
    };

    let first = read(&node, a.0, 1, a.1);
    let mut b = b1;
    for timestamp in [1070, 1080, 1090, 1100, 1110, 1120, 1130] {
        b = append(&mut node, b.0, 1, timestamp);
    }
    // Bracket both clockless recovery calls with fresh observations at the same input.
    let before_explicit = read(&node, a.0, 1, b.1);
    node.check_observed_history(b.0, b.1).unwrap();
    assert_eq!(node.recover().unwrap(), b.0);
    let after_explicit = read(&node, b.0, 2, b.1);
    for timestamp in [1140, 1150] {
        a = append(&mut node, a.0, 0, timestamp);
    }
    let before_cold = read(&node, b.0, 2, a.1);
    node.check_observed_history(a.0, a.1).unwrap();
    drop(node);
    let node = open();
    let after_cold = read(&node, a.0, 3, a.1);
    let record = json!({
        "schema": "local-growth-clock-switch-v1", "skew": skew, "admissions": admissions,
        "samples": [first, before_explicit, after_explicit, before_cold, after_cold]
    });
    println!("PON_GROWTH_CLOCK_SWITCH {record}");
}

#[test]
fn growth_task_confirmation_after_explicit_and_cold_recovery_agrees() {
    let cfg = settings();
    let skew = cfg.limit("future_skew_seconds").unwrap();
    let now = 1080_u64.checked_sub(skew).unwrap();
    let dir_a = tempfile::tempdir().unwrap();
    let dir_b = tempfile::tempdir().unwrap();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap()
    };
    let mut a = open(&dir_a);
    let mut b = open(&dir_b);
    let mut packets = Vec::new();
    let mut deliver = |a: &mut Node, b: &mut Node, packet: &GrowthPacket| {
        let id = packet.id().unwrap();
        let h = &packet.header.ledger;
        for node in [a, b] {
            let active = node.active().unwrap();
            assert_eq!(node.admit_growth(packet, now).unwrap(), id);
            assert_eq!(node.active().unwrap(), active);
        }
        packets.push(json!({
            "id": hex::encode(id), "parent": hex::encode(h.parent),
            "height": h.height, "timestamp": h.timestamp
        }));
        id
    };
    let make_at = |node: &Node, parent, txs, height: u64| {
        node.make_growth_consensus_maintenance(parent, txs, public(3), 990 + 10 * height, 4096)
            .unwrap()
    };
    let task = hash(
        b"task-instance-v3",
        &[
            &cfg.network(),
            &cfg.parameters(),
            &public(0),
            &1u64.to_le_bytes(),
            &public(1),
            &12_345u64.to_le_bytes(),
            &6u64.to_le_bytes(),
        ],
    );
    let key = format!("task:{}", hex::encode(task));
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(12_345u64.to_le_bytes());
    payload.extend(6u64.to_le_bytes());
    let lock = signed(&cfg, 0, 1, 2, payload);
    let first = make_at(&a, cfg.genesis(), vec![lock], 1);
    let shared = deliver(&mut a, &mut b, &first);
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(shared, now).unwrap(), shared);
        let initial = node.growth_current_working().unwrap();
        assert_eq!(initial.working[&key]["remaining"], 12_345);
        assert_eq!(initial.commitment.escrow_balance, 12_345);
    }
    let initial_provider = a
        .growth_account(shared, public(1))
        .unwrap()
        .unwrap()
        .balance;
    let locked_owner = a
        .growth_account(shared, public(0))
        .unwrap()
        .unwrap()
        .balance;
    let mut receipt = task.to_vec();
    receipt.extend([71u8; 32]);
    let submit = signed(&cfg, 1, 1, 4, receipt.clone());
    let accept = signed(&cfg, 0, 2, 5, receipt);
    let second = make_at(&a, shared, vec![submit, accept], 2);
    let settled = deliver(&mut a, &mut b, &second);
    let queries = [
        (hash(b"tx-id", &[&first.transactions[0]]), shared),
        (hash(b"tx-id", &[&second.transactions[0]]), settled),
        (hash(b"tx-id", &[&second.transactions[1]]), settled),
    ];
    let read = |node: &Node, tip: Hash, height: u64, generation: u64, status_block: Hash| {
        let before = rows(&node.db);
        let paid = height != 9;
        let active = node.growth_current_working().unwrap();
        assert_eq!((active.block, active.generation), (tip, generation));
        assert_eq!(active.height, height);
        // Mandatory cleanup retires zero-remaining rows after the deadline.
        // A historical outcome survives without authorizing a new settlement.
        let historical = node.growth_working(status_block).unwrap();
        let status = &historical[&key]["status"];
        assert_eq!(historical[&key]["remaining"], 0);
        assert_eq!(historical[&key]["deadline"], 6);
        if height == 2 {
            assert_eq!(active.working[&key], historical[&key]);
        } else {
            assert!(!active.working.contains_key(&key));
        }
        assert_eq!(status, if paid { "settled" } else { "expired" });
        assert_eq!(active.commitment.escrow_balance, 0);
        let provider = node.growth_account(tip, public(1)).unwrap().unwrap();
        let owner = node.growth_account(tip, public(0)).unwrap().unwrap();
        if paid {
            assert!(provider.balance > initial_provider);
        } else {
            assert_eq!(provider.balance, initial_provider);
            assert!(owner.balance > locked_owner);
        }
        let nonces = node.next_nonces(&[public(0), public(1)]).unwrap();
        assert_eq!(nonces, if paid { vec![3, 2] } else { vec![2, 1] });
        node.check_observed_history(tip, now).unwrap();
        let batch = node.confirmations(&queries, now).unwrap();
        assert_eq!(batch.ancestry_checked, height);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.observations.len(), 3);
        for (i, row) in batch.observations.iter().enumerate() {
            let present = i == 0 || paid;
            assert_eq!(row.transaction, hex::encode(queries[i].0));
            assert_eq!(row.included_block, hex::encode(queries[i].1));
            assert_eq!(row.observed_tip, hex::encode(tip));
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.reorged, !present);
            assert_eq!(row.confirmed, present && height >= 8);
            assert!(!row.finalized && !row.execution_authority);
        }
        let exact = node.growth_exact_packet_observation(&second).unwrap();
        assert_eq!(exact["stored_exact"], true);
        assert_eq!(exact["active_chain_member"], paid);
        assert_eq!(exact["generation"], generation);
        assert_eq!(exact["active_depth"], json!(batch.observations[2].depth));
        assert_eq!(
            exact["active_work_depth_hex"],
            json!(batch.observations[2].work_delta)
        );
        if height == 2 {
            assert_eq!(exact["accepted_task"]["task_id"], hex::encode(task));
            assert_eq!(
                exact["accepted_task"]["accept_tx_id"],
                batch.observations[2].transaction
            );
        }
        if height > 6 {
            assert!(exact["accepted_task"].is_null());
        }
        for flag in [
            "confirmation_authority",
            "finality_authority",
            "execution_authority",
            "production_activation",
        ] {
            assert_eq!(exact[flag], false);
        }
        assert_eq!(node.active().unwrap(), (tip, generation));
        assert_eq!(rows(&node.db), before);
        json!({
            "batch": batch, "historical_status": status, "status_block": hex::encode(status_block),
            "current_task": active.working.get(&key), "escrow": active.commitment.escrow_balance,
            "owner_balance": owner.balance, "provider_balance": provider.balance, "next_nonces": nonces, "exact": exact
        })
    };
    let both = |a: &Node, b: &Node, tip, height, generation, status_block| {
        let left = read(a, tip, height, generation, status_block);
        let right = read(b, tip, height, generation, status_block);
        assert_eq!(left, right);
        [left, right]
    };
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(settled, now).unwrap(), settled);
    }
    let pending = both(&a, &b, settled, 2, 2, settled);
    let mut tip = settled;
    for height in 3..=8 {
        let packet = make_at(&a, tip, vec![], height);
        tip = deliver(&mut a, &mut b, &packet);
    }
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(tip, now).unwrap(), tip);
    }
    let confirmed = both(&a, &b, tip, 8, 3, settled);
    let mut expiry = shared;
    let mut refund = None;
    for height in 2..=9 {
        let packet = make_at(&a, expiry, vec![], height);
        expiry = deliver(&mut a, &mut b, &packet);
        if height == 6 {
            refund = Some(expiry);
        }
    }
    assert_eq!(both(&a, &b, tip, 8, 3, settled), confirmed);
    a.check_observed_history(expiry, now).unwrap();
    b.check_observed_history(expiry, now).unwrap();
    assert_eq!(a.recover().unwrap(), expiry);
    drop(b);
    let b = open(&dir_b);
    let expired = both(&a, &b, expiry, 9, 4, refund.unwrap());
    let record = json!({
        "schema": "growth-task-recovery-v1", "skew": skew, "now": now, "packets": packets,
        "task": hex::encode(task), "initial_provider": initial_provider,
        "locked_owner": locked_owner, "samples": [pending, confirmed, expired]
    });
    println!("PON_GROWTH_TASK_RECOVERY {record}");
}

#[test]
fn growth_task_supply_history_survives_explicit_and_cold_recovery() {
    let cfg = settings();
    let skew = cfg.limit("future_skew_seconds").unwrap();
    let now = 1080_u64.checked_sub(skew).unwrap();
    let dir_a = tempfile::tempdir().unwrap();
    let dir_b = tempfile::tempdir().unwrap();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap()
    };
    let mut a = open(&dir_a);
    let mut b = open(&dir_b);
    let mut blocks = Vec::new();
    let mut deliver = |a: &mut Node, b: &mut Node, packet: &GrowthPacket| {
        let id = packet.id().unwrap();
        for node in [a, b] {
            let active = node.active().unwrap();
            assert_eq!(node.admit_growth(packet, now).unwrap(), id);
            assert_eq!(node.active().unwrap(), active);
        }
        blocks.push(id);
        id
    };
    let make_at = |node: &Node, parent, txs, height: u64| {
        node.make_growth_consensus_maintenance(parent, txs, public(3), 990 + 10 * height, 4096)
            .unwrap()
    };
    let task = hash(
        b"task-instance-v3",
        &[
            &cfg.network(),
            &cfg.parameters(),
            &public(0),
            &1u64.to_le_bytes(),
            &public(1),
            &12_345u64.to_le_bytes(),
            &6u64.to_le_bytes(),
        ],
    );
    let key = format!("task:{}", hex::encode(task));
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(12_345u64.to_le_bytes());
    payload.extend(6u64.to_le_bytes());
    let lock = signed(&cfg, 0, 1, 2, payload);
    let first = make_at(&a, cfg.genesis(), vec![lock], 1);
    let shared = deliver(&mut a, &mut b, &first);
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(shared, now).unwrap(), shared);
        let initial = node.growth_current_working().unwrap();
        assert_eq!(initial.working[&key]["remaining"], 12_345);
        assert_eq!(initial.commitment.escrow_balance, 12_345);
    }
    let mut receipt = task.to_vec();
    receipt.extend([71u8; 32]);
    let submit = signed(&cfg, 1, 1, 4, receipt.clone());
    let accept = signed(&cfg, 0, 2, 5, receipt);
    let second = make_at(&a, shared, vec![submit, accept], 2);
    let settled = deliver(&mut a, &mut b, &second);
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(settled, now).unwrap(), settled);
    }
    let mut tip = settled;
    for height in 3..=8 {
        let packet = make_at(&a, tip, vec![], height);
        tip = deliver(&mut a, &mut b, &packet);
    }
    for node in [&mut a, &mut b] {
        assert_eq!(node.activate_observed(tip, now).unwrap(), tip);
    }
    let mut expiry = shared;
    for height in 2..=9 {
        let packet = make_at(&a, expiry, vec![], height);
        expiry = deliver(&mut a, &mut b, &packet);
    }
    assert_eq!(blocks.len(), 16);
    // Inspect both retained branches by immutable block id. No concurrent writers.
    let read = |node: &Node, expected: Hash, generation: u64| {
        let before = rows(&node.db);
        assert_eq!(node.active().unwrap(), (expected, generation));
        let mut history = Vec::new();
        for &block in &blocks {
            let observation = node.growth_observe(block).unwrap();
            assert_eq!(observation.block, block);
            let c = observation.commitment;
            let working = node.growth_working(block).unwrap();
            let balances = [0_u64, 1, 2, 3].map(|i| {
                node.growth_account(block, public(i))
                    .unwrap()
                    .unwrap()
                    .balance
            });
            assert_eq!(c.permanent_account_count, 4);
            assert_eq!(observation.permanent_accounts, 4);
            assert_eq!(balances.iter().sum::<u64>(), c.permanent_account_balance);
            let mut rewards = Vec::new();
            let mut held = 0_u64;
            for (name, value) in &working {
                if name.starts_with("reward:") {
                    assert_eq!(value["owner"], hex::encode(public(3)));
                    rewards.push((
                        value["maturity"].as_u64().unwrap(),
                        value["amount"].as_u64().unwrap(),
                    ));
                } else if name.starts_with("task:")
                    || name.starts_with("quota:")
                    || name.starts_with("release:")
                {
                    assert_eq!(name, &key);
                    held = held
                        .checked_add(value["remaining"].as_u64().unwrap())
                        .unwrap();
                }
            }
            rewards.sort_unstable();
            assert_eq!(held, c.escrow_balance);
            assert_eq!(rewards.iter().map(|r| r.1).sum::<u64>(), c.reward_balance);
            assert_eq!(working["meta:issued"], c.issued);
            assert_eq!(
                c.permanent_account_balance
                    .checked_add(c.escrow_balance)
                    .and_then(|v| v.checked_add(c.reward_balance)),
                Some(c.issued)
            );
            let task_row = working.get(&key).map(|v| {
                json!({"status": v["status"], "remaining": v["remaining"], "deadline": v["deadline"]})
            });
            history.push(json!({
                "block":hex::encode(block), "balances":balances, "task":task_row,
                "rewards":rewards, "working_issued":working["meta:issued"],
                "account_count":c.permanent_account_count, "account_sum":c.permanent_account_balance,
                "escrow":c.escrow_balance, "pending":c.reward_balance, "issued":c.issued
            }));
        }
        assert_eq!(node.active().unwrap(), (expected, generation));
        assert_eq!(rows(&node.db), before);
        history
    };
    let history = read(&a, tip, 3);
    assert_eq!(read(&b, tip, 3), history);
    assert_eq!(a.recover().unwrap(), expiry);
    drop(b);
    let b = open(&dir_b);
    assert_eq!(read(&a, expiry, 4), history);
    assert_eq!(read(&b, expiry, 4), history);
    let record = json!({
        "schema":"growth-task-supply-history-v1", "now":now, "task":hex::encode(task),
        "before":hex::encode(tip), "after":hex::encode(expiry), "history":history
    });
    println!("PON_GROWTH_SUPPLY_HISTORY {record}");
}

fn growth_receiver_fixture_packet(
    sender: &Node,
    tip: Hash,
    height: u64,
    transfer: &[u8],
) -> (u64, GrowthPacket) {
    // Use the existing 37-block fixture's schedule, then carry the same
    // spacing through another boundary while the transfer remains live.
    let now = if height <= 15 {
        1 + height
    } else if height <= 31 {
        161 + (height - 16) * 40
    } else {
        761 + (height - 31) * 10
    };
    let txs = if height == 31 {
        vec![transfer.to_vec()]
    } else {
        vec![]
    };
    let packet = sender
        .make_growth_consensus_maintenance(tip, txs, public(3), now, 4096)
        .unwrap();
    (now, packet)
}

#[test]
fn growth_receiver_observes_confirmation_across_retarget_and_reopen() {
    use std::time::{Instant, SystemTime, UNIX_EPOCH};

    let cfg = settings();
    let sender_dir = tempfile::tempdir().unwrap();
    let receiver_dir = tempfile::tempdir().unwrap();
    let mut sender =
        Node::open_with_permanent_account_growth_v2(sender_dir.path(), cfg.clone()).unwrap();
    let open =
        || Node::open_with_permanent_account_growth_v2(receiver_dir.path(), cfg.clone()).unwrap();
    let mut receiver = open();
    let transfer = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transfer]);
    let mut tip = cfg.genesis();
    let mut included = tip;
    let mut observed = Vec::new();
    let mut first_confirmation = None;
    let origin = Instant::now();
    // Bracket each local wall reading with two monotonic samples. Protocol
    // seconds below are fixture inputs and cannot calibrate a system clock.
    let stamp = || {
        let lo = origin.elapsed().as_nanos();
        let wall = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        let hi = origin.elapsed().as_nanos();
        [
            u64::try_from(lo).unwrap(),
            u64::try_from(wall.as_nanos()).unwrap(),
            u64::try_from(hi).unwrap(),
        ]
    };
    for height in 1..=55_u64 {
        let (now, packet) = growth_receiver_fixture_packet(&sender, tip, height, &transfer);
        let id = sender.admit_growth(&packet, now).unwrap();
        let header = &packet.header.ledger;
        assert_eq!(header.height, height);
        assert_eq!(header.parent, tip);
        assert_eq!(header.timestamp, now);
        assert_eq!(receiver.growth_expected_target(tip).unwrap(), header.target);
        let bytes = packet.encode().unwrap();
        // Local byte handoff. The receiver has a different persistent store.
        let ready = stamp();
        let received = GrowthPacket::decode(&bytes).unwrap();
        let decoded = stamp();
        let admitted = receiver.admit_growth(&received, now).unwrap();
        let stored = stamp();
        assert_eq!(admitted, id);
        assert_eq!(receiver.active().unwrap(), (tip, height - 1));
        assert_eq!(receiver.growth_packet(id).unwrap().encode().unwrap(), bytes);
        let before_activation = stamp();
        assert_eq!(receiver.activate_observed(id, now).unwrap(), id);
        let active = stamp();
        assert_eq!(receiver.active().unwrap(), (id, height));
        assert_eq!(
            sender.record(id).unwrap().work.bytes(),
            receiver.record(id).unwrap().work.bytes()
        );
        if height == 31 {
            included = id;
        }
        let query = |node: &Node| {
            if height < 31 {
                return serde_json::Value::Null;
            }
            let value = node.confirmation(member, included, now).unwrap();
            assert_eq!(value.depth, Some(height - 31));
            assert!(!value.reorged && !value.finalized && !value.execution_authority);
            let delta = node
                .record(id)
                .unwrap()
                .work
                .checked_sub(node.record(included).unwrap().work)
                .unwrap();
            assert_eq!(value.work_delta, Some(hex::encode(delta.bytes())));
            serde_json::to_value(value).unwrap()
        };
        let view = query(&receiver);
        if height == 37 {
            assert_eq!(view["confirmed"], false);
        }
        if view["confirmed"] == true {
            first_confirmation.get_or_insert(height);
        }
        let recovery = if matches!(height, 15 | 16 | 31 | 32 | 37 | 48 | 55) {
            receiver.check_observed_history(id, now).unwrap();
            let start = stamp();
            drop(receiver);
            receiver = open();
            let reopened = stamp();
            assert_eq!(receiver.active().unwrap(), (id, height));
            receiver.check_observed_history(id, now).unwrap();
            assert_eq!(query(&receiver), view);
            Some([start, reopened, stamp()])
        } else {
            None
        };
        observed.push(json!({
            "height": height, "now": now, "tip": hex::encode(id), "parent": hex::encode(tip),
            "bytes": bytes.len(), "target": hex::encode(header.target),
            "work": hex::encode(receiver.record(id).unwrap().work.bytes()),
            "marks": [ready, decoded, stored, before_activation, active],
            "reopen": recovery, "view": view,
        }));
        tip = id;
    }
    let first = first_confirmation.unwrap();
    assert!(first > 37);
    let data = json!({
        "schema": "growth-local-receiver-clock-v1", "first": first,
        "transaction": hex::encode(member), "observed": observed,
    });
    println!("PON_LOCAL_RECEIVER_CLOCK {data}");
}

fn growth_reward_history_row(node: &Node, block: Hash) -> serde_json::Value {
    let header = node.growth_packet(block).unwrap().header.ledger;
    assert_eq!(header.miner, public(3));
    let c = node.growth_observe(block).unwrap().commitment;
    let state = node.growth_working(block).unwrap();
    let balance = node
        .growth_account(block, header.miner)
        .unwrap()
        .unwrap()
        .balance;
    let mut rewards = Vec::new();
    for (key, value) in &state {
        if key.starts_with("reward:") {
            assert_eq!(value["owner"], hex::encode(header.miner));
            rewards.push((
                value["maturity"].as_u64().unwrap(),
                value["amount"].as_u64().unwrap(),
            ));
        }
    }
    rewards.sort_unstable();
    assert_eq!(rewards.iter().map(|r| r.1).sum::<u64>(), c.reward_balance);
    assert_eq!(state["meta:issued"], c.issued);
    assert_eq!(c.escrow_balance, 0);
    assert_eq!(
        c.permanent_account_balance.checked_add(c.reward_balance),
        Some(c.issued)
    );
    json!({
        "block":hex::encode(block), "height":header.height, "miner":hex::encode(header.miner),
        "balance":balance, "queued":rewards, "pending":c.reward_balance,
        "accounts":c.permanent_account_balance, "issued":c.issued, "escrow":c.escrow_balance
    })
}

#[test]
fn growth_transfer_reward_matures_before_local_confirmation_after_reopen() {
    let cfg = settings();
    let sender_dir = tempfile::tempdir().unwrap();
    let receiver_dir = tempfile::tempdir().unwrap();
    let mut sender =
        Node::open_with_permanent_account_growth_v2(sender_dir.path(), cfg.clone()).unwrap();
    let open =
        || Node::open_with_permanent_account_growth_v2(receiver_dir.path(), cfg.clone()).unwrap();
    let mut receiver = open();
    let transfer = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transfer]);
    let fee = cfg.app.fees[1] + transfer.len() as u64 * cfg.limit("byte_fee_units").unwrap();
    let initial = cfg.limit("genesis_funding_units_per_account").unwrap();
    let subsidy = cfg.limit("block_subsidy_units").unwrap();
    let delay = cfg.limit("reward_maturity_blocks").unwrap();
    assert_eq!(delay, 20);
    let mut tip = cfg.genesis();
    let mut included = tip;
    let mut checkpoints = Vec::new();
    let mut blocks = Vec::new();
    for height in 1..=55_u64 {
        let (now, packet) = growth_receiver_fixture_packet(&sender, tip, height, &transfer);
        tip = sender.admit_growth(&packet, now).unwrap();
        let received = GrowthPacket::decode(&packet.encode().unwrap()).unwrap();
        assert_eq!(receiver.admit_growth(&received, now).unwrap(), tip);
        assert_eq!(receiver.activate_observed(tip, now).unwrap(), tip);
        blocks.push(tip);
        if height == 31 {
            included = tip;
        }
        if matches!(height, 20 | 21 | 31 | 50 | 51 | 52 | 55) {
            let read = |node: &Node| {
                assert_eq!(node.active().unwrap(), (tip, height));
                node.check_observed_history(tip, now).unwrap();
                let ledger = growth_reward_history_row(node, tip);
                let paid = height.saturating_sub(delay);
                let paid_fee = if paid >= 31 { fee } else { 0 };
                assert_eq!(ledger["balance"], initial + paid * subsidy + paid_fee);
                let view = if height >= 31 {
                    let value = node.confirmation(member, included, now).unwrap();
                    assert_eq!(value.confirmed, height >= 52);
                    assert!(!value.reorged && !value.finalized && !value.execution_authority);
                    serde_json::to_value(value).unwrap()
                } else {
                    serde_json::Value::Null
                };
                json!({"ledger":ledger, "view":view})
            };
            let before = read(&receiver);
            drop(receiver);
            receiver = open();
            let after = read(&receiver);
            assert_eq!(before, after);
            checkpoints.push(json!({"height":height, "before":before, "after":after}));
        }
    }
    let history: Vec<_> = blocks
        .into_iter()
        .map(|id| growth_reward_history_row(&receiver, id))
        .collect();
    let data = json!({
        "schema":"growth-local-reward-replay-v1", "transaction":hex::encode(member),
        "encoded_bytes":transfer.len(), "checkpoints":checkpoints, "history":history
    });
    println!("PON_GROWTH_REWARD_REPLAY {data}");
}

fn growth_rejoin_receive(
    node: &mut Node,
    frame: &(u64, Hash, Vec<u8>),
    now: u64,
) -> serde_json::Value {
    growth_rejoin_receive_at(node, frame, now, std::time::Instant::now(), || {})
}

fn growth_rejoin_receive_at(
    node: &mut Node,
    frame: &(u64, Hash, Vec<u8>),
    now: u64,
    start: std::time::Instant,
    mut before_call: impl FnMut(),
) -> serde_json::Value {
    let packet = GrowthPacket::decode(&frame.2).unwrap();
    let decoded = start.elapsed().as_nanos();
    let header = &packet.header.ledger;
    assert_eq!(header.timestamp, frame.0);
    assert_eq!(node.active().unwrap(), (header.parent, header.height - 1));
    before_call();
    let id = node.admit_growth(&packet, now).unwrap();
    let stored = start.elapsed().as_nanos();
    assert_eq!(id, frame.1);
    assert_eq!(node.active().unwrap(), (header.parent, header.height - 1));
    assert_eq!(node.growth_packet(id).unwrap().encode().unwrap(), frame.2);
    let checked = start.elapsed().as_nanos();
    before_call();
    assert_eq!(node.activate_observed(id, now).unwrap(), id);
    let activated = start.elapsed().as_nanos();
    assert_eq!(node.active().unwrap(), (id, header.height));
    json!([
        header.height,
        now,
        frame.2.len(),
        decoded,
        stored,
        checked,
        activated
    ])
}

#[test]
fn growth_rejoin_and_fresh_receiver_replay_retained_prefix_then_follow() {
    let cfg = settings();
    let source_dir = tempfile::tempdir().unwrap();
    let returning_dir = tempfile::tempdir().unwrap();
    let fresh_dir = tempfile::tempdir().unwrap();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap()
    };
    let mut source = open(&source_dir);
    let mut returning = open(&returning_dir);
    let transfer = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transfer]);
    let publish = |node: &mut Node, height: u64| {
        let (tip, generation) = node.active().unwrap();
        assert_eq!(generation + 1, height);
        let (now, packet) = growth_receiver_fixture_packet(node, tip, height, &transfer);
        let id = node.admit_growth(&packet, now).unwrap();
        assert_eq!(node.activate_observed(id, now).unwrap(), id);
        (now, id, packet.encode().unwrap())
    };
    let mut frames = Vec::new();
    let mut resumed = Vec::new();
    let mut late = Vec::new();
    for height in 1..=37 {
        let frame = publish(&mut source, height);
        resumed.push(growth_rejoin_receive(&mut returning, &frame, frame.0));
        frames.push(frame);
    }
    let included = frames[30].1;
    let snapshot = |node: &Node, now: u64| {
        let active = node.growth_current_working().unwrap();
        let tip = active.block;
        assert_eq!(node.active().unwrap(), (tip, active.generation));
        assert_eq!(active.generation, active.height);
        node.check_observed_history(tip, now).unwrap();
        let batch = node.confirmations(&[(member, included)], now).unwrap();
        assert_eq!(batch.ancestry_checked, active.height);
        assert_eq!(batch.distinct_bodies_checked, 1);
        assert_eq!(batch.observations.len(), 1);
        assert_eq!(batch.observations[0].confirmed, active.height >= 52);
        assert_eq!(active.working, node.growth_working(tip).unwrap());
        assert_eq!(
            active.commitment,
            node.growth_observe(tip).unwrap().commitment
        );
        json!({
            "tip":hex::encode(tip), "generation":active.generation, "height":active.height,
            "commitment":hex::encode(active.commitment.id), "accounts":active.commitment.permanent_account_balance,
            "pending":active.commitment.reward_balance, "issued":active.commitment.issued, "batch":batch
        })
    };
    let left = snapshot(&returning, frames[36].0);
    assert_eq!(left, snapshot(&source, frames[36].0));
    drop(returning);
    for height in 38..=52 {
        frames.push(publish(&mut source, height));
    }
    let joined_now = frames[51].0;
    let join_tip = source.active().unwrap();
    assert_eq!(join_tip, (frames[51].1, 52));
    let start = std::time::Instant::now();
    let mut returning = open(&returning_dir);
    let resume_ns = start.elapsed().as_nanos();
    let restored = snapshot(&returning, frames[36].0);
    assert_eq!(restored, left);
    let start = std::time::Instant::now();
    let mut fresh = open(&fresh_dir);
    let fresh_ns = start.elapsed().as_nanos();
    let newcomer = fresh.active().unwrap();
    assert_eq!(newcomer, (cfg.genesis(), 0));
    let mut checkpoints = Vec::new();
    for (index, frame) in frames.iter().enumerate() {
        let height = index + 1;
        if height > 37 {
            resumed.push(growth_rejoin_receive(&mut returning, frame, joined_now));
        }
        late.push(growth_rejoin_receive(&mut fresh, frame, joined_now));
        if matches!(height, 37 | 50 | 51 | 52) {
            let a = snapshot(&returning, joined_now);
            let b = snapshot(&fresh, joined_now);
            assert_eq!(a, b);
            if height == 52 {
                assert_eq!(a, snapshot(&source, joined_now));
            }
            checkpoints.push([a, b]);
        }
    }
    assert_eq!(source.active().unwrap(), join_tip);
    for height in 53..=55 {
        let frame = publish(&mut source, height);
        resumed.push(growth_rejoin_receive(&mut returning, &frame, frame.0));
        late.push(growth_rejoin_receive(&mut fresh, &frame, frame.0));
        frames.push(frame);
    }
    let now = frames[54].0;
    let final_state = snapshot(&source, now);
    let a = snapshot(&returning, now);
    let b = snapshot(&fresh, now);
    assert_eq!(a, final_state);
    assert_eq!(b, final_state);
    checkpoints.push([a, b]);
    let mut history = Vec::new();
    let mut parent = cfg.genesis();
    for (_, id, _) in &frames {
        let row = growth_reward_history_row(&source, *id);
        let observed = source.growth_observe(*id).unwrap();
        for node in [&returning, &fresh] {
            assert_eq!(node.record(*id).unwrap().parent, Some(parent));
            assert_eq!(
                node.growth_observe(*id).unwrap().commitment,
                observed.commitment
            );
            assert_eq!(growth_reward_history_row(node, *id), row);
        }
        history.push(row);
        parent = *id;
    }
    let data = json!({
        "schema":"growth-local-rejoin-v1", "transaction":hex::encode(member),
        "left":left, "restored":restored, "fresh_genesis":hex::encode(newcomer.0),
        "source_at_join":hex::encode(join_tip.0), "join_now":joined_now,
        "open_ns":[resume_ns,fresh_ns], "returning":resumed, "fresh":late,
        "checkpoints":checkpoints, "final":final_state, "history":history
    });
    println!("PON_GROWTH_REJOIN {data}");
}

#[test]
fn growth_rejoin_releases_each_shared_packet_at_the_held_byte_boundary() {
    let (data, _) = growth_limited_service_capture(GrowthServiceOrder::PrefixFirst);
    println!("PON_GROWTH_LIMITED_QUEUE {data}");
}

#[test]
fn growth_rejoin_records_local_service_windows_for_both_receivers() {
    let (queue, timing) = growth_limited_service_capture(GrowthServiceOrder::PrefixFirst);
    let record = json!({"schema":"growth-local-service-v1","queue":queue,"timing":timing});
    println!("PON_GROWTH_LOCAL_SERVICE {record}");
}

#[test]
fn growth_rejoin_alternates_after_initial_publications() {
    let (prefix, old_time) = growth_limited_service_capture(GrowthServiceOrder::PrefixFirst);
    let (turns, new_time) = growth_limited_service_capture(GrowthServiceOrder::Alternate);
    growth_compare_receiver_inputs(&prefix, &turns, &old_time, &new_time);
    let data = json!({
        "schema":"growth-local-turns-v1",
        "prefix":{"queue":prefix,"timing":old_time},
        "alternate":{"queue":turns,"timing":new_time}
    });
    println!("PON_GROWTH_LOCAL_TURNS {data}");
}

#[test]
fn growth_rejoin_spaces_returning_reads_between_fresh_deliveries() {
    let (turns, old_time) = growth_limited_service_capture(GrowthServiceOrder::Alternate);
    let (spaced, new_time) = growth_limited_service_capture(GrowthServiceOrder::Spaced);
    growth_compare_receiver_inputs(&turns, &spaced, &old_time, &new_time);
    let data = json!({
        "schema":"growth-spaced-service-v1",
        "alternate":{"queue":turns,"timing":old_time},
        "spaced":{"queue":spaced,"timing":new_time}
    });
    println!("PON_GROWTH_SPACED_SERVICE {data}");
}

fn growth_compare_receiver_inputs(
    prefix: &serde_json::Value,
    turns: &serde_json::Value,
    old_time: &serde_json::Value,
    new_time: &serde_json::Value,
) {
    for key in ["schema", "limit", "packets", "releases", "views"] {
        assert_eq!(prefix[key], turns[key]);
    }
    assert_ne!(prefix["cuts"], turns["cuts"]);
    let deliveries = |timing: &serde_json::Value, who: &str| {
        timing["received"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|row| row[0] == who)
            .map(|row| [row[1].clone(), row[2].clone(), row[3].clone()])
            .collect::<Vec<_>>()
    };
    for receiver in ["A", "B"] {
        let old = deliveries(old_time, receiver);
        assert_eq!(old.len(), 55);
        assert_eq!(old, deliveries(new_time, receiver));
    }
}

enum GrowthServiceOrder {
    PrefixFirst,
    Alternate,
    Spaced,
}

fn growth_limited_service_capture(
    order: GrowthServiceOrder,
) -> (serde_json::Value, serde_json::Value) {
    use std::collections::VecDeque;
    use std::rc::Rc;
    type Queue = VecDeque<Rc<(u64, Hash, Vec<u8>)>>;
    // The cap covers stored encoded payloads only. Database history, temporary
    // encodings, node working state and container overhead are separate.
    const LIMIT: usize = 2_588_621;
    let cfg = settings();
    let source_dir = tempfile::tempdir().unwrap();
    let returning_dir = tempfile::tempdir().unwrap();
    let fresh_dir = tempfile::tempdir().unwrap();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap()
    };
    let mut source = open(&source_dir);
    let mut returning = open(&returning_dir);
    let transfer = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transfer]);
    let held = |q: &Queue| {
        let bytes = q.iter().map(|v| v.2.len()).sum::<usize>();
        let capacity = q.iter().map(|v| v.2.capacity()).sum::<usize>();
        assert_eq!(bytes, capacity);
        assert!(capacity <= LIMIT);
        [q.len(), bytes, capacity]
    };
    // One process-local epoch. These are observations, not deadlines or model time.
    let origin = std::time::Instant::now();
    let stamp = || u64::try_from(origin.elapsed().as_nanos()).unwrap();
    let mut published = Vec::new();
    let mut received = Vec::new();
    let mut snapshots = Vec::new();
    let mut dropped = Vec::new();
    let mut receive = |who: &str, node: &mut Node, frame: &(u64, Hash, Vec<u8>), now: u64| {
        let begin = stamp();
        let mut edges = [0; 2];
        let mut calls = edges.iter_mut();
        let event = growth_rejoin_receive_at(node, frame, now, origin, || {
            *calls.next().unwrap() = stamp();
        });
        let end = stamp();
        assert!(calls.next().is_none());
        let times = [
            begin,
            event[3].as_u64().unwrap(),
            edges[0],
            event[4].as_u64().unwrap(),
            event[5].as_u64().unwrap(),
            edges[1],
            event[6].as_u64().unwrap(),
            end,
        ];
        assert!(times.windows(2).all(|p| p[0] <= p[1]));
        received.push(json!([who, event[0], event[1], event[2], times]));
        event
    };
    let mut publish = |node: &mut Node, q: &mut Queue, height: u64| {
        let begin = stamp();
        let (tip, generation) = node.active().unwrap();
        assert_eq!(generation + 1, height);
        let (now, packet) = growth_receiver_fixture_packet(node, tip, height, &transfer);
        let wire = packet.encode().unwrap().into_boxed_slice().into_vec();
        let size = wire.len();
        let capacity = wire.capacity();
        assert!(held(q)[2].checked_add(capacity).unwrap() <= LIMIT);
        let ready = stamp();
        let id = node.admit_growth(&packet, now).unwrap();
        let admitted = stamp();
        assert_eq!(node.activate_observed(id, now).unwrap(), id);
        let before_push = stamp();
        q.push_back(Rc::new((now, id, wire)));
        let after_push = stamp();
        published.push([begin, ready, admitted, before_push, after_push]);
        (id, size, capacity, held(q))
    };
    let mut queue = Queue::new();
    let mut inputs = Vec::new();
    for height in 1..=37 {
        inputs.push(publish(&mut source, &mut queue, height));
        let frame = queue.back().unwrap();
        let event = receive("A", &mut returning, frame, frame.0);
        assert_eq!(event[0], height);
    }
    let left = returning.active().unwrap();
    assert_eq!(left, (inputs[36].0, 37));
    drop(returning);
    for height in 38..=52 {
        inputs.push(publish(&mut source, &mut queue, height));
    }
    let before_return = stamp();
    let mut returning = open(&returning_dir);
    assert_eq!(returning.active().unwrap(), left);
    let after_return = stamp();
    let mut fresh = open(&fresh_dir);
    assert_eq!(fresh.active().unwrap(), (cfg.genesis(), 0));
    let after_fresh = stamp();
    let mut cut = |op: &str, q: &Queue, owner: &Node, a: &Node, b: &Node| {
        let begin = stamp();
        let s = owner.active().unwrap().1;
        let x = a.active().unwrap().1;
        let y = b.active().unwrap().1;
        assert_eq!(q.len() as u64, s - x.min(y));
        // The two outstanding suffixes can overlap in the same queue.
        let waiting = |h: u64| {
            let n = usize::try_from(s - h).unwrap();
            assert!(n <= q.len());
            q.iter().rev().take(n).map(|v| v.2.len()).sum::<usize>()
        };
        let a_bytes = waiting(x);
        let b_bytes = waiting(y);
        let size = held(q);
        assert_eq!(a_bytes.max(b_bytes), size[1]);
        snapshots.push((begin, stamp(), a_bytes, b_bytes));
        json!([op, s, x, y, size])
    };
    assert_eq!(held(&queue)[1], LIMIT);
    let mut cuts = vec![cut("-", &queue, &source, &returning, &fresh)];
    let mut releases = Vec::new();
    let mut next_a = left.1 + 1;
    for height in 1..=55_u64 {
        let now = queue.back().unwrap().0;
        let front = queue.front().unwrap();
        // Keep all three initial publications and every receiver's explicit
        // observation inputs identical. After that, A may read ahead in the
        // retained queue, but B still determines when the front can be dropped.
        let take_a = match order {
            GrowthServiceOrder::PrefixFirst => next_a == height,
            GrowthServiceOrder::Alternate => height > 3 && next_a <= 55,
            GrowthServiceOrder::Spaced => {
                // Fixed B completion heights for this 55-packet fixture only.
                // Scheduling never changes the supplied clock or the queue cap.
                const AFTER_B: [u64; 18] = [
                    4, 13, 19, 24, 30, 35, 40, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54,
                ];
                AFTER_B.contains(&(height - 1))
            }
        };
        if take_a {
            let index = usize::try_from(next_a.checked_sub(height).unwrap()).unwrap();
            let frame = queue.get(index).unwrap();
            let event = receive("A", &mut returning, frame, now);
            assert_eq!(event[0], next_a);
            next_a += 1;
            cuts.push(cut("A", &queue, &source, &returning, &fresh));
        }
        let event = receive("B", &mut fresh, front, now);
        assert_eq!(event[0], height);
        assert!(returning.active().unwrap().1 >= height);
        assert_eq!(fresh.active().unwrap(), (front.1, height));
        let id = front.1;
        let witness = Rc::downgrade(front);
        let initial = witness.strong_count();
        let before = held(&queue);
        assert_eq!(initial, 1);
        let before_drop = stamp();
        drop(queue.pop_front().unwrap());
        dropped.push([before_drop, stamp()]);
        let after = held(&queue);
        let remaining = witness.strong_count();
        let gone = witness.upgrade().is_none();
        assert!(gone);
        assert_eq!(remaining, 0);
        releases.push(json!([
            height,
            hex::encode(id),
            now,
            before,
            after,
            initial,
            remaining,
            gone
        ]));
        cuts.push(cut("B", &queue, &source, &returning, &fresh));
        if height <= 3 {
            inputs.push(publish(&mut source, &mut queue, 52 + height));
            assert_eq!(held(&queue)[1], LIMIT);
            cuts.push(cut("S", &queue, &source, &returning, &fresh));
        }
    }
    assert_eq!(next_a, 56);
    assert!(queue.is_empty());
    let included = inputs[30].0;
    let tip = inputs[54].0;
    let now = source.growth_packet(tip).unwrap().header.ledger.timestamp;
    let query = |node: &Node| {
        assert_eq!(node.active().unwrap(), (tip, 55));
        node.check_observed_history(tip, now).unwrap();
        let view = node.confirmation(member, included, now).unwrap();
        assert!(view.confirmed && !view.finalized && !view.execution_authority);
        serde_json::to_value(view).unwrap()
    };
    let before_queries = stamp();
    let views = [query(&source), query(&returning), query(&fresh)];
    let after_queries = stamp();
    assert_eq!(views[0], views[1]);
    assert_eq!(views[0], views[2]);
    let mut packets = Vec::new();
    for (id, size, capacity, occupancy) in inputs {
        let row = growth_reward_history_row(&source, id);
        assert_eq!(growth_reward_history_row(&returning, id), row);
        assert_eq!(growth_reward_history_row(&fresh, id), row);
        packets.push(json!([hex::encode(id), size, capacity, occupancy]));
    }
    let data = json!({
        "schema":"growth-limited-queue-v1", "limit":LIMIT, "packets":packets,
        "cuts":cuts, "releases":releases, "views":views
    });
    assert_eq!(published.len(), 55);
    assert_eq!(received.len(), 110);
    assert_eq!(dropped.len(), 55);
    assert_eq!(snapshots.len(), 77);
    let timing = json!({
        "published":published, "received":received, "cuts":snapshots, "dropped":dropped,
        "opening":[before_return,after_return,after_fresh],
        "queries":[before_queries,after_queries]
    });
    (data, timing)
}

// The following hand-off files belong to this test only. The three PGH2
// databases, not the files, determine the active heads and remaining work.
fn growth_restart_phase(root: &std::path::Path, phase: &str) -> serde_json::Value {
    use std::collections::VecDeque;
    use std::fs;

    let save = matches!(phase, "save" | "seed");
    let rebuild = !matches!(phase, "save" | "resume");
    type Frame = (u64, Hash, Vec<u8>);
    let origin = std::time::Instant::now();
    let stamp = || u64::try_from(origin.elapsed().as_nanos()).unwrap();
    let cfg = settings();
    let open = |name: &str| {
        let path = root.join(name);
        if save {
            fs::create_dir(&path).unwrap();
        }
        Node::open_with_permanent_account_growth_v2(&path, cfg.clone()).unwrap()
    };
    let mut source = open("source");
    let mut a = open("returning");
    let mut b = open("fresh");
    let opened = stamp();
    let transaction = transfer(&cfg, 0, 1, public(100), 1000);
    let member = hash(b"tx-id", &[&transaction]);
    let mut q = VecDeque::<Frame>::new();
    let mut published = Vec::new();
    let mut events = Vec::new();
    let mut receive = |who: &str, node: &mut Node, f: &Frame, now: u64| {
        let event = growth_rejoin_receive_at(node, f, now, origin, || {});
        events.push(json!([
            who,
            event[0],
            now,
            event[2],
            hex::encode(f.1),
            event[6]
        ]));
    };
    if save {
        let mut publish = |node: &mut Node, queue: &mut VecDeque<Frame>| {
            let (tip, h) = node.active().unwrap();
            let (now, packet) = growth_receiver_fixture_packet(node, tip, h + 1, &transaction);
            let wire = packet.encode().unwrap().into_boxed_slice().into_vec();
            let id = node.admit_growth(&packet, now).unwrap();
            assert_eq!(node.activate_observed(id, now).unwrap(), id);
            let lo = stamp();
            queue.push_back((now, id, wire));
            published.push([lo, stamp()]);
            assert!(queue.iter().map(|v| v.2.capacity()).sum::<usize>() <= 2_588_621);
        };
        for _ in 1..=37 {
            publish(&mut source, &mut q);
            let f = q.back().unwrap();
            receive("A", &mut a, f, f.0);
        }
        for _ in 38..=52 {
            publish(&mut source, &mut q);
        }
        // Same spaced delivery prefix as the single-process fixture.
        for delivered in 0..=50 {
            let now = q.back().unwrap().0;
            if [4, 13, 19, 24, 30, 35, 40, 44, 45, 46, 47, 48, 49, 50].contains(&delivered) {
                let offset = usize::try_from(a.active().unwrap().1 - delivered).unwrap();
                receive("A", &mut a, &q[offset], now);
            }
            if delivered == 50 {
                break;
            }
            receive("B", &mut b, q.front().unwrap(), now);
            assert!(a.active().unwrap().1 > delivered);
            q.pop_front().unwrap();
            if delivered < 3 {
                publish(&mut source, &mut q);
            }
        }
        assert_eq!(published.len(), 55);
    }
    let (tip, top) = source.active().unwrap();
    let a_head = a.active().unwrap();
    let b_head = b.active().unwrap();
    let expected = match phase {
        "finish" => [55, 52, 51],
        "recheck" => [55, 55, 55],
        _ => [55, 51, 50],
    };
    assert_eq!([top, a_head.1, b_head.1], expected);
    let now = source.growth_packet(tip).unwrap().header.ledger.timestamp;
    let mut ids = Vec::new();
    let mut parent = tip;
    for _ in 0..top {
        ids.push(parent);
        parent = source.record(parent).unwrap().parent.unwrap();
    }
    assert_eq!(parent, cfg.genesis());
    ids.reverse();
    let at = |height: u64| ids[usize::try_from(height - 1).unwrap()];
    assert_eq!(a_head.0, at(a_head.1));
    assert_eq!(b_head.0, at(b_head.1));
    let state = |node: &Node| {
        let (id, height) = node.active().unwrap();
        assert_eq!(at(height), id);
        node.check_observed_history(id, now).unwrap();
        let ledger = growth_reward_history_row(node, id);
        let view = node.confirmation(member, at(31), now).unwrap();
        assert_eq!(view.confirmed, height >= 52);
        assert!(!view.finalized && !view.execution_authority && !view.reorged);
        json!({
            "height":height, "tip":hex::encode(id), "view":view,
            "work":hex::encode(node.record(id).unwrap().work.bytes()),
            "commitment":hex::encode(node.growth_observe(id).unwrap().commitment.id),
            "balance":ledger["balance"], "issued":ledger["issued"],
            "pending":ledger["pending"], "accounts":ledger["accounts"]
        })
    };
    let heads = [state(&source), state(&a), state(&b)];
    let checkpoint = root.join("fixture.json");
    if rebuild {
        assert!(!checkpoint.exists());
        assert!((51..=55).all(|h| !root.join(format!("packet-{h}")).exists()));
    }
    if rebuild && !save {
        let writes = source.db.total_changes();
        let count = usize::try_from(top - b_head.1).unwrap();
        let suffix = source
            .growth_active_suffix((tip, top), b_head.0, count, 49_777 * count)
            .unwrap();
        assert_eq!(suffix.len(), count);
        for packet in suffix {
            let now = packet.header.ledger.timestamp;
            let wire = packet.encode().unwrap().into_boxed_slice().into_vec();
            q.push_back((now, packet.id().unwrap(), wire));
        }
        assert_eq!(source.db.total_changes(), writes);
    }
    let mut retained = Vec::new();
    for h in b_head.1 + 1..=top {
        let path = root.join(format!("packet-{h}"));
        let id = at(h);
        let stored = source.growth_packet(id).unwrap();
        let timestamp = stored.header.ledger.timestamp;
        if !save && !rebuild {
            let bytes = fs::read(&path).unwrap();
            q.push_back((timestamp, id, bytes.into_boxed_slice().into_vec()));
        }
        let f = &q[usize::try_from(h - b_head.1 - 1).unwrap()];
        assert_eq!((f.0, f.1), (timestamp, id));
        assert_eq!(f.2, stored.encode().unwrap());
        if rebuild {
            // Output only. The supervisor compares exact bytes and sends none back.
            println!("GROWTH_REBUILT_BYTES {}", hex::encode(&f.2));
        } else if save {
            fs::write(&path, &f.2).unwrap();
        }
        retained.push(json!([h, hex::encode(id), f.2.len()]));
    }
    assert_eq!(q.len(), usize::try_from(top - b_head.1).unwrap());
    assert_eq!(q.iter().map(|v| v.2.len()).sum::<usize>(), 49_777 * q.len());
    let manifest = if rebuild {
        // Only the seed has original queue timestamps. Re-encoding is not publication.
        let pushes = if save { &published[50..] } else { &[] };
        json!({"heads":heads,"retained":retained,"push_ns":pushes})
    } else if save {
        let m = json!({"heads":heads,"retained":retained,"push_ns":&published[50..]});
        fs::write(&checkpoint, serde_json::to_vec(&m).unwrap()).unwrap();
        m
    } else {
        let m: serde_json::Value = serde_json::from_slice(&fs::read(&checkpoint).unwrap()).unwrap();
        assert_eq!(m["heads"], json!(heads));
        assert_eq!(m["retained"], json!(retained));
        m
    };
    let ready = stamp();
    let mut resumed = Vec::new();
    if !save {
        while let Some(f) = q.front() {
            let next = b.active().unwrap().1 + 1;
            assert_eq!(f.1, at(next));
            if a.active().unwrap().1 < next {
                receive("A", &mut a, f, now);
            }
            if phase == "split" && next == 52 {
                // A has already activated 52. B still needs this complete packet.
                assert_eq!(a.active().unwrap(), (at(52), 52));
                assert_eq!(b.active().unwrap(), (at(51), 51));
                break;
            }
            receive("B", &mut b, f, now);
            assert_eq!(a.active().unwrap(), b.active().unwrap());
            let common = state(&a);
            assert_eq!(common, state(&b));
            resumed.push(common);
            q.pop_front().unwrap();
        }
    }
    let exit_heads = rebuild.then(|| [state(&source), state(&a), state(&b)]);
    if !save && phase != "split" {
        if phase == "recheck" {
            assert_eq!(heads[0], heads[1]);
            assert_eq!(heads[0], heads[2]);
        } else {
            assert_eq!(resumed.last().unwrap(), &heads[0]);
        }
        let mut previous = cfg.genesis();
        for id in ids {
            let row = growth_reward_history_row(&source, id);
            for receiver in [&a, &b] {
                assert_eq!(receiver.record(id).unwrap().parent, Some(previous));
                assert_eq!(growth_reward_history_row(receiver, id), row);
            }
            previous = id;
        }
    }
    let mut result = json!({
        "save":save, "pid":std::process::id(), "opened_ns":opened, "ready_ns":ready,
        "manifest":manifest, "events":events, "resumed":resumed,
        "remaining":q.len(), "end_ns":stamp()
    });
    if let Some(end) = exit_heads {
        result["exit_heads"] = json!(end);
        result["phase"] = json!(phase);
    }
    result
}

#[test]
fn growth_rejoin_restores_queue_and_receiver_progress_across_processes() {
    const TEST: &str =
        "store::growth::tests::confirmation::growth_rejoin_restores_queue_and_receiver_progress_across_processes";
    growth_restart_run(TEST, false);
}

#[test]
fn growth_rejoin_rebuilds_from_source_history_across_restarts() {
    const TEST: &str =
        "store::growth::tests::confirmation::growth_rejoin_rebuilds_from_source_history_across_restarts";
    growth_restart_run(TEST, true);
}

fn growth_restart_run(test: &str, rebuild: bool) {
    if let Some(dir) = std::env::var_os("TRNM_TEST_GROWTH_RESTART_DIR") {
        let phase = std::env::var("TRNM_TEST_GROWTH_RESTART_PHASE").unwrap();
        if rebuild {
            assert!(matches!(
                phase.as_str(),
                "seed" | "split" | "finish" | "recheck"
            ));
        } else {
            assert!(matches!(phase.as_str(), "save" | "resume"));
        }
        let row = growth_restart_phase(std::path::Path::new(&dir), &phase);
        println!("GROWTH_RESTART_CHILD {row}");
        return;
    }
    let dir = tempfile::tempdir().unwrap();
    let origin = std::time::Instant::now();
    let stamp = || u64::try_from(origin.elapsed().as_nanos()).unwrap();
    let mut bodies: Vec<Vec<u8>> = Vec::new();
    let mut run = |phase: &str| {
        let lo = stamp();
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", test, "--test-threads=1", "--nocapture"])
            .env("TRNM_TEST_GROWTH_RESTART_DIR", dir.path())
            .env("TRNM_TEST_GROWTH_RESTART_PHASE", phase)
            .output()
            .unwrap();
        let hi = stamp();
        let stdout = String::from_utf8(output.stdout).unwrap();
        assert!(
            output.status.success(),
            "{phase}\n{stdout}\n{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            stdout
                .matches("test result: ok. 1 passed; 0 failed")
                .count(),
            1
        );
        let mut rows = stdout
            .lines()
            .filter_map(|s| s.split_once("GROWTH_RESTART_CHILD "));
        let (_, record) = rows.next().unwrap();
        assert!(rows.next().is_none());
        let child: serde_json::Value = serde_json::from_str(record).unwrap();
        assert_eq!(child["save"], matches!(phase, "save" | "seed"));
        if rebuild {
            assert_eq!(child["phase"], phase);
            let packets: Vec<_> = stdout
                .lines()
                .filter_map(|s| s.split_once("GROWTH_REBUILT_BYTES "))
                .map(|(_, bytes)| hex::decode(bytes).unwrap())
                .collect();
            let retained = child["manifest"]["retained"].as_array().unwrap();
            assert_eq!(packets.len(), retained.len());
            if phase == "seed" {
                bodies = packets;
                assert_eq!(bodies.len(), 5);
            } else {
                assert_eq!(packets, bodies[bodies.len() - packets.len()..]);
            }
        }
        assert_ne!(child["pid"], std::process::id());
        assert!(child["end_ns"].as_u64().unwrap() <= hi - lo);
        json!({"bracket_ns":[lo,hi],"child":child})
    };
    if rebuild {
        let mut phases: Vec<serde_json::Value> = Vec::new();
        let mut workers = std::collections::BTreeSet::new();
        for (name, received, remaining) in [
            ("seed", 101, 5),
            ("split", 2, 4),
            ("finish", 7, 0),
            ("recheck", 0, 0),
        ] {
            let record = run(name);
            let child = &record["child"];
            assert!(workers.insert(child["pid"].as_u64().unwrap()));
            assert_eq!(child["events"].as_array().unwrap().len(), received);
            assert_eq!(child["remaining"], remaining);
            if let Some(prev) = phases.last() {
                assert_eq!(child["manifest"]["heads"], prev["child"]["exit_heads"]);
            }
            phases.push(record);
        }
        let data = json!({
            "schema":"growth-rebuilt-delivery-v1", "parent_pid":std::process::id(), "phases":phases
        });
        println!("PON_GROWTH_REBUILT_DELIVERY {data}");
        return;
    }
    let save = run("save");
    let resume = run("resume");
    assert_ne!(save["child"]["pid"], resume["child"]["pid"]);
    assert_eq!(save["child"]["manifest"], resume["child"]["manifest"]);
    assert_eq!(save["child"]["events"].as_array().unwrap().len(), 101);
    assert_eq!(resume["child"]["events"].as_array().unwrap().len(), 9);
    let data = json!({
        "schema":"growth-process-restart-v1", "parent_pid":std::process::id(),
        "save":save, "resume":resume
    });
    println!("PON_GROWTH_PROCESS_RESTART {data}");
}

#[test]
fn growth_active_suffix_reads_height_independently_of_generation() {
    let dir = tempfile::tempdir().unwrap();
    let cfg = settings();
    let open = || Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap();
    let mut source = open();
    let genesis = cfg.genesis();
    let mut tip = genesis;
    let mut ids = Vec::new();
    let mut wires = Vec::new();
    for _ in 0..3 {
        let packet = make(&source, tip, vec![]);
        wires.push(packet.encode().unwrap());
        tip = source.admit_growth(&packet, 100_000).unwrap();
        ids.push(tip);
    }
    assert_eq!(source.activate_observed(tip, 100_000).unwrap(), tip);
    let read = |node: &Node| {
        let active = node.active().unwrap();
        assert_eq!(active, (tip, 1));
        assert_eq!(node.record(tip).unwrap().height, 3);
        let before = rows(&node.db);
        let writes = node.db.total_changes();
        for i in 0..=ids.len() {
            let cursor = if i == 0 { genesis } else { ids[i - 1] };
            let expected = &wires[i..];
            let bytes = expected.iter().map(Vec::len).sum();
            let packets = node
                .growth_active_suffix(active, cursor, expected.len(), bytes)
                .unwrap();
            assert_eq!(packets.len(), expected.len());
            for (packet, wire) in packets.iter().zip(expected) {
                assert_eq!(&packet.encode().unwrap(), wire);
            }
        }
        assert_eq!(node.active().unwrap(), active);
        assert_eq!(node.db.total_changes(), writes);
        assert_eq!(rows(&node.db), before);
    };
    read(&source);
    drop(source);
    read(&open());
}

fn growth_read_own_cursor(
    source: &Node,
    receiver: &mut Node,
    take: usize,
    prefix: bool,
) -> serde_json::Value {
    let cfg = settings();
    let member = hash(b"tx-id", &[&transfer(&cfg, 0, 1, public(100), 1000)]);
    let pinned = source.active().unwrap();
    let top = source.record(pinned.0).unwrap().height;
    assert_eq!(top, 55);
    let now = source
        .growth_packet(pinned.0)
        .unwrap()
        .header
        .ledger
        .timestamp;
    let mut included = pinned.0;
    for _ in 31..top {
        included = source.record(included).unwrap().parent.unwrap();
    }
    let snapshot = |node: &Node| {
        let (id, generation) = node.active().unwrap();
        let height = node.record(id).unwrap().height;
        if height == 0 {
            assert_eq!((id, generation), (cfg.genesis(), 0));
            return json!({"height":0,"generation":0,"block":hex::encode(id)});
        }
        let ledger = growth_reward_history_row(node, id);
        assert_eq!(ledger, growth_reward_history_row(source, id));
        let view = node.confirmation(member, included, now).unwrap();
        assert_eq!(view.active_generation, generation);
        assert_eq!(view.confirmed, height >= 52);
        assert!(!view.finalized && !view.execution_authority && !view.reorged);
        json!({"height":height,"generation":generation,"block":hex::encode(id),
            "ledger":ledger,"view":view})
    };
    let before = snapshot(receiver);
    let active = receiver.active().unwrap();
    let height = receiver.record(active.0).unwrap().height;
    let count = usize::try_from(top - height).unwrap();
    let changes = source.db.total_changes();
    assert!(take <= count);
    let suffix = if prefix {
        source.growth_active_prefix(
            pinned,
            active.0,
            count,
            take,
            take * limits::MAX_PACKET_BYTES,
        )
    } else {
        source.growth_active_suffix(pinned, active.0, count, count * limits::MAX_PACKET_BYTES)
    }
    .unwrap();
    assert_eq!(source.db.total_changes(), changes);
    assert_eq!(suffix.len(), if prefix { take } else { count });
    let mut admitted = active.0;
    let mut packets = Vec::new();
    for (index, packet) in suffix.into_iter().enumerate() {
        let id = packet.id().unwrap();
        let wire = packet.encode().unwrap();
        assert_eq!(wire, source.growth_packet(id).unwrap().encode().unwrap());
        packets.push((packet.header.ledger.height, hex::encode(id), wire.len()));
        if index < take {
            let received = GrowthPacket::decode(&wire).unwrap();
            assert_eq!(received.header.ledger.parent, admitted);
            admitted = receiver.admit_growth(&received, now).unwrap();
            assert_eq!(admitted, id);
            assert_eq!(receiver.growth_packet(id).unwrap().encode().unwrap(), wire);
            assert_eq!(receiver.active().unwrap(), active);
        }
    }
    if take > 0 {
        assert_eq!(receiver.activate_observed(admitted, now).unwrap(), admitted);
        assert_eq!(receiver.active().unwrap(), (admitted, active.1 + 1));
    } else {
        assert!(packets.is_empty());
        assert_eq!(receiver.active().unwrap(), active);
    }
    let after = snapshot(receiver);
    assert_eq!(after["height"], height + u64::try_from(take).unwrap());
    assert_eq!(source.active().unwrap(), pinned);
    assert_eq!(source.db.total_changes(), changes);
    json!({"pid":std::process::id(),"source":[hex::encode(pinned.0),pinned.1,top],"now":now,
        "before":before,"packets":packets,"taken":take,"after":after})
}

#[test]
fn growth_rejoin_resumes_independent_cursors_across_alternating_leads() {
    const TEST: &str = "store::growth::tests::confirmation::growth_rejoin_resumes_independent_cursors_across_alternating_leads";
    growth_run_own_cursors(TEST, false);
}

#[test]
fn growth_rejoin_reads_only_the_next_independent_batch() {
    const TEST: &str =
        "store::growth::tests::confirmation::growth_rejoin_reads_only_the_next_independent_batch";
    growth_run_own_cursors(TEST, true);
}

fn growth_run_own_cursors(test: &str, prefix: bool) {
    let cfg = settings();
    let open =
        |path: &Path| Node::open_with_permanent_account_growth_v2(path, cfg.clone()).unwrap();
    if let Some(path) = std::env::var_os("TRNM_TEST_CURSOR_SOURCE") {
        let destination = std::env::var_os("TRNM_TEST_CURSOR_RECEIVER").unwrap();
        let take = std::env::var("TRNM_TEST_CURSOR_TAKE")
            .unwrap()
            .parse::<usize>()
            .unwrap();
        let source = open(Path::new(&path));
        let mut receiver = open(Path::new(&destination));
        let row = growth_read_own_cursor(&source, &mut receiver, take, prefix);
        println!("GROWTH_CURSOR_CHILD {row}");
        return;
    }
    let origin = tempfile::tempdir().unwrap();
    let dirs = [tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap()];
    let mut source = open(origin.path());
    let tx = transfer(&cfg, 0, 1, public(100), 1000);
    let mut tip = cfg.genesis();
    for height in 1..=55 {
        let (now, packet) = growth_receiver_fixture_packet(&source, tip, height, &tx);
        tip = source.admit_growth(&packet, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
    }
    drop(source);
    let mut stages = Vec::new();
    let mut workers = BTreeSet::from([std::process::id()]);
    let mut heads = [None, None];
    // Only a directory pair and a local receive count cross the process boundary.
    for (who, take, expected) in [
        (0, 45, 45),
        (1, 38, 38),
        (1, 14, 52),
        (0, 10, 55),
        (1, 3, 55),
        (0, 0, 55),
        (1, 0, 55),
    ] {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", test, "--test-threads=1", "--nocapture"])
            .env("TRNM_TEST_CURSOR_SOURCE", origin.path())
            .env("TRNM_TEST_CURSOR_RECEIVER", dirs[who].path())
            .env("TRNM_TEST_CURSOR_TAKE", take.to_string())
            .output()
            .unwrap();
        let stdout = String::from_utf8(output.stdout).unwrap();
        assert!(
            output.status.success(),
            "{stdout}\n{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            stdout
                .matches("test result: ok. 1 passed; 0 failed")
                .count(),
            1
        );
        let mut records = stdout
            .lines()
            .filter_map(|s| s.split_once("GROWTH_CURSOR_CHILD "));
        let (_, payload) = records.next().unwrap();
        assert!(records.next().is_none());
        let row: serde_json::Value = serde_json::from_str(payload).unwrap();
        assert!(workers.insert(u32::try_from(row["pid"].as_u64().unwrap()).unwrap()));
        assert_eq!(row["source"][0], hex::encode(tip));
        assert_eq!(row["taken"], take);
        assert_eq!(row["after"]["height"], expected);
        if let Some(previous) = heads[who].replace(row["after"].clone()) {
            assert_eq!(row["before"], previous);
        } else {
            assert_eq!(row["before"]["height"], 0);
        }
        let receiver = ["A", "B"][who];
        stages.push(json!({"receiver":receiver,"record":row}));
    }
    let [a, b] = heads.map(Option::unwrap);
    assert_eq!(a["ledger"], b["ledger"]);
    assert_eq!(a["generation"], 2);
    assert_eq!(b["generation"], 3);
    assert_eq!(a["block"], hex::encode(tip));
    assert_eq!(a["block"], b["block"]);
    let report =
        json!({"schema":"growth-own-cursors-v1","parent_pid":std::process::id(),"stages":stages});
    if prefix {
        println!("PON_GROWTH_CURSOR_PREFIX {report}");
    } else {
        println!("PON_GROWTH_OWN_CURSORS {report}");
    }
}

fn growth_pipe_snapshot(node: &Node, now: u64) -> serde_json::Value {
    let (id, generation) = node.active().unwrap();
    let height = node.record(id).unwrap().height;
    let cfg = settings();
    if height == 0 {
        assert_eq!((id, generation), (cfg.genesis(), 0));
        return json!({"height":0,"generation":0,"block":hex::encode(id)});
    }
    let member = hash(b"tx-id", &[&transfer(&cfg, 0, 1, public(100), 1000)]);
    let mut included = id;
    for _ in 31..height {
        included = node.record(included).unwrap().parent.unwrap();
    }
    let view = node.confirmation(member, included, now).unwrap();
    assert_eq!(view.confirmed, height >= 52);
    assert_eq!(view.active_generation, generation);
    assert!(!view.finalized && !view.execution_authority && !view.reorged);
    let ledger = growth_reward_history_row(node, id);
    json!({"height":height,"generation":generation,"block":hex::encode(id),
        "ledger":ledger,"view":view})
}

fn growth_pipe_ns(origin: Option<std::time::Instant>) -> u64 {
    origin.map_or(0, |start| {
        let duration = std::time::Instant::now()
            .checked_duration_since(start)
            .unwrap();
        u64::try_from(duration.as_nanos()).unwrap()
    })
}

fn growth_pipe_receive(receiver: &mut Node, take: usize, clock: Option<std::time::Instant>) {
    use std::io::{Read, Write};
    fn field<const N: usize>(input: &mut &[u8]) -> [u8; N] {
        let mut b = [0; N];
        input.read_exact(&mut b).unwrap();
        b
    }
    let stamp = || growth_pipe_ns(clock);
    let opened = stamp();
    let active = receiver.active().unwrap();
    let request = format!("GROWTH_PIPE_REQUEST {} {take}\n", hex::encode(active.0));
    let request_before = stamp();
    print!("{request}");
    std::io::stdout().flush().unwrap();
    let flushed = stamp();

    // This framing belongs only to the local test. stdin contains no harness output.
    let bound = 60 + take * (4 + limits::MAX_PACKET_BYTES);
    let mut wire = Vec::new();
    let read_before = stamp();
    let bytes = std::io::stdin()
        .take(u64::try_from(bound + 1).unwrap())
        .read_to_end(&mut wire)
        .unwrap();
    let read_after = stamp();
    assert!(bytes <= bound);
    let mut input = wire.as_slice();
    let tip: Hash = field(&mut input);
    let generation = u64::from_be_bytes(field(&mut input));
    let top = u64::from_be_bytes(field(&mut input));
    let now = u64::from_be_bytes(field(&mut input));
    let count = u32::from_be_bytes(field(&mut input));
    assert_eq!(usize::try_from(count).unwrap(), take);
    let before = growth_pipe_snapshot(receiver, now);
    let before_checked = stamp();
    let mut admissions = Vec::new();
    let mut admitted = active.0;
    let mut packets = Vec::new();
    for _ in 0..count {
        let n = usize::try_from(u32::from_be_bytes(field(&mut input))).unwrap();
        assert!(n <= limits::MAX_PACKET_BYTES);
        let (body, rest) = input.split_at(n);
        input = rest;
        let packet = GrowthPacket::decode(body).unwrap();
        assert_eq!(packet.header.ledger.parent, admitted);
        assert_eq!(packet.encode().unwrap(), body);
        let lo = stamp();
        admitted = receiver.admit_growth(&packet, now).unwrap();
        let hi = stamp();
        assert_eq!(admitted, packet.id().unwrap());
        assert_eq!(
            receiver.growth_packet(admitted).unwrap().encode().unwrap(),
            body
        );
        assert_eq!(receiver.active().unwrap(), active);
        if clock.is_some() {
            admissions.push([lo, hi, stamp()]);
        }
        packets.push((packet.header.ledger.height, hex::encode(admitted), n));
    }
    assert!(input.is_empty());
    let mut activation = None;
    if take > 0 {
        let lo = stamp();
        let returned = receiver.activate_observed(admitted, now).unwrap();
        activation = Some([lo, stamp()]);
        assert_eq!(returned, admitted);
        assert_eq!(receiver.active().unwrap(), (admitted, active.1 + 1));
    } else {
        assert_eq!(receiver.active().unwrap(), active);
        assert_eq!(active.0, tip);
    }
    let after = growth_pipe_snapshot(receiver, now);
    let checked = stamp();
    let mut row = json!({"pid":std::process::id(),"source":[hex::encode(tip),generation,top],
        "now":now,"before":before,"packets":packets,"taken":take,"after":after,
        "read_bytes":bytes,"request_bytes":request.len()});
    if clock.is_some() {
        let metadata = stamp();
        row["receiver_ns"] = json!({
            "opened":opened,"request_before":request_before,"flushed":flushed,
            "read_before":read_before,"read_after":read_after,"before_checked":before_checked,
            "admissions":admissions,"activation":activation,"after_checked":checked,"metadata":metadata
        });
    }
    println!("GROWTH_PIPE_RESULT {row}");
}

fn growth_pipe_send(
    prepare_source: impl FnOnce() -> Node,
    watch_request: bool,
    tail_order: Option<GrowthReopenOrder>,
    reopen_tail: impl FnOnce(Node) -> Node,
    destination: &Path,
    take: usize,
    clock: Option<std::time::Instant>,
) -> (Node, serde_json::Value) {
    use std::io::{BufRead, BufReader, Read, Write};
    use std::process::{Command, Stdio};
    let stamp = || growth_pipe_ns(clock);
    let test = if clock.is_some() {
        "store::growth::tests::confirmation::growth_prefix_observes_process_pipe_service_and_batch_waits"
    } else {
        "store::growth::tests::confirmation::growth_prefix_crosses_process_pipes_and_restores_each_receiver"
    };
    let spawn_before = stamp();
    let mut child = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", test, "--test-threads=1", "--nocapture"])
        .env("TRNM_TEST_PIPE_RECEIVER", destination)
        .env("TRNM_TEST_PIPE_TAKE", take.to_string())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let spawn_after = stamp();
    let mut reader = BufReader::new(child.stdout.take().unwrap());
    let mut line = String::new();
    let mut stdout_bytes = 0;
    // On both measured arms only the fourth request uses a scoped reader.
    // The node stays on the caller's thread. Selection waits for both events.
    let mut receive_request = || {
        let reader_start = watch_request.then(stamp);
        let request = loop {
            line.clear();
            let n = reader.read_line(&mut line).unwrap();
            let read_at = stamp();
            assert_ne!(n, 0);
            stdout_bytes += n;
            if let Some((_, request)) = line.split_once("GROWTH_PIPE_REQUEST ") {
                let (key, requested) = request.trim_end().split_once(' ').unwrap();
                assert_eq!(requested.parse::<usize>().unwrap(), take);
                let cursor: Hash = hex::decode(key).unwrap().try_into().unwrap();
                break (
                    cursor,
                    "GROWTH_PIPE_REQUEST ".len() + request.len(),
                    read_at,
                );
            }
        };
        (request, reader_start.map(|start| [start, stamp()]))
    };
    let (source, ((cursor, request_bytes, request_line), reader_marks)) = if watch_request {
        std::thread::scope(|scope| {
            let task = scope.spawn(receive_request);
            let source = prepare_source();
            (source, task.join().unwrap())
        })
    } else {
        (prepare_source(), receive_request())
    };
    let parsed = stamp();
    let pinned = source.active().unwrap();
    let top = source.record(pinned.0).unwrap().height;
    let now = source
        .growth_packet(pinned.0)
        .unwrap()
        .header
        .ledger
        .timestamp;
    assert_eq!(top, 55);
    let changes = source.db.total_changes();
    let select_before = stamp();
    let packets = source
        .growth_active_prefix(pinned, cursor, 55, take, take * limits::MAX_PACKET_BYTES)
        .unwrap();
    let select_after = stamp();
    assert_eq!(source.db.total_changes(), changes);
    assert_eq!(packets.len(), take);
    let encode_before = stamp();
    let mut wire = Vec::new();
    wire.extend_from_slice(&pinned.0);
    for field in [pinned.1, top, now] {
        wire.extend_from_slice(&field.to_be_bytes());
    }
    wire.extend_from_slice(&u32::try_from(take).unwrap().to_be_bytes());
    let mut sent = Vec::new();
    let mut last = cursor;
    for packet in packets {
        assert_eq!(packet.header.ledger.parent, last);
        last = packet.id().unwrap();
        let body = packet.encode().unwrap();
        wire.extend_from_slice(&u32::try_from(body.len()).unwrap().to_be_bytes());
        wire.extend_from_slice(&body);
        sent.push((packet.header.ledger.height, hex::encode(last), body.len()));
    }
    let encode_after = stamp();
    let mut sink = child.stdin.take().unwrap();
    let write_before = stamp();
    sink.write_all(&wire).unwrap();
    let write_after = stamp();
    drop(sink);
    let closed = stamp();
    let mut stdout = String::new();
    let mut result_line = None;
    // In both third-reply arms the reader records its own return before
    // joining. Only the parent thread owns the source database.
    let mut read_result = || {
        let start = tail_order.map(|_| stamp());
        if clock.is_some() {
            loop {
                let offset = stdout.len();
                let n = reader.read_line(&mut stdout).unwrap();
                let read_at = stamp();
                assert_ne!(n, 0);
                stdout_bytes += n;
                if stdout[offset..].contains("GROWTH_PIPE_RESULT ") {
                    result_line = Some(read_at);
                    break;
                }
            }
        }
        stdout_bytes += reader.read_to_string(&mut stdout).unwrap();
        (start, stamp())
    };
    let (source, (reading, eof), saved) = if let Some(order) = tail_order {
        std::thread::scope(|scope| {
            let task = scope.spawn(read_result);
            let copy_start = stamp();
            let row = serde_json::to_vec(&growth_reward_history_row(&source, last)).unwrap();
            assert_eq!(source.active().unwrap(), pinned);
            let copy_end = stamp();
            let (restored, reply) = if order == GrowthReopenOrder::DuringReply {
                let restored = reopen_tail(source);
                (restored, task.join().unwrap())
            } else {
                assert_eq!(order, GrowthReopenOrder::AfterReply);
                let reply = task.join().unwrap();
                (reopen_tail(source), reply)
            };
            (restored, reply, Some((row, [copy_start, copy_end])))
        })
    } else {
        (source, read_result(), None)
    };
    let joined = tail_order.map(|_| stamp());
    assert!(child.wait().unwrap().success());
    let waited = stamp();
    assert_eq!(
        stdout
            .matches("test result: ok. 1 passed; 0 failed")
            .count(),
        1
    );
    let mut results = stdout
        .lines()
        .filter_map(|s| s.split_once("GROWTH_PIPE_RESULT "));
    let (_, payload) = results.next().unwrap();
    assert!(results.next().is_none());
    let row: serde_json::Value = serde_json::from_str(payload).unwrap();
    assert_eq!(row["pid"], child.id());
    assert_eq!(row["request_bytes"], request_bytes);
    assert_eq!(row["read_bytes"], wire.len());
    assert_eq!(row["before"]["block"], hex::encode(cursor));
    assert_eq!(row["packets"], json!(sent));
    let ledger = growth_reward_history_row(&source, last);
    assert_eq!(row["after"]["ledger"], ledger);
    if let Some((saved_row, _)) = &saved {
        assert_eq!(&serde_json::to_vec(&ledger).unwrap(), saved_row);
        assert_eq!(
            &serde_json::to_vec(&row["after"]["ledger"]).unwrap(),
            saved_row
        );
    }
    assert_eq!(source.active().unwrap(), pinned);
    let checked = stamp();
    let mut stage = json!({"written_bytes":wire.len(),"child_stdout_bytes":stdout_bytes,
           "result_json_bytes":payload.len(),"record":row});
    if let Some(reply) = result_line {
        stage["sender_ns"] = json!({
            "spawn_before":spawn_before,"spawn_after":spawn_after,"request_line":request_line,
            "parsed":parsed,"select_before":select_before,"select_after":select_after,
            "encode_before":encode_before,"encode_after":encode_after,"write_before":write_before,
            "write_after":write_after,"closed":closed,"result_line":reply,"eof":eof,
            "waited":waited,"checked":checked
        });
    }
    if let Some(marks) = reader_marks {
        stage["sender_ns"]["request_reader"] = json!(marks);
    }
    if let Some((saved_row, copy)) = saved {
        stage["sender_ns"]["reply_reader"] = json!([reading.unwrap(), joined.unwrap()]);
        stage["sender_ns"]["ledger_copy"] = json!(copy);
        stage["saved_ledger_bytes"] = json!(saved_row.len());
    }
    (source, stage)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum GrowthReopenOrder {
    Serial,
    SpawnFirst,
    AfterReply,
    DuringReply,
    SecondWindow,
    ThirdWindow,
}

#[test]
fn growth_prefix_crosses_process_pipes_and_restores_each_receiver() {
    growth_run_pipe_service(false, None);
}

#[test]
fn growth_prefix_observes_process_pipe_service_and_batch_waits() {
    growth_run_pipe_service(true, None);
}

fn growth_run_pipe_service(trace: bool, order: Option<GrowthReopenOrder>) {
    let Some(report) = growth_pipe_report(trace, order, [45, 38]) else {
        return;
    };
    match order {
        Some(GrowthReopenOrder::Serial) => println!("PON_GROWTH_REOPEN_SERIAL {report}"),
        Some(GrowthReopenOrder::SpawnFirst) => println!("PON_GROWTH_REOPEN_SPAWN_FIRST {report}"),
        Some(GrowthReopenOrder::AfterReply) => println!("PON_GROWTH_TAIL_AFTER {report}"),
        Some(GrowthReopenOrder::DuringReply) => println!("PON_GROWTH_TAIL_DURING {report}"),
        Some(GrowthReopenOrder::SecondWindow) => println!("PON_GROWTH_SECOND_WINDOW {report}"),
        Some(GrowthReopenOrder::ThirdWindow) => println!("PON_GROWTH_THIRD_WINDOW {report}"),
        None if trace => println!("PON_GROWTH_PIPE_CLOCK {report}"),
        None => println!("PON_GROWTH_PIPE {report}"),
    }
}

fn growth_pipe_report(
    trace: bool,
    order: Option<GrowthReopenOrder>,
    [a, b]: [usize; 2],
) -> Option<serde_json::Value> {
    let cfg = settings();
    let open =
        |path: &Path| Node::open_with_permanent_account_growth_v2(path, cfg.clone()).unwrap();
    if let Some(path) = std::env::var_os("TRNM_TEST_PIPE_RECEIVER") {
        let take = std::env::var("TRNM_TEST_PIPE_TAKE")
            .unwrap()
            .parse::<usize>()
            .unwrap();
        let clock = trace.then(std::time::Instant::now);
        growth_pipe_receive(&mut open(Path::new(&path)), take, clock);
        return None;
    }
    let origin = tempfile::tempdir().unwrap();
    let dirs = [tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap()];
    let mut source = open(origin.path());
    let tx = transfer(&cfg, 0, 1, public(100), 1000);
    let mut tip = cfg.genesis();
    for height in 1..=55 {
        let (now, packet) = growth_receiver_fixture_packet(&source, tip, height, &tx);
        tip = source.admit_growth(&packet, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
    }
    let clock = trace.then(std::time::Instant::now);
    let mut heads = [None, None];
    let mut stages = Vec::new();
    let mut workers = BTreeSet::from([std::process::id()]);
    let batches = [
        (0, a),
        (1, b),
        (1, 52 - b),
        (0, 55 - a),
        (1, 3),
        (0, 0),
        (1, 0),
    ];
    for (who, take) in batches {
        let submitted = growth_pipe_ns(clock);
        let mut reopen = None;
        let mut tail_reopen = None;
        let recover = |current: Node, interval: &mut Option<[u64; 2]>| {
            let lo = growth_pipe_ns(clock);
            let before = current.active().unwrap();
            drop(current);
            let restored = open(origin.path());
            assert_eq!(restored.active().unwrap(), before);
            *interval = Some([lo, growth_pipe_ns(clock)]);
            restored
        };
        let fourth = stages.len() == 3;
        let spawn_first = order == Some(GrowthReopenOrder::SpawnFirst);
        let step = stages.len() + 1;
        let window = match order {
            Some(GrowthReopenOrder::SecondWindow) => Some(2),
            Some(GrowthReopenOrder::ThirdWindow) => Some(3),
            _ => None,
        };
        let with_tail = window.is_some()
            || matches!(
                order,
                Some(GrowthReopenOrder::AfterReply | GrowthReopenOrder::DuringReply)
            );
        // Observe both reply windows in both arms, including the ledger
        // copy and read thread. Only the selected callback reopens the node.
        let tail_order = match (window, step) {
            (Some(_), 2 | 3) => Some(GrowthReopenOrder::DuringReply),
            (None, 3) if with_tail => order,
            _ => None,
        };
        let recover_here = window.unwrap_or(step) == step;
        if fourth && !spawn_first && !with_tail {
            source = recover(source, &mut reopen);
        }
        let (restored, mut stage) = growth_pipe_send(
            || {
                if fourth && spawn_first {
                    recover(source, &mut reopen)
                } else {
                    source
                }
            },
            fourth && order.is_some(),
            tail_order,
            |node| {
                if recover_here {
                    recover(node, &mut tail_reopen)
                } else {
                    node
                }
            },
            dirs[who].path(),
            take,
            clock,
        );
        source = restored;
        if trace {
            stage["sender_ns"]["submitted"] = json!(submitted);
            assert_eq!(tail_reopen.is_some(), tail_order.is_some() && recover_here);
            stage["sender_ns"]["reopen"] = json!(reopen.or(tail_reopen));
        }
        let label = ["A", "B"][who];
        stage["receiver"] = json!(label);
        let row = &stage["record"];
        assert!(workers.insert(u32::try_from(row["pid"].as_u64().unwrap()).unwrap()));
        if let Some(previous) = heads[who].replace(row["after"].clone()) {
            assert_eq!(row["before"], previous);
        } else {
            assert_eq!(row["before"]["height"], 0);
        }
        stages.push(stage);
    }
    let [a, b] = heads.map(Option::unwrap);
    assert_eq!(a["ledger"], b["ledger"]);
    assert_eq!(a["generation"], 2);
    assert_eq!(b["generation"], 3);
    assert_eq!(a["block"], hex::encode(tip));
    assert_eq!(a["block"], b["block"]);
    Some(json!({"schema":"growth-process-pipe-v1","parent_pid":std::process::id(),"stages":stages}))
}

#[test]
fn growth_prefix_pairs_source_reopen_serial_then_spawn_first() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::Serial));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::SpawnFirst));
}

#[test]
fn growth_prefix_pairs_source_reopen_spawn_first_then_serial() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::SpawnFirst));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::Serial));
}

#[test]
fn growth_prefix_pairs_reopen_after_then_during_third_reply() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::AfterReply));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::DuringReply));
}

#[test]
fn growth_prefix_pairs_reopen_during_then_after_third_reply() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::DuringReply));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::AfterReply));
}

#[test]
fn growth_prefix_pairs_reopen_second_then_third_window() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::SecondWindow));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::ThirdWindow));
}

#[test]
fn growth_prefix_pairs_reopen_third_then_second_window() {
    growth_run_pipe_service(true, Some(GrowthReopenOrder::ThirdWindow));
    growth_run_pipe_service(true, Some(GrowthReopenOrder::SecondWindow));
}

#[test]
fn growth_prefix_rebalances_frames_across_both_reopen_windows() {
    for (window, marker) in [
        (GrowthReopenOrder::SecondWindow, "SECOND"),
        (GrowthReopenOrder::ThirdWindow, "THIRD"),
    ] {
        let report = growth_pipe_report(true, Some(window), [42, 41]).unwrap();
        let stages = report["stages"].as_array().unwrap();
        let heights = [42_u64, 41, 52, 55, 55, 55, 55];
        let debt = [3_385_053_u64, 1_343_979, 796_432, 149_331, 0, 0, 0];
        assert_eq!(stages.len(), heights.len());
        let mut remaining = 5_475_904_u64;
        let mut visits = [0_u64; 2];
        let mut peak = 0_u64;
        let mut total = 0_u64;
        for (step, stage) in stages.iter().enumerate() {
            let row = &stage["record"];
            let after = &row["after"];
            let view = &after["view"];
            let ledger = &after["ledger"];
            assert_eq!(after["height"], heights[step]);
            assert_eq!(view["included_height"], 31);
            assert_eq!(view["depth"], heights[step] - 31);
            assert_eq!(view["confirmed"], step >= 2);
            let queued = ledger["queued"].as_array().unwrap();
            let reward = queued.iter().find(|r| r[0] == 51);
            assert_eq!(
                reward.map(|r| r[1].as_u64().unwrap()),
                (step < 2).then_some(1299)
            );
            assert_eq!(ledger["pending"], if step < 2 { 20_299 } else { 20_000 });

            // Infer loop iterations from the fixed tip and durable cursor.
            // Debt counts each recipient's outstanding packet bodies separately.
            assert_eq!(row["source"][2], 55);
            let owner = usize::from(stage["receiver"] == "B");
            visits[owner] += 55 - row["before"]["height"].as_u64().unwrap();
            for packet in row["packets"].as_array().unwrap() {
                remaining -= packet[2].as_u64().unwrap();
            }
            assert_eq!(remaining, debt[step]);
            let bytes = row["read_bytes"].as_u64().unwrap();
            peak = peak.max(bytes);
            total += bytes;
        }
        assert_eq!(visits, [68, 72]);
        assert_eq!((peak, total), (2_091_079, 5_476_764));
        println!("PON_GROWTH_REBALANCED_{marker} {report}");
    }
}

// A single publication can cover a whole admitted suffix. Confirmation
// belongs to the selected block history, not to the number of publications.
#[test]
#[ignore = "explicit development check of all eight pending-suffix boundaries"]
fn growth_batch_confirmation_is_stable_across_all_pending_suffix_lengths() {
    fn read(node: &Node, chain: &[Hash], queries: &[(Hash, Hash)], cut: usize, phase: &str) {
        let height = if phase == "pending" { cut } else { 7 };
        let generation = height.min(cut + 1);
        let tip = chain[height];
        assert_eq!(node.active().unwrap(), (tip, generation as u64));
        let writes = node.db.total_changes();
        let journal = node
            .db
            .prepare("SELECT generation,ordinal,kind,block FROM events ORDER BY 1,2")
            .unwrap()
            .query_map([], |r| {
                Ok((
                    r.get::<_, usize>(0)?,
                    r.get::<_, usize>(1)?,
                    r.get::<_, u64>(2)?,
                    hex::encode(r.get::<_, Vec<u8>>(3)?),
                ))
            })
            .unwrap()
            .collect::<rusqlite::Result<Vec<_>>>()
            .unwrap();
        assert_eq!(journal.len(), height);
        for (index, (epoch, ordinal, kind, block)) in journal.iter().enumerate() {
            assert_eq!(*epoch, (index + 1).min(cut + 1));
            assert_eq!(*ordinal, index.saturating_sub(cut));
            assert_eq!(*kind, 1);
            assert_eq!(*block, hex::encode(chain[index + 1]));
        }
        let now = crate::ingress::now().unwrap();
        let batch = node.confirmations(queries, now).unwrap();
        assert_eq!(batch.observations.len(), 2);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.ancestry_checked, height as u64);
        for (i, row) in batch.observations.iter().enumerate() {
            let (tx, block) = queries[i];
            let depth = (height as u64).checked_sub((i + 1) as u64);
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.included_height, (i + 1) as u64);
            assert_eq!(row.observed_tip, hex::encode(tip));
            assert_eq!(row.observed_height, height as u64);
            assert_eq!(row.active_generation, generation as u64);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.depth, depth);
            assert_eq!(row.reorged, depth.is_none());
            assert_eq!(row.work_delta.is_some(), depth.is_some());
            assert_eq!(row.confirmed, i == 0 && height == 7);
            assert!(!row.finalized && !row.execution_authority);
        }
        assert_eq!(node.active().unwrap(), (tip, generation as u64));
        assert_eq!(node.db.total_changes(), writes);
        let record = node.record(tip).unwrap();
        let result = serde_json::json!({
            "cut": cut, "phase": phase, "height": height, "generation": generation,
            "tip": hex::encode(tip), "root": hex::encode(record.root),
            "work": hex::encode(record.work.bytes()), "journal": journal, "batch": batch,
        });
        println!("GROWTH_SUFFIX_CONFIRMATION_V1 {result}");
    }

    let cfg = settings();
    let sender_dir = tempfile::tempdir().unwrap();
    let mut sender =
        Node::open_with_permanent_account_growth_v2(sender_dir.path(), cfg.clone()).unwrap();
    let mut chain = vec![cfg.genesis()];
    let mut queries = Vec::new();
    let mut wires = Vec::new();
    for i in 0..7 {
        let txs = match i {
            0 => vec![transfer(&cfg, 0, 1, public(100), 1000)],
            1 => vec![transfer(&cfg, 1, 1, public(101), 1000)],
            _ => vec![],
        };
        let packet = make(&sender, chain[i], txs);
        let block = sender
            .admit_growth(&packet, crate::ingress::now().unwrap())
            .unwrap();
        if i < 2 {
            queries.push((hash(b"tx-id", &[&packet.transactions[0]]), block));
        }
        wires.push(packet.encode().unwrap());
        chain.push(block);
    }
    drop(sender);
    for cut in 0..=7 {
        let dir = tempfile::tempdir().unwrap();
        let open = || Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap();
        let mut node = open();
        for (i, wire) in wires.iter().enumerate() {
            let packet = GrowthPacket::decode(wire).unwrap();
            let before = node.active().unwrap();
            let id = node
                .admit_growth(&packet, crate::ingress::now().unwrap())
                .unwrap();
            assert_eq!(id, chain[i + 1]);
            assert_eq!(node.active().unwrap(), before);
            if i < cut {
                assert_eq!(node.activate(id).unwrap(), id);
            }
        }
        read(&node, &chain, &queries, cut, "pending");
        drop(node);
        for phase in ["recover", "reopen"] {
            let node = open();
            read(&node, &chain, &queries, cut, phase);
        }
    }
}

// The same payment may appear at different heights on two retained branches.
// Membership and confirmation refer to an inclusion, while the active account
// history must contain that payment exactly once.
#[test]
#[ignore = "explicit development check of a transfer included on both branches"]
fn growth_confirmation_distinguishes_two_inclusions_of_one_payment() {
    let cfg = settings();
    let dir = tempfile::tempdir().unwrap();
    let open = || Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap();
    let mut node = open();
    let now = 100_000;
    let shared_packet = make(&node, cfg.genesis(), vec![]);
    let shared = admit(&mut node, &shared_packet);
    let sender = public(0);
    let receiver = public(100);
    let balance = |node: &Node, tip, owner| {
        node.growth_account(tip, owner)
            .unwrap()
            .map_or(0, |a| a.balance)
    };
    let initial = [
        balance(&node, shared, sender),
        balance(&node, shared, receiver),
    ];
    assert_eq!(node.next_nonces(&[sender]).unwrap(), vec![1]);
    let payment = transfer(&cfg, 0, 1, receiver, 1000);
    let tx = hash(b"tx-id", &[&payment]);
    let extend = |node: &mut Node, mut parent: Hash, end: u64, inclusion: u64| {
        for h in node.record(parent).unwrap().height + 1..=end {
            let txs = if h == inclusion {
                vec![payment.clone()]
            } else {
                vec![]
            };
            let packet = make(node, parent, txs);
            parent = node.admit_growth(&packet, now).unwrap();
        }
        parent
    };
    let a2 = extend(&mut node, shared, 2, 2);
    let a8 = extend(&mut node, a2, 8, 2);
    assert_eq!(node.activate_observed(a8, now).unwrap(), a8);
    let b4 = extend(&mut node, shared, 4, 4);
    let b9 = extend(&mut node, b4, 9, 4);
    let queries = [(tx, a2), (tx, b4)];
    let debited = balance(&node, a2, sender);
    assert!(initial[0].checked_sub(debited).unwrap() >= 1000);
    let read = |node: &Node, tip: Hash, generation: u64, active: usize, height: u64| {
        let writes = node.db.total_changes();
        assert_eq!(node.active().unwrap(), (tip, generation));
        let nonces = node.next_nonces(&[sender]).unwrap();
        let balances = [balance(node, tip, sender), balance(node, tip, receiver)];
        assert_eq!(nonces, vec![2]);
        assert_eq!(balances, [debited, initial[1] + 1000]);
        let batch = node.confirmations(&queries, now).unwrap();
        let reverse = node.confirmations(&[queries[1], queries[0]], now).unwrap();
        assert_eq!(batch.ancestry_checked, height);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.observations.len(), 2);
        assert_eq!(reverse.observations.len(), 2);
        let mut index = Vec::new();
        for (i, row) in batch.observations.iter().enumerate() {
            let block = queries[i].1;
            let packet = node.growth_packet(block).unwrap();
            assert_eq!(
                packet.transactions.as_slice(),
                std::slice::from_ref(&payment)
            );
            let exact = node.growth_exact_packet_observation(&packet).unwrap();
            let included = [2, 4][i];
            let depth = (i == active).then_some(height - included);
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.included_height, included);
            assert_eq!(row.observed_tip, hex::encode(tip));
            assert_eq!(row.observed_height, height);
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.observed_now, now);
            assert_eq!(row.depth, depth);
            assert_eq!(row.reorged, i != active);
            assert_eq!(row.work_delta.is_some(), i == active);
            assert_eq!(row.confirmed, depth.is_some_and(|d| d >= 6));
            assert!(!row.execution_authority && !row.finalized);
            assert_eq!(exact["generation"], generation);
            assert_eq!(exact["stored_exact"], true);
            assert_eq!(exact["active_chain_member"], i == active);
            assert_eq!(exact["active_depth"], json!(depth));
            assert_eq!(exact["active_work_depth_hex"], json!(row.work_delta));
            assert_eq!(json!(row), json!(reverse.observations[1 - i]));
            index.push(json!([
                exact["stored_exact"],
                exact["generation"],
                exact["active_chain_member"],
                exact["active_depth"],
                exact["active_work_depth_hex"]
            ]));
        }
        assert_eq!(node.active().unwrap(), (tip, generation));
        assert_eq!(node.db.total_changes(), writes);
        json!({"batch":batch,"index":index,"reverse":reverse.observations,"balances":balances,"nonces":nonces})
    };
    let first = read(&node, a8, 2, 0, 8);
    assert_eq!(node.recover().unwrap(), b9);
    let moved = read(&node, b9, 3, 1, 9);
    let b10 = extend(&mut node, b9, 10, 4);
    assert_eq!(node.activate_observed(b10, now).unwrap(), b10);
    let confirmed = read(&node, b10, 4, 1, 10);
    let a11 = extend(&mut node, a8, 11, 2);
    let pending = read(&node, b10, 4, 1, 10);
    assert_eq!(pending, confirmed);
    drop(node);
    let node = open();
    let restored = read(&node, a11, 5, 0, 11);
    drop(node);
    let repeated = read(&open(), a11, 5, 0, 11);
    assert_eq!(restored, repeated);
    let result =
        json!({"initial":initial,"samples":[first,moved,confirmed,pending,restored,repeated]});
    println!("GROWTH_PAYMENT_INCLUSIONS_V1 {result}");
}

// Compare completed callbacks and native results on each side of two SQL page boundaries.
#[test]
#[ignore = "explicit development comparison of PNH1 pages and the PGH2 ancestor walk"]
fn growth_confirmation_matches_legacy_across_header_pages() {
    use serde_json::{json, Value};
    use std::sync::atomic::AtomicU64;

    const NOW: u64 = 100_000;
    const WIDTH: u64 = crate::store::HISTORY_HEADER_BATCH;

    fn read(node: &Node, growth: bool, h: u64, ordered: &[(Hash, Hash)]) -> Value {
        let active = node.active().unwrap();
        let writes = node.db.total_changes();
        let mut queries = ordered.to_vec();
        queries.rotate_left(1); // Two different transactions in block 1 straddle the other queries.
        let mut ends = Vec::new();
        let ancestors = AtomicU64::new(0);
        let bodies = AtomicUsize::new(0);
        let before = node.history_read_counters();
        let batch = if growth {
            node.growth_confirmations_with_progress(&queries, NOW, &|point| {
                match point {
                    GrowthProgress::ConfirmationAncestor { index } => {
                        assert_eq!(ancestors.fetch_add(1, Ordering::SeqCst), index);
                    }
                    GrowthProgress::ConfirmationBody { index } => {
                        assert_eq!(bodies.fetch_add(1, Ordering::SeqCst), index);
                    }
                    _ => {}
                }
                Ok(())
            })
        } else {
            node.confirmations_with_progress(&queries, NOW, &mut |checked| {
                if checked > 0 {
                    ends.push(checked);
                }
                Ok(())
            })
        }
        .unwrap();
        let after = node.history_read_counters();
        let pages = after.header_link_queries - before.header_link_queries;
        let bytes = after.header_trace_bytes - before.header_trace_bytes;
        if growth {
            assert_eq!(ancestors.load(Ordering::SeqCst), h + 1); // Includes EOF.
            assert_eq!(bodies.load(Ordering::SeqCst), batch.distinct_bodies_checked);
        } else {
            assert_eq!(pages, h.div_ceil(WIDTH));
            assert_eq!(
                bytes,
                h * (node.settings().packet_header_length() as u64 + 32)
            );
            assert_eq!(
                ends,
                (1..=pages).map(|i| (i * WIDTH).min(h)).collect::<Vec<_>>()
            );
        }
        assert_eq!(batch.ancestry_checked, h);
        assert_eq!(batch.distinct_bodies_checked + 1, queries.len());
        assert_eq!(batch.observations.len(), queries.len());
        for (row, (tx, block)) in batch.observations.iter().zip(&queries) {
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(block));
            assert_eq!(row.included_height, node.record(*block).unwrap().height);
            assert_eq!(row.observed_tip, hex::encode(active.0));
            assert_eq!(row.active_generation, active.1);
            assert_eq!(row.observed_height, h);
            assert_eq!(row.depth, Some(h - row.included_height));
            assert_eq!(row.observed_now, NOW);
            assert!(!row.reorged && !row.finalized && !row.execution_authority);
        }
        assert_eq!(
            json!(batch),
            json!(node.confirmations(&queries, NOW).unwrap())
        );
        assert_eq!(node.active().unwrap(), active);
        assert_eq!(node.db.total_changes(), writes);
        json!({"batch":batch, "ends":ends, "header_link_queries":pages, "header_trace_bytes":bytes,
               "ancestor_callbacks":ancestors.load(Ordering::SeqCst),"body_callbacks":bodies.load(Ordering::SeqCst)})
    }

    fn history(growth: bool) -> Vec<Value> {
        let dir = tempfile::tempdir().unwrap();
        let cfg = if growth { settings() } else { base_settings() };
        let open = || {
            if growth {
                Node::open_with_permanent_account_growth_v2(dir.path(), cfg.clone()).unwrap()
            } else {
                Node::open(dir.path(), cfg.clone(), 1).unwrap()
            }
        };
        let mut node = open();
        let mut tip = cfg.genesis();
        let mut queries = Vec::new();
        let mut result = Vec::new();
        let pay = |from, nonce| transfer(&cfg, from, nonce, public(100 + from), 1000);
        for h in 1..=129 {
            let txs = match h {
                1 => vec![pay(0, 1), pay(1, 1)],
                2 => vec![pay(2, 1)],
                58 => vec![pay(0, 2)],
                59 => vec![pay(1, 2)],
                64 => vec![pay(0, 3)],
                65 => vec![pay(1, 3)],
                66 => vec![pay(2, 2)],
                _ => vec![],
            };
            let ids: Vec<_> = txs.iter().map(|tx| hash(b"tx-id", &[tx])).collect();
            tip = if growth {
                let packet = make(&node, tip, txs);
                node.admit_growth(&packet, NOW).unwrap()
            } else {
                let packet = node
                    .make_consensus_maintenance(tip, txs, public(3), 1 + 10 * h, 4096)
                    .unwrap();
                node.admit(&packet, NOW).unwrap()
            };
            assert_eq!(node.activate_observed(tip, NOW).unwrap(), tip);
            queries.extend(ids.into_iter().map(|tx| (tx, tip)));
            if matches!(h,63..=65 | 128..=129) {
                result.push(read(&node, growth, h, &queries));
            }
        }
        drop(node);
        let cold = read(&open(), growth, 129, &queries);
        assert_eq!(result.last(), Some(&cold));
        result.push(cold);
        result
    }

    let pnh = history(false);
    let pgh = history(true);
    assert_eq!(pnh.len(), 6);
    assert_eq!(pgh.len(), 6);
    for (a, b) in pnh.iter().zip(&pgh) {
        let mut a = a["batch"].clone();
        let mut b = b["batch"].clone();
        for (x, y) in a["observations"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .zip(b["observations"].as_array_mut().unwrap())
        {
            for key in [
                "transaction",
                "included_block",
                "observed_tip",
                "network",
                "parameters",
                "genesis",
            ] {
                assert_ne!(
                    x.as_object_mut().unwrap().remove(key).unwrap(),
                    y.as_object_mut().unwrap().remove(key).unwrap()
                );
            }
        }
        assert_eq!(a, b);
    }
    println!(
        "GROWTH_CONFIRMATION_PAGES_V1 {}",
        json!({"pnh1":pnh,"pgh2":pgh})
    );
}

// Count completed, bounded PNP2 SELECTs only inside the call on this thread.
// Two requests share the first inclusion, with a different body in between.
#[test]
fn growth_confirmation_packet_reads_follow_one_snapshot() {
    use serde_json::{json, Value};
    const NOW: u64 = 100_000;
    const LOADS_PER_BODY: usize = 1;

    fn observe(node: &Node, queries: &[(Hash, Hash)]) -> Value {
        let before = rows(&node.db);
        let active = node.active().unwrap();
        let lengths = [queries[0].1, queries[1].1]
            .map(|id| node.growth_packet(id).unwrap().encode().unwrap().len());
        let call = |stop: Option<GrowthProgress>| {
            let events = Mutex::new(Vec::new());
            let writes = node.db.total_changes();
            assert!(node.db.is_autocommit());
            assert_eq!(CONFIRMATION_PACKET_READS.replace(Some((0, 0))), None);
            let result = node.growth_confirmations_with_progress(queries, NOW, &|point| {
                events.lock().unwrap().push(point);
                if Some(point) == stop {
                    return Err("CONFIRMATION_CANCELLED".into());
                }
                Ok(())
            });
            let loads = CONFIRMATION_PACKET_READS.take().unwrap();
            assert!(node.db.is_autocommit());
            assert_eq!(node.db.total_changes(), writes);
            assert_eq!(node.active().unwrap(), active);
            (result, events.into_inner().unwrap(), loads)
        };
        let (result, events, loads) = call(None);
        let batch = result.unwrap();
        let all = (
            2 * LOADS_PER_BODY,
            LOADS_PER_BODY * lengths.iter().sum::<usize>(),
        );
        assert_eq!(loads, all);
        assert_eq!(batch.distinct_bodies_checked, 2);
        assert_eq!(batch.observations.len(), queries.len());
        for (row, (tx, id)) in batch.observations.iter().zip(queries) {
            assert_eq!(row.transaction, hex::encode(tx));
            assert_eq!(row.included_block, hex::encode(id));
        }
        let first = (LOADS_PER_BODY, LOADS_PER_BODY * lengths[0]);
        let mut stops = vec![];
        for (stop, expected) in [
            (GrowthProgress::ObservationDelta, (1, lengths[0])),
            (GrowthProgress::ConfirmationBody { index: 1 }, first),
            (GrowthProgress::ConfirmationAncestor { index: 1 }, all),
            (GrowthProgress::ObservationReady, all),
        ] {
            let (result, stopped, reads) = call(Some(stop));
            let error = result.unwrap_err().to_string();
            assert_eq!(error, "CONFIRMATION_CANCELLED");
            let index = events.iter().position(|p| *p == stop).unwrap();
            assert_eq!(stopped, events[..=index]);
            assert_eq!(reads, expected);
            stops.push(json!({"at":format!("{stop:?}"),"events":stopped.len(),"reads":reads,"error":error}));
        }
        assert_eq!(
            json!(batch),
            json!(node.confirmations(queries, NOW).unwrap())
        );
        assert_eq!(rows(&node.db), before);
        json!({"batch":batch, "lengths":lengths, "reads":loads, "stops":stops,
            "events":events.len(), "order":hex::encode(hash(b"test-growth-progress", &[format!("{events:?}").as_bytes()]))})
    }

    let (dir, settings, mut node, first, ids) = confirmed_growth_fixture(true);
    let tx = transfer(&settings, 2, 1, public(102), 1000);
    let id = hash(b"tx-id", &[&tx]);
    let next = make(&node, node.active().unwrap().0, vec![tx]);
    let second = admit(&mut node, &next);
    let queries = [(ids[1], first), (id, second), (ids[0], first)];
    let hot = observe(&node, &queries);
    drop(node);
    let reopened = Node::open_with_permanent_account_growth_v2(dir.path(), settings).unwrap();
    let cold = observe(&reopened, &queries);
    assert_eq!(hot, cold);
    println!(
        "GROWTH_CONFIRMATION_PACKET_READS {}",
        json!({"hot":hot,"cold":cold})
    );
}

// Exercise the real development wall-clock entry, independently of fixture
// header time. The source and receiving stores never share a state directory.
#[test]
fn receiver_wall_clock_and_reopened_history_across_profiles() {
    use std::time::{Instant, SystemTime, UNIX_EPOCH};

    struct Timeline {
        epoch: Instant,
        events: Vec<serde_json::Value>,
    }
    impl Timeline {
        fn stamp(&self) -> [u64; 3] {
            let lo = self.epoch.elapsed().as_nanos();
            let unix = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
            let hi = self.epoch.elapsed().as_nanos();
            [lo, unix.as_nanos(), hi].map(|n| u64::try_from(n).unwrap())
        }
        fn observed<T>(&mut self, name: &str, action: impl FnOnce(u64) -> T) -> T {
            let before = self.stamp();
            let seconds = crate::ingress::now().unwrap();
            let entered = self.stamp();
            let value = action(seconds);
            let done = self.stamp();
            self.events
                .push(json!([name, before, seconds, entered, done]));
            value
        }
        fn unclocked<T>(&mut self, name: &str, action: impl FnOnce() -> T) -> T {
            let before = self.stamp();
            let value = action();
            let done = self.stamp();
            self.events.push(json!([name, before, null, null, done]));
            value
        }
    }

    let mut timeline = Timeline {
        epoch: Instant::now(),
        events: Vec::new(),
    };
    for owner in ["legacy-v2", "authenticated-v1", "growth-v2"] {
        let growth = owner == "growth-v2";
        let cfg = if growth {
            settings()
        } else {
            Settings::development(Some(1)).unwrap()
        };
        let open = |path: &std::path::Path| {
            match owner {
                "growth-v2" => {
                    Node::open_with_permanent_account_growth_v2_and_workers(path, cfg.clone(), 1)
                }
                "authenticated-v1" => Node::open_with_authenticated_state(path, cfg.clone(), 1),
                _ => Node::open(path, cfg.clone(), 1),
            }
            .unwrap()
        };
        let source = tempfile::tempdir().unwrap();
        let sink = tempfile::tempdir().unwrap();
        let mut sender = open(source.path());
        let mut receiver = timeline.unclocked("open", || open(sink.path()));
        let mut tip = cfg.genesis();
        let mut queries = Vec::new();
        for height in 1..=55_u64 {
            // Same development timestamps as growth_receiver_fixture_packet.
            // The two members cross opposite threshold orders at 16 and 32.
            let logical = match height {
                1..=15 => 1 + height,
                16..=31 => 161 + (height - 16) * 40,
                _ => 761 + (height - 31) * 10,
            };
            let txs = match height {
                15 => vec![transfer(&cfg, 0, 1, public(100), 1000)],
                31 => vec![transfer(&cfg, 1, 1, public(101), 1000)],
                _ => vec![],
            };
            let member = txs.first().map(|tx| hash(b"tx-id", &[tx]));
            let (bytes, id, target) = if growth {
                let p = sender
                    .make_growth_consensus_maintenance(tip, txs, public(3), logical, 4096)
                    .unwrap();
                assert_eq!(p.header.ledger.timestamp, logical);
                let id = sender.admit_growth(&p, logical).unwrap();
                (p.encode().unwrap(), id, p.header.ledger.target)
            } else {
                let p = sender.make(tip, txs, public(3), logical, 4096).unwrap();
                assert_eq!(p.header.timestamp, logical);
                let id = sender.admit(&p, logical).unwrap();
                (p.encode().unwrap(), id, p.header.target)
            };
            assert_eq!(sender.activate_observed(id, logical).unwrap(), id);
            let admitted = if growth {
                let p = GrowthPacket::decode(&bytes).unwrap();
                timeline.observed("admit", |now| receiver.admit_growth(&p, now).unwrap())
            } else {
                let p = crate::Packet::decode(&bytes).unwrap();
                timeline.observed("admit", |now| receiver.admit(&p, now).unwrap())
            };
            assert_eq!(admitted, id);
            assert_eq!(receiver.active().unwrap(), (tip, height - 1));
            let active = timeline.observed("activate", |now| {
                receiver.activate_observed(id, now).unwrap()
            });
            assert_eq!(active, id);
            assert_eq!(receiver.active().unwrap(), (id, height));
            let work = receiver.record(id).unwrap().work.bytes();
            assert_eq!(sender.record(id).unwrap().work.bytes(), work);
            if let Some(tx) = member {
                queries.push((tx, id));
            }
            let compare = |node: &Node, clock: &mut Timeline, name: &str| {
                let expected = sender.confirmations(&queries, logical).unwrap();
                clock.observed(name, |now| {
                    let actual = node.confirmations(&queries, now).unwrap();
                    assert_eq!(actual.observations.len(), queries.len());
                    for (v, reference) in actual.observations.iter().zip(&expected.observations) {
                        assert_eq!(v.observed_now, now);
                        assert_eq!(reference.observed_now, logical);
                        assert_eq!(v.observed_height, height);
                        assert_eq!(v.observed_tip, hex::encode(id));
                        assert!(!v.finalized && !v.execution_authority && !v.reorged);
                        let first = match v.included_height {
                            15 => 21,
                            31 => 52,
                            _ => panic!("unexpected inclusion"),
                        };
                        assert_eq!(v.confirmed, height >= first);
                    }
                    let wall = serde_json::to_value(actual).unwrap();
                    let reference = serde_json::to_value(expected).unwrap();
                    // Normalize an independent comparison copy. Log the original views.
                    let mut comparison = wall.clone();
                    for v in comparison["observations"].as_array_mut().unwrap() {
                        v["observed_now"] = json!(logical);
                    }
                    assert_eq!(comparison, reference);
                    json!({"wall": wall, "reference": reference})
                })
            };
            let view = (!queries.is_empty()).then(|| compare(&receiver, &mut timeline, "query"));
            let recheck = if matches!(
                height,
                15 | 16 | 17 | 20 | 21 | 31 | 32 | 37 | 48 | 51 | 52 | 55
            ) {
                timeline.observed("history_before", |now| {
                    receiver.check_observed_history(id, now).unwrap();
                });
                timeline.unclocked("drop", || drop(receiver));
                receiver = timeline.unclocked("reopen", || open(sink.path()));
                assert_eq!(receiver.active().unwrap(), (id, height));
                let recovered = timeline.unclocked("recover", || receiver.recover().unwrap());
                assert_eq!(recovered, id);
                assert_eq!(receiver.active().unwrap(), (id, height));
                timeline.observed("history_after", |now| {
                    receiver.check_observed_history(id, now).unwrap();
                });
                let again = compare(&receiver, &mut timeline, "recheck");
                assert_eq!(again["reference"], view.as_ref().unwrap()["reference"]);
                Some(again)
            } else {
                None
            };
            let row = json!({
                "owner": owner, "height": height, "header_second": logical,
                "parent": hex::encode(tip), "id": hex::encode(id),
                "work": hex::encode(work), "target": hex::encode(target), "bytes": bytes.len(),
                "query": view, "recheck": recheck, "events": std::mem::take(&mut timeline.events)
            });
            println!("PON_WALL_REOPEN {row}");
            tip = id;
        }
    }
}

#[test]
fn growth_receivers_converge_after_opposite_admission_orders_and_restart() {
    // All receivers see the same encoded packets. The sender fixes the two
    // valid histories once. The only variables are order and recovery entry.
    let cfg = settings();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2_and_workers(dir.path(), cfg.clone(), 1).unwrap()
    };
    let source = tempfile::tempdir().unwrap();
    let mut producer = open(&source);
    let genesis = cfg.genesis();
    let initial_packet = make(&producer, genesis, vec![]);
    let shared = admit(&mut producer, &initial_packet);
    let common = producer.growth_packet(shared).unwrap().encode().unwrap();
    let payee = public(100);
    let payer = public(0);
    let payment = transfer(&cfg, 0, 1, payee, 1000);
    let transaction = hash(b"tx-id", &[&payment]);
    let mut branch = |end: u64, at: u64| {
        let mut parent = shared;
        let mut frames = Vec::new();
        for height in 2..=end {
            let txs = if height == at {
                vec![payment.clone()]
            } else {
                vec![]
            };
            let packet = make(&producer, parent, txs);
            parent = producer.admit_growth(&packet, 100_000).unwrap();
            frames.push((parent, packet.encode().unwrap()));
        }
        frames
    };
    let a = branch(11, 2);
    let b = branch(10, 4);
    let q = [(transaction, a[0].0), (transaction, b[2].0)];
    let balance = |node: &Node, tip, account| {
        node.growth_account(tip, account)
            .unwrap()
            .map_or(0, |v| v.balance)
    };
    let paid = [
        balance(&producer, a[0].0, payer),
        balance(&producer, shared, payee) + 1000,
    ];
    let receive = |node: &mut Node, pin: Hash, body: &[u8]| {
        let active = node.active().unwrap();
        let packet = GrowthPacket::decode(body).unwrap();
        let id = node
            .admit_growth(&packet, crate::ingress::now().unwrap())
            .unwrap();
        assert_eq!(id, pin);
        assert_eq!(node.growth_packet(id).unwrap().encode().unwrap(), body);
        assert_eq!(node.active().unwrap(), active);
    };
    let read = |node: &Node, tip: Hash, height: u64, side: usize| {
        let writes = node.db.total_changes();
        let (head, generation) = node.active().unwrap();
        assert_eq!(head, tip);
        let now = crate::ingress::now().unwrap();
        node.check_observed_history(head, now).unwrap();
        let batch = node.confirmations(&q, now).unwrap();
        assert_eq!(batch.observations.len(), 2);
        assert_eq!(node.next_nonces(&[payer]).unwrap(), vec![2]);
        assert_eq!(
            [balance(node, head, payer), balance(node, head, payee)],
            paid
        );
        for (i, row) in batch.observations.iter().enumerate() {
            let depth = (side == i).then_some(height - [2, 4][i]);
            assert_eq!(row.transaction, hex::encode(transaction));
            assert_eq!(row.included_block, hex::encode(q[i].1));
            assert_eq!(row.included_height, [2, 4][i]);
            assert_eq!(row.observed_height, height);
            assert_eq!(row.observed_tip, hex::encode(head));
            assert_eq!(row.observed_now, now);
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.depth, depth);
            assert_eq!(row.confirmed, depth.is_some_and(|d| d >= 6));
            assert_eq!(row.reorged, side != i);
            assert_eq!(row.work_delta.is_some(), side == i);
            assert!(!row.finalized && !row.execution_authority);
        }
        assert_eq!(node.db.total_changes(), writes);
        let active = &batch.observations[side];
        json!({"height":height,"tip":hex::encode(head),"active":side,
            "depth":active.depth,"work":active.work_delta,"confirmed":active.confirmed,
            "included_block":active.included_block,"balances":paid,"nonce":2})
    };
    let mut consensus = None;
    for (b_first, cold) in [(false, false), (true, true), (false, true), (true, false)] {
        let home = tempfile::tempdir().unwrap();
        let mut node = open(&home);
        receive(&mut node, shared, &common);
        let (first, second) = if b_first {
            (&b[..8], &a[..7])
        } else {
            (&a[..7], &b[..8])
        };
        for (pin, body) in first {
            receive(&mut node, *pin, body);
        }
        let head = first.last().unwrap().0;
        assert_eq!(
            node.activate_observed(head, crate::ingress::now().unwrap())
                .unwrap(),
            head
        );
        for (pin, body) in second {
            receive(&mut node, *pin, body);
        }
        let initial = read(
            &node,
            head,
            if b_first { 9 } else { 8 },
            usize::from(b_first),
        );
        let before = node.active().unwrap().1;
        if cold {
            drop(node);
            node = open(&home);
        } else {
            assert_eq!(node.recover().unwrap(), b[7].0);
        }
        let pending = read(&node, b[7].0, 9, 1);
        let after = node.active().unwrap().1;
        assert_eq!(after, before + u64::from(!b_first));
        receive(&mut node, b[8].0, &b[8].1);
        assert_eq!(
            node.activate_observed(b[8].0, crate::ingress::now().unwrap())
                .unwrap(),
            b[8].0
        );
        let confirmed = read(&node, b[8].0, 10, 1);
        for (pin, body) in &a[7..] {
            receive(&mut node, *pin, body);
        }
        assert_eq!(read(&node, b[8].0, 10, 1), confirmed);
        if cold {
            assert_eq!(node.recover().unwrap(), a[9].0);
        } else {
            drop(node);
            node = open(&home);
        }
        let restored = read(&node, a[9].0, 11, 0);
        let end = node.active().unwrap().1;
        assert_eq!(end, after + 2);
        drop(node);
        let reopened = open(&home);
        assert_eq!(read(&reopened, a[9].0, 11, 0), restored);
        assert_eq!(reopened.active().unwrap().1, end);
        let business = json!([pending, confirmed, restored]);
        if let Some(prior) = &consensus {
            assert_eq!(prior, &business);
        } else {
            consensus = Some(business.clone());
        }
        let report = json!({"b_first":b_first,"cold_first":cold,"start":initial,
            "generations":[before,after,end],"business":business});
        println!("PON_RECEIVER_ORDER {report}");
    }
}

#[test]
#[ignore = "explicit 60-store receiver and recovery coverage"]
fn growth_receiver_grid_and_both_recovery_entries() {
    // Use the same two eligible histories for every local receiver.
    let cfg = settings();
    let open = |dir: &tempfile::TempDir| {
        Node::open_with_permanent_account_growth_v2_and_workers(dir.path(), cfg.clone(), 1).unwrap()
    };
    let source = tempfile::tempdir().unwrap();
    let mut producer = open(&source);
    let genesis = cfg.genesis();
    let initial_packet = make(&producer, genesis, vec![]);
    let shared = admit(&mut producer, &initial_packet);
    let common = producer.growth_packet(shared).unwrap().encode().unwrap();
    let payee = public(100);
    let payer = public(0);
    let payment = transfer(&cfg, 0, 1, payee, 1000);
    let transaction = hash(b"tx-id", &[&payment]);
    let mut branch = |end: u64, at: u64| {
        let mut parent = shared;
        let mut frames = Vec::new();
        for height in 2..=end {
            let txs = if height == at {
                vec![payment.clone()]
            } else {
                vec![]
            };
            let packet = make(&producer, parent, txs);
            parent = producer.admit_growth(&packet, 100_000).unwrap();
            frames.push((parent, packet.encode().unwrap()));
        }
        frames
    };
    let a = branch(11, 2);
    let b = branch(10, 4);
    let q = [(transaction, a[0].0), (transaction, b[2].0)];
    let balance = |node: &Node, tip, account| {
        node.growth_account(tip, account)
            .unwrap()
            .map_or(0, |v| v.balance)
    };
    let paid = [
        balance(&producer, a[0].0, payer),
        balance(&producer, shared, payee) + 1000,
    ];
    let receive = |node: &mut Node, pin: Hash, body: &[u8]| {
        let active = node.active().unwrap();
        let packet = GrowthPacket::decode(body).unwrap();
        let id = node
            .admit_growth(&packet, crate::ingress::now().unwrap())
            .unwrap();
        assert_eq!(id, pin);
        assert_eq!(node.growth_packet(id).unwrap().encode().unwrap(), body);
        assert_eq!(node.active().unwrap(), active);
        id
    };
    let read = |node: &Node, tip: Hash, height: u64, side: usize, expected_generation: u64| {
        let writes = node.db.total_changes();
        let (head, generation) = node.active().unwrap();
        assert_eq!((head, generation), (tip, expected_generation));
        let now = crate::ingress::now().unwrap();
        node.check_observed_history(head, now).unwrap();
        let batch = node.confirmations(&q, now).unwrap();
        assert_eq!(batch.observations.len(), 2);
        let nonce = node.next_nonces(&[payer]).unwrap();
        assert_eq!(nonce, vec![2]);
        assert_eq!(batch.ancestry_checked, height);
        assert_eq!(batch.distinct_bodies_checked, 2);
        let reverse = node.confirmations(&[q[1], q[0]], now).unwrap();
        assert_eq!(reverse.observations.len(), 2);
        let balances = [balance(node, head, payer), balance(node, head, payee)];
        assert_eq!(balances, paid);
        for (i, row) in batch.observations.iter().enumerate() {
            let depth = (side == i).then_some(height - [2, 4][i]);
            assert_eq!(row.transaction, hex::encode(transaction));
            assert_eq!(json!(row), json!(reverse.observations[1 - i]));
            assert_eq!(row.included_block, hex::encode(q[i].1));
            assert_eq!(row.included_height, [2, 4][i]);
            assert_eq!(row.observed_height, height);
            assert_eq!(row.observed_tip, hex::encode(head));
            assert_eq!(row.observed_now, now);
            assert_eq!(row.active_generation, generation);
            assert_eq!(row.depth, depth);
            assert_eq!(row.confirmed, depth.is_some_and(|d| d >= 6));
            assert_eq!(row.reorged, side != i);
            assert_eq!(row.work_delta.is_some(), side == i);
            assert!(!row.finalized && !row.execution_authority);
        }
        assert_eq!(node.db.total_changes(), writes);

        json!({"batch":batch,"balances":balances,"nonces":nonce})
    };
    // Each word visits a row or column of the 7 by 8 admission grid.
    // The two outer paths are shared. The central cut has 15 edges.
    let mut routes = Vec::new();
    for i in 0..=7 {
        routes.push(format!(
            "{}{}{}",
            "A".repeat(i),
            "B".repeat(8),
            "A".repeat(7 - i)
        ));
    }
    for j in 1..8 {
        routes.push(format!(
            "{}{}{}",
            "B".repeat(j),
            "A".repeat(7),
            "B".repeat(8 - j)
        ));
    }
    let mut edges = std::collections::BTreeSet::new();
    let mut runs = 0;
    for route in routes {
        for (cold_one, cold_two) in [(false, false), (false, true), (true, false), (true, true)] {
            let home = tempfile::tempdir().unwrap();
            let mut node = open(&home);
            receive(&mut node, shared, &common);
            assert_eq!(node.active().unwrap(), (genesis, 0));
            let mut trace = Vec::new();
            let (mut i, mut j) = (0, 0);
            let mut first = None;
            for step in route.bytes() {
                edges.insert((i, j, step));
                let (pin, body) = match step {
                    b'A' => {
                        i += 1;
                        &a[i - 1]
                    }
                    b'B' => {
                        j += 1;
                        &b[j - 1]
                    }
                    _ => unreachable!(),
                };
                let id = receive(&mut node, *pin, body);
                if first.is_none() && (i == 7 || j == 8) {
                    assert_eq!(
                        node.activate_observed(id, crate::ingress::now().unwrap())
                            .unwrap(),
                        id
                    );
                    first = Some(id);
                }
                let (tip, generation) = node.active().unwrap();
                assert_eq!(
                    (tip, generation),
                    (first.unwrap_or(genesis), u64::from(first.is_some()))
                );
                trace.push(json!([hex::encode(id), hex::encode(tip), generation]));
            }
            assert_eq!((i, j), (7, 8));
            let (head, height, side) = if route.ends_with('B') {
                (a[6].0, 8, 0)
            } else {
                (b[7].0, 9, 1)
            };
            assert_eq!(first, Some(head));
            let start = read(&node, head, height, side, 1);
            if cold_one {
                drop(node);
                node = open(&home);
            } else {
                assert_eq!(node.recover().unwrap(), b[7].0);
            }
            let after = 1 + u64::from(side == 0);
            let pending = read(&node, b[7].0, 9, 1, after);
            receive(&mut node, b[8].0, &b[8].1);
            assert_eq!(
                node.activate_observed(b[8].0, crate::ingress::now().unwrap())
                    .unwrap(),
                b[8].0
            );
            let confirmed = read(&node, b[8].0, 10, 1, after + 1);
            for (pin, body) in &a[7..] {
                receive(&mut node, *pin, body);
            }
            let held = read(&node, b[8].0, 10, 1, after + 1);
            if cold_two {
                drop(node);
                node = open(&home);
            } else {
                assert_eq!(node.recover().unwrap(), a[9].0);
            }
            let restored = read(&node, a[9].0, 11, 0, after + 2);
            drop(node);
            let last = open(&home);
            let reopened = read(&last, a[9].0, 11, 0, after + 2);
            let writes = last.db.total_changes();
            assert_eq!(
                last.growth_packet(shared).unwrap().encode().unwrap(),
                common
            );
            for (pin, body) in a.iter().chain(&b) {
                assert_eq!(&last.growth_packet(*pin).unwrap().encode().unwrap(), body);
            }
            assert_eq!(last.db.total_changes(), writes);
            let report = json!({"route":route,"cold":[cold_one,cold_two],"trace":trace,
            "views":[start,pending,confirmed,held,restored,reopened]});
            println!("PON_RECEIVER_GRID {report}");
            runs += 1;
        }
    }
    assert_eq!((runs, edges.len()), (60, 127));
}

// Record the ingress second independently from the end of confirmation.
// The optional edge alignment schedules the caller only. The callback does not wait.
#[test]
#[ignore = "explicit development observation at local second boundaries"]
fn growth_confirmation_reports_ingress_second_through_recovery() {
    use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
    let cfg = settings();
    let dir = tempfile::tempdir().unwrap();
    let open = || {
        Node::open_with_permanent_account_growth_v2_and_workers(dir.path(), cfg.clone(), 1).unwrap()
    };
    let mut receiver = open();
    let mut tip = cfg.genesis();
    let mut queries = Vec::new();
    for i in 0..7 {
        let txs = match i {
            0 => vec![transfer(&cfg, 0, 1, public(100), 1000)],
            1 => vec![transfer(&cfg, 1, 1, public(101), 1000)],
            _ => vec![],
        };
        let packet = make(&receiver, tip, txs);
        let block = receiver
            .admit_growth(&packet, crate::ingress::now().unwrap())
            .unwrap();
        if i < 2 {
            queries.push((hash(b"tx-id", &[&packet.transactions[0]]), block));
        }
        assert_eq!(
            receiver
                .activate_observed(block, crate::ingress::now().unwrap())
                .unwrap(),
            block
        );
        tip = block;
    }
    let epoch = Instant::now();
    let mono = || u64::try_from(epoch.elapsed().as_nanos()).unwrap();
    let stamp = || {
        let lo = mono();
        let wall = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        [lo, u64::try_from(wall.as_nanos()).unwrap(), mono()]
    };
    let baseline = receiver.confirmations(&queries, 100_000).unwrap();
    let phase_read = |node: &Node, phase: &str| {
        let calibration: Vec<_> = (0..64).map(|_| stamp()).collect();
        let active = node.active().unwrap();
        let writes = node.db.total_changes();
        assert_eq!(active, (tip, 7));
        for lead in [0_u64, 2_000_000, 500_000] {
            let events = Mutex::new(Vec::new());
            if lead > 0 {
                let wait = 1_000_000_000 - stamp()[1] % 1_000_000_000;
                std::thread::sleep(Duration::from_nanos(wait.saturating_sub(lead)));
            }
            let lo = mono();
            let sec = crate::ingress::now().unwrap();
            let hi = mono();
            let batch = node
                .growth_confirmations_with_progress(&queries, sec, &|point| {
                    let (label, index) = match point {
                        GrowthProgress::BeforeObservation => ("entry", 0),
                        GrowthProgress::ConfirmationBody { index } => {
                            ("body", u64::try_from(index).unwrap())
                        }
                        GrowthProgress::ConfirmationAncestor { index } => ("ancestor", index),
                        GrowthProgress::ObservationReady => ("ready", 0),
                        _ => return Ok(()),
                    };
                    events.lock().unwrap().push((label, index, stamp()));
                    Ok(())
                })
                .unwrap();
            let returned = stamp();
            let events = events.into_inner().unwrap();
            assert_eq!(events.len(), 12);
            assert_eq!(events[0].0, "entry");
            assert_eq!(events[11].0, "ready");
            assert_eq!(batch.ancestry_checked, 7);
            assert_eq!(batch.distinct_bodies_checked, 2);
            assert_eq!(batch.observations.len(), 2);
            assert_eq!(node.active().unwrap(), active);
            assert_eq!(node.db.total_changes(), writes);
            assert!(node.db.is_autocommit());
            let mut normalized = json!(batch);
            for (i, row) in batch.observations.iter().enumerate() {
                assert_eq!(row.observed_now, sec);
                assert_eq!(row.confirmed, i == 0);
                assert!(!row.finalized && !row.execution_authority && !row.reorged);
                normalized["observations"][i]["observed_now"] = json!(100_000);
            }
            assert_eq!(normalized, json!(baseline));
            let row = json!({"phase":phase, "lead":lead,"calibration":calibration,
                "ingress":[lo,sec,hi],"events":events,"returned":returned,"batch":batch,"baseline":baseline});
            println!("GROWTH_INGRESS_TRACE {row}");
        }
    };
    phase_read(&receiver, "active");
    drop(receiver);
    let mut restored = open();
    phase_read(&restored, "reopened");
    assert_eq!(restored.recover().unwrap(), tip);
    phase_read(&restored, "recovered");
}

// Compare immediate recover with recovery at open after the writer has exited.
// No observation from the writer is passed to the next reader as an input.
#[test]
#[ignore = "explicit development comparison of store recovery in fresh processes"]
fn pending_suffix_in_fresh_processes_matches_explicit_recovery() {
    use std::fs;
    use std::process::Command;
    use std::time::Instant;

    const CASE: &str = "store::growth::tests::confirmation::pending_suffix_in_fresh_processes_matches_explicit_recovery";
    const ROOT: &str = "TRNM_TEST_SUFFIX_PROFILES";
    const PHASE: &str = "TRNM_TEST_SUFFIX_PHASE";
    if std::env::var_os(ROOT).is_none() {
        let dir = tempfile::tempdir().unwrap();
        for phase in ["prepare", "reopen", "repeat"] {
            let result = Command::new(std::env::current_exe().unwrap())
                .args([
                    CASE,
                    "--ignored",
                    "--exact",
                    "--nocapture",
                    "--test-threads=1",
                ])
                .env(ROOT, dir.path())
                .env(PHASE, phase)
                .output()
                .unwrap();
            let stdout = String::from_utf8(result.stdout).unwrap();
            assert!(
                result.status.success(),
                "{phase}: {stdout} {}",
                String::from_utf8_lossy(&result.stderr)
            );
            assert!(stdout.contains("test result: ok. 1 passed;"));
            let rows: Vec<_> = stdout
                .lines()
                .filter_map(|line| line.split_once("SUFFIX_FRESH_CHILD "))
                .collect();
            assert_eq!(rows.len(), if phase == "prepare" { 24 } else { 48 });
            for (_, row) in rows {
                println!("SUFFIX_FRESH {row}");
            }
        }
        return;
    }

    let dir = std::path::PathBuf::from(std::env::var_os(ROOT).unwrap());
    let phase = std::env::var(PHASE).unwrap();
    assert!(matches!(phase.as_str(), "prepare" | "reopen" | "repeat"));
    let prepare = phase == "prepare";
    let start = Instant::now();
    let stamp = || u64::try_from(start.elapsed().as_nanos()).unwrap();
    for profile in ["legacy-v2", "authenticated-v1", "growth-v2"] {
        let growth = profile == "growth-v2";
        let cfg = if growth {
            settings()
        } else {
            Settings::development(Some(1)).unwrap()
        };
        let open = |path: &std::path::Path| {
            match profile {
                "growth-v2" => {
                    Node::open_with_permanent_account_growth_v2_and_workers(path, cfg.clone(), 1)
                }
                "authenticated-v1" => Node::open_with_authenticated_state(path, cfg.clone(), 1),
                _ => Node::open(path, cfg.clone(), 1),
            }
            .unwrap()
        };
        let manifest = dir.join(format!("{profile}.json"));
        let mut packets = Vec::new();
        type Bindings = (Vec<Hash>, Vec<(Hash, Hash)>);
        let (chain, queries): Bindings = if prepare {
            let src = dir.join(format!("{profile}-source"));
            fs::create_dir(&src).unwrap();
            let mut sender = open(&src);
            let mut chain = vec![cfg.genesis()];
            let mut queries = Vec::new();
            for i in 0..7 {
                let txs = match i {
                    0 => vec![transfer(&cfg, 0, 1, public(100), 1000)],
                    1 => vec![transfer(&cfg, 1, 1, public(101), 1000)],
                    _ => vec![],
                };
                let member = txs.first().map(|b| hash(b"tx-id", &[b]));
                let logical = 2 + i as u64;
                let (body, id) = if growth {
                    let p = sender
                        .make_growth_consensus_maintenance(chain[i], txs, public(3), logical, 4096)
                        .unwrap();
                    (
                        p.encode().unwrap(),
                        sender.admit_growth(&p, logical).unwrap(),
                    )
                } else {
                    let p = sender
                        .make(chain[i], txs, public(3), logical, 4096)
                        .unwrap();
                    (p.encode().unwrap(), sender.admit(&p, logical).unwrap())
                };
                assert_eq!(sender.activate_observed(id, logical).unwrap(), id);
                if let Some(tx) = member {
                    queries.push((tx, id));
                }
                packets.push(body);
                chain.push(id);
            }
            fs::write(&manifest, serde_json::to_vec(&(&chain, &queries)).unwrap()).unwrap();
            (chain, queries)
        } else {
            serde_json::from_slice(&fs::read(&manifest).unwrap()).unwrap()
        };
        assert_eq!(chain.len(), 8);
        assert_eq!(queries.len(), 2);
        for cut in 0..=7 {
            for method in ["explicit", "cold"] {
                let path = dir.join(format!("{profile}-{cut}-{method}"));
                if prepare {
                    fs::create_dir(&path).unwrap();
                } else {
                    assert!(path.is_dir());
                }
                let opening = stamp();
                let mut node = open(&path);
                let opened = stamp();
                if prepare {
                    for (i, body) in packets.iter().enumerate() {
                        let now = crate::ingress::now().unwrap();
                        let id = if growth {
                            node.admit_growth(&GrowthPacket::decode(body).unwrap(), now)
                        } else {
                            node.admit(&crate::Packet::decode(body).unwrap(), now)
                        }
                        .unwrap();
                        assert_eq!(id, chain[i + 1]);
                        if i < cut {
                            assert_eq!(
                                node.activate_observed(id, crate::ingress::now().unwrap())
                                    .unwrap(),
                                id
                            );
                        }
                    }
                    assert_eq!(node.active().unwrap(), (chain[cut], cut as u64));
                    if method == "cold" {
                        continue;
                    }
                    assert_eq!(node.recover().unwrap(), chain[7]);
                }
                let recovered = stamp();
                let generation = 7.min(cut + 1) as u64;
                assert_eq!(node.active().unwrap(), (chain[7], generation));
                let writes = node.db.total_changes();
                let before = stamp();
                let now = crate::ingress::now().unwrap();
                let sampled = stamp();
                let batch = node.confirmations(&queries, now).unwrap();
                let after = stamp();
                assert_eq!(batch.observations.len(), 2);
                assert_eq!(batch.ancestry_checked, 7);
                assert_eq!(batch.distinct_bodies_checked, 2);
                for (i, row) in batch.observations.iter().enumerate() {
                    assert_eq!(row.observed_tip, hex::encode(chain[7]));
                    assert_eq!(row.observed_now, now);
                    assert_eq!(row.active_generation, generation);
                    assert_eq!(row.depth, Some(6 - i as u64));
                    assert_eq!(row.confirmed, i == 0);
                    assert!(!row.reorged && !row.execution_authority && !row.finalized);
                }
                assert_eq!(node.db.total_changes(), writes);
                assert_eq!(node.active().unwrap(), (chain[7], generation));
                let row = json!({"profile":profile,"phase":phase,"pid":std::process::id(),"cut":cut,
                    "method":method,"now":now,"marks":[opening,opened,recovered,before,sampled,after],"batch":batch});
                let mut view = json!(batch);
                for v in view["observations"].as_array_mut().unwrap() {
                    v["observed_now"] = json!(0);
                }
                let expected = dir.join(format!("{profile}-{cut}.json"));
                if prepare {
                    fs::write(expected, serde_json::to_vec(&view).unwrap()).unwrap();
                } else {
                    let prior: serde_json::Value =
                        serde_json::from_slice(&fs::read(expected).unwrap()).unwrap();
                    assert_eq!(view, prior);
                }
                println!("SUFFIX_FRESH_CHILD {row}");
            }
        }
    }
}
