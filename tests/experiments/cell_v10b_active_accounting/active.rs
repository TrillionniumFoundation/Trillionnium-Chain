// Consistent with the native catalog fixture, retire the old generation
// first. Record only the first batch of six confirmations before exit.
fn gap(s: &mut Session, n: &mut Node, j: &mut Journal, out: &mut Value) -> R<()> {
    let old = s.retire(n, j, 7, false)?;
    let h = height(n, &s.tasks[0])?;
    assert_eq!(h, 100);
    let anchor = json!([h, hex::encode(n.active()?.0)]);
    fs::write("anchor.json", serde_json::to_vec(&anchor)?)?;
    let mut p = Platform::open(8, s.dl)?;
    let mut reads = vec![];
    let mut blocks = vec![];
    for h in 100..=109 {
        reads.push(s.serve(n, &mut p, h, false)?);
        if h == 100 {
            blocks.push(s.step(n, j, 101)?);
        } else if h < 109 {
            blocks.push(s.advance(n, h + 1)?);
        }
    }
    out["retired"] = old;
    out["anchor"] = anchor;
    out["reads"] = json!(reads);
    out["blocks"] = json!(blocks);
    out["end"] = s.point(n, j)?;
    out["journal_root"] = j.report()?["journal_root"].clone();
    println!("{out}");
    std::io::Write::flush(&mut std::io::stdout())?;
    std::process::exit(0)
}

fn live(n: &mut Node, s: &Bindings) -> R<Vec<Value>> {
    let h = height(n, &s.tasks[0])?;
    let mut active = vec![];
    for g in [7, 8] {
        let (from, until) = window(g);
        if !(from..until).contains(&h) {
            continue;
        }
        let ids: Vec<_> = s
            .terms
            .iter()
            .enumerate()
            .filter(|(_, term)| **term == (from, until))
            .map(|(i, _)| i)
            .collect();
        assert_eq!(ids.len(), 87);
        let mut service = Session::new()?;
        assert!(service.tasks.is_empty() && service.payments.is_empty());
        for &i in &ids {
            assert!(!s.closed[i]);
            assert_eq!(s.historical[i], 0);
            let current = n.observe_funding(funding_id(&s.tasks[i])?)?;
            assert_eq!(
                (current.anchor.block, current.anchor.generation),
                n.active()?
            );
            let row = current.row.ok_or("active Task funding")?;
            assert_eq!(row["status"], "reserved");
            assert_eq!(row["remaining"], s.prices[i]);
            service.tasks.push(s.tasks[i].clone());
        }
        let mut p = Platform::open(g, service.dl)?;
        active.push(service.serve(n, &mut p, h, false)?);
    }
    Ok(active)
}

fn main() -> R<()> {
    let stage = std::env::args().nth(1).ok_or("stage")?;
    match stage.as_str() {
        "fund" | "store" | "old" | "handoff" | "resume" | "both" | "gap" => producer(),
        "inspect" | "recover" | "check" | "advance-closed" | "inventory" | "verify" => {
            for f in ["tasks.json", "receipts.json", "subjects.json", "seeds"] {
                assert!(!Path::new(f).exists());
            }
            read()
        }
        _ => Err("fixture stage".into()),
    }
}
