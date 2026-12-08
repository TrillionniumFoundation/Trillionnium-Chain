#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WireAck {
    effect_key: String,
    payload_sha256: String,
    provider_operation_id_sha256: String,
    status: String,
}
