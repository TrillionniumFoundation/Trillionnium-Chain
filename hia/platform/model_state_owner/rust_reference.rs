// This extension is appended after the exact execution_state/rust_reference.rs.
// Registry operations and all model arithmetic are actual complete original code.
use crate::integer_factor_candidate_v2::{self as factor, FactorState, IntegerModelV2};
use crate::model_evolution_v5 as evolution;
use trnm_protocol::integer_evolution_v3::EvolutionWitnessV3;
use trnm_protocol::pon_wire::{Hash, WireError};

struct ModelState<'a>(&'a mut State);
impl FactorState for ModelState<'_> {
    fn get(&mut self, key: &str) -> Option<Value> { self.0.get(key).cloned() }
    fn put(&mut self, key: String, value: Value) { self.0.insert(key, value); }
    fn scan(&mut self, prefix: &str) -> State {
        prefix_rows(self.0, prefix).map(|(k, v)| (k.clone(), v.clone())).collect()
    }
}
struct ModelRead<'a>(&'a State);
impl FactorState for ModelRead<'_> {
    fn get(&mut self, key: &str) -> Option<Value> { self.0.get(key).cloned() }
    fn put(&mut self, _: String, _: Value) { unreachable!("read-only original query") }
    fn scan(&mut self, prefix: &str) -> State {
        prefix_rows(self.0, prefix).map(|(k, v)| (k.clone(), v.clone())).collect()
    }
}
fn model_hash(bytes: &[u8]) -> Hash { bytes.try_into().expect("exact 32-byte context field") }
fn model_config(context: &[u8]) -> Config {
    assert_eq!(context.len(), 160);
    let mut cfg = Config::installed_with_model_profiles(
        crate::public_evaluation::QUORUM_PROFILE,
        "legacy-task-v1",
        evolution::PROFILE,
    ).expect("original explicit development configuration");
    // These are ordinary caller values. They grant no installed/Node authority.
    cfg.network = model_hash(&context[..32]);
    cfg.parameters = model_hash(&context[32..64]);
    cfg.family = model_hash(&context[64..96]);
    cfg.params["factor_genesis_artifact"] = json!(hex::encode(&context[128..160]));
    assert_eq!(cfg.params["candidate_round_blocks"].as_u64(), Some(128),
        "native admission preserves the original installed round configuration");
    cfg
}
fn model_error(error: &'static str) -> u64 {
    match error {
        "FACTOR_PARENT" => 200,
        "FACTOR_HASH" => 201,
        "FACTOR_PARENT_RELEASE" => 202,
        "FACTOR_PARENT_FAMILY" => 203,
        "FACTOR_MODEL_COLLISION" => 204,
        "FACTOR_MODEL_MISSING" => 205,
        "FACTOR_MODEL_METADATA" => 206,
        "FACTOR_MODEL_CHUNK" => 207,
        "FACTOR_MODEL_LENGTH" => 208,
        "FACTOR_MODEL_VERSION" => 209,
        "FACTOR_MODEL_CONTEXT" => 210,
        "EVOLUTION_GRAPH" => 211,
        "FACTOR_MODEL_RANGE" => 212,
        "FACTOR_MODEL_HASH" => 213,
        "EVOLUTION_DELTA_RANGE" => 1031,
        "EVOLUTION_MODEL_RANGE" => 1032,
        "EVOLUTION_NOOP_OPERATION" => 1033,
        "EVOLUTION_NOOP" => 1034,
        "EVOLUTION_FAMILY" => 1040,
        "EVOLUTION_PARENT" => 1041,
        "EVOLUTION_COMPUTED_HASH" => 1042,
        "EVOLUTION_UPDATE_COLLISION" => 1043,
        "SUBMISSION_ROUND" => 1044,
        "DUPLICATE_FUNCTION_UPDATE" => 1045,
        other => panic!("unmapped actual original model error: {other}"),
    }
}

fn model_admit(s: &mut impl FactorState, data: &[u8], height: u64)
    -> std::result::Result<Vec<u8>, (u64, &'static str)> {
    let witness = EvolutionWitnessV3::decode(&data[160..]).map_err(model_wire_error)?;
    let cfg = model_config(&data[..160]);
    let result = evolution::admit(s, &cfg, model_hash(&data[96..128]), height, &witness)
        .map_err(|error| (model_error(error), error))?;
    Ok(encode_value(&result))
}
fn model_wire_error(error: WireError) -> (u64, &'static str) {
    match error {
        WireError::Length => (1011, "WIRE_LENGTH"),
        WireError::Version => (1012, "WIRE_VERSION"),
        WireError::Noncanonical => (1013, "WIRE_NONCANONICAL"),
        WireError::Limit => (1014, "WIRE_LIMIT"),
        other => panic!("unmapped actual original wire error: {other:?}"),
    }
}
fn model_query(state: &State, op: u64, data: &[u8]) -> std::result::Result<Vec<u8>, (u64, &'static str)> {
    // Local composition deliberately resolves the complete parent before ILF3.
    let cfg = model_config(&data[..160]);
    let current = evolution::current_model(state, &cfg).map_err(|e| (model_error(e), e))?;
    let (reference, parent) = factor::parent(&mut ModelRead(state), &cfg)
        .map_err(|e| (model_error(e), e))?;
    assert_eq!(current, parent);
    if op == 28 {
        let mut output = reference.to_vec();
        output.extend_from_slice(&parent.id());
        output.extend_from_slice(&parent.encode());
        return Ok(output);
    }
    let witness = EvolutionWitnessV3::decode(&data[160..]).map_err(model_wire_error)?;
    if witness.family != cfg.family { return Err((1040, "EVOLUTION_FAMILY")); }
    if witness.parent_ref != reference || witness.parent_artifact != parent.id() {
        return Err((1041, "EVOLUTION_PARENT"));
    }
    let sender = model_hash(&data[96..128]);
    let built = evolution::build_witness(state, &cfg, sender, witness.round,
        witness.active_experts, witness.operations.clone(), witness.components_root)
        .map_err(|e| (model_error(e), e))?;
    let candidate = evolution::hia_model_derive_observer::candidate(state, &cfg, &built)
        .map_err(|e| (model_error(e), e))?;
    let decoded = IntegerModelV2::decode_evolution(&candidate, cfg.family).unwrap();
    assert_eq!(decoded.id(), built.candidate_artifact);
    assert_eq!(evolution::contribution_id(&cfg, sender, &built), built.contribution_id);
    if witness.candidate_artifact != built.candidate_artifact
        || witness.update_id != built.update_id
        || witness.contribution_id != built.contribution_id {
        return Err((1042, "EVOLUTION_COMPUTED_HASH"));
    }
    let mut output = parent.id().to_vec();
    output.extend_from_slice(&built.candidate_artifact);
    output.extend_from_slice(&built.update_id);
    output.extend_from_slice(&built.contribution_id);
    output.extend_from_slice(&candidate);
    Ok(output)
}

fn model_view_query(view: &mut View<'_>, op: u64, data: &[u8]) -> std::result::Result<Vec<u8>, (u64, &'static str)> {
    // Real original View methods retain point reads and complete prefix scans,
    // including the observations made before an ordinary model refusal.
    let cfg = model_config(&data[..160]);
    evolution::check_context(&cfg).map_err(|e| (model_error(e), e))?;
    let (reference, parent) = factor::parent(view, &cfg).map_err(|e| (model_error(e), e))?;
    if op == 28 {
        let mut output = reference.to_vec();
        output.extend_from_slice(&parent.id());
        output.extend_from_slice(&parent.encode());
        return Ok(output);
    }
    let witness = EvolutionWitnessV3::decode(&data[160..]).map_err(model_wire_error)?;
    if witness.family != cfg.family { return Err((1040, "EVOLUTION_FAMILY")); }
    if witness.parent_ref != reference || witness.parent_artifact != parent.id() {
        return Err((1041, "EVOLUTION_PARENT"));
    }
    let (candidate, update) = evolution::hia_model_derive_observer::from_factor_state(view, &cfg, &witness)
        .map_err(|e| (model_error(e), e))?;
    let decoded = IntegerModelV2::decode_evolution(&candidate, cfg.family).unwrap();
    let artifact = decoded.id();
    let contribution = evolution::contribution_id(&cfg, model_hash(&data[96..128]), &witness);
    if witness.candidate_artifact != artifact || witness.update_id != update
        || witness.contribution_id != contribution {
        return Err((1042, "EVOLUTION_COMPUTED_HASH"));
    }
    let mut output = parent.id().to_vec();
    output.extend_from_slice(&artifact);
    output.extend_from_slice(&update);
    output.extend_from_slice(&contribution);
    output.extend_from_slice(&candidate);
    Ok(output)
}

impl Registry {
    fn model_step(&mut self, step: &Value, sequence: u64) -> Value {
        let name = step["op"].as_str().unwrap();
        if name != "model.load" && name != "model.verify" && name != "model.admit" {
            return self.step(step, sequence);
        }
        let op = match name { "model.load" => 28_u64, "model.verify" => 29, _ => 30 };
        let height = step.get("arg").and_then(Value::as_u64).unwrap_or(0);
        let a = self.label(step, "a");
        let data = hex::decode(step["data_hex"].as_str().unwrap()).unwrap();
        let mut output = Vec::new();
        let mut status = 0_u64;
        let mut error = None;
        let frame_ok = if op == 28 { data.len() == 160 } else { (402..=1968).contains(&data.len()) };
        if !frame_ok {
            status = 64;
            error = Some("LOCAL_FRAME");
        } else if !self.objects.contains_key(&a) {
            status = 65;
            error = Some("LOCAL_STALE_HANDLE");
        } else if !matches!(self.objects[&a], Item::State(_) | Item::View(_)) {
            status = 68;
            error = Some("LOCAL_HANDLE_KIND");
        } else if op == 30 && matches!(self.objects[&a], Item::State(_))
            && self.objects.values().any(|item| matches!(item, Item::View(view) if view._base_id == a)) {
            status = 66;
            error = Some("LOCAL_BORROWED_STATE");
        } else if op == 30 {
            self.called("model_evolution_v5::admit(actual owner)");
            if matches!(self.objects[&a], Item::View(_)) {
                let view = self.view(a);
                let before_base = view.base.clone();
                let before_writes = view.writes.clone();
                match model_admit(view, &data, height) {
                    Ok(bytes) => output = bytes,
                    Err((code, original)) => {
                        status = code; error = Some(original);
                        assert_eq!(view.writes, before_writes, "refused admission changed View writes");
                    }
                }
                assert_eq!(*view.base, before_base, "admission changed immutable View base");
            } else {
                let state = self.state_mut(a);
                let before = state.clone();
                match model_admit(&mut ModelState(&mut *state), &data, height) {
                    Ok(bytes) => output = bytes,
                    Err((code, original)) => {
                        status = code; error = Some(original);
                        assert_eq!(*state, before, "refused admission changed State");
                    }
                }
            }
        } else if matches!(self.objects[&a], Item::View(_)) {
            self.called("FactorState::parent(actual View)");
            let view = self.view(a);
            let before_base = view.base.clone();
            let before_writes = view.writes.clone();
            match model_view_query(view, op, &data) {
                Ok(bytes) => output = bytes,
                Err((code, original)) => { status = code; error = Some(original); }
            }
            assert_eq!(*view.base, before_base, "model query changed View base");
            assert_eq!(view.writes, before_writes, "model query changed View writes");
        } else {
            self.called("model_evolution_v5::current_model");
            let state = self.state(a);
            let before = state.clone();
            match model_query(state, op, &data) {
                Ok(bytes) => output = bytes,
                Err((code, original)) => { status = code; error = Some(original); }
            }
            assert_eq!(state, &before, "original model query changed State");
        }
        json!({"observation":{"op":op,"sequence":sequence,"status":status,"result":0,
            "data_hex":hex::encode(output),"live_objects":self.objects.len()},"original_error":error})
    }
}
#[test]
fn model_evaluate() {
    let path = std::env::var("TRNM_HIA_MODEL_STATE_CORPUS").expect("required exact model corpus");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let case: Value = serde_json::from_str(&line.unwrap()).unwrap();
        assert_eq!(case["schema"], "trnm.model-state-history.v1");
        let mut registry = Registry::new();
        let mut observations = Vec::new();
        let mut errors = Vec::new();
        for (index, step) in case["commands"].as_array().unwrap().iter().enumerate() {
            let row = registry.model_step(step, (index + 1) as u64);
            observations.push(row["observation"].clone());
            errors.push(row["original_error"].clone());
        }
        assert!(registry.objects.is_empty(), "history must close actual original objects");
        println!("MSP_ORIGINAL:{}", serde_json::to_string(&json!({
            "name":case["name"], "observations":observations, "original_errors":errors,
            "actual_method_calls":registry.calls, "borrowed_base_materializations":registry.borrowed_base_materializations,
            "safe_test_base_clone":true, "native_runtime_host_proxy":false,
        })).unwrap());
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}
#[test]
fn model_produce() {
    let path = std::env::var("TRNM_HIA_MODEL_STATE_PRODUCERS").expect("required exact producer inputs");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let request: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let context = hex::decode(request["context_hex"].as_str().unwrap()).unwrap();
        let cfg = model_config(&context);
        let sender = model_hash(&context[96..128]);
        let parent_raw = hex::decode(request["parent_hex"].as_str().unwrap()).unwrap();
        let parent = IntegerModelV2::decode_evolution(&parent_raw, cfg.family).unwrap();
        let reference: Hash = model_hash(&hex::decode(request["reference_hex"].as_str().unwrap()).unwrap());
        let template = EvolutionWitnessV3::decode(&hex::decode(request["witness_hex"].as_str().unwrap()).unwrap()).unwrap();
        let mut state = State::new();
        factor::store_model(&mut ModelState(&mut state), &parent).unwrap();
        state.insert("model:current".to_owned(), json!(hex::encode(reference)));
        if hex::encode(reference) != cfg.params["factor_genesis_artifact"] {
            state.insert(format!("release:{}", hex::encode(reference)),
                json!({"family":hex::encode(cfg.family), "artifact":hex::encode(parent.id())}));
        }
        let built = evolution::build_witness(&state, &cfg, sender, template.round,
            template.active_experts, template.operations, template.components_root).unwrap();
        let candidate = evolution::hia_model_derive_observer::candidate(&state, &cfg, &built).unwrap();
        let canonical = built.encode().unwrap();
        let load = model_query(&state, 28, &context).unwrap();
        let mut request_bytes = context.clone();
        request_bytes.extend_from_slice(&canonical);
        let verify = model_query(&state, 29, &request_bytes).unwrap();
        assert_eq!(&verify[128..], candidate);
        let round_blocks = cfg.params["candidate_round_blocks"].as_u64().unwrap();
        let mut admitted_state = None;
        let mut admission_result = None;
        let actual_admit = if let Some(height) = built.round.checked_mul(round_blocks) {
            let mut admitted = state.clone();
            let result = evolution::admit(&mut ModelState(&mut admitted), &cfg, sender, height, &built).unwrap();
            let stored = factor::load_model(&mut ModelState(&mut admitted), built.candidate_artifact, cfg.family).unwrap();
            assert_eq!(stored.encode(), candidate);
            admitted_state = Some(admitted);
            admission_result = Some(hex::encode(encode_value(&result)));
            true
        } else { false };
        println!("MSP_PRODUCED:{}", serde_json::to_string(&json!({
            "name":request["name"], "context_hex":hex::encode(context), "state":state,
            "parent_hex":hex::encode(parent_raw), "witness_hex":hex::encode(canonical),
            "load_hex":hex::encode(load), "verify_hex":hex::encode(verify),
            "actual_admit":actual_admit, "original_round_blocks":round_blocks,
            "admitted_state":admitted_state, "admission_result_hex":admission_result,
        })).unwrap());
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}
