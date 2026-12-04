fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().collect();
    if args.get(1).and_then(|v| v.to_str()) != Some("fence-reason") {
        return fixture_main();
    }
    let path = std::path::Path::new(&args[2]);
    let raw = args[3].to_str().ok_or("reason is not UTF-8")?;
    if raw.len() != 64 {
        return Err("expected exactly one digest".into());
    }
    let mut reason = [0u8; 32];
    for (i, byte) in reason.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&raw[i * 2..i * 2 + 2], 16)?;
    }
    let owner = SqliteMigrationHandoffStoreV0::open_existing(path)?;
    let before = owner.readback_v0()?;
    let after = owner.fence_v0(Digest32V0(reason))?;
    assert_eq!(after.state, MigrationHandoffStateV0::Fenced);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(after.fence_reason_digest, Some(Digest32V0(reason)));
    assert_eq!(after.record_digest, after.canonical_digest());
    assert_eq!(SqliteMigrationHandoffStoreV0::open_existing(path)?.readback_v0()?, after);
    Ok(())
}
