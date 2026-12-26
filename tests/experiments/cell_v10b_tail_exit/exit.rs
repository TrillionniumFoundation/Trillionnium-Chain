// Application adapter for the public two-catalog fixture only.
fn one_budget(j: &Journal, i: usize) -> R<Value> {
    let key = hex::encode(id(i, 3));
    let report = j.report()?;
    let rows = report["budgets"].as_array().unwrap();
    let matched: Vec<_> = rows.iter().filter(|v| v["budget"] == key).collect();
    assert_eq!(matched.len(), 1);
    Ok(matched[0].clone())
}

impl Session {
    fn extra(
        &mut self,
        a: &str,
        node: &mut Node,
        j: &mut Journal,
        blocks: &mut Vec<Value>,
        checks: &mut Vec<Value>,
        reads: &mut Vec<Value>,
        out: &mut Value,
    ) -> R<()> {
        match a {
            "depart-ack" => {
                let mut p = Platform::open(8, self.dl)?;
                let _ = self.replay(node, j, &mut p, true)?;
                return Err("expected instrumented owner exit".into());
            }
            "resume-ack" => {
                let mut p = Platform::open(8, self.dl)?;
                out["budget_start"] = one_budget(j, 164)?;
                out["target_start"] = inspect_tail(&mut p, self.dl)?;
                let cache = store("scratch/empty.sqlite")?;
                let u = cache.cache_usage()?;
                assert_eq!((u.logical_bytes, u.chunk_rows, u.manifest_rows), (0, 0, 0));
                let roots = self.roots(node, j, &mut p.catalog, &cache, 8, false)?;
                // Prefix 79 is solely an assertion selector in this observer.
                let ack = self.apply(node, j, &mut p, &cache, 79)?;
                let u = cache.cache_usage()?;
                assert_eq!((u.logical_bytes, u.chunk_rows, u.manifest_rows), (0, 0, 0));
                checks.push(json!({"roots":roots,"inventory":inventory(&p.catalog,8,98,self.dl)?,
                                   "ack":ack,"stage":[u.logical_bytes,u.chunk_rows,u.manifest_rows]}));
                out["budget_end"] = one_budget(j, 164)?;
                out["target_end"] = inspect_tail(&mut p, self.dl)?;
                out["applied"] = self.point(node, j)?;
                checks.push(self.replay(node, j, &mut p, false)?);
                out["repeated"] = self.point(node, j)?;
                reads.push(self.serve(node, &mut p, 98, false)?);
                blocks.push(self.step(node, j, 99)?);
                out["ledger"] = j.report()?;
            }
            "before-tail" => {
                for h in 116..=129 {
                    blocks.push(self.step(node, j, h)?);
                }
                assert_eq!(self.payments.len(), 171);
            }
            "depart-paid" => {
                assert_eq!(self.payments.len(), 171);
                let block = self.advance(node, 130)?;
                assert_eq!(self.payments.len(), 174);
                for i in 171..173 {
                    let op = decode(&self.payments[i][3])?;
                    assert_eq!(
                        j.record_native_payment(node, id(i, 2), op)?,
                        NativeBudgetReplayV1::New
                    );
                }
                out["block"] = block;
                out["point"] = self.point(node, j)?;
                out["budget"] = one_budget(j, 173)?;
                println!("{out}");
                std::io::Write::flush(&mut std::io::stdout())?;
                std::process::exit(0);
            }
            "resume-paid" => self.recover(node, j, out)?,
            _ => return Err("unknown stage".into()),
        }
        Ok(())
    }
    fn recover(&mut self, node: &mut Node, j: &mut Journal, out: &mut Value) -> R<()> {
        assert_eq!(self.payments.len(), 171);
        let prior = j
            .reobserve_native_payment(node, id(170, 2))?
            .historical
            .anchor;
        let tip = node.active()?.0;
        assert_eq!(prior.height, 129);
        assert_eq!(height(node, &self.tasks[0])?, 130);
        let packet = node.growth_packet(tip)?;
        assert_eq!(packet.id()?, tip);
        assert_eq!(packet.header.ledger.parent, prior.block);
        assert_eq!(packet.header.ledger.height, 130);
        let packet_len = packet.encode()?.len();
        let txs = &packet.transactions;
        assert_eq!(txs.len(), 6);
        // Require the exact three ordered pairs at this fixture's final block.
        // Validate all identities and amounts with the native owner before appending.
        let mut evidence = vec![];
        for (i, pair) in (171..174).zip(txs.chunks_exact(2)) {
            let proof = Envelope::decode(&pair[0]).map_err(|_| "proof decode")?;
            let accept = Envelope::decode(&pair[1]).map_err(|_| "accept decode")?;
            let subject = decode(&self.subjects[i])?;
            let mut body = decode(&self.tasks[i])?.to_vec();
            body.extend(subject);
            let beneficiary = public(who(provider(i % 87)));
            assert_eq!((proof.tag, accept.tag), (4, 5));
            assert_eq!((proof.sender, accept.sender), (beneficiary, public(0)));
            assert_eq!(proof.payload, body);
            assert_eq!(accept.payload, body);
            let operation = hash(b"tx-id", &[&pair[1]]);
            let source = funding_id(&self.tasks[i])?;
            let maximum_gross_units = self.f.terms[i % 87].0;
            let observed = node.observe_payment(&NativePaymentQueryV1 {
                source,
                subject,
                beneficiary,
                operation,
                maximum_gross_units,
            })?;
            assert_eq!(observed.operation, operation);
            assert_eq!(observed.source, source);
            assert_eq!(observed.beneficiary, beneficiary);
            assert_eq!(observed.subject, subject);
            assert_eq!(observed.anchor.block, tip);
            assert_eq!(observed.anchor.height, 130);
            assert_eq!(observed.gross_escrow_debit, maximum_gross_units);
            evidence.push((i, hash(b"tx-id", &[&pair[0]]), observed));
        }
        out["lookup"] = json!([
            prior.height,
            hex::encode(prior.block),
            hex::encode(tip),
            packet_len,
            txs.iter().map(Vec::len).collect::<Vec<_>>()
        ]);
        out["budget_start"] = one_budget(j, 173)?;
        let mut rows = vec![];
        for (i, proof, observed) in evidence {
            let key = id(i, 2);
            let op = observed.operation;
            let status = j.record_native_payment(node, key, op)?;
            let got = j.reobserve_native_payment(node, key)?;
            assert_eq!(got.observed, observed);
            assert_eq!(got.historical, observed);
            let replay = j.record_native_payment(node, key, op)?;
            self.payments
                .push(json!([i, 130, hex::encode(proof), hex::encode(op)]));
            rows.push(json!([
                i,
                hex::encode(observed.subject),
                hex::encode(observed.beneficiary),
                observed.gross_escrow_debit,
                observed.beneficiary_credit,
                format!("{status:?}"),
                format!("{replay:?}"),
                j.report()?["sequence"]
            ]));
        }
        out["budget_end"] = one_budget(j, 173)?;
        out["observed"] = json!(rows);
        out["transactions"] = json!(self.payments);
        Ok(())
    }
}

fn inspect_tail(p: &mut Platform, dl: Instant) -> R<Value> {
    let c = &p.file.plan().chunks()[12].slots()[5];
    let v = &mut p.providers[5];
    assert_eq!(v.descriptor(c.binding(), c.operation(), dl)?, *c);
    let item = v.inspect_target(c.binding(), c.operation(), dl, &mut || Ok(()))?;
    Ok(json!([
        hex::encode(c.operation()),
        hex::encode(c.owner().provider_store),
        hex::encode(item.shard().id()),
        item.shard().encode().len()
    ]))
}
