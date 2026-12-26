// Supplemental owner-authorized cancellation in a fresh development branch.
fn main() -> R<()> {
    assert!(!Path::new("seeds").exists());
    let mut node = chain("six")?;
    let j = open_budget(&node)?;
    let s = Session::new()?;
    let mut p = Platform::open(7, s.dl)?;
    let task = decode(&s.tasks[0])?;
    let owner = public(0);
    let prior = node.observe_funding(funding_id(&s.tasks[0])?)?;
    assert_eq!(prior.anchor.height, 20);
    let row = prior.row.ok_or("reserved Task")?;
    assert_eq!(row["status"], "reserved");
    assert_eq!(row["owner"], hex::encode(owner));
    assert_eq!(row["provider"], hex::encode(public(1)));
    assert_eq!(row["remaining"], 615);
    let before = inspect(&mut p, s.dl)?;
    let start = state(&mut node, &j, &s)?;
    let nonce = node.next_nonce(owner)?;
    let tx = signed(node.settings(), 0, nonce, 3, task.to_vec());
    let cancel = json!([nonce, tx.len(), hex::encode(hash(b"tx-id", &[&tx]))]);
    mine(&mut node, vec![tx], 21)?;
    let current = node.observe_funding(funding_id(&s.tasks[0])?)?;
    let actual = current.row.ok_or("cancelled Task")?;
    assert_eq!(actual["status"], "cancelled");
    assert_eq!(actual["remaining"], 0);
    let out = json!({"start":start,"before":before,"cancel":cancel,
        "transition":[row["status"],actual["status"]],"end":state(&mut node,&j,&s)?,
        "target":inspect(&mut p,s.dl)?});
    println!("{out}");
    Ok(())
}
