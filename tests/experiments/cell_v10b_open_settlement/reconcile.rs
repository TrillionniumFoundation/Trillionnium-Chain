// The original owner supplies the complete answer. Retain the source key
// selected internally by the completed-effect readback, without substituting data.
struct ReadSource<'a> {
    node: &'a mut Node,
    seen: Vec<NativeFundingSourceV1>,
}
impl NativeFundingOwnerV1 for ReadSource<'_> {
    fn observe_funding(
        &mut self,
        source: NativeFundingSourceV1,
    ) -> NativeBudgetResultV1<NativeFundingObservationV1> {
        let actual = self.node.observe_funding(source)?;
        self.seen.push(actual.source);
        Ok(actual)
    }
    fn observe_payment(
        &mut self,
        q: &NativePaymentQueryV1,
    ) -> NativeBudgetResultV1<NativePaymentObservationV1> {
        self.node.observe_payment(q)
    }
}

#[derive(Default)]
struct Bindings {
    tasks: Vec<Value>,
    subjects: Vec<Value>,
    prices: Vec<u64>,
    operations: Vec<Value>,
    claims: Vec<Hash>,
    budgets: Vec<Hash>,
    sites: Vec<usize>,
    historical: Vec<u64>,
    closed: Vec<bool>,
}

fn restore(n: &mut Node, j: &Journal, report: &Value) -> R<Bindings> {
    let dl = Instant::now() + Duration::from_secs(245);
    let mut p = Platform::open(7, dl)?;
    let mut archive = BTreeMap::new();
    let raw = fs::read("ack.bin")?;
    assert_eq!(raw.len() % 64, 0);
    for pair in raw.chunks_exact(64) {
        let op: Hash = pair[..32].try_into()?;
        let receipt: Hash = pair[32..].try_into()?;
        assert!(archive.insert(op, receipt).is_none());
    }
    let mut physical = BTreeMap::new();
    for chunk in p.file.plan().chunks() {
        for (c, v) in chunk.slots().iter().zip(&mut p.providers) {
            let op = c.operation();
            let got = v.descriptor(c.binding(), op, dl)?;
            assert_eq!(got, *c);
            let cc = got.retention_contract();
            let r = n.retire_native_cell_shard(j, v, c.binding(), op, dl)?;
            assert!(r.retired);
            assert_eq!(r.funding_operation, cc.funding_operation);
            let entry = (
                r.funding_operation,
                cc.commitment(v.store_id()),
                cc.retain_from_height,
                cc.retain_until_height,
                c.owner().slot as usize,
            );
            assert!(physical.insert(op, entry).is_none());
        }
    }
    assert_eq!(p.file.plan().catalog_store(), p.catalog.store_id());
    for root in p.file.plan().roots() {
        let op = root.operation();
        let cc = p.catalog.contract(op, dl)?;
        assert_eq!(cc.version.commitment(), root.version());
        assert_eq!(
            p.catalog.contract_commitment(&cc)?,
            root.contract_commitment()
        );
        let got = n.retire_native_cell_version(j, &mut p.catalog, op, dl)?;
        assert_eq!((got.operation, got.version), (op, root.version()));
        assert_eq!(got.contract_commitment, root.contract_commitment());
        let site = (0..6)
            .find(|k| public(who(*k)) == cc.responsible_owner)
            .ok_or("responsible owner")?;
        let entry = (
            cc.funding_operation,
            got.contract_commitment,
            cc.retain_from_height,
            cc.retain_until_height,
            site,
        );
        assert!(physical.insert(op, entry).is_none());
        for item in &cc.objects {
            let entry = (
                item.funding_operation,
                item.commitment(p.catalog.store_id()),
                item.retain_from_height,
                item.retain_until_height,
                site,
            );
            if let Some(old) = physical.insert(item.operation, entry) {
                assert_eq!(old, entry);
            } else {
                let r = n.retire_native_cell_version_member(
                    j,
                    &mut p.catalog,
                    op,
                    item.operation,
                    None,
                    dl,
                )?;
                assert!(r.retired);
                assert_eq!(r.funding_operation, item.funding_operation);
            }
        }
    }
    let tip = n.active()?.0;
    let mut by_source = BTreeMap::new();
    for (op, (claim, effect, lo, hi, site)) in physical {
        let receipt = archive.remove(&op).ok_or("missing archived readback")?;
        let mut call = ReadSource {
            node: n,
            seen: vec![],
        };
        let at =
            j.reobserve_completed_effect(&mut call, claim, op, effect, Some((lo, hi)), receipt)?;
        assert_eq!(at.block, tip);
        assert_eq!(call.seen.len(), 1);
        let key = call.seen[0].key();
        assert!(by_source.insert(key, (op, claim, effect, site)).is_none());
    }
    assert!(archive.is_empty());
    let mut records = BTreeMap::new();
    for v in report["budgets"].as_array().ok_or("budgets")? {
        let key = v["source"].as_str().ok_or("source")?.to_owned();
        assert!(records.insert(key, v).is_none());
    }
    assert_eq!(records.len(), by_source.len());
    let mut data = Bindings::default();
    for (key, (op, claim, effect, site)) in by_source {
        let row = records.remove(&key).ok_or("funding source")?;
        data.tasks
            .push(json!(key.strip_prefix("task:").ok_or("Task")?));
        data.operations.push(json!(hex::encode(op)));
        data.subjects.push(json!(hex::encode(effect)));
        data.prices.push(row["cap"].as_u64().ok_or("cap")?);
        data.claims.push(claim);
        data.budgets.push(decode(&row["budget"])?);
        data.sites.push(site);
        data.historical.push(
            row["historically_observed_native_gross_debit"]
                .as_u64()
                .ok_or("debit")?,
        );
        data.closed.push(row["closed"].as_bool().ok_or("closure")?);
    }
    assert_eq!(j.report()?, *report);
    Ok(data)
}

fn observe_active(
    n: &mut Node,
    j: &mut Journal,
    s: &Bindings,
    mode: &str,
    settled: Vec<(usize, NativePaymentObservationV1)>,
    out: &mut Value,
) -> R<()> {
    let mut active: BTreeMap<_, _> = settled.into_iter().collect();
    let mut rows = vec![];
    let mut totals = [0u64; 4];
    let mut bindings = vec![];
    let mut closes = 0;
    let mut waiting = 0;
    for i in 0..s.tasks.len() {
        let claim = s.claims[i];
        let budget = s.budgets[i];
        let w = s.prices[i];
        bindings.push(json!([hex::encode(claim), hex::encode(budget), s.sites[i]]));
        let status = out["evidence"][i][1].as_str().ok_or("decision")?;
        if status == "receipt" || status == "reserved" {
            waiting += 1;
        }
        let mut action = "none";
        let mut old = Value::Null;
        if let Some(payment) = active.remove(&i) {
            assert_eq!(status, "settled");
            totals[0] += w;
            if s.historical[i] > 0 {
                action = "confirmed";
            } else if mode == "recover" || mode == "settle" {
                assert!(!s.closed[i]);
                assert_eq!(
                    j.record_native_payment(n, claim, payment.operation)?,
                    NativeBudgetReplayV1::New
                );
                action = "record";
                totals[1] += w;
            } else {
                action = "unrecorded";
                totals[2] += w;
            }
            if action != "unrecorded" {
                let r = j.reobserve_native_payment(n, claim)?;
                assert_eq!(r.observed, payment);
                assert_eq!(r.historical.operation, payment.operation);
                assert_eq!(r.historical.gross_escrow_debit, w);
                old = json!([
                    r.historical.anchor.height,
                    hex::encode(r.historical.anchor.block)
                ]);
            }
        } else if s.historical[i] > 0 {
            assert_ne!(status, "settled");
            match j.reobserve_native_payment(n, claim) {
                Err(NativeBudgetErrorV1::Owner(code)) if code == "NATIVE_PAYMENT_NOT_CONFIRMED" => {
                    totals[3] += w;
                    action = "historical-only";
                }
                _ => return Err("unexpected historical re-observation".into()),
            }
        }
        rows.push(json!([i, status, action, old]));
    }
    assert!(active.is_empty());
    if mode == "settle" {
        assert_eq!(waiting, 0);
        assert_eq!(totals[3], 0);
        for budget in &s.budgets {
            assert_eq!(j.close_expired(n, *budget)?, NativeBudgetReplayV1::New);
            closes += 1;
        }
    }
    out["waiting"] = json!(waiting);
    out["closures"] = json!(closes);
    out["bindings"] = json!(bindings);
    out["decisions"] = json!(rows);
    out["money"] = json!(totals);
    out["after"] = j.report()?;
    out["end"] = snapshot(n)?;
    assert_eq!(out["start"], out["end"]);
    Ok(())
}
