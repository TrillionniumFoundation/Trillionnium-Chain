fn price() -> u64 {
    let a = env::args().nth(3).unwrap().parse::<u64>().unwrap();
    assert!(matches!(a, 200 | 323 | 324 | 325 | 343 | 344 | 400));
    a
}

fn balances(node: &Node) -> [u64; 2] {
    [balance(node, public(0)), balance(node, public(1))]
}

fn main() {
    let mode = env::args().nth(1).unwrap();
    let width = env::args().nth(4).unwrap().parse::<usize>().unwrap();
    let gap = env::args().nth(5).unwrap().parse::<u64>().unwrap();
    assert!(matches!(width, 1 | 2 | 4 | 8));
    assert!(matches!(gap, 0 | 10));
    let root = env::current_dir().unwrap();
    let mut node = open(&root.join("node"));
    assert_eq!(terms(), (14, 16));
    if mode == "fund" {
        assert_eq!(balances(&node), [10_000_000, 10_000_000]);
        return prepare_all(&mut node, 4, 0);
    }
    let inputs: Vec<Item> = serde_json::from_slice(&fs::read("funds.json").unwrap()).unwrap();
    assert_eq!(inputs.len(), 4);
    assert!(ready(&sample(&node, &inputs), 4));
    let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("prefix").unwrap()).unwrap();
    let mut owner =
        CellVersionRetentionStoreV3::open(&root.join("owner"), version_config(), minimum).unwrap();
    let mut journal =
        NativeBudgetStoreV1::open(&root.join("journal.sqlite"), config(&node)).unwrap();
    let req = request(&owner, minimum);
    let mut claims: Vec<_> = req.members.iter().map(|x| &x.claim).collect();
    claims.push(&req.claim);
    let mut sources: Vec<_> = req.members.iter().map(|x| x.policy.source).collect();
    sources.push(req.policy.source);
    let mut rows = Vec::new();
    for (i, claim) in claims.iter().enumerate() {
        assert_eq!(sources[i], NativeFundingSourceV1::Task(inputs[i].0));
        assert_eq!(
            claim.monetary_reservation,
            if i < 3 { price() } else { 400 }
        );
        assert_eq!(claim.beneficiary, public(1));
        rows.push(json!([
            hex::encode(claim.claim),
            hex::encode(claim.subject),
            claim.monetary_reservation
        ]));
    }
    if mode == "readback" {
        let before = journal.report().unwrap();
        let mut result = Vec::new();
        for claim in &claims {
            let reading = journal
                .reobserve_native_payment(&mut node, claim.claim)
                .unwrap();
            let old = reading.historical;
            let new = reading.observed;
            assert_eq!(new.subject, claim.subject);
            assert_eq!(new.operation, old.operation);
            assert_eq!(new.beneficiary, public(1));
            assert_eq!(new.beneficiary_credit, claim.monetary_reservation);
            assert_eq!(new.gross_escrow_debit, new.beneficiary_credit);
            assert_eq!(new.anchor.block, old.anchor.block);
            assert_eq!(
                journal
                    .record_native_payment(&mut node, claim.claim, new.operation)
                    .unwrap(),
                NativeBudgetReplayV1::Done
            );
            result.push(json!([
                hex::encode(new.operation),
                new.beneficiary_credit,
                new.anchor.height,
                hex::encode(new.anchor.block)
            ]));
        }
        assert_eq!(journal.report().unwrap(), before);
        println!(
            "{}",
            json!({"balances":balances(&node),"payments":result,"journal":before})
        );
        return;
    }
    assert_eq!(mode, "service");
    assert_eq!(node.active().unwrap().1, 7);
    let before = balances(&node);
    let src = root.join("source/version-cache.sqlite");
    let cache = CellStoreV1::open_read_only(&src).unwrap();
    let held = node
        .retain_native_cell_version(&mut journal, &mut owner, &cache, req.clone(), deadline())
        .unwrap();
    assert!(held.target.acknowledged && !held.target.retired && held.effect == req.claim.subject);
    assert_eq!(held.members.len(), 3);
    assert!(held
        .members
        .iter()
        .all(|m| m.target.acknowledged && !m.target.retired));
    drop(cache);
    let mut reads = Vec::new();
    for h in 7..16 {
        let (tip, height) = node.active().unwrap();
        assert_eq!(height, h);
        if h != gap {
            owner.service_set(h, h + 1, deadline()).unwrap();
            read_complete(&mut owner, &req);
            reads.push(h);
        }
        if h < 15 || gap != 0 {
            mine(&mut node, tip, vec![]);
        }
    }
    assert_eq!(before, balances(&node));
    for claim in &claims {
        if reads.len() == 9 {
            assert_eq!(
                journal
                    .record_resources(
                        claim.claim,
                        NativeResourceOutcomeV1::Positive,
                        Some(claim.resource_reservation.clone())
                    )
                    .unwrap(),
                NativeBudgetReplayV1::New
            );
        } else {
            assert_eq!(
                journal
                    .record_resources(claim.claim, NativeResourceOutcomeV1::Unknown, None)
                    .unwrap(),
                NativeBudgetReplayV1::New
            );
        }
    }
    let charged = journal.report().unwrap();
    if gap != 0 {
        assert_eq!(reads.len(), 8);
        println!(
            "{}",
            json!({"reads":reads,"before":before,"rows":rows,"charged":charged,
            "end":balances(&node),"settlement":null})
        );
        return;
    }
    // Only the isolated development fixture has these senders. Both parties
    // use committed account sequences. No deployment or network endpoints.
    let start0 = node.next_nonce(public(0)).unwrap();
    let start1 = node.next_nonce(public(1)).unwrap();
    let mut txs = Vec::new();
    for (i, c) in claims.iter().enumerate() {
        let mut payload = inputs[i].0.to_vec();
        payload.extend(c.subject);
        txs.push(signed(
            node.settings(),
            1,
            start1 + i as u64,
            4,
            payload.clone(),
        ));
        txs.push(signed(node.settings(), 0, start0 + i as u64, 5, payload));
    }
    assert!(txs.iter().all(|t| t.len() == 223));
    let ops: Vec<_> = txs.iter().map(|t| hash(b"tx-id", &[t])).collect();
    for (i, c) in claims.iter().enumerate() {
        assert!(journal
            .record_native_payment(&mut node, c.claim, ops[2 * i + 1])
            .is_err());
    }
    assert_eq!(charged, journal.report().unwrap());
    let mut queries = Vec::new();
    let mut steps = Vec::new();
    for (j, packets) in txs.chunks(width).enumerate() {
        let parent = node.active().unwrap().0;
        let b = mine(&mut node, parent, packets.to_vec());
        for k in 0..packets.len() {
            queries.push((ops[j * width + k], b));
        }
        let v = observe(&node, &queries);
        steps.push(json!({"now":balances(&node),"observation":v}));
    }
    loop {
        let last = &steps.last().unwrap()["observation"];
        if ready(last, 8) {
            break;
        }
        assert!(node.active().unwrap().1 < 35);
        let tip = node.active().unwrap().0;
        mine(&mut node, tip, vec![]);
        steps.push(json!({"now":balances(&node),"observation":observe(&node,&queries)}));
    }
    assert_eq!(node.next_nonce(public(0)).unwrap(), start0 + 4);
    assert_eq!(node.next_nonce(public(1)).unwrap(), start1 + 4);
    let final_balances = balances(&node);
    let mut money = Vec::new();
    for (i, c) in claims.iter().enumerate() {
        let op = ops[2 * i + 1];
        assert_eq!(
            journal
                .record_native_payment(&mut node, c.claim, op)
                .unwrap(),
            NativeBudgetReplayV1::New
        );
        let pair = journal
            .reobserve_native_payment(&mut node, c.claim)
            .unwrap();
        let obs = pair.observed;
        assert_eq!(obs.operation, op);
        assert_eq!(obs.subject, c.subject);
        assert_eq!(obs.source, sources[i]);
        assert_eq!(obs.beneficiary, c.beneficiary);
        assert_eq!(obs.gross_escrow_debit, c.monetary_reservation);
        assert_eq!(obs.beneficiary_credit, c.monetary_reservation);
        money.push(json!([
            hex::encode(op),
            obs.beneficiary_credit,
            obs.anchor.height,
            hex::encode(obs.anchor.block)
        ]));
    }
    assert_eq!(balances(&node), final_balances);
    let ids: Vec<_> = queries
        .iter()
        .map(|(tx, b)| [hex::encode(tx), hex::encode(b)])
        .collect();
    println!(
        "{}",
        json!({"reads":reads,"before":before,"rows":rows,"charged":charged,"end":final_balances,
        "settlement":{"ids":ids,"steps":steps,"payments":money,"journal":journal.report().unwrap()}})
    );
}
