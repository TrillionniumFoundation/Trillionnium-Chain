// Complete original libraries supply Config, parent replay and build_witness.
// This fixture constructs inert State input; it does not copy derive arithmetic.
use std::io::{self, Read, Write};
use trnm_mvcc_fee::{
    integer_factor_candidate_v2::{self as factor, IntegerModelV2},
    model_evolution_v5 as evolution,
    pon_executor::Config,
    public_evaluation,
};
use trnm_protocol::{
    integer_evolution_v3::EvolutionWitnessV3,
    pon_wire::{Hash, WireError},
};

fn configuration() -> Config {
    Config::installed_with_model_profiles(
        public_evaluation::QUORUM_PROFILE,
        "legacy-task-v1",
        evolution::PROFILE,
    )
    .expect("unchanged original installed development configuration")
}

fn model_error(error: &str) -> u8 {
    match error {
        "FACTOR_MODEL_LENGTH" => 21,
        "FACTOR_MODEL_VERSION" => 22,
        "FACTOR_MODEL_CONTEXT" => 23,
        "EVOLUTION_GRAPH" => 24,
        "FACTOR_MODEL_RANGE" => 25,
        other => panic!("unexpected original parent decoder failure: {other}"),
    }
}

fn original(cfg: &Config, raw: &[u8]) -> Result<Hash, u8> {
    if !(8000..=9566).contains(&raw.len()) {
        return Err(100);
    }
    let split = raw.len() - factor::EVOLUTION_MODEL_BYTES;
    let witness = EvolutionWitnessV3::decode(&raw[..split]).map_err(|error| match error {
        WireError::Length => 11,
        WireError::Version => 12,
        WireError::Noncanonical => 13,
        WireError::Limit => 14,
        other => panic!("unreachable original ILF3 decoder error: {other:?}"),
    })?;
    let parent =
        IntegerModelV2::decode_evolution(&raw[split..], witness.family).map_err(model_error)?;
    assert_eq!(
        witness.family, cfg.family,
        "fixture uses the original installed family"
    );

    // Actual original parent() and load_model() independently validate these
    // State rows, canonical chunks, family and complete content hash. This
    // is supplied in-memory fixture State, not an authenticated live owner.
    let mut state = factor::bootstrap_state(cfg).expect("original bootstrap State");
    let encoded = parent.encode();
    let id = parent.id();
    let prefix = format!("linear-model-v3:{}:", hex::encode(id));
    state.insert(
        format!("{prefix}meta"),
        serde_json::json!({"schema":"integer-model-chunks-v3",
            "bytes":encoded.len(),"chunks":encoded.len().div_ceil(factor::CHUNK_BYTES),
            "family":hex::encode(cfg.family)}),
    );
    for (index, chunk) in encoded.chunks(factor::CHUNK_BYTES).enumerate() {
        state.insert(
            format!("{prefix}{index:02}"),
            serde_json::json!(hex::encode(chunk)),
        );
    }
    let reference = hex::encode(witness.parent_ref);
    assert_ne!(cfg.params["factor_genesis_artifact"], reference);
    state.insert("model:current".into(), serde_json::json!(reference));
    state.insert(
        format!("release:{reference}"),
        serde_json::json!({"family":hex::encode(cfg.family),"artifact":hex::encode(id)}),
    );
    let before = state.clone();
    let result = evolution::build_witness(
        &state,
        cfg,
        [51; 32],
        witness.round,
        witness.active_experts,
        witness.operations,
        witness.components_root,
    );
    assert_eq!(
        state, before,
        "original producer must not mutate fixture State"
    );
    result
        .map(|value| value.candidate_artifact)
        .map_err(|error| match error {
            "EVOLUTION_DELTA_RANGE" => 31,
            "EVOLUTION_MODEL_RANGE" => 32,
            "EVOLUTION_NOOP_OPERATION" => 33,
            "EVOLUTION_NOOP" => 34,
            other => panic!("unexpected original build_witness failure: {other}"),
        })
}

fn main() -> io::Result<()> {
    let cfg = configuration();
    let mut output = io::stdout().lock();
    if std::env::args().nth(1).as_deref() == Some("--family") {
        output.write_all(&cfg.family)?;
        return Ok(());
    }
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    while !rest.is_empty() {
        let size = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        let (raw, tail) = rest[4..].split_at(size);
        rest = tail;
        match original(&cfg, raw) {
            Ok(id) => {
                output.write_all(&[0])?;
                output.write_all(&id)?;
            }
            Err(code) => output.write_all(&[code])?,
        }
    }
    Ok(())
}
