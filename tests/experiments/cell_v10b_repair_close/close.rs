// Normal development-chain follow-up after the repaired plan has fully reopened.
fn repair_proof() -> R<Value> {
    Ok(serde_json::from_slice(&fs::read("new-repair.json")?)?)
}
fn note(j: &mut Journal, n: &mut Node, i: usize, operation: Hash) -> R<Value> {
    let k = id(i, 2);
    let v = j.record_native_payment(n, k, operation)?;
    let read = j.reobserve_native_payment(n, k)?;
    let old = read.historical;
    let now = read.observed;
    assert_eq!(now.operation, operation);
    assert_eq!(
        j.record_native_payment(n, k, operation)?,
        NativeBudgetReplayV1::Done
    );
    Ok(json!([
        i,
        format!("{:?}", v),
        hex::encode(operation),
        hex::encode(now.subject),
        old.anchor.height,
        hex::encode(old.anchor.block),
        now.anchor.height,
        hex::encode(now.anchor.block),
        now.gross_escrow_debit,
        now.beneficiary_credit
    ]))
}
fn block(n: &mut Node, h: u64, txs: Vec<Vec<u8>>) -> R<Value> {
    let count = txs.len();
    mine(n, txs, h)?;
    Ok(json!([h, count, balances(n)?, hex::encode(n.active()?.0)]))
}
fn main() -> R<()> {
    let args: Vec<_> = std::env::args().collect();
    let a = args[1].as_str();
    let paid = match args[2].as_str() {
        "paid" => true,
        "expiry" => false,
        _ => panic!(),
    };
    assert!(!Path::new("seeds").exists());
    let mut n = chain("six")?;
    let mut j = open_budget(&n)?;
    let mut s = Session::new()?;
    let r = repair_proof()?;
    assert_eq!(s.tasks.len(), 87);
    let mut out = json!({"start":state(&mut n,&j,&s)?});
    let before = height(&mut n, &s.tasks[0])?;
    let mut blocks = vec![];
    let mut reads = vec![];
    let mut payments = vec![];
    let mut closed = vec![];
    match a {
        "active" => {
            assert_eq!(before, 22);
            let mut p = Platform::open(7, s.dl)?;
            for h in 23..=99 {
                blocks.push(block(&mut n, h, vec![])?);
                if [23, 50, 98, 99].contains(&h) {
                    reads.push(s.serve(&mut n, &mut p, h, false)?);
                }
            }
        }
        "deadline" => {
            assert_eq!(before, 99);
            let mut p = Platform::open(7, s.dl)?;
            reads.push(s.serve(&mut n, &mut p, 99, false)?);
            let binding = repair_request(&p, &repair_id()?)?;
            assert_eq!(hex::encode(binding.claim.subject), r[1].as_str().unwrap());
            assert_eq!(r[0], "New");
            assert_eq!(r[3], true);
            assert_eq!(r[4], false);
            assert_eq!(r[5], 0);
            assert_eq!(r[6], 96);
            assert_eq!(r[8][0], true);
            let cpu = r[8][1].as_u64().unwrap();
            assert!(cpu > 0 && cpu <= r[8][2].as_u64().unwrap());
            drop(p);
            blocks.push(block(&mut n, 100, vec![])?);
            let retired = s.retire(&mut n, &mut j, 7, false)?;
            assert_eq!(retired["shards"][0], json!([0, 4096, 0, 96]));
            out["retired"] = retired;
            // Account one distinct CRS1 input and one acknowledged output. The owner CPU
            // counter is from the actual New invocation, never the subsequent replay.
            let used = NativeBudgetResourcesV1::Repair {
                cpu_ns: cpu,
                download_bytes: 96,
                upload_bytes: 96,
                attempts: 1,
            };
            let applied = j.record_resources(
                id(200, 2),
                NativeResourceOutcomeV1::Positive,
                Some(used.clone()),
            )?;
            let again =
                j.record_resources(id(200, 2), NativeResourceOutcomeV1::Positive, Some(used))?;
            out["resources"] = json!([
                format!("{:?}", applied),
                format!("{:?}", again),
                cpu,
                96,
                96,
                1
            ]);
            out["after_resources"] = state(&mut n, &j, &s)?;
            for i in (0..87).chain([200]) {
                closed.push(json!([
                    i,
                    format!("{:?}", j.close_expired(&mut n, id(i, 3))?)
                ]));
            }
        }
        "storage-block" => {
            assert_eq!(before, 100);
            assert!(s.payments.is_empty());
            blocks.push(s.advance(&mut n, 101)?);
            out["executed"] = json!(s.payments);
        }
        "storage-observe" => {
            assert_eq!(before, 101);
            assert_eq!(s.payments.len(), 6);
            for i in 0..6 {
                payments.push(note(&mut j, &mut n, i, decode(&s.payments[i][3])?)?);
            }
        }
        "storage-rest" => {
            assert_eq!(before, 101);
            assert_eq!(s.payments.len(), 6);
            for h in 102..=115 {
                blocks.push(s.step(&mut n, &mut j, h)?);
            }
            assert_eq!(s.payments.len(), 87);
            out["executed"] = json!(s.payments);
        }
        "choice" => {
            assert_eq!(before, 115);
            let task = repair_id()?;
            let source = n.observe_funding(funding_id(&task)?)?;
            let row = source.row.ok_or("repair Task")?;
            assert_eq!(row["remaining"], 400);
            assert_eq!(row["status"], "reserved");
            assert_eq!(row["owner"], hex::encode(public(0)));
            assert_eq!(row["provider"], hex::encode(public(1)));
            assert_eq!(s.payments.len(), 87);
            let mut txs = vec![];
            if paid {
                let mut body = decode(&task)?.to_vec();
                body.extend(decode(&r[1])?);
                let np = n.next_nonce(public(1))?;
                let ns = n.next_nonce(public(0))?;
                let proof = signed(n.settings(), 1, np, 4, body.clone());
                let accept = signed(n.settings(), 0, ns, 5, body);
                assert_eq!((proof.len(), accept.len()), (223, 223));
                let entry = json!([
                    200,
                    116,
                    hex::encode(hash(b"tx-id", &[&proof])),
                    hex::encode(hash(b"tx-id", &[&accept]))
                ]);
                out["nonces"] = json!([np, ns]);
                out["executed"] = entry.clone();
                s.payments.push(entry);
                txs.extend([proof, accept]);
            }
            blocks.push(block(&mut n, 116, txs)?);
        }
        "prune" => {
            assert_eq!(before, 116);
            let mut ticks = vec![];
            for h in 117..=132 {
                blocks.push(block(&mut n, h, vec![])?);
                let mut accounts = vec![];
                for task in [&s.tasks[0], &repair_id()?] {
                    let actual = n.observe_funding(funding_id(task)?)?;
                    let entry = actual
                        .row
                        .as_ref()
                        .map(|row| json!([row["status"], row["remaining"]]));
                    accounts.push(entry);
                }
                ticks.push(json!([h, accounts]));
            }
            out["ticks"] = json!(ticks);
        }
        "receive" | "reopen" => {
            assert_eq!(before, 132);
            assert_eq!(s.payments.len(), 87 + usize::from(paid));
            // Funds already moved or expired. Only record observed transactions.
            if paid {
                payments.push(note(&mut j, &mut n, 200, decode(&s.payments[87][3])?)?);
            }
            for i in 0..87 {
                if a == "receive" || i == 0 {
                    payments.push(note(&mut j, &mut n, i, decode(&s.payments[i][3])?)?);
                }
            }
            for i in (0..87).chain([200]) {
                closed.push(json!([
                    i,
                    format!("{:?}", j.close_expired(&mut n, id(i, 3))?)
                ]));
            }
            let mut live = vec![];
            for task in s.tasks.iter().chain([&repair_id()?]) {
                live.push(n.observe_funding(funding_id(task)?)?.row.is_some());
            }
            out["present"] = json!(live);
            out["ledger"] = j.report()?;
        }
        _ => panic!(),
    }
    s.save()?;
    out["end"] = state(&mut n, &j, &s)?;
    out["reads"] = json!(reads);
    out["blocks"] = json!(blocks);
    out["payments"] = json!(payments);
    out["closed"] = json!(closed);
    println!("{out}");
    Ok(())
}
