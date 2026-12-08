// Fixture input binding around complete unchanged original M06 libraries.
// No source overlay or copy of derive arithmetic/hash computation is used.
use std::io::{self, Read, Write};
use trnm_mvcc_fee::{
    integer_factor_candidate_v2::{self as factor, IntegerModelV2},
    model_evolution_v5 as evolution,
    pon_executor::{Config, State},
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
    .expect("original installed development configuration")
}

fn digest(raw: &[u8], offset: usize) -> Hash {
    raw[offset..offset + 32]
        .try_into()
        .expect("bounded fixture digest")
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

fn original(raw: &[u8], check: bool) -> Result<(Vec<u8>, Vec<u8>), u8> {
    if !(8168..=9734).contains(&raw.len()) {
        return Err(100);
    }
    let context_at = raw.len() - 168;
    let parent_at = context_at - factor::EVOLUTION_MODEL_BYTES;
    let context = &raw[context_at..];
    if &context[..8] != b"EVCB0001" {
        return Err(100);
    }
    let witness = EvolutionWitnessV3::decode(&raw[..parent_at]).map_err(|error| match error {
        WireError::Length => 11,
        WireError::Version => 12,
        WireError::Noncanonical => 13,
        WireError::Limit => 14,
        other => panic!("unreachable original ILF3 decoder error: {other:?}"),
    })?;
    if witness.family != digest(context, 72) {
        return Err(40);
    }
    let parent = IntegerModelV2::decode_evolution(&raw[parent_at..context_at], witness.family)
        .map_err(model_error)?;
    let reference = digest(context, 104);
    if check && (witness.parent_ref != reference || witness.parent_artifact != parent.id()) {
        return Err(41);
    }
    let mut cfg = configuration();
    assert_eq!(
        cfg.family, witness.family,
        "fixture uses the installed family"
    );
    // Network and parameter domain values are explicit inert fixture context.
    // Their consistency does not assert a signed/installed external context.
    cfg.network = digest(context, 8);
    cfg.parameters = digest(context, 40);
    let sender = digest(context, 136);
    let encoded = parent.encode();
    let id = parent.id();
    let mut state = State::new();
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
    let reference_text = hex::encode(reference);
    assert_ne!(cfg.params["factor_genesis_artifact"], reference_text);
    state.insert("model:current".into(), serde_json::json!(reference_text));
    state.insert(
        format!("release:{reference_text}"),
        serde_json::json!({"family":hex::encode(cfg.family),"artifact":hex::encode(id)}),
    );
    let before = state.clone();
    let produced = evolution::build_witness(
        &state,
        &cfg,
        sender,
        witness.round,
        witness.active_experts,
        witness.operations.clone(),
        witness.components_root,
    )
    .map_err(|error| match error {
        "EVOLUTION_DELTA_RANGE" => 31,
        "EVOLUTION_MODEL_RANGE" => 32,
        "EVOLUTION_NOOP_OPERATION" => 33,
        "EVOLUTION_NOOP" => 34,
        other => panic!("unexpected original build_witness failure: {other}"),
    });
    assert_eq!(
        state, before,
        "original producer leaves fixture State unchanged"
    );
    let produced = produced?;
    assert_eq!(
        evolution::contribution_id(&cfg, sender, &produced),
        produced.contribution_id
    );
    if check
        && (witness.candidate_artifact != produced.candidate_artifact
            || witness.update_id != produced.update_id
            || witness.contribution_id != produced.contribution_id)
    {
        return Err(42);
    }
    let identities = [
        produced.parent_artifact,
        produced.candidate_artifact,
        produced.update_id,
        produced.contribution_id,
    ]
    .concat();
    Ok((
        produced
            .encode()
            .expect("original canonical producer witness"),
        identities,
    ))
}

fn main() -> io::Result<()> {
    let mut output = io::stdout().lock();
    if std::env::args().nth(1).as_deref() == Some("--context") {
        let cfg = configuration();
        output.write_all(b"EVCB0001")?;
        output.write_all(&cfg.network)?;
        output.write_all(&cfg.parameters)?;
        output.write_all(&cfg.family)?;
        output.write_all(&[42; 32])?;
        output.write_all(&[51; 32])?;
        return Ok(());
    }
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    while !rest.is_empty() {
        let mode = rest[0];
        assert!(mode <= 1);
        let size = u32::from_le_bytes(rest[1..5].try_into().unwrap()) as usize;
        let (raw, tail) = rest[5..].split_at(size);
        rest = tail;
        match original(raw, mode == 1) {
            Ok((witness, identities)) => {
                output.write_all(&[0])?;
                output.write_all(&(witness.len() as u32).to_le_bytes())?;
                output.write_all(&witness)?;
                output.write_all(&identities)?;
            }
            Err(code) => output.write_all(&[code])?,
        }
    }
    Ok(())
}
