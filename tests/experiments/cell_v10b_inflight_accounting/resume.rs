// Additional process boundaries for the public catalog driver.
fn occupancy(c: &CellStoreV1) -> R<Value> {
    let u = c.cache_usage()?;
    Ok(json!([u.logical_bytes, u.chunk_rows, u.manifest_rows]))
}

fn sampled(j: &Journal) -> R<Value> {
    let r = j.report()?;
    let rows = r["budgets"].as_array().ok_or("M12")?;
    let ids = [0, 1, 2, 3, 4, 5, 84, 85, 86];
    let mut selected = Vec::new();
    for i in ids {
        let k = hex::encode(id(i, 3));
        if let Some(v) = rows.iter().find(|v| v["budget"] == k) {
            selected.push(v.clone());
        }
    }
    Ok(json!([
        r["sequence"],
        r["source_count"],
        r["claim_count"],
        selected
    ]))
}

impl Session {
    fn resolve_root(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        c: &mut Catalog,
        cache: &CellStoreV1,
    ) -> R<Value> {
        let v = self.f.root(7, 1);
        let mut members = Vec::new();
        for m in &v.objects {
            let k = self.f.object_index(&m.manifest);
            let (policy, claim) = self.claim(7, k, m.commitment(c.store_id()))?;
            members.push(NativeCellRetentionRequestV1 {
                policy,
                claim,
                contract: m.clone(),
            });
        }
        let (policy, claim) = self.claim(7, 86, c.contract_commitment(&v)?)?;
        let req = NativeCellVersionRetentionRequestV3 {
            policy,
            claim,
            contract: v,
            expected_catalog: c.anchor(self.dl)?,
            members,
        };
        let rc = node.retain_native_cell_version(b, c, cache, req, self.dl)?;
        let evidence = rc
            .members
            .iter()
            .map(|m| {
                json!([
                    hex::encode(m.target.operation),
                    hex::encode(m.effect),
                    format!("{:?}", m.replay),
                    m.target.initial_copy_bytes_committed,
                    m.target.repair_bytes_committed
                ])
            })
            .collect::<Vec<_>>();
        Ok(json!([
            format!("{:?}", rc.replay),
            hex::encode(rc.effect),
            hex::encode(rc.target_receipt),
            hex::encode(rc.target.anchor.encode()),
            evidence
        ]))
    }

    fn physical(&self, p: &mut Platform) -> R<Value> {
        let first = &p.file.plan().chunks()[0];
        let op = first.slots()[0].operation();
        let read = p.providers[0].read(first.binding(), op, self.dl, &mut || Ok(()))?;
        Ok(json!([
            hex::encode(read.operation()),
            hex::encode(read.shard().id()),
            read.shard().encode().len(),
            hex::encode(read.provider_store())
        ]))
    }

    fn resolve_slot(
        &mut self,
        node: &mut Node,
        b: &mut Journal,
        p: &mut Platform,
        cache: &CellStoreV1,
    ) -> R<Value> {
        let request = self.requests(7, &p.file)?.remove(0);
        let got = node.retain_native_cell_shard(b, &mut p.providers[0], cache, request, self.dl)?;
        let t = &got.native.target;
        assert!(t.acknowledged && !t.retired);
        Ok(json!([
            format!("{:?}", got.native.replay),
            hex::encode(got.native.effect),
            hex::encode(got.native.target_receipt),
            t.initial_copy_bytes_committed,
            t.repair_bytes_committed,
            hex::encode(got.stored.shard().id())
        ]))
    }

    fn receipt(&self, node: &mut Node, b: &mut Journal, i: usize) -> R<Value> {
        let tx = decode(&self.payments[i][3])?;
        let claim = id(i, 2);
        let status = b.record_native_payment(node, claim, tx)?;
        let receipt = b.reobserve_native_payment(node, claim)?.observed;
        assert_eq!(receipt.operation, tx);
        assert_eq!(receipt.source, funding_id(&self.tasks[i])?);
        assert_eq!(receipt.subject, decode(&self.subjects[i])?);
        Ok(json!([
            i,
            format!("{:?}", status),
            hex::encode(receipt.operation),
            hex::encode(receipt.subject),
            receipt.anchor.height,
            hex::encode(receipt.anchor.block),
            receipt.gross_escrow_debit,
            receipt.beneficiary_credit
        ]))
    }
}

fn phases(
    a: &str,
    s: &mut Session,
    node: &mut Node,
    j: &mut Journal,
    out: &mut Value,
    blocks: &mut Vec<Value>,
    reads: &mut Vec<Value>,
    checks: &mut Vec<Value>,
) -> R<bool> {
    match a {
        "pause-root" => {
            let mut c = catalog(7, true)?;
            let cache = store("scratch/seed.sqlite")?;
            s.f.seed(&cache)?;
            let e = s
                .roots(node, j, &mut c, &cache, 7, true)
                .expect_err("TCA3 stop");
            assert!(e.to_string().contains("OBSERVER_PAUSE_TCA3_ACK"), "{e}");
            out["pause"] = json!("OBSERVER_PAUSE_TCA3_ACK");
            out["observed"] = inventory(&c, 7, 20, s.dl)?;
        }
        "resume-root" => {
            let mut c = catalog(7, false)?;
            let empty = store("scratch/empty.sqlite")?;
            out["previous"] = inventory(&c, 7, 20, s.dl)?;
            out["status"] = json!([
                s.resolve_root(node, j, &mut c, &empty)?,
                s.resolve_root(node, j, &mut c, &empty)?
            ]);
            out["empty"] = occupancy(&empty)?;
            out["observed"] = inventory(&c, 7, 20, s.dl)?;
            let stage = store("scratch/plan.sqlite")?;
            let file = s.create_plan(&mut c, &stage, 7)?;
            out["plan"] = json!([
                hex::encode(file.commitment()),
                fs::metadata("plan-7.crp1")?.len()
            ]);
            out["stage"] = occupancy(&stage)?;
            drop(providers(7, true)?);
        }
        "pause-slot" => {
            let mut p = Platform::open(7, s.dl)?;
            let stage = store("scratch/one.sqlite")?;
            p.file
                .plan()
                .stage_from_catalog(&mut p.catalog, &stage, 20, s.dl)?;
            out["stage"] = occupancy(&stage)?;
            let e = s
                .resolve_slot(node, j, &mut p, &stage)
                .expect_err("CSP1 stop");
            assert!(e.to_string().contains("OBSERVER_PAUSE_CSP1_ACK"), "{e}");
            out["pause"] = json!("OBSERVER_PAUSE_CSP1_ACK");
            out["physical"] = s.physical(&mut p)?;
        }
        "resume-slot" => {
            let mut p = Platform::open(7, s.dl)?;
            let empty = store("scratch/empty.sqlite")?;
            out["previous"] = s.physical(&mut p)?;
            out["status"] = json!([
                s.resolve_slot(node, j, &mut p, &empty)?,
                s.resolve_slot(node, j, &mut p, &empty)?
            ]);
            out["empty"] = occupancy(&empty)?;
            out["physical"] = s.physical(&mut p)?;
        }
        "complete" => {
            let mut p = Platform::open(7, s.dl)?;
            let stage = store("scratch/remaining.sqlite")?;
            p.file
                .plan()
                .stage_from_catalog(&mut p.catalog, &stage, 20, s.dl)?;
            out["stage"] = occupancy(&stage)?;
            out["ack"] = s.apply(node, j, &mut p, &stage, 1)?;
        }
        "pause-first" => {
            let mut p = Platform::open(8, s.dl)?;
            checks.push(s.replay(node, j, &mut p, false)?);
            out["original_retired"] = s.retire(node, j, 7, false)?;
            reads.push(s.serve(node, &mut p, 100, false)?);
            blocks.push(s.advance(node, 101)?);
            out["accepted"] = json!(s.payments);
        }
        "resume-first" => {
            let mut records = Vec::new();
            for i in 0..6 {
                records.push(s.receipt(node, j, i)?);
            }
            out["applied"] = json!(records);
            out["after"] = s.point(node, j)?;
            out["again"] = s.receipt(node, j, 0)?;
            out["repeated"] = s.point(node, j)?;
            let mut p = Platform::open(8, s.dl)?;
            for h in 101..105 {
                reads.push(s.serve(node, &mut p, h, false)?);
                blocks.push(s.step(node, j, h + 1)?);
            }
        }
        "pause-last" => {
            out["replacement_retired"] = s.retire(node, j, 8, false)?;
            for h in 111..=114 {
                blocks.push(s.step(node, j, h)?);
            }
            blocks.push(s.advance(node, 115)?);
            out["accepted"] = json!(&s.payments[84..]);
            out["prefix"] = s.receipt(node, j, 84)?;
        }
        "resume-last" => {
            let mut records = Vec::new();
            for i in 84..87 {
                records.push(s.receipt(node, j, i)?);
            }
            out["applied"] = json!(records);
            out["after"] = s.point(node, j)?;
            out["again"] = s.receipt(node, j, 86)?;
            out["repeated"] = s.point(node, j)?;
        }
        _ => return Ok(false),
    }
    Ok(true)
}
