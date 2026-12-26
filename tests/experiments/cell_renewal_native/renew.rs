type Request = NativeCellVersionRetentionRequestV3;
type Note = (Hash, Hash, Hash, Hash, u64);

fn accounts(node: &Node) -> [u64; 3] {
    let [s, p] = balances(node);
    [s, p, balance(node, public(3))]
}

fn claims(req: &Request) -> Vec<&NativeBudgetClaimV1> {
    let mut entries: Vec<_> = req.members.iter().map(|m| &m.claim).collect();
    entries.push(&req.claim);
    entries
}

fn start(
    node: &mut Node,
    journal: &mut NativeBudgetStoreV1,
    owner: &mut CellVersionRetentionStoreV3,
    ids: &[Item],
    number: usize,
) -> Request {
    assert_eq!(node.active().unwrap().1, 7 + 9 * number as u64);
    assert!(ready(&sample(node, ids), 4));
    let source = tempfile::tempdir().unwrap();
    let (cache, mut c) = version_material(source.path(), number as u8);
    if number == 1 {
        c.operation = [171; 32];
        c.funding_operation = [172; 32];
        c.retain_from_height = 16;
        c.retain_until_height = 25;
        c.repair_deadline_height = 23;
        for (i, m) in c.objects.iter_mut().enumerate() {
            m.operation = [131 + i as u8; 32];
            m.funding_operation = [141 + i as u8; 32];
            m.retain_from_height = 16;
            m.retain_until_height = 25;
        }
    }
    let mut position = 0;
    let mut req = funded_version(
        &mut |amount| {
            assert_eq!(amount, [324, 324, 324, 400][position]);
            position += 1;
            NativeFundingSourceV1::Task(ids[position - 1].0)
        },
        owner,
        c,
    );
    assert_eq!(position, 4);
    if number == 1 {
        req.policy.budget = [173; 32];
        req.claim.budget = req.policy.budget;
        for (i, m) in req.members.iter_mut().enumerate() {
            m.policy.budget = [151 + i as u8; 32];
            m.claim.budget = m.policy.budget;
        }
    }
    let held = node
        .retain_native_cell_version(journal, owner, &cache, req.clone(), deadline())
        .unwrap();
    assert_eq!(held.replay, NativeBudgetReplayV1::New);
    assert_eq!(held.effect, req.claim.subject);
    assert!(held.target.acknowledged && !held.target.retired);
    assert_eq!(held.members.len(), 3);
    assert!(held
        .members
        .iter()
        .all(|v| v.target.acknowledged && !v.target.retired));
    drop(cache);
    source.close().unwrap();
    req
}

fn retire(
    node: &mut Node,
    journal: &NativeBudgetStoreV1,
    owner: &mut CellVersionRetentionStoreV3,
    req: &Request,
) -> Value {
    let h = node.active().unwrap().1;
    assert_eq!(h, req.contract.retain_until_height);
    let op = req.contract.operation;
    let prior = journal.report().unwrap();
    let usage = owner.inventory(h, deadline()).unwrap().usage;
    let unavailable = owner
        .service_set(h, h + 1, deadline())
        .unwrap_err()
        .to_string();
    assert!(unavailable.contains("version retention complete service unavailable"));
    let retired = node
        .retire_native_cell_version(journal, owner, op, deadline())
        .unwrap();
    assert_eq!(retired.observed_at.height, h);
    for obj in &req.contract.objects {
        let ack = node
            .retire_native_cell_version_member(journal, owner, op, obj.operation, None, deadline())
            .unwrap();
        assert!(ack.retired);
    }
    assert_eq!(prior, journal.report().unwrap());
    let after = owner.inventory(h, deadline()).unwrap().usage;
    json!([
        h,
        hex::encode(retired.contract_commitment),
        req.contract.objects.len(),
        usage.occupied_bytes,
        after.occupied_bytes,
        usage.expired_unretired_versions,
        after.expired_unretired_versions,
        after.initial_copy_bytes_committed,
        unavailable
    ])
}

fn sign_group(node: &Node, req: &Request, ids: &[Item], notes: &mut Vec<Note>) -> Vec<Vec<u8>> {
    let sponsor = node.next_nonce(public(0)).unwrap();
    let provider = node.next_nonce(public(1)).unwrap();
    let mut txs = Vec::new();
    for (i, c) in claims(req).into_iter().enumerate() {
        let mut payload = ids[i].0.to_vec();
        payload.extend(c.subject);
        let r = signed(node.settings(), 1, provider + i as u64, 4, payload.clone());
        let a = signed(node.settings(), 0, sponsor + i as u64, 5, payload);
        assert_eq!((r.len(), a.len()), (223, 223));
        let payment = hash(b"tx-id", &[&a]);
        notes.push((
            c.claim,
            c.subject,
            ids[i].0,
            payment,
            c.monetary_reservation,
        ));
        txs.extend([r, a]);
    }
    txs
}

fn check_payment(
    node: &mut Node,
    journal: &mut NativeBudgetStoreV1,
    note: &Note,
    first: bool,
) -> Value {
    let &(claim, subject, task, operation, amount) = note;
    let before = accounts(node);
    let replay = journal
        .record_native_payment(node, claim, operation)
        .unwrap();
    assert_eq!(
        replay,
        if first {
            NativeBudgetReplayV1::New
        } else {
            NativeBudgetReplayV1::Done
        }
    );
    let pair = journal.reobserve_native_payment(node, claim).unwrap();
    for obs in [&pair.historical, &pair.observed] {
        assert_eq!(obs.source, NativeFundingSourceV1::Task(task));
        assert_eq!(obs.operation, operation);
        assert_eq!(obs.subject, subject);
        assert_eq!(obs.beneficiary, public(1));
        assert_eq!(obs.beneficiary_credit, amount);
        assert_eq!(obs.gross_escrow_debit, amount);
    }
    assert_eq!(accounts(node), before);
    assert_eq!(pair.observed.anchor.height, node.active().unwrap().1);
    assert_eq!(pair.observed.anchor.block, node.active().unwrap().0);
    json!([
        hex::encode(claim),
        hex::encode(subject),
        hex::encode(task),
        hex::encode(operation),
        amount,
        pair.historical.anchor.height,
        hex::encode(pair.historical.anchor.block)
    ])
}

fn main() {
    let dir = env::current_dir().unwrap();
    let width = env::args().nth(4).unwrap().parse::<usize>().unwrap();
    assert!(matches!(width, 1 | 2 | 4 | 8));
    assert_eq!(price(), 324);
    let mut node = open(&dir.join("node"));
    let mut journal = NativeBudgetStoreV1::open(&dir.join("journal"), config(&node)).unwrap();
    if env::args().nth(1).unwrap() == "reopen" {
        let minimum = CellVersionCatalogAnchorV3::decode(&fs::read("pin").unwrap()).unwrap();
        let owner =
            CellVersionRetentionStoreV3::open(&dir.join("owner"), version_config(), minimum)
                .unwrap();
        assert_eq!(owner.anchor(deadline()).unwrap().encode(), minimum.encode());
        let notes: Vec<Note> = serde_json::from_slice(&fs::read("notes").unwrap()).unwrap();
        let prior = journal.report().unwrap();
        let rows: Vec<_> = notes
            .iter()
            .map(|n| check_payment(&mut node, &mut journal, n, false))
            .collect();
        assert_eq!(journal.report().unwrap(), prior);
        let (tip, h) = node.active().unwrap();
        assert_eq!(h, 52);
        println!(
            "{}",
            json!({"tip":hex::encode(tip),"height":h,"balances":accounts(&node),
                             "paid":rows,"journal_root":prior["journal_root"],"sequence":prior["sequence"]})
        );
        return;
    }
    assert_eq!(env::args().nth(1).unwrap(), "serve");
    assert_eq!(accounts(&node), [10_000_000; 3]);
    let mut owner =
        CellVersionRetentionStoreV3::create(&dir.join("owner"), version_config()).unwrap();
    let mut groups: [Vec<Item>; 2] = [Vec::new(), Vec::new()];
    let mut reqs = Vec::new();
    let mut entries = Vec::new();
    let mut sent: Vec<(Hash, Hash, u64)> = Vec::new();
    let mut tips = Vec::new();
    let mut notes = Vec::new();
    let mut paid = Vec::new();
    let mut retired = Vec::new();
    let mut reads = [0, 0];
    let mut queue = Vec::new();
    let mut checkpoint = Value::Null;
    for h in 1..=52u64 {
        if h == 1 || h == 10 {
            let term = usize::from(h == 10);
            block(&mut node, &mut groups[term], 4);
            for &(_, tx, b) in &groups[term] {
                sent.push((tx, b, h));
            }
        } else {
            if h == 16 || h == 25 {
                let i = usize::from(h == 25);
                assert_eq!(reads[i], 9);
                assert!(queue.is_empty());
                queue = sign_group(&node, &reqs[i], &groups[i], &mut notes);
                assert_eq!(queue.len(), 8);
            }
            let txs: Vec<_> = queue.drain(..width.min(queue.len())).collect();
            let ops: Vec<_> = txs.iter().map(|t| hash(b"tx-id", &[t])).collect();
            let parent = node.active().unwrap().0;
            let tip = mine(&mut node, parent, txs);
            for op in ops {
                sent.push((op, tip, h));
            }
        }
        let (tip, at) = node.active().unwrap();
        assert_eq!(at, h);
        let queries: Vec<_> = sent
            .iter()
            .filter(|(_, _, k)| h - *k <= 6)
            .map(|&(t, b, _)| (t, b))
            .collect();
        let seen = if queries.is_empty() {
            Value::Null
        } else {
            let obs = observe(&node, &queries);
            json!([obs["ancestry"], obs["bodies"], obs["items"]])
        };
        if h == 7 || h == 16 {
            let term = usize::from(h == 16);
            let req = start(&mut node, &mut journal, &mut owner, &groups[term], term);
            let members: Vec<_> = req
                .contract
                .objects
                .iter()
                .map(|v| json!([v.manifest.size(), hex::encode(v.manifest.id())]))
                .collect();
            entries.push(json!([
                h,
                hex::encode(req.contract.version.commitment()),
                hex::encode(req.claim.subject),
                members
            ]));
            reqs.push(req);
        }
        if h == 16 || h == 25 {
            let i = usize::from(h == 25);
            retired.push(retire(&mut node, &journal, &mut owner, &reqs[i]));
        }
        let mut selected = Value::Null;
        if (7..=24).contains(&h) {
            let i = usize::from(h >= 16);
            let r = &reqs[i];
            let live = owner.service_set(h, h + 1, deadline()).unwrap();
            assert_eq!(live.entries().len(), 1);
            assert_eq!(live.referenced_objects().unwrap().len(), 3);
            assert_eq!(live.entries()[0].version, r.contract.version);
            read_complete(&mut owner, r);
            selected = json!(i);
            reads[i] += 1;
            if reads[i] == 9 {
                for c in claims(r) {
                    assert_eq!(
                        journal
                            .record_resources(
                                c.claim,
                                NativeResourceOutcomeV1::Positive,
                                Some(c.resource_reservation.clone())
                            )
                            .unwrap(),
                        NativeBudgetReplayV1::New
                    );
                }
            }
        }
        for i in 0..2usize {
            if h == 15 + i as u64 * 9 + (8 / width) as u64 + 6 {
                let group: Vec<_> = sent[8 + 8 * i..16 + 8 * i]
                    .iter()
                    .map(|&(t, b, _)| (t, b))
                    .collect();
                assert!(ready(&observe(&node, &group), 8));
                for n in &notes[4 * i..4 * i + 4] {
                    paid.push(check_payment(&mut node, &mut journal, n, true));
                }
            }
        }
        if h == 15 {
            let anchor = owner.anchor(deadline()).unwrap();
            let prior = journal.report().unwrap();
            let balances = accounts(&node);
            drop(owner);
            drop(journal);
            drop(node);
            node = open(&dir.join("node"));
            owner = CellVersionRetentionStoreV3::open(&dir.join("owner"), version_config(), anchor)
                .unwrap();
            journal = NativeBudgetStoreV1::open(&dir.join("journal"), config(&node)).unwrap();
            assert_eq!(node.active().unwrap(), (tip, h));
            assert_eq!(accounts(&node), balances);
            assert_eq!(journal.report().unwrap(), prior);
            let pending = sample(&node, &groups[1]);
            assert!(!ready(&pending, 4));
            checkpoint = json!([
                hex::encode(tip),
                balances,
                prior["sequence"],
                prior["journal_root"],
                pending["items"]
            ]);
        }
        tips.push(json!([hex::encode(tip), accounts(&node), selected, seen]));
    }
    assert_eq!(reads, [9, 9]);
    assert_eq!(paid.len(), 8);
    assert!(queue.is_empty());
    assert_eq!(node.next_nonce(public(0)).unwrap(), 17);
    assert_eq!(node.next_nonce(public(1)).unwrap(), 9);
    fs::write("pin", owner.anchor(deadline()).unwrap().encode()).unwrap();
    fs::write("notes", serde_json::to_vec(&notes).unwrap()).unwrap();
    let txs: Vec<_> = sent
        .iter()
        .map(|(t, _, h)| json!([hex::encode(t), h]))
        .collect();
    println!(
        "{}",
        json!({"transactions":txs,"entries":entries,"retired":retired,"tips":tips,
                        "checkpoint":checkpoint,"paid":paid,"journal":journal.report().unwrap()})
    );
}
