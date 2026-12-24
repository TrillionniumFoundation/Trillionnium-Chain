fn initialization_schema_is_existing(
    current: &BTreeMap<String, String>,
    expected: &BTreeMap<String, String>,
    intent: bool,
    existing_owner_only: bool,
    ordinary: bool,
) -> Result<bool> {
    #[cfg(feature = "hia-node-init-io-native")]
    if ordinary {
        use trnm_sqlite_io_boundary::node_init_schema_validation::{classify, SchemaVerdict};
        return match classify(current, expected, intent)? {
            SchemaVerdict::NeedsInitialization => Ok(false),
            SchemaVerdict::Existing => Ok(true),
            SchemaVerdict::IntentRequired => {
                ensure(false, "INITIALIZATION_INTENT_REQUIRED").map(|()| false)
            }
            SchemaVerdict::SchemaMismatch => ensure(false, "SCHEMA").map(|()| false),
        };
    }
    #[cfg(not(feature = "hia-node-init-io-native"))]
    let _ = ordinary;
    if current.is_empty() {
        ensure(!existing_owner_only, "PQ_EXISTING_OWNER_INITIALIZED")?;
        ensure(intent, "INITIALIZATION_INTENT_REQUIRED")?;
        Ok(false)
    } else {
        ensure(current == expected, "SCHEMA")?;
        Ok(true)
    }
}
