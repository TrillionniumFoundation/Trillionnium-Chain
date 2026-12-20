use super::*;

pub(super) fn object(row: &CellRetentionReadbackV1) -> Value {
    json!({"operation":hex::encode(row.operation),"manifest":hex::encode(row.manifest),
        "payload_bytes":row.payload_bytes,"reserved_bytes":row.reserved_bytes,
        "physical_arena_bytes":row.physical_arena_bytes,
        "initial_copy_bytes_committed":row.initial_copy_bytes_committed,
        "repair_bytes_committed":row.repair_bytes_committed,
        "acknowledged":row.acknowledged,"retired":row.retired})
}
pub(super) fn readback(row: &CellVersionRetentionReadbackV3) -> Value {
    json!({"operation":hex::encode(row.operation),"version":hex::encode(row.version),
        "anchor":hex::encode(row.anchor.encode()),"acknowledged":row.acknowledged,
        "retired":row.retired,"objects":row.objects.iter().map(object).collect::<Vec<_>>()})
}
pub(super) fn usage(row: &CellVersionRetentionUsageV3) -> Value {
    json!({"historical_versions":row.historical_versions,"protected_versions":row.protected_versions,
        "pending_versions":row.pending_versions,"active_versions":row.active_versions,
        "expired_unretired_versions":row.expired_unretired_versions,"metadata_bytes":row.metadata_bytes,
        "historical_objects":row.historical_objects,"occupied_bytes":row.occupied_bytes,
        "promised_unallocated_bytes":row.promised_unallocated_bytes,
        "retired_version_occupied_bytes":row.retired_version_occupied_bytes,
        "initial_copy_bytes_committed":row.initial_copy_bytes_committed,
        "repair_bytes_committed":row.repair_bytes_committed})
}
pub(super) fn process_io() -> Option<BTreeMap<String, u64>> {
    let raw = fs::read_to_string("/proc/self/io").ok()?;
    let mut values = BTreeMap::new();
    for line in raw.lines() {
        let (key, value) = line.split_once(':')?;
        values.insert(key.to_string(), value.trim().parse().ok()?);
    }
    Some(values)
}
pub(super) fn io_difference(
    before: Option<BTreeMap<String, u64>>,
    after: Option<BTreeMap<String, u64>>,
) -> Value {
    let (Some(before), Some(after)) = (before, after) else {
        return json!({"measured":false});
    };
    let delta: BTreeMap<_, _> = after
        .iter()
        .map(|(name, &value)| {
            (
                name.clone(),
                before.get(name).and_then(|&b| value.checked_sub(b)),
            )
        })
        .collect();
    json!({"measured":true,"source":"Linux /proc/self/io","before":before,"after":after,"delta":delta,
        "scope":"this Rust process; includes metadata and owner verification; physical bytes depend on OS cache"})
}
pub(super) fn peak_rss() -> Option<u64> {
    let raw = fs::read_to_string("/proc/self/status").ok()?;
    let value = raw.lines().find_map(|line| line.strip_prefix("VmHWM:"))?;
    let mut fields = value.split_whitespace();
    let kilobytes: u64 = fields.next()?.parse().ok()?;
    if fields.next()? != "kB" {
        return None;
    }
    kilobytes.checked_mul(1024)
}
