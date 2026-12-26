// One synthetic public storage generation. Only this process creates transactions.
fn grow_one(n: &mut Node, h: u64, txs: Vec<Vec<u8>>) -> R<Value> {
    let count = txs.len();
    mine(n, txs, h)?;
    Ok(json!([h, count, balances(n)?, hex::encode(n.active()?.0)]))
}
fn emit(
    s: &mut Session,
    node: &mut Node,
    j: &mut Journal,
    a: &str,
    blocks: &mut Vec<Value>,
    checks: &mut Vec<Value>,
    reads: &mut Vec<Value>,
    out: &mut Value,
) -> R<()> {
    assert_eq!(s.tasks.len(), 87);
    assert!(s.payments.is_empty());
    if a == "serve" {
        let mut p = Platform::open(7, s.dl)?;
        checks.push(s.replay(node, j, &mut p, false)?);
        for h in 20..100 {
            if [20, 50, 99].contains(&h) {
                reads.push(s.serve(node, &mut p, h, false)?);
            }
            blocks.push(grow_one(node, h + 1, vec![])?);
        }
        drop(p);
        out["retired"] = s.retire(node, j, 7, false)?;
        for i in 0..87 {
            assert_eq!(j.close_expired(node, id(i, 3))?, NativeBudgetReplayV1::New);
        }
        out["checkpoint"] = json!([height(node, &s.tasks[0])?, hex::encode(node.active()?.0)]);
        fs::write("anchor.json", serde_json::to_vec(&out["checkpoint"])?)?;
        return Ok(());
    }
    assert_eq!(a, "execute");
    let mut noted = vec![];
    let mut events = vec![];
    for h in 101..=132 {
        let mut offsets = [0u64; 8];
        let mut txs = vec![];
        let mut accepts = vec![];
        for i in 0usize..87 {
            let b = ((i / 5) * 7 + 3) % 17;
            let t = 101 + (b + b / 3) as u64;
            let tags: &[u8] = match (i % 5, h) {
                (1, d) | (3, d) if d == t => &[4],
                (2, d) if d == t + 1 => &[3],
                (3, d) if d == t + 2 => &[5],
                (4, d) if d == t => &[4, 5],
                _ => &[],
            };
            for &tag in tags {
                let sender = if tag == 4 { who(provider(i)) } else { 0 };
                let mut body = decode(&s.tasks[i])?.to_vec();
                if tag != 3 {
                    body.extend(decode(&s.subjects[i])?);
                }
                let nonce = node.next_nonce(public(sender))? + offsets[sender as usize];
                offsets[sender as usize] += 1;
                let tx = signed(node.settings(), sender, nonce, tag, body);
                let op = hash(b"tx-id", &[&tx]);
                events.push(json!([h, tag, i, sender, hex::encode(op), tx.len()]));
                if tag == 5 {
                    accepts.push((i, op));
                }
                txs.push(tx);
            }
        }
        blocks.push(grow_one(node, h, txs)?);
        for (i, op) in accepts {
            if noted.len() < 6 {
                assert_eq!(
                    j.record_native_payment(node, id(i, 2), op)?,
                    NativeBudgetReplayV1::New
                );
                noted.push(json!([i, h, hex::encode(op)]));
            }
        }
    }
    out["noted"] = json!(noted);
    out["events"] = json!(events);
    out["blocks"] = json!(blocks);
    out["end"] = s.point(node, j)?;
    println!("{out}");
    std::io::Write::flush(&mut std::io::stdout())?;
    std::process::exit(0)
}
