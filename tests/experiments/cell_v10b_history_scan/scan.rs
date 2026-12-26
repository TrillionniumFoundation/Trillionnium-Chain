// Recovery reads an application checkpoint and the native growth branch.
// It never reads generator schedules or previous process output files.
fn account_set(n: &Node, block: Hash) -> R<Vec<u64>> {
    let mut r = vec![];
    for v in std::iter::once(0).chain((0..6).map(who)) {
        r.push(
            n.growth_account(block, public(v))?
                .ok_or("missing account")?
                .balance,
        );
    }
    Ok(r)
}

fn main() -> R<()> {
    let mode = std::env::args().nth(1).ok_or("mode")?;
    assert!(matches!(
        mode.as_str(),
        "short" | "partial" | "finish" | "again"
    ));
    let mut n = chain("six")?;
    let mut j = open_budget(&n)?;
    let s = Session::new()?;
    assert!(s.payments.is_empty());
    let total = s.tasks.len();
    let anchor: Value = serde_json::from_slice(&fs::read("anchor.json")?)?;
    let floor = anchor[0].as_u64().ok_or("checkpoint")?;
    let start = decode(&anchor[1])?;
    let tip = n.active()?.0;
    let top = height(&mut n, &s.tasks[0])?;
    let mut out = json!({"checkpoint":anchor,"start":s.point(&mut n,&j)?});
    let mut cur = tip;
    let mut h = top;
    let mut bytes = 0usize;
    let mut items = vec![];
    let mut route = vec![];
    let limit = if mode == "short" { 8 } else { 64 };
    // No state changes until we have a complete descending path to the cursor.
    while cur != start && h > floor && items.len() < limit {
        let packet = n.growth_packet(cur)?;
        let size = packet.encode()?.len();
        assert_eq!(packet.id()?, cur);
        let header = &packet.header.ledger;
        assert_eq!(header.height, h);
        assert_eq!(header.network, n.settings().network());
        assert_eq!(header.parameters, n.settings().parameters());
        let parent = header.parent;
        bytes += size;
        if bytes > 8 * 1024 * 1024 {
            return Err("fixture history budget".into());
        }
        route.push(json!([
            h,
            hex::encode(cur),
            hex::encode(parent),
            size,
            packet.transactions.len(),
            packet.transactions.iter().map(Vec::len).sum::<usize>()
        ]));
        items.push((h, cur, packet.transactions));
        cur = parent;
        h -= 1;
    }
    out["route"] = json!(route);
    out["volume"] = json!([items.len(), bytes, limit]);
    if h != floor || cur != start {
        out["status"] = json!("incomplete");
        out["end"] = s.point(&mut n, &j)?;
        println!("{out}");
        return Ok(());
    }
    let mut by_id = std::collections::BTreeMap::<Hash, usize>::new();
    let mut amounts = vec![];
    let mut deadlines = vec![];
    let initial = n.growth_working(start)?;
    let mut balances = account_set(&n, start)?;
    out["initial"] = json!(balances);
    for (i, t) in s.tasks.iter().enumerate() {
        assert!(by_id.insert(decode(t)?, i).is_none());
        let v = initial
            .get(&funding_id(t)?.key())
            .ok_or("missing initial Task")?;
        assert_eq!(v["status"], "reserved");
        assert_eq!(v["owner"], hex::encode(public(0)));
        assert_eq!(v["provider"], hex::encode(public(who(provider(i)))));
        assert!(v["output"].is_null());
        let amount = v["remaining"].as_u64().ok_or("escrow")?;
        assert_eq!(amount, s.f.terms[i].0);
        amounts.push(amount);
        deadlines.push(v["deadline"].as_u64().ok_or("deadline")?);
    }
    let mut proof = vec![None::<(u64, Hash)>; total];
    let mut terminal = vec![None::<(&'static str, u64, Option<Hash>)>; total];
    let mut events = vec![];
    let mut states = vec![];
    let mut fees = 0u64;
    let mut credited = 0u64;
    let mut cancelled = 0u64;
    let mut expired = 0u64;
    for (h, block, txs) in items.into_iter().rev() {
        let working = n.growth_working(block)?;
        for raw in txs {
            let env = Envelope::decode(&raw).map_err(|_| "envelope codec")?;
            assert_eq!(env.network, n.settings().network());
            let task: Hash = env.payload.get(..32).ok_or("missing task")?.try_into()?;
            let i = *by_id.get(&task).ok_or("out of scope task")?;
            let k = provider(i);
            let sender = if env.tag == 4 { who(k) } else { 0 };
            assert_eq!(env.sender, public(sender));
            let op = hash(b"tx-id", &[&raw]);
            let fee = match env.tag {
                3 => 100,
                4 | 5 => 120,
                _ => return Err("unknown fee class".into()),
            };
            let charge = fee + raw.len() as u64;
            let payer = if env.tag == 4 { k + 1 } else { 0 };
            balances[payer] = balances[payer].checked_sub(charge).ok_or("fee")?;
            fees += charge;
            assert!(terminal[i].is_none() && h < deadlines[i]);
            if env.tag == 3 {
                assert_eq!(env.payload.len(), 32);
                assert!(proof[i].is_none());
                terminal[i] = Some(("cancelled", h, Some(op)));
                balances[0] += amounts[i];
                cancelled += amounts[i];
            } else {
                assert_eq!(&env.payload[32..], &decode(&s.subjects[i])?);
                match env.tag {
                    4 => {
                        assert!(proof[i].is_none());
                        proof[i] = Some((h, op));
                    }
                    5 => {
                        assert!(proof[i].is_some());
                        terminal[i] = Some(("settled", h, Some(op)));
                        balances[k + 1] += amounts[i];
                        credited += amounts[i];
                    }
                    _ => return Err("outside fixture transaction grammar".into()),
                }
            }
            events.push(json!([h, env.tag, i, sender, hex::encode(op), raw.len()]));
        }
        let mut count = [0usize; 6];
        let mut held = 0;
        for i in 0..total {
            let v = working.get(&funding_id(&s.tasks[i])?.key());
            if h > deadlines[i] {
                assert!(v.is_none() && terminal[i].is_some());
                count[5] += 1;
                continue;
            }
            let v = v.ok_or("missing retained Task transition")?;
            assert_eq!(v["owner"], hex::encode(public(0)));
            assert_eq!(v["provider"], hex::encode(public(who(provider(i)))));
            assert_eq!(v["deadline"], deadlines[i]);
            if h == deadlines[i] && terminal[i].is_none() {
                assert_eq!(v["status"], "expired");
                assert_eq!(v["remaining"], 0);
                terminal[i] = Some(("expired", h, None));
                balances[0] += amounts[i];
                expired += amounts[i];
            }
            let status = terminal[i].map(|x| x.0).unwrap_or(if proof[i].is_some() {
                "receipt"
            } else {
                "reserved"
            });
            let rem = if terminal[i].is_some() { 0 } else { amounts[i] };
            assert_eq!(v["status"], status);
            assert_eq!(v["remaining"], rem);
            assert_eq!(
                v["output"],
                if proof[i].is_some() {
                    s.subjects[i].clone()
                } else {
                    Value::Null
                }
            );
            held += rem;
            let idx = ["reserved", "receipt", "settled", "cancelled", "expired"]
                .iter()
                .position(|v| *v == status)
                .unwrap();
            count[idx] += 1;
        }
        assert_eq!(balances, account_set(&n, block)?);
        assert_eq!(
            credited + cancelled + expired + held,
            amounts.iter().sum::<u64>()
        );
        states.push(json!([
            h, count, held, credited, cancelled, expired, fees, balances
        ]));
    }
    assert_eq!(tip, n.active()?.0);
    let mut evidence = vec![];
    let mut settled = vec![];
    for i in 0..total {
        let (status, h, op) = terminal[i].ok_or("unresolved Task")?;
        evidence.push(json!([
            i,
            status,
            amounts[i],
            h,
            op.map(hex::encode),
            proof[i].map(|(ph, id)| [json!(ph), json!(hex::encode(id))])
        ]));
        if status != "settled" {
            continue;
        }
        let q = NativePaymentQueryV1 {
            source: funding_id(&s.tasks[i])?,
            subject: decode(&s.subjects[i])?,
            beneficiary: public(who(provider(i))),
            operation: op.ok_or("acceptance")?,
            maximum_gross_units: amounts[i],
        };
        let r = n.native_payment_observation(&q)?;
        assert_eq!((r.anchor.height, r.anchor.block), (top, tip));
        assert_eq!(
            (r.subject, r.source, r.beneficiary),
            (q.subject, q.source, q.beneficiary)
        );
        assert_eq!(
            (r.gross_escrow_debit, r.beneficiary_credit, r.operation),
            (amounts[i], amounts[i], q.operation)
        );
        settled.push((i, r));
    }
    assert_eq!(tip, n.active()?.0);
    out["states"] = json!(states);
    out["events"] = json!(events);
    out["evidence"] = json!(evidence);
    out["owner_checks"] = json!(settled.len());
    let mut appended = 0;
    let mut observations = vec![];
    for (i, r) in settled {
        let status = j.record_native_payment(&mut n, id(i, 2), r.operation)?;
        let checked = j.reobserve_native_payment(&mut n, id(i, 2))?;
        assert_eq!(checked.observed, r);
        let old = checked.historical;
        assert_eq!(
            (old.operation, old.source, old.subject, old.beneficiary),
            (r.operation, r.source, r.subject, r.beneficiary)
        );
        assert_eq!(
            (old.gross_escrow_debit, old.beneficiary_credit),
            (r.gross_escrow_debit, r.beneficiary_credit)
        );
        if status == NativeBudgetReplayV1::New {
            appended += 1;
        }
        observations.push(json!([
            i,
            format!("{status:?}"),
            hex::encode(old.operation),
            old.anchor.height,
            hex::encode(old.anchor.block),
            old.gross_escrow_debit,
            old.beneficiary_credit,
            j.report()?["sequence"]
        ]));
        if mode == "partial" && appended == 9 {
            break;
        }
    }
    out["observations"] = json!(observations);
    out["status"] = json!(if mode == "partial" {
        "interrupted"
    } else {
        "complete"
    });
    out["end"] = s.point(&mut n, &j)?;
    if mode != "partial" {
        out["ledger"] = j.report()?;
    }
    println!("{out}");
    if mode == "partial" {
        std::io::Write::flush(&mut std::io::stdout())?;
        std::process::exit(0)
    }
    Ok(())
}
