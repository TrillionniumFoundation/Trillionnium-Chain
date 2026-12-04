// This adapter parses only explicit value bytes. The actual public original
// SQLite owner performs every transition, transaction and cold readback check.
fn ht_digest(raw: &[u8], offset: usize) -> Digest32V0 {
    Digest32V0(raw[offset..offset + 32].try_into().unwrap())
}
fn ht_u64(raw: &[u8], offset: usize) -> u64 {
    u64::from_be_bytes(raw[offset..offset + 8].try_into().unwrap())
}
fn ht_readback(raw: &[u8], offset: usize) -> DurableDeltaReadbackV0 {
    DurableDeltaReadbackV0 {
        plan_digest: ht_digest(raw, offset),
        target_schema_digest: ht_digest(raw, offset + 32),
        source_context_digest: ht_digest(raw, offset + 64),
        target_context_digest: ht_digest(raw, offset + 96),
        rows_digest: ht_digest(raw, offset + 128),
        state_root: ht_digest(raw, offset + 160),
        row_count: ht_u64(raw, offset + 192),
        generation: ht_u64(raw, offset + 200),
        last_delta_digest: ht_digest(raw, offset + 208),
    }
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().collect();
    if args[1] != "transition-payload" { return fence_main(); }
    let encoded = args[3].to_str().ok_or("payload must be text")?.as_bytes();
    if encoded.len() % 2 != 0 { return Err("hex payload width".into()); }
    let mut payload = Vec::with_capacity(encoded.len() / 2);
    for pair in encoded.chunks_exact(2) {
        payload.push(u8::from_str_radix(std::str::from_utf8(pair)?, 16)?);
    }
    let operation = payload.first().copied().ok_or("missing transition operation")?;
    let width = match operation { 3 => 376, 4 => 240, 5 => 176, 6 => 99, _ => return Err("unknown transition operation".into()) };
    if payload.len() != width + 1 { return Err("exact transition payload required".into()); }
    let data = &payload[1..];
    let path = std::path::Path::new(&args[2]);
    let owner = SqliteMigrationHandoffStoreV0::open_existing(path)?;
    let prior = owner.readback_v0()?;
    let after = match operation {
        3 => owner.durable_install_v0(
            ht_digest(data, 0),
            DurableDeltaInstallReceiptV0 {
                previous_root: ht_digest(data, 32),
                installed_root: ht_digest(data, 64),
                generation: ht_u64(data, 96),
                delta_digest: ht_digest(data, 104),
            },
            ht_readback(data, 136),
        )?,
        4 => owner.readback_cas_v0(ht_readback(data, 0))?,
        5 => owner.cutover_agreed_v0(CutoverAgreementV0 {
            plan_digest: ht_digest(data, 0),
            target_state_root: ht_digest(data, 32),
            target_genesis_id: ht_digest(data, 64),
            signed_weight: ht_u64(data, 96),
            required_weight: ht_u64(data, 104),
            signer_set_digest: ht_digest(data, 112),
            agreement_digest: ht_digest(data, 144),
        })?,
        6 => {
            let mut receipts = Vec::new();
            for slot in 0..3 {
                let at = slot * 33;
                receipts.push(MigrationReadinessReceiptV0 {
                    module: MigrationReadinessModuleV0::try_from(data[at])?,
                    receipt_digest: ht_digest(data, at + 1),
                });
            }
            owner.runtime_ready_v0(receipts.try_into().map_err(|_| "three readiness modules")?)?
        }
        _ => unreachable!(),
    };
    assert_eq!(after.state as u8, operation);
    assert_eq!(after.revision, prior.revision + 1);
    assert_eq!(after.record_digest, after.canonical_digest());
    let cold = SqliteMigrationHandoffStoreV0::open_existing(path)?.readback_v0()?;
    assert_eq!(after, cold);
    Ok(())
}
