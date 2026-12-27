// Recheck full owner anchors and the recorded native payment, including
// the original owner generation. Never install a synthetic owner response.
fn detail(n: &mut Node, j: &Journal, s: &Bindings, out: &mut Value) -> R<()> {
    let current = n.observe_funding(funding_id(&s.tasks[0])?)?.anchor;
    assert_eq!((current.block, current.generation), n.active()?);
    assert_eq!(
        current.height,
        n.growth_packet(current.block)?.header.ledger.height
    );
    assert_eq!(current.network, n.settings().network());
    assert_eq!(current.parameters, n.settings().parameters());
    assert_eq!(current.genesis, n.settings().genesis());
    out["live"] = json!([
        hex::encode(current.network),
        hex::encode(current.parameters),
        hex::encode(current.genesis),
        hex::encode(current.block),
        hex::encode(current.state_root),
        current.height,
        current.generation
    ]);
    let mut history = vec![];
    for i in 0..s.tasks.len() {
        let decision = &out["decisions"][i];
        if decision[2] != "confirmed" && decision[2] != "record" {
            continue;
        }
        let r = j.reobserve_native_payment(n, s.claims[i])?;
        assert_eq!(r.observed.anchor, current);
        let mut h = r.historical;
        let at = h.anchor;
        assert_eq!(
            (at.network, at.parameters, at.genesis),
            (current.network, current.parameters, current.genesis)
        );
        h.anchor = current;
        assert_eq!(h, r.observed);
        history.push(json!([
            i,
            hex::encode(h.operation),
            h.source.key(),
            hex::encode(h.subject),
            hex::encode(h.beneficiary),
            h.gross_escrow_debit,
            h.beneficiary_credit,
            [
                at.height,
                hex::encode(at.block),
                hex::encode(at.state_root),
                at.generation
            ]
        ]));
    }
    out["history"] = json!(history);
    assert_eq!((current.block, current.generation), n.active()?);
    assert_eq!(j.report()?, out["after"]);
    Ok(())
}
