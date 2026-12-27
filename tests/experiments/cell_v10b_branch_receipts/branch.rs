// Development fixture conventions map claims and budgets to the
// same index. Membership and amounts are discovered from native owner records.
use std::cell::Cell as Counter;
use trnm_pon_node::GrowthProgress;
struct Bindings {
    tasks: Vec<Value>,
    subjects: Vec<Value>,
    prices: Vec<u64>,
    operations: Vec<Value>,
}

fn restore(n: &mut Node, j: &Journal, ledger: &Value) -> R<Bindings> {
    let dl = Instant::now() + Duration::from_secs(245);
    let mut p = Platform::open(7, dl)?;
    let rows = ledger["budgets"].as_array().ok_or("budgets")?;
    let mut effects = BTreeMap::new();
    let mut members = BTreeSet::new();
    let mut bind = |op: Hash, claim: Hash, effect: Hash| {
        let k = claim[1] as usize;
        assert_eq!(claim, id(k, 2));
        if let Some(prior) = effects.insert(k, (op, effect)) {
            assert_eq!(prior, (op, effect));
        }
    };
    for chunk in p.file.plan().chunks() {
        for (c, v) in chunk.slots().iter().zip(&mut p.providers) {
            let op = c.operation();
            let got = v.descriptor(c.binding(), op, dl)?;
            assert_eq!(got, *c);
            let physical = got.retention_contract();
            let r = n.retire_native_cell_shard(j, v, c.binding(), op, dl)?;
            assert!(r.retired);
            assert_eq!(r.funding_operation, physical.funding_operation);
            bind(op, r.funding_operation, physical.commitment(v.store_id()));
        }
    }
    assert_eq!(p.file.plan().catalog_store(), p.catalog.store_id());
    for root in p.file.plan().roots() {
        let op = root.operation();
        let contract = p.catalog.contract(op, dl)?;
        assert_eq!(contract.version.commitment(), root.version());
        assert_eq!(
            p.catalog.contract_commitment(&contract)?,
            root.contract_commitment()
        );
        let r = n.retire_native_cell_version(j, &mut p.catalog, op, dl)?;
        assert_eq!((r.operation, r.version), (op, root.version()));
        assert_eq!(r.contract_commitment, root.contract_commitment());
        assert_eq!(r.observed_at.block, n.active()?.0);
        bind(op, contract.funding_operation, r.contract_commitment);
        for c in &contract.objects {
            bind(
                c.operation,
                c.funding_operation,
                c.commitment(p.catalog.store_id()),
            );
            if members.insert(c.operation) {
                let q = n.retire_native_cell_version_member(
                    j,
                    &mut p.catalog,
                    op,
                    c.operation,
                    None,
                    dl,
                )?;
                assert!(q.retired);
                assert_eq!(q.funding_operation, c.funding_operation);
            }
        }
    }
    assert_eq!(effects.len(), rows.len());
    let mut tasks = vec![Value::Null; rows.len()];
    let mut subjects = vec![Value::Null; rows.len()];
    let mut prices = vec![0; rows.len()];
    let mut operations = vec![Value::Null; rows.len()];
    for row in rows {
        let key = decode(&row["budget"])?;
        let k = key[1] as usize;
        assert_eq!(key, id(k, 3));
        let value = row["source"]
            .as_str()
            .ok_or("source")?
            .strip_prefix("task:")
            .ok_or("Task")?;
        assert!(tasks[k].is_null());
        tasks[k] = json!(value);
        let (op, effect) = effects.remove(&k).ok_or("missing owner")?;
        subjects[k] = json!(hex::encode(effect));
        operations[k] = json!(hex::encode(op));
        prices[k] = row["cap"].as_u64().ok_or("cap")?;
        assert_eq!(row["committed_units"], prices[k]);
        assert_eq!(row["closed"], true);
    }
    assert!(effects.is_empty());
    Ok(Bindings {
        tasks,
        subjects,
        prices,
        operations,
    })
}

fn snapshot(n: &Node) -> R<Value> {
    let (id, generation) = n.active()?;
    let h = n.growth_packet(id)?.header.ledger.height;
    Ok(json!([h, hex::encode(id), generation, account_set(n, id)?]))
}

fn extend(n: &mut Node, j: &Journal, mode: &str, ledger: &Value) -> R<Value> {
    let start = snapshot(n)?;
    let top = start[0].as_u64().ok_or("height")?;
    let mut parent = if mode == "extend-side" {
        // Select the latest recorded observation predating the bulk readback.
        let mut best = None;
        for row in ledger["budgets"].as_array().unwrap() {
            if row["historically_observed_native_gross_debit"] == 0 {
                continue;
            }
            let key = decode(&row["budget"])?;
            let old = j
                .reobserve_native_payment(n, id(key[1] as usize, 2))?
                .historical
                .anchor;
            if old.height < top && best.map(|(h, _)| old.height > h).unwrap_or(true) {
                best = Some((old.height, old.block));
            }
        }
        best.ok_or("prior observation")?.1
    } else {
        // The test coordinator remembers the original chain tip only to
        // construct a second ordinary extension, never for payment analysis.
        decode(&json!(std::env::args().nth(2).ok_or("original head")?))?
    };
    let base = n.growth_packet(parent)?.header.ledger.height;
    let seed = json!([base, hex::encode(parent)]);
    assert!(base < top && top - base < 64);
    let mut transitions = vec![];
    for h in base + 1..=top + 1 {
        let packet =
            n.make_growth_consensus_maintenance(parent, vec![], public(3), 1 + 10 * h, 4096)?;
        assert_eq!(packet.header.ledger.parent, parent);
        assert_eq!(packet.header.ledger.height, h);
        assert!(packet.transactions.is_empty());
        let size = packet.encode()?.len();
        let accepted = n.admit_growth(&packet, 100000)?;
        let counts = Counter::new([0u64; 4]);
        let selected = n.growth_activate_with_progress(accepted, &|x| {
            let mut tally = counts.get();
            match x {
                GrowthProgress::ReorgAncestor { .. } => tally[0] += 1,
                GrowthProgress::ReorgWrite { .. } => tally[1] += 1,
                GrowthProgress::ReorgReadback { .. } => tally[2] += 1,
                GrowthProgress::BeforeCommit => tally[3] += 1,
                _ => {}
            }
            counts.set(tally);
            Ok(())
        })?;
        let (tip, generation) = n.active()?;
        assert_eq!(tip, selected);
        transitions.push(json!([
            h,
            hex::encode(accepted),
            hex::encode(parent),
            size,
            hex::encode(tip),
            generation,
            counts.get()
        ]));
        parent = accepted;
    }
    let end = snapshot(n)?;
    assert_eq!(j.report()?, *ledger);
    Ok(
        json!({"start":start,"seed":seed,"blocks":transitions,"end":end,
             "root":ledger["journal_root"],"sequence":ledger["sequence"]}),
    )
}

fn compare(
    n: &mut Node,
    j: &Journal,
    ledger: &Value,
    settled: Vec<(usize, NativePaymentObservationV1)>,
    out: &mut Value,
) -> R<()> {
    let mut active: BTreeMap<_, _> = settled.into_iter().collect();
    let mut rows = vec![];
    let mut active_gross = 0;
    let mut past_only = 0;
    for entry in ledger["budgets"].as_array().unwrap() {
        let w = entry["historically_observed_native_gross_debit"]
            .as_u64()
            .ok_or("gross")?;
        if w == 0 {
            continue;
        }
        let i = decode(&entry["budget"])?[1] as usize;
        match j.reobserve_native_payment(n, id(i, 2)) {
            Ok(read) => {
                let expected = active.remove(&i).ok_or("payment missing from route")?;
                assert_eq!(read.observed, expected);
                let old = read.historical;
                assert_eq!(old.operation, expected.operation);
                assert_eq!(old.gross_escrow_debit, w);
                active_gross += w;
                rows.push(json!([
                    i,
                    w,
                    "confirmed",
                    old.anchor.height,
                    hex::encode(old.anchor.block),
                    hex::encode(old.operation)
                ]));
            }
            Err(NativeBudgetErrorV1::Owner(msg)) if msg == "NATIVE_PAYMENT_NOT_CONFIRMED" => {
                assert!(!active.contains_key(&i));
                assert!(matches!(
                    out["evidence"][i][1].as_str(),
                    Some("expired" | "cancelled")
                ));
                past_only += w;
                rows.push(json!([i, w, msg]));
            }
            Err(e) => return Err(e.into()),
        }
    }
    assert!(active.is_empty());
    assert_eq!(j.report()?, *ledger);
    out["payments"] = json!(rows);
    out["gross"] = json!([active_gross, past_only]);
    out["end"] = snapshot(n)?;
    assert_eq!(out["start"], out["end"]);
    Ok(())
}
