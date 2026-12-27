// Keep only actual native owner receipts keyed by operation.
// No Task, budget, claim or effect is serialized in the archive.
fn capture(operation: Hash, receipt: Hash) -> R<()> {
    use std::io::Write;
    let mut f = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open("ack.bin")?;
    f.write_all(&operation)?;
    f.write_all(&receipt)?;
    f.sync_data()?;
    Ok(())
}
