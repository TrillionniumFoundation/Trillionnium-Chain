//! Public development-only ordinary Task receipts and original provider retirement.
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
fn held_cfg() -> CellRs46ShardProviderConfigV1 {
    let mut conf = cfg(0);
    conf.owner_generation = 8;
    conf.capacity_bytes = 2 * PAGE;
    conf.maximum_obligations = 1;
    conf
}

fn service(node: &mut Node) -> R<Value> {
    assert!(!Path::new("seeds").exists());
    let begin = Instant::now();
    let deadline = begin + Duration::from_secs(130);
    let jobs = read_json("pins.json")?;
    let mut tasks = read_json("tasks.json")?;
    let mut ops = read_json("ops.json")?;
    let mut journal = open_budget(node)?;
    let mut providers = Vec::new();
    for s in 0..6 {
        providers.push(CellRs46ShardProviderV1::open(
            Path::new(&format!("./provider-{s}")),
            cfg(s),
        )?);
    }
    let n = jobs.len();
    let mut subjects = Vec::new();
    for (j, g) in jobs.iter().enumerate() {
        let b = binding(g)?;
        for (s, p) in providers.iter_mut().enumerate() {
            let c = p.descriptor(&b, decode(&ops[6 * j + s])?, deadline)?;
            subjects.push(json!(hex::encode(
                c.retention_contract().commitment(p.store_id())
            )));
        }
    }
    let mut reads = Vec::new();
    let mut ret = Vec::new();
    let mut renew = None;
    let mut tx_bytes = 0;
    let start = balances(node)?;
    for h in 20..100 {
        assert_eq!(height(node, &tasks[0])?, h);
        let mut bytes = 0;
        let mut raw = 0;
        let mut budget = CellRs46RepairBudgetV1::new(deadline, 8, 126954, 208994);
        for (j, g) in jobs.iter().enumerate() {
            let b = binding(g)?;
            let mut strands = Vec::new();
            let mut code = None;
            for (s, p) in providers.iter_mut().enumerate() {
                let op = decode(&ops[j * 6 + s])?;
                let item = p.read(&b, op, deadline, &mut || Ok(()))?;
                assert_eq!(item.shard().id(), decode(&g["ids"][s])?);
                assert_eq!(item.operation(), op);
                let data = item.shard().encode();
                bytes += data.len();
                if s == 0 {
                    let contract = p.descriptor(&b, op, deadline)?;
                    code = Some(contract.codeword().clone());
                    if h == 99 && j == 0 {
                        let mut owner = contract.owner().clone();
                        owner.provider_store = held_cfg().store_id()?;
                        owner.owner_generation = 8;
                        owner.original_operation = [71; 32];
                        owner.funding_operation = [148; 32];
                        owner.retain_from_height = 100;
                        owner.retain_until_height = 110;
                        let new = CellRs46ShardContractV1::from_verified_shard(
                            owner,
                            &b,
                            contract.codeword(),
                            contract.placement(),
                            &data,
                        )?;
                        let stage = CellStoreV1::open(
                            Path::new("./handoff.sqlite"),
                            CellCacheConfigV4 {
                                max_database_bytes: 64 << 20,
                                max_logical_bytes: 48 << 20,
                                max_chunk_rows: 128,
                                max_manifest_rows: 32,
                            },
                        )?;
                        CellRs46ShardProviderV1::cache_shard(
                            &new,
                            new.operation(),
                            &data,
                            &stage,
                            deadline,
                        )?;
                        renew = Some((new, stage));
                    }
                }
                strands.push(data);
            }
            let inputs: Vec<_> = strands
                .iter()
                .enumerate()
                .map(|(s, x)| CellRs46ShardInputV1 {
                    index: s as u8,
                    wire: x,
                })
                .collect();
            let observed =
                code.unwrap()
                    .repair_chunk(&b, decode(&g["code"])?, &inputs, &mut budget)?;
            assert_eq!(observed.verified_slots(), &[0, 1, 2, 3, 4, 5]);
            assert!(observed.repaired_shards().is_empty());
            raw += observed.source().len();
        }
        let u = budget.usage();
        reads.push(json!([
            h,
            n * 6,
            bytes,
            raw,
            u.attempts_committed,
            u.input_bytes_committed,
            u.reconstruction_bytes_committed,
            hex::encode(node.active()?.0)
        ]));
        let mut batch = Vec::new();
        if h == 98 {
            let (task, tx) = prepare(node, public(1), 1231, 130, node.next_nonce(public(0))?);
            tx_bytes = tx.len();
            batch.push(tx);
            tasks.push(json!(hex::encode(task)));
        }
        mine(node, batch, h + 1)?;
    }
    assert_eq!(height(node, &tasks[0])?, 100);
    let (contract, stage) = renew.ok_or("replacement")?;
    let mut next = CellRs46ShardProviderV1::create(Path::new("./replacement"), held_cfg())?;
    let budget = [208; 32];
    let extra = contract.retention_contract().commitment(next.store_id());
    let req = NativeCellShardRetentionRequestV1 {
        policy: NativeBudgetPolicyV1 {
            budget,
            source: funding_id(tasks.last().unwrap())?,
            monetary_cap: 1231,
            deadline: 110,
            resource_cap: cap(4177, 10),
            max_inflight: 1,
        },
        claim: NativeBudgetClaimV1 {
            claim: contract.owner().funding_operation,
            budget,
            subject: extra,
            beneficiary: public(1),
            monetary_reservation: 1231,
            resource_reservation: cap(4177, 10),
        },
        contract: contract.clone(),
    };
    let effect = node.retain_native_cell_shard(&mut journal, &mut next, &stage, req, deadline)?;
    assert_eq!(effect.native.replay, NativeBudgetReplayV1::New);
    assert_eq!(effect.stored.shard().id(), decode(&jobs[0]["ids"][0])?);
    assert_eq!(effect.native.target.reserved_bytes, 8192);
    drop(stage);
    fs::remove_file("handoff.sqlite")?;
    for (j, g) in jobs.iter().enumerate() {
        let b = binding(g)?;
        for (s, p) in providers.iter_mut().enumerate() {
            let i = 6 * j + s;
            let ack =
                node.retire_native_cell_shard(&mut journal, p, &b, decode(&ops[i])?, deadline)?;
            assert!(ack.retired);
            ret.push(json!([
                i,
                100,
                ack.reserved_bytes,
                ack.initial_copy_bytes_committed,
                ack.repair_bytes_committed
            ]));
            assert_eq!(
                journal.record_resources(
                    ack.funding_operation,
                    NativeResourceOutcomeV1::Positive,
                    Some(cap(ack.payload_bytes, 80))
                )?,
                NativeBudgetReplayV1::New
            );
        }
    }
    let mut extension = Vec::new();
    let b = binding(&jobs[0])?;
    for h in 100..110 {
        assert_eq!(height(node, &tasks[0])?, h);
        let o = next.read(&b, contract.operation(), deadline, &mut || Ok(()))?;
        assert_eq!(o.shard().id(), decode(&jobs[0]["ids"][0])?);
        extension.push(json!([
            h,
            o.shard().encode().len(),
            hex::encode(node.active()?.0)
        ]));
        mine(node, vec![], h + 1)?;
    }
    let end_height = height(node, &tasks[0])?;
    assert_eq!(end_height, 110);
    let ack =
        node.retire_native_cell_shard(&mut journal, &mut next, &b, contract.operation(), deadline)?;
    assert!(ack.retired);
    ret.push(json!([
        n * 6,
        110,
        ack.reserved_bytes,
        ack.initial_copy_bytes_committed,
        ack.repair_bytes_committed
    ]));
    assert_eq!(
        journal.record_resources(
            ack.funding_operation,
            NativeResourceOutcomeV1::Positive,
            Some(cap(ack.payload_bytes, 10))
        )?,
        NativeBudgetReplayV1::New
    );

    subjects.push(json!(hex::encode(extra)));
    ops.push(json!(hex::encode(contract.operation())));
    fs::write("subjects.json", serde_json::to_vec(&subjects)?)?;
    fs::write("tasks.json", serde_json::to_vec(&tasks)?)?;
    fs::write("ops.json", serde_json::to_vec(&ops)?)?;
    Ok(
        json!({"before":start,"end":balances(node)?,"renewal_task":tasks.last(),"new_op":ops.last(),
          "new_store":hex::encode(ack.store_id),"new_cost":tx_bytes,"term":reads,"extended":extension,
          "retired":ret,"subjects":subjects,"ledger":journal.report()?,"height":end_height}),
    )
}

fn claim(i: usize, last: usize) -> Hash {
    if i == last {
        [148; 32]
    } else {
        [100 + i as u8; 32]
    }
}
fn budget(i: usize, last: usize) -> Hash {
    if i == last {
        [208; 32]
    } else {
        [160 + i as u8; 32]
    }
}
fn outcome(node: &mut Node, paid: bool) -> R<Value> {
    let tasks = read_json("tasks.json")?;
    let effects = read_json("subjects.json")?;
    let last = tasks.len() - 1;
    let mut journal = open_budget(node)?;
    assert_eq!(height(node, &tasks[0])?, 110);
    let mut acceptance = Vec::new();
    let mut steps = Vec::new();
    let mut transfers = Vec::new();
    let before = balances(node)?;
    for h in 111..=132 {
        let mut txs = Vec::new();
        if paid && h <= 119 {
            for i in (6 * (h - 111) as usize)..tasks.len().min(6 * (h - 110) as usize) {
                let s = if i == last { 0 } else { i % 6 };
                let mut body = decode(&tasks[i])?.to_vec();
                body.extend(decode(&effects[i])?);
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
                    node.next_nonce(public(0))? + txs.len() as u64 / 2,
                    5,
                    body,
                );
                assert_eq!((provider.len(), client.len()), (223, 223));
                let op = hash(b"tx-id", &[&client]);
                transfers.push(json!([
                    i,
                    h,
                    hex::encode(hash(b"tx-id", &[&provider])),
                    hex::encode(op)
                ]));
                acceptance.push(op);
                txs.extend([provider, client]);
            }
        }
        let n = txs.len();
        mine(node, txs, h)?;
        assert_eq!(height(node, &tasks[0])?, h);
        steps.push(json!([
            h,
            n,
            balances(node)?,
            hex::encode(node.active()?.0)
        ]));
    }
    let owned = balances(node)?;
    let mut payments = Vec::new();
    if paid {
        assert_eq!(acceptance.len(), tasks.len());
        for (i, op) in acceptance.iter().enumerate() {
            let id = claim(i, last);
            assert_eq!(
                journal.record_native_payment(node, id, *op)?,
                NativeBudgetReplayV1::New
            );
            let r = journal.reobserve_native_payment(node, id)?.observed;
            assert_eq!(r.subject, decode(&effects[i])?);
            assert_eq!(r.operation, *op);
            assert_eq!(r.source, funding_id(&tasks[i])?);
            payments.push(json!([
                hex::encode(*op),
                r.anchor.height,
                hex::encode(r.anchor.block),
                r.gross_escrow_debit,
                r.beneficiary_credit
            ]));
        }
    }
    for i in 0..tasks.len() {
        assert_eq!(
            journal.close_expired(node, budget(i, last))?,
            NativeBudgetReplayV1::New
        );
    }
    assert_eq!(owned, balances(node)?);
    Ok(
        json!({"before":before,"end":owned,"steps":steps,"transactions":transfers,
        "payments":payments,"ledger":journal.report()?}),
    )
}

fn final_open(node: &mut Node, paid: bool) -> R<Value> {
    let tasks = read_json("tasks.json")?;
    let mut journal = open_budget(node)?;
    let ledger = journal.report()?;
    let mut rows = Vec::new();
    let mut absent = 0;
    for (i, t) in tasks.iter().enumerate() {
        let source = funding_id(t)?;
        if node.observe_funding(source)?.row.is_none() {
            absent += 1;
        }
        let last = tasks.len() - 1;
        if paid {
            let r = journal
                .reobserve_native_payment(node, claim(i, last))?
                .observed;
            assert_eq!(r.source, source);
            assert_eq!(
                journal.record_native_payment(node, claim(i, last), r.operation)?,
                NativeBudgetReplayV1::Done
            );
            rows.push(json!([
                hex::encode(r.operation),
                r.anchor.height,
                hex::encode(r.anchor.block),
                r.gross_escrow_debit,
                r.beneficiary_credit
            ]));
        }
        assert_eq!(
            journal.close_expired(node, budget(i, last))?,
            NativeBudgetReplayV1::Done
        );
    }
    let jobs = read_json("pins.json")?;
    let ops = read_json("ops.json")?;
    let deadline = Instant::now() + Duration::from_secs(45);
    let mut retired = Vec::new();
    for s in 0..=6 {
        let (path, conf) = if s == 6 {
            ("./replacement".to_string(), held_cfg())
        } else {
            (format!("./provider-{s}"), cfg(s))
        };
        let mut p = CellRs46ShardProviderV1::open(Path::new(&path), conf)?;
        for j in 0..if s == 6 { 1 } else { jobs.len() } {
            let i = if s == 6 { tasks.len() - 1 } else { 6 * j + s };
            let ack = node.retire_native_cell_shard(
                &mut journal,
                &mut p,
                &binding(&jobs[j])?,
                decode(&ops[i])?,
                deadline,
            )?;
            assert!(ack.retired);
            retired.push(json!([
                i,
                ack.reserved_bytes,
                ack.initial_copy_bytes_committed,
                ack.repair_bytes_committed
            ]));
        }
    }
    assert_eq!(ledger, journal.report()?);
    Ok(
        json!({"retired":retired,"absent":absent,"payments":rows,"end":balances(node)?,"ledger":ledger}),
    )
}
fn main() -> R<()> {
    let a: Vec<String> = std::env::args().collect();
    let paid = a[1] == "settle";
    let mut node = chain(&a[1])?;
    let r = match a[2].as_str() {
        "fund" => funding(&mut node, 6 * a[3].parse::<usize>()?, "balanced")?,
        "store" => exercise(&mut node, "balanced", false)?,
        "term" => service(&mut node)?,
        "finish" => outcome(&mut node, paid)?,
        "reopen" => final_open(&mut node, paid)?,
        _ => return Err("stage".into()),
    };
    println!("{r}");
    Ok(())
}
