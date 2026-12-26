// External scheduler for a single development publisher and one local owner.
fn main() {
    let root = env::current_dir().unwrap();
    let mut node = open(&root.join("node"));
    let mode = env::args().nth(1).unwrap();
    let start = env::args().nth(3).unwrap().parse::<u64>().unwrap();
    let width = env::args().nth(4).unwrap().parse::<usize>().unwrap();
    assert!(matches!(mode.as_str(), "send" | "guard" | "reopen"));
    assert!((1..=3).contains(&width));
    if mode != "reopen" {
        while node.active().unwrap().1 < start {
            let parent = node.active().unwrap().0;
            mine(&mut node, parent, vec![]);
        }
        assert_eq!(node.active().unwrap().1, start);
    }
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let req = request(&owner, minimum);
    let mut budgets =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let source = root.join("source/version-cache.sqlite");
    let cache = if !source.is_file() {
        assert!(!root.join("source").exists());
        CellStoreV1::open(&root.join("empty.sqlite"), cache_config()).unwrap()
    } else {
        CellStoreV1::open_read_only(&source).unwrap()
    };
    assert!(mode != "reopen" || !source.is_file());
    let before = state(&node, &budgets, &owner);
    let mut missing = Vec::new();
    if mode != "reopen" {
        for (i, object) in req.contract.objects.iter().enumerate() {
            match owner.reconcile_member(req.contract.operation, object.operation, deadline()) {
                Ok(t) => assert!(t.acknowledged && !t.retired),
                Err(CellErrorV1::Invalid("chunk digest")) => {
                    cache.verify_complete(&object.manifest).unwrap();
                    missing.push(i);
                }
                Err(e) => panic!("unexpected member {e}"),
            }
        }
    }
    let mut progress = Vec::new();
    let mut repaired = Vec::new();
    let mut sent = 0;
    let mut failure = None;
    let mut bytes = 0;
    let mut held = false;
    let due = req.contract.repair_deadline_height;
    let fits = missing.is_empty() || start + missing.len().div_ceil(width) as u64 <= due;
    if mode == "guard" && !fits {
        held = true;
    } else {
        'batches: for group in missing.chunks(width) {
            let nonce = node.next_nonce(public(0)).unwrap();
            let (tasks, packets): (Vec<_>, Vec<_>) = (0..group.len())
                .map(|i| task_packet(&node, nonce + i as u64))
                .unzip();
            bytes += packets.iter().map(Vec::len).sum::<usize>();
            let parent = node.active().unwrap().0;
            mine(&mut node, parent, packets);
            assert_eq!(
                node.next_nonce(public(0)).unwrap(),
                nonce + group.len() as u64
            );
            let height = node.active().unwrap().1;
            progress.push(json!([height, group.len()]));
            sent += tasks.len();
            for (&i, task) in group.iter().zip(tasks) {
                let plan = contract_for(&owner, &req, i, task);
                let prior = state(&node, &budgets, &owner);
                let first = match node.repair_native_cell_version_member(
                    &mut budgets,
                    &mut owner,
                    &cache,
                    plan.clone(),
                    deadline(),
                ) {
                    Ok(r) => r,
                    Err(e) => {
                        assert!(height > due, "unexpected refusal {e}");
                        assert_eq!(prior, state(&node, &budgets, &owner));
                        failure = Some(e.to_string());
                        break 'batches;
                    }
                };
                assert!(height <= due && first.target.acknowledged && !first.target.retired);
                assert_eq!(first.replay, NativeBudgetReplayV1::New);
                let charged = state(&node, &budgets, &owner);
                let repeat = node
                    .repair_native_cell_version_member(
                        &mut budgets,
                        &mut owner,
                        &cache,
                        plan,
                        deadline(),
                    )
                    .unwrap();
                assert_eq!(repeat.replay, NativeBudgetReplayV1::Done);
                assert_eq!(repeat.target_receipt, first.target_receipt);
                assert_eq!(charged, state(&node, &budgets, &owner));
                repaired.push(req.contract.objects[i].manifest.size());
            }
        }
    }
    let pre = state(&node, &budgets, &owner);
    let final_call =
        node.retain_native_cell_version(&mut budgets, &mut owner, &cache, req.clone(), deadline());
    let after = state(&node, &budgets, &owner);
    let outcome = match final_call {
        Ok(r) => {
            assert!(r.target.acknowledged && !r.target.retired);
            assert_eq!(r.effect, req.claim.subject);
            read_complete(&mut owner, &req);
            json!({"replay":format!("{:?}",r.replay),"receipt":hex::encode(r.target_receipt),"read":651})
        }
        Err(e) => {
            assert_eq!(pre, after);
            assert!(owner
                .verify_version(req.contract.operation, deadline())
                .is_err());
            json!({"read":0,"error":e.to_string()})
        }
    };
    let h = node.active().unwrap().1;
    let serves = owner.service_set(h, h + 1, deadline()).is_ok();
    let expired = owner
        .inventory(h, deadline())
        .unwrap()
        .usage
        .expired_unretired_versions;
    assert_eq!(after, state(&node, &budgets, &owner));
    println!(
        "{}",
        json!({"missing":missing,"repair":repaired,"sent":sent,
        "blocks":progress,"tx_bytes":bytes,"held":held,"failure":failure,
        "outcome":outcome,"before":before,"after":after,"service":serves,"expired":expired})
    );
}
