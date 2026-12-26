// Local business policies observing unchanged native confirmations.
fn small_work(s: &str) -> u64 {
    let bytes: [u8; 64] = hex::decode(s).unwrap().try_into().unwrap();
    assert!(bytes[..56].iter().all(|n| *n == 0));
    u64::from_be_bytes(bytes[56..].try_into().unwrap())
}

fn observe(node: &Node, queries: &[(Hash, Hash)]) -> Value {
    let (tip, h) = node.active().unwrap();
    let clock = 1 + 10 * h;
    let r = node.confirmations(queries, clock).unwrap();
    assert_eq!(r.observations.len(), queries.len());
    let mut rows = Vec::new();
    for (x, (tx, block)) in r.observations.iter().zip(queries) {
        assert_eq!(x.transaction, hex::encode(tx));
        assert_eq!(x.included_block, hex::encode(block));
        assert_eq!(x.observed_tip, hex::encode(tip));
        assert_eq!(x.observed_now, clock);
        assert_eq!(x.observed_height, h);
        assert_eq!(x.active_generation, h);
        assert_eq!(x.policy, "installed-depth-and-required-work");
        assert!(!x.reorged && !x.finalized && !x.execution_authority);
        rows.push(json!([
            x.included_height,
            x.depth.unwrap(),
            small_work(x.work_delta.as_ref().unwrap()),
            small_work(&x.required_work_delta),
            x.confirmed
        ]));
    }
    json!({"tip":hex::encode(tip),"height":h,"clock":clock,"ancestry":r.ancestry_checked,
           "bodies":r.distinct_bodies_checked,"items":rows})
}
fn outcome(
    node: &mut Node,
    budgets: &mut NativeBudgetStoreV1,
    owner: &mut CellVersionRetentionStoreV3,
    cache: &CellStoreV1,
    req: &NativeCellVersionRetentionRequestV3,
) -> Value {
    let before = state(node, budgets, owner);
    let call = node.retain_native_cell_version(budgets, owner, cache, req.clone(), deadline());
    let v = match call {
        Ok(r) => {
            assert!(r.target.acknowledged && !r.target.retired && r.effect == req.claim.subject);
            read_complete(owner, req);
            json!({"read":651,"replay":format!("{:?}",r.replay),"receipt":hex::encode(r.target_receipt)})
        }
        Err(e) => {
            assert_eq!(before, state(node, budgets, owner));
            assert!(owner
                .verify_version(req.contract.operation, deadline())
                .is_err());
            json!({"read":0,"error":e.to_string()})
        }
    };
    let h = node.active().unwrap().1;
    let service = owner.service_set(h, h + 1, deadline()).is_ok();
    json!({"result":v,"service":service,"ledger":state(node,budgets,owner)})
}

fn main() {
    let mode = env::args().nth(1).unwrap();
    let start = env::args().nth(3).unwrap().parse::<u64>().unwrap();
    let q = env::args().nth(4).unwrap().parse::<usize>().unwrap();
    let root = env::current_dir().unwrap();
    let mut node = open(&root.join("node"));
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let mut budgets =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let req = request(&owner, minimum);
    if mode == "offline" {
        assert!(!root.join("source").exists());
        let cache = CellStoreV1::open(&root.join("empty.sqlite"), cache_config()).unwrap();
        let queries: Vec<(Hash, Hash)> =
            serde_json::from_slice(&fs::read("questions").unwrap()).unwrap();
        let observation = observe(&node, &queries);
        let read = outcome(&mut node, &mut budgets, &mut owner, &cache, &req);
        println!("{}", json!({"observation":observation,"read":read}));
        return;
    }
    assert!(mode == "current" || mode == "confirmed");
    assert!((1..=3).contains(&q));
    let cache = CellStoreV1::open_read_only(&root.join("source/version-cache.sqlite")).unwrap();
    let mut missing = Vec::new();
    for (i, o) in req.contract.objects.iter().enumerate() {
        match owner.reconcile_member(req.contract.operation, o.operation, deadline()) {
            Ok(t) => assert!(t.acknowledged && !t.retired),
            Err(CellErrorV1::Invalid("chunk digest")) => {
                cache.verify_complete(&o.manifest).unwrap();
                missing.push(i);
            }
            Err(e) => panic!("unexpected member {e}"),
        }
    }
    assert!(!missing.is_empty());
    while node.active().unwrap().1 < start {
        let parent = node.active().unwrap().0;
        mine(&mut node, parent, vec![]);
    }
    let initial = state(&node, &budgets, &owner);
    let mut queries = Vec::new();
    let mut plans = Vec::new();
    let mut identities = Vec::new();
    for group in missing.chunks(q) {
        let nonce = node.next_nonce(public(0)).unwrap();
        let (tasks, packets): (Vec<_>, Vec<_>) = (0..group.len())
            .map(|k| task_packet(&node, nonce + k as u64))
            .unzip();
        let txs: Vec<_> = packets.iter().map(|p| hash(b"tx-id", &[p])).collect();
        let parent = node.active().unwrap().0;
        let block = mine(&mut node, parent, packets);
        assert_eq!(
            node.next_nonce(public(0)).unwrap(),
            nonce + group.len() as u64
        );
        for ((task, tx), &i) in tasks.into_iter().zip(txs).zip(group) {
            let NativeFundingSourceV1::Task(id) = task else {
                panic!("task expected")
            };
            identities.push(json!([
                hex::encode(id),
                hex::encode(tx),
                hex::encode(block)
            ]));
            queries.push((tx, block));
            plans.push(contract_for(&owner, &req, i, task));
        }
    }
    fs::write("questions", serde_json::to_vec(&queries).unwrap()).unwrap();
    let mut observations = Vec::new();
    let mut dispatch = None;
    let mut refusal = None;
    let mut tip_at_decision = None;
    let mut repaired = Vec::new();
    for index in 0..=6 {
        if index != 0 {
            let parent = node.active().unwrap().0;
            mine(&mut node, parent, vec![]);
        }
        let seen = observe(&node, &queries);
        let ready = seen["items"]
            .as_array()
            .unwrap()
            .iter()
            .all(|x| x[4] == true);
        observations.push(seen);
        if dispatch.is_none() && (mode == "current" || ready) {
            tip_at_decision = Some(node.active().unwrap().1);
            for (plan, &i) in plans.iter().zip(&missing) {
                let before = state(&node, &budgets, &owner);
                match node.repair_native_cell_version_member(
                    &mut budgets,
                    &mut owner,
                    &cache,
                    plan.clone(),
                    deadline(),
                ) {
                    Ok(r) => {
                        assert_eq!(r.replay, NativeBudgetReplayV1::New);
                        assert!(r.target.acknowledged && !r.target.retired);
                        repaired.push(req.contract.objects[i].manifest.size());
                    }
                    Err(e) => {
                        assert_eq!(before, state(&node, &budgets, &owner));
                        refusal = Some(e.to_string());
                        break;
                    }
                }
            }
            dispatch = Some(outcome(&mut node, &mut budgets, &mut owner, &cache, &req));
        }
    }
    assert!(dispatch.is_some());
    println!(
        "{}",
        json!({"initial":initial,"transactions":identities,"observations":observations,
        "dispatch_height":tip_at_decision,"repair":repaired,"refusal":refusal,"dispatch":dispatch})
    );
}
