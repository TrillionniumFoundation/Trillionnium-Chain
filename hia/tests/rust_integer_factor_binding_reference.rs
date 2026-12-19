// Full original factor admission against an inert State; no source overlay,
// copied BA arithmetic, model transformation, or copied hash implementation.
use std::io::{self, Read, Write};
use trnm_mvcc_fee::{
    integer_factor_candidate_v2::{self as factor, FactorInputV2, FactorState, IntegerModelV2},
    pon_executor::{Config, State},
    public_evaluation,
};
use trnm_protocol::{
    integer_factor_v2::FactorWitnessV2,
    pon_wire::{Hash, WireError},
};

fn configuration() -> Config {
    Config::installed_with_model_profiles(
        public_evaluation::PROFILE,
        "legacy-task-v1",
        factor::PROFILE,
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
        "FACTOR_MODEL_RANGE" => 25,
        other => panic!("unexpected original parent decoder failure: {other}"),
    }
}

fn factor_error(error: &str) -> u8 {
    match error {
        "FACTOR_ARITHMETIC" => 31,
        "FACTOR_MODEL_RANGE" => 32,
        "FACTOR_NOOP" => 33,
        "FACTOR_RANGE" => 34,
        "FACTOR_FAMILY" => 40,
        "FACTOR_PARENT" => 41,
        "FACTOR_COMPUTED_HASH" => 42,
        other => panic!("unexpected original factor admission failure: {other}"),
    }
}

struct Fixture(State);
impl FactorState for Fixture {
    fn get(&mut self, key: &str) -> Option<serde_json::Value> {
        self.0.get(key).cloned()
    }
    fn put(&mut self, key: String, value: serde_json::Value) {
        self.0.insert(key, value);
    }
    fn scan(&mut self, prefix: &str) -> State {
        self.0
            .range(prefix.to_owned()..)
            .take_while(|(key, _)| key.starts_with(prefix))
            .map(|(key, value)| (key.clone(), value.clone()))
            .collect()
    }
}

fn original(raw: &[u8], check: bool) -> Result<(Vec<u8>, Vec<u8>), u8> {
    if !(8686..=9206).contains(&raw.len()) {
        return Err(100);
    }
    let context_at = raw.len() - 168;
    let parent_at = context_at - factor::MODEL_BYTES;
    let context = &raw[context_at..];
    if &context[..8] != b"FDCB0001" {
        return Err(100);
    }
    let witness = FactorWitnessV2::decode(&raw[..parent_at]).map_err(|error| match error {
        WireError::Length => 11,
        WireError::Version => 12,
        WireError::Noncanonical => 13,
        WireError::Limit => 14,
        other => panic!("unreachable original ILF2 decoder error: {other:?}"),
    })?;
    if witness.family != digest(context, 72) {
        return Err(40);
    }
    let parent =
        IntegerModelV2::decode(&raw[parent_at..context_at], witness.family).map_err(model_error)?;
    let reference = digest(context, 104);
    let mut cfg = configuration();
    assert_eq!(
        cfg.family, witness.family,
        "fixture uses the installed family"
    );
    cfg.network = digest(context, 8);
    cfg.parameters = digest(context, 40);
    // This fixture isolates derive/identity semantics for every u64 round. The
    // real public admit method still executes its height-to-round predicate.
    // Period one is an explicit local fixture, not a live installed profile.
    cfg.params["candidate_round_blocks"] = serde_json::json!(1_u64);
    let sender = digest(context, 136);
    let encoded = parent.encode();
    let id = parent.id();
    let mut state = State::new();
    let prefix = format!("linear-model-v2:{}:", hex::encode(id));
    state.insert(
        format!("{prefix}meta"),
        serde_json::json!({
            "schema":"integer-model-chunks-v2", "bytes":encoded.len(),
            "chunks":encoded.len().div_ceil(factor::CHUNK_BYTES), "family":hex::encode(cfg.family),
        }),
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
        serde_json::json!({
            "family":hex::encode(cfg.family), "artifact":hex::encode(id),
        }),
    );
    let before = state.clone();
    let admitted = if check {
        witness
    } else {
        let produced = factor::build_witness(
            &state,
            &cfg,
            sender,
            witness.round,
            FactorInputV2 {
                slot: witness.slot,
                rank: witness.rank,
                coefficients: witness.factors,
            },
            witness.components_root,
        )
        .map_err(factor_error)?;
        assert_eq!(
            state, before,
            "original producer leaves fixture State unchanged"
        );
        produced
    };
    let mut fixture = Fixture(state.clone());
    let record = factor::admit(&mut fixture, &cfg, sender, admitted.round, &admitted)
        .map_err(factor_error)?;
    assert_eq!(
        state, before,
        "original admission changed only its distinct State clone"
    );
    assert_eq!(record["artifact"], hex::encode(admitted.candidate_artifact));
    assert_eq!(record["artifact_bytes"], factor::MODEL_BYTES);
    assert_eq!(
        factor::contribution_id(&cfg, sender, &admitted),
        admitted.contribution_id
    );
    let normal_prefix = format!("linear-normal-v2:{}:", hex::encode(admitted.update_id));
    let mut normal = Vec::new();
    for row in 0..3 {
        let values = fixture.0[&format!("{normal_prefix}{row}")]
            .as_array()
            .unwrap();
        assert_eq!(values.len(), 257);
        for value in values {
            normal.extend(
                i16::try_from(value.as_i64().unwrap())
                    .unwrap()
                    .to_le_bytes(),
            );
        }
    }
    let candidate_prefix = format!(
        "linear-model-v2:{}:",
        hex::encode(admitted.candidate_artifact)
    );
    let mut candidate = Vec::new();
    for chunk in 0..factor::MODEL_BYTES.div_ceil(factor::CHUNK_BYTES) {
        candidate.extend(
            hex::decode(
                fixture.0[&format!("{candidate_prefix}{chunk:02}")]
                    .as_str()
                    .unwrap(),
            )
            .unwrap(),
        );
    }
    let decoded = IntegerModelV2::decode(&candidate, cfg.family).unwrap();
    assert_eq!(decoded.id(), admitted.candidate_artifact);
    assert_eq!(decoded.encode(), candidate);
    assert_eq!((normal.len(), candidate.len()), (1542, 7756));
    let mut output = [
        admitted.parent_artifact,
        admitted.candidate_artifact,
        admitted.update_id,
        admitted.contribution_id,
    ]
    .concat();
    output.extend(normal);
    output.extend(candidate);
    Ok((
        admitted.encode().expect("original canonical witness"),
        output,
    ))
}

fn main() -> io::Result<()> {
    let mut output = io::stdout().lock();
    if std::env::args().nth(1).as_deref() == Some("--context") {
        let cfg = configuration();
        output.write_all(b"FDCB0001")?;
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
            Ok((witness, result)) => {
                output.write_all(&[0])?;
                output.write_all(&(witness.len() as u32).to_le_bytes())?;
                output.write_all(&witness)?;
                output.write_all(&result)?;
            }
            Err(code) => output.write_all(&[code])?,
        }
    }
    Ok(())
}
