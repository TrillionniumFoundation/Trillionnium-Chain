//! Development-only adjacent retention sets and local M09 + M12 + Node cold reconciliation.
include!("accounts.rs");

fn who(slot: usize) -> u64 {
    [1, 2, 4, 5, 6, 7][slot]
}

fn balances(node: &Node) -> R<Value> {
    let tip = node.active()?.0;
    let mut r = vec![money(node)?];
    for s in 0..6 {
        r.push(
            node.growth_account(tip, public(who(s)))?
                .map_or(0, |a| a.balance),
        );
    }
    Ok(json!(r))
}
fn open_budget(node: &Node) -> R<NativeBudgetStoreV1> {
    Ok(NativeBudgetStoreV1::open(
        Path::new("./events.sqlite"),
        NativeBudgetConfigV1 {
            network: node.settings().network(),
            parameters: node.settings().parameters(),
            genesis: node.settings().genesis(),
            max_records: 256,
        },
    )?)
}
fn read_json(file: &str) -> R<Vec<Value>> {
    Ok(serde_json::from_slice(&fs::read(file)?)?)
}
fn funding_id(v: &Value) -> R<NativeFundingSourceV1> {
    Ok(NativeFundingSourceV1::Task(decode(v)?))
}
fn height(node: &mut Node, task: &Value) -> R<u64> {
    Ok(node.observe_funding(funding_id(task)?)?.anchor.height)
}
fn binding(g: &Value) -> R<CellRs46ChunkBindingV1> {
    let m = CellManifestV1::decode(&hex::decode(g["raw"].as_str().unwrap())?)?;
    Ok(CellRs46ChunkBindingV1::from_pinned_manifest(
        &m,
        decode(&g["manifest"])?,
        m.context(),
        g["index"].as_u64().unwrap() as u32,
    )?)
}
fn cap(w: u64, span: u64) -> NativeBudgetResourcesV1 {
    let bytes = w.div_ceil(PAGE) * PAGE;
    NativeBudgetResourcesV1::Storage {
        retained_bytes: bytes,
        retained_byte_blocks: bytes * span,
    }
}

type Provider = CellRs46ShardProviderV1;
type Contract = CellRs46ShardContractV1;
type Journal = NativeBudgetStoreV1;

fn dig(v: &Value) -> R<[u8; 64]> {
    let mut out = [0; 64];
    hex::decode_to_slice(v.as_str().ok_or("pin")?, &mut out)?;
    Ok(out)
}
fn context(c: &CellReleaseClosureV1, model: bool) -> CellLoaderContextV1 {
    use CellFileRoleV1::*;
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles: if model {
            vec![Base, Tokenizer, Configuration]
        } else {
            vec![Configuration]
        },
        max_payload_bytes: 65656,
        max_chunks: 7,
    }
}
fn store(p: &str) -> R<CellStoreV1> {
    Ok(CellStoreV1::open(
        Path::new(p),
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 48 << 20,
            max_chunk_rows: 128,
            max_manifest_rows: 32,
        },
    )?)
}
fn open(g: u64, n: usize, create: bool) -> R<Vec<Provider>> {
    let mut ps = Vec::new();
    for s in 0..n {
        let mut conf = cfg(s);
        conf.owner_generation = g;
        let name = if g == 7 {
            format!("./provider-{s}")
        } else {
            format!("./renewal-{s}")
        };
        ps.push(if create {
            Provider::create(Path::new(&name), conf)?
        } else {
            Provider::open(Path::new(&name), conf)?
        });
    }
    Ok(ps)
}
fn window(g: u64) -> (u64, u64) {
    match g {
        7 => (20, 100),
        8 => (98, 110),
        _ => unreachable!(),
    }
}
fn budget_id(i: usize) -> Hash {
    [160 + i as u8; 32]
}
fn claim(i: usize, n: usize) -> Hash {
    if i < n * 6 {
        [100 + i as u8; 32]
    } else {
        let mut t = [8; 32];
        t[1] = (i - n * 6) as u8;
        t
    }
}
fn bind_owner(c: &Contract, t: &Value, i: usize) -> R<NativeCellShardRetentionRequestV1> {
    let budget = budget_id(i);
    let w = c.manifest().size();
    let amt = face("balanced", w);
    let own = c.owner();
    let res = cap(w, own.retain_until_height - own.retain_from_height);
    Ok(NativeCellShardRetentionRequestV1 {
        policy: NativeBudgetPolicyV1 {
            budget,
            source: funding_id(t)?,
            monetary_cap: amt,
            deadline: own.retain_until_height,
            resource_cap: res.clone(),
            max_inflight: 1,
        },
        claim: NativeBudgetClaimV1 {
            claim: own.funding_operation,
            budget,
            subject: c.retention_contract().commitment(own.provider_store),
            beneficiary: public(who(own.slot as usize)),
            monetary_reservation: amt,
            resource_reservation: res,
        },
        contract: c.clone(),
    })
}
struct State {
    jobs: Vec<Value>,
    tasks: Vec<Value>,
    ops: Vec<Value>,
    subjects: Vec<Value>,
    txs: Vec<Value>,
    width: usize,
    dl: Instant,
}
impl State {
    fn read(width: usize) -> R<Self> {
        assert!(!Path::new("seeds").exists());
        let mut a = Self {
            jobs: read_json("pins.json")?,
            tasks: read_json("tasks.json")?,
            ops: read_json("ops.json")?,
            subjects: vec![],
            txs: vec![],
            width,
            dl: Instant::now() + Duration::from_secs(125),
        };
        if Path::new("subjects.json").exists() {
            a.subjects = read_json("subjects.json")?;
            a.txs = read_json("receipts.json")?;
        }
        Ok(a)
    }
    fn save(&self) -> R<()> {
        for (f, v) in [
            ("ops", &self.ops),
            ("tasks", &self.tasks),
            ("subjects", &self.subjects),
            ("receipts", &self.txs),
        ] {
            fs::write(format!("{f}.json"), serde_json::to_vec(v)?)?;
        }
        Ok(())
    }
    fn idx(&self, g: u64, j: usize, s: usize) -> usize {
        if g == 7 {
            j * 6 + s
        } else {
            self.jobs.len() * 6 + j * self.width + s
        }
    }

    // Re-open funded effects with an empty cache. New-term publication is the
    // only action allowed to take separate input, from the live prior owner.
    fn sync(
        &mut self,
        node: &mut Node,
        journal: &mut Journal,
        ps: &mut [Provider],
        g: u64,
        jobs: std::ops::Range<usize>,
        mut src: Option<&mut [Provider]>,
    ) -> R<Vec<Value>> {
        let first = src.is_some();
        let stage = store(&format!("scratch/stage-{g}-{first}.sqlite"))?;
        let n = self.jobs.len();
        let h = height(node, &self.tasks[0])?;
        let (start, end) = window(g);
        assert!((start..end).contains(&h));
        let mut log = vec![];
        for j in jobs {
            let job = &self.jobs[j];
            let b = binding(job)?;
            for (s, p) in ps.iter_mut().enumerate() {
                let i = self.idx(g, j, s);
                let c = if let Some(ref mut old) = src {
                    assert_eq!((g, h, i), (8, 98, self.ops.len()));
                    let op = decode(&self.ops[j * 6 + s])?;
                    let prior = old[s].descriptor(&b, op, self.dl)?;
                    let item = old[s].read(&b, op, self.dl, &mut || Ok(()))?;
                    let wire = item.shard().encode();
                    assert_eq!(item.shard().id(), decode(&job["ids"][s])?);
                    let mut owner = prior.owner().clone();
                    owner.owner_generation = g;
                    owner.original_operation = [70 + j as u8; 32];
                    owner.provider_store = p.store_id();
                    owner.funding_operation = claim(i, n);
                    owner.retain_from_height = start;
                    owner.retain_until_height = end;
                    let replacement = Contract::from_verified_shard(
                        owner,
                        &b,
                        prior.codeword(),
                        prior.placement(),
                        &wire,
                    )?;
                    Provider::cache_shard(
                        &replacement,
                        replacement.operation(),
                        &wire,
                        &stage,
                        self.dl,
                    )?;
                    self.ops.push(json!(hex::encode(replacement.operation())));
                    replacement
                } else {
                    p.descriptor(&b, decode(&self.ops[i])?, self.dl)?
                };
                let req = bind_owner(&c, &self.tasks[i], i)?;
                assert_eq!(req.claim.claim, claim(i, n));
                assert_eq!(
                    (c.owner().retain_from_height, c.owner().retain_until_height),
                    (start, end)
                );
                let observed = node.observe_funding(req.policy.source)?;
                let row = observed.row.ok_or("funding")?;
                assert_eq!(observed.anchor.height, h);
                assert_eq!(row["provider"], hex::encode(public(who(s))));
                assert_eq!(row["remaining"], req.policy.monetary_cap);
                assert_eq!(row["deadline"], if g == 7 { 120 + s } else { 130 + s });
                let subject = json!(hex::encode(req.claim.subject));
                if self.subjects.len() == i {
                    self.subjects.push(subject.clone());
                }
                assert_eq!(self.subjects[i], subject);
                let result = node.retain_native_cell_shard(journal, p, &stage, req, self.dl)?;
                let ack = &result.native.target;
                assert!(ack.acknowledged && !ack.retired);
                assert_eq!(
                    result.native.replay,
                    if first {
                        NativeBudgetReplayV1::New
                    } else {
                        NativeBudgetReplayV1::Done
                    }
                );
                assert_eq!(result.stored.shard().id(), decode(&job["ids"][s])?);
                assert_eq!(result.stored.operation(), c.operation());
                assert_eq!(ack.operation, c.operation());
                log.push(json!([
                    i,
                    hex::encode(ack.operation),
                    hex::encode(ack.store_id),
                    hex::encode(result.stored.shard().id()),
                    hex::encode(result.native.effect),
                    ack.payload_bytes,
                    ack.reserved_bytes,
                    ack.physical_arena_bytes,
                    ack.initial_copy_bytes_committed,
                    ack.repair_bytes_committed,
                    row["remaining"],
                    format!("{:?}", result.native.replay)
                ]));
            }
        }
        if !first {
            assert_eq!(stage.cache_usage()?.chunk_rows, 0);
        }
        Ok(log)
    }

    fn serve(&self, node: &mut Node, g: u64, h: u64, ps: &mut [Provider]) -> R<Value> {
        let (start, end) = window(g);
        let tip = node.active()?;
        assert!((start..end).contains(&h));
        assert_eq!(height(node, &self.tasks[0])?, h);
        let owner: Value = serde_json::from_slice(&fs::read("roster.json")?)?;
        let mut versions = [
            CellVersionContentV2::decode(&fs::read("packed")?)?,
            CellVersionContentV2::decode(&fs::read("parent")?)?,
        ];
        let models = versions
            .each_ref()
            .map(|x| context(x.version().model().closure(), true));
        let envs = versions
            .each_ref()
            .map(|x| context(x.version().environment(), false));
        let keys = ["child", "parent"];
        let contexts: [CellVersionLoaderContextV1<'_>; 2] =
            std::array::from_fn(|i| CellVersionLoaderContextV1 {
                commitment: dig(&owner[keys[i]]["version"]).unwrap(),
                model: &models[i],
                environment: &envs[i],
            });
        let dir = format!("scratch/request-{g}-{h}");
        fs::create_dir(&dir)?;
        let name = format!("{dir}/content.sqlite");
        let dst = store(&name)?;
        assert_eq!(dst.cache_usage()?.chunk_rows, 0);
        for v in &versions {
            for m in v.version().manifests() {
                dst.put_manifest(m.id(), &m.encode())?;
            }
        }
        let mut budget = CellRs46RepairBudgetV1::new_with_cache(
            self.dl,
            8,
            if ps.len() == 6 { 126954 } else { 84636 },
            208994,
            164080,
        );
        let mut raw = 0;
        let mut missing = 0;
        for (j, job) in self.jobs.iter().enumerate() {
            let b = binding(job)?;
            let mut strands = vec![];
            for (s, p) in ps.iter_mut().enumerate() {
                let op = decode(&self.ops[self.idx(g, j, s)])?;
                let item = p.read(&b, op, self.dl, &mut || Ok(()))?;
                assert_eq!(item.operation(), op);
                assert_eq!(item.provider_store(), p.store_id());
                assert_eq!(item.shard().id(), decode(&job["ids"][s])?);
                strands.push(item.shard().encode());
            }
            let c = ps[0].descriptor(&b, decode(&self.ops[self.idx(g, j, 0)])?, self.dl)?;
            let inputs: Vec<_> = strands
                .iter()
                .enumerate()
                .map(|(s, x)| CellRs46ShardInputV1 {
                    index: s as u8,
                    wire: x,
                })
                .collect();
            let k = usize::from(j == 7);
            let pin = versions[k].pin_for_owner(&contexts[k], dig(&owner[keys[k]]["tcv2"])?)?;
            let target = CellRs46CacheTargetV1 {
                store: &dst,
                content: &pin,
            };
            let observed = c.codeword().repair_chunk_to_cache(
                &b,
                decode(&job["code"])?,
                &inputs,
                target,
                &mut budget,
            )?;
            assert!(observed.cache_readback_observed() && observed.rejected_slots().is_empty());
            assert_eq!(observed.verified_slots(), &[0, 1, 2, 3, 4, 5][..ps.len()]);
            for repaired in observed.repaired_shards() {
                assert_eq!(
                    repaired.id(),
                    decode(&job["ids"][repaired.index() as usize])?
                );
                missing += 1;
            }
            raw += observed.source().len();
        }
        drop(dst);
        let dst = CellStoreV1::open_read_only(Path::new(&name))?;
        let cache = dst.cache_usage()?;
        let mut readback = Value::Null;
        if self.jobs.len() == 8 {
            let mut order = [0usize, 1];
            order.sort_by_key(|&i| contexts[i].commitment);
            let entries = order.map(|i| CellRetainedVersionEntryV1 {
                version: versions[i].version().clone(),
                retain_from_height: start,
                retain_until_height: end,
            });
            let roster = CellRetainedVersionSetV1::new(g, entries.into())?;
            let views = order.map(|i| CellVersionLoaderContextV1 {
                commitment: contexts[i].commitment,
                model: &models[i],
                environment: &envs[i],
            });
            let current = CellRetainedSetOwnerV1 {
                commitment: dig(&owner["windows"][g.to_string()])?,
                epoch: g,
                current_height: h,
                required_until_height: end,
                versions: &views,
            };
            versions.sort_by_key(CellVersionContentV2::commitment);
            let graph = CellVersionContentClosureV3::new(
                vec![owner["proof"]["child_slot"].as_u64().unwrap() as u16],
                versions.into(),
            )?;
            let roots = [dig(&owner["proof"]["root"])?];
            let lineage = CellContentLineagePinV3 {
                commitment: dig(&owner["proof"]["commitment"])?,
                roots: &roots,
            };
            let mut session = CellContentReadSessionV2::new(
                CellReleaseLimitsV1 {
                    deadline: self.dl,
                    max_payload_bytes: 131312,
                    max_chunks: 14,
                },
                2,
            )?;
            let receipt = roster.verify_content_lineage_cached(
                &graph,
                &dst,
                &current,
                &lineage,
                &mut session,
            )?;
            let u = receipt.usage();
            readback = json!([
                receipt.epoch(),
                receipt.current_height(),
                hex::encode(receipt.retained_commitment()),
                hex::encode(receipt.content().commitment()),
                u.attempted_scans,
                u.reserved_chunks,
                u.reserved_payload_bytes
            ]);
        }
        drop(dst);
        fs::remove_dir_all(dir)?;
        assert_eq!(tip, node.active()?);
        let u = budget.usage();
        Ok(json!([
            g,
            h,
            hex::encode(tip.0),
            ps.len() * self.jobs.len(),
            raw,
            missing,
            u.attempts_committed,
            u.input_bytes_committed,
            u.reconstruction_bytes_committed,
            u.cache_bytes_committed,
            cache.chunk_rows,
            cache.manifest_rows,
            cache.logical_bytes,
            readback
        ]))
    }
    fn retire(
        &self,
        node: &mut Node,
        journal: &mut Journal,
        g: u64,
        ps: &mut [Provider],
        repeat: bool,
    ) -> R<Vec<Value>> {
        let (_, end) = window(g);
        let h = height(node, &self.tasks[0])?;
        assert!(h == end || (repeat && h > end));
        let mut records = vec![];
        for (j, job) in self.jobs.iter().enumerate() {
            let b = binding(job)?;
            for (s, p) in ps.iter_mut().enumerate() {
                let i = self.idx(g, j, s);
                let ack =
                    node.retire_native_cell_shard(journal, p, &b, decode(&self.ops[i])?, self.dl)?;
                assert!(ack.retired);
                assert_eq!(ack.funding_operation, claim(i, self.jobs.len()));
                if !repeat {
                    assert_eq!(
                        journal.record_resources(
                            ack.funding_operation,
                            NativeResourceOutcomeV1::Positive,
                            Some(cap(ack.payload_bytes, end - window(g).0))
                        )?,
                        NativeBudgetReplayV1::New
                    );
                }
                records.push(json!([
                    i,
                    ack.reserved_bytes,
                    ack.initial_copy_bytes_committed,
                    ack.repair_bytes_committed
                ]));
            }
        }
        Ok(records)
    }
    fn pay(&mut self, node: &mut Node, h: u64, g: u64, job: usize) -> R<Vec<Vec<u8>>> {
        let mut txs = vec![];
        for s in 0..if g == 7 { 6 } else { self.width } {
            let i = self.idx(g, job, s);
            assert_eq!(self.txs.len(), i);
            let mut body = decode(&self.tasks[i])?.to_vec();
            body.extend(decode(&self.subjects[i])?);
            let provider = signed(
                node.settings(),
                who(s),
                node.next_nonce(public(who(s)))?,
                4,
                body.clone(),
            );
            let client = signed(
                node.settings(),
                0,
                node.next_nonce(public(0))? + s as u64,
                5,
                body,
            );
            assert_eq!((provider.len(), client.len()), (223, 223));
            self.txs.push(json!([
                i,
                h,
                hex::encode(hash(b"tx-id", &[&provider])),
                hex::encode(hash(b"tx-id", &[&client]))
            ]));
            txs.extend([provider, client]);
        }
        Ok(txs)
    }
    fn receipts(&self, node: &mut Node, journal: &mut Journal) -> R<Vec<Value>> {
        let mut records = vec![];
        for (i, entry) in self.txs.iter().enumerate() {
            let op = decode(&entry[3])?;
            let id = claim(i, self.jobs.len());
            let observed = journal.reobserve_native_payment(node, id)?.observed;
            assert_eq!(observed.subject, decode(&self.subjects[i])?);
            assert_eq!(observed.source, funding_id(&self.tasks[i])?);
            assert_eq!(observed.operation, op);
            assert_eq!(
                journal.record_native_payment(node, id, op)?,
                NativeBudgetReplayV1::Done
            );
            records.push(json!([
                hex::encode(op),
                observed.anchor.height,
                hex::encode(observed.anchor.block),
                observed.gross_escrow_debit,
                observed.beneficiary_credit
            ]));
        }
        Ok(records)
    }
}

fn checkpoint(node: &mut Node, journal: &Journal, st: &State) -> R<Value> {
    let mut count = 0;
    let mut amount = 0;
    let h = height(node, &st.tasks[0])?;
    let tip = node.active()?.0;
    for task in &st.tasks {
        let v = node.observe_funding(funding_id(task)?)?;
        assert_eq!(v.anchor.height, h);
        assert_eq!(v.anchor.block, tip);
        if let Some(row) = v.row {
            count += 1;
            amount += row["remaining"].as_u64().ok_or("amount")?;
        }
    }
    let ledger = journal.report()?;
    let totals = ledger["budgets"]
        .as_array()
        .unwrap()
        .iter()
        .fold([0u64; 6], |mut t, b| {
            for (i, k) in [
                "committed_units",
                "historically_observed_beneficiary_credit",
                "historically_observed_native_gross_debit",
                "pending_effects",
            ]
            .iter()
            .enumerate()
            {
                t[i] += b[k].as_u64().unwrap();
            }
            t[4] += b["resource_charge"][0].as_u64().unwrap();
            t[5] += b["resource_charge"][1].as_u64().unwrap();
            t
        });
    Ok(json!([
        h,
        hex::encode(tip),
        balances(node)?,
        count,
        amount,
        ledger["sequence"],
        ledger["claim_count"],
        totals
    ]))
}
fn phase(node: &mut Node, kind: &str, action: &str) -> R<Value> {
    let width = if kind == "six" { 6 } else { 4 };
    let mut a = State::read(width).map_err(|e| format!("inputs: {e}"))?;
    let n = a.jobs.len();
    let mut j = open_budget(node)?;
    let start = checkpoint(node, &j, &a)?;
    let mut out = json!({"start":start});
    let mut sync = vec![];
    let mut loaded = vec![];
    let mut blocks = vec![];
    let mut retired = vec![];
    match action {
        "old" => {
            let mut old = open(7, 6, false)?;
            sync.extend(
                a.sync(node, &mut j, &mut old, 7, 0..n, None)
                    .map_err(|e| format!("replay: {e}"))?,
            );
            for h in 20..98 {
                loaded.push(a.serve(node, 7, h, &mut old)?);
                let mut txs = vec![];
                if h >= 81 {
                    for i in a.tasks.len()..((6 + width) * n).min(a.tasks.len() + 4) {
                        let s = (i - n * 6) % width;
                        let ix = (i - n * 6) / width;
                        let amt = face("balanced", a.jobs[ix]["wire"].as_u64().unwrap());
                        let (task, tx) = prepare(
                            node,
                            public(who(s)),
                            amt,
                            130 + s as u64,
                            node.next_nonce(public(0))? + txs.len() as u64,
                        );
                        assert_eq!(tx.len(), 239);
                        txs.push(tx);
                        a.tasks.push(json!(hex::encode(task)));
                    }
                }
                let size = txs.len();
                mine(node, txs, h + 1)?;
                if h >= 81 {
                    blocks.push(json!([
                        h + 1,
                        size,
                        balances(node)?,
                        hex::encode(node.active()?.0)
                    ]));
                }
            }
            out["tasks"] = json!(a.tasks);
        }
        "partial" | "resume" | "both" => {
            let mut old = open(7, 6, false).map_err(|e| format!("open prior: {e}"))?;
            let mut new =
                open(8, width, action == "partial").map_err(|e| format!("open next: {e}"))?;
            sync.extend(
                a.sync(node, &mut j, &mut old, 7, 0..n, None)
                    .map_err(|e| format!("replay: {e}"))?,
            );
            let cut = n / 2;
            let (first, last) = match action {
                "partial" => (0, cut),
                "resume" => (cut, n),
                _ => (n, n),
            };
            if first > 0 {
                sync.extend(a.sync(node, &mut j, &mut new, 8, 0..first, None)?);
            }
            if first < last {
                sync.extend(
                    a.sync(node, &mut j, &mut new, 8, first..last, Some(&mut old))
                        .map_err(|e| format!("handoff: {e}"))?,
                );
            }
            if action == "partial" {
                out["ledger"] = j.report()?;
            } else {
                let h = if action == "resume" { 98 } else { 99 };
                for (g, p) in [(7, &mut old), (8, &mut new)] {
                    loaded.push(a.serve(node, g, h, p)?);
                }
                out["ledger"] = j.report()?;
                if action == "resume" {
                    out["subjects"] = json!(a.subjects);
                }
                mine(node, vec![], h + 1)?;
            }
        }
        "switch" | "new" | "last" => {
            let mut new = open(8, width, false)?;
            sync.extend(
                a.sync(node, &mut j, &mut new, 8, 0..n, None)
                    .map_err(|e| format!("replay: {e}"))?,
            );
            let (lo, hi) = match action {
                "switch" => (100, 104),
                "new" => (104, 109),
                _ => (109, 110),
            };
            if lo == 100 {
                let mut old = open(7, 6, false)?;
                retired.extend(a.retire(node, &mut j, 7, &mut old, false)?);
            }
            for h in lo..hi {
                loaded.push(a.serve(node, 8, h, &mut new)?);
                let begin = a.txs.len();
                let txs = if h - 100 < n as u64 {
                    a.pay(node, h + 1, 7, (h - 100) as usize)?
                } else {
                    vec![]
                };
                let cnt = txs.len();
                mine(node, txs, h + 1)?;
                for i in begin..a.txs.len() {
                    assert_eq!(
                        j.record_native_payment(node, claim(i, n), decode(&a.txs[i][3])?)?,
                        NativeBudgetReplayV1::New
                    );
                }
                blocks.push(json!([
                    h + 1,
                    cnt,
                    balances(node)?,
                    hex::encode(node.active()?.0)
                ]));
            }
            out["observed"] = json!(a.receipts(node, &mut j)?);
            out["ledger"] = j.report()?;
        }
        "finish" | "reopen" => {
            let repeat = action == "reopen";
            let mut new = open(8, width, false)?;
            if repeat {
                retired.extend(a.retire(node, &mut j, 7, &mut open(7, 6, false)?, true)?);
            }
            retired.extend(a.retire(node, &mut j, 8, &mut new, repeat)?);
            if !repeat {
                for h in 111..=140 {
                    let job = (h - 111) as usize;
                    let txs = if job < n && kind != "mixed" {
                        a.pay(node, h, 8, job)?
                    } else {
                        vec![]
                    };
                    let cnt = txs.len();
                    mine(node, txs, h)?;
                    blocks.push(json!([
                        h,
                        cnt,
                        balances(node)?,
                        hex::encode(node.active()?.0)
                    ]));
                }
                for i in 6 * n..a.txs.len() {
                    assert_eq!(
                        j.record_native_payment(node, claim(i, n), decode(&a.txs[i][3])?)?,
                        NativeBudgetReplayV1::New
                    );
                }
            }
            out["observed"] = json!(a.receipts(node, &mut j)?);
            for i in 0..a.tasks.len() {
                assert_eq!(
                    j.close_expired(node, budget_id(i))?,
                    if repeat {
                        NativeBudgetReplayV1::Done
                    } else {
                        NativeBudgetReplayV1::New
                    }
                );
            }
            out["transactions"] = json!(a.txs);
            out["ledger"] = j.report()?;
        }
        _ => return Err("phase".into()),
    }
    out["end"] = checkpoint(node, &j, &a)?;
    out["sync"] = json!(sync);
    out["loads"] = json!(loaded);
    out["blocks"] = json!(blocks);
    out["retired"] = json!(retired);
    a.save()?;
    Ok(out)
}
fn main() -> R<()> {
    let a: Vec<String> = std::env::args().collect();
    let mut node = chain(&a[1])?;
    let r = match a[2].as_str() {
        "fund" => funding(&mut node, 6 * a[3].parse::<usize>()?, "balanced")?,
        "store" => exercise(&mut node, "balanced", false)?,
        action => phase(&mut node, &a[1], action)?,
    };
    println!("{r}");
    Ok(())
}
