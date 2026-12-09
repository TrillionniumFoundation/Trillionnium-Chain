// Appended after the unchanged State/View observer and model owner observer.
// The candidate body marker is replaced by an exact contiguous source slice.
struct CandidateCommand { sender: Hash, payload: Vec<u8> }
struct CandidateState<'a, T: FactorState>(&'a mut T);
impl<T: FactorState> FactorState for CandidateState<'_, T> {
    fn get(&mut self, key: &str) -> Option<Value> { self.0.get(key) }
    fn put(&mut self, key: String, value: Value) { self.0.put(key, value); }
    fn scan(&mut self, prefix: &str) -> State { self.0.scan(prefix) }
}

fn candidate_original_stage<T: FactorState>(
    mut s: CandidateState<'_, T>, cfg: &Config, tx: &CandidateCommand, height: u64,
) -> Result<Value> {
/* ORIGINAL_TAG24_CANDIDATE_FRAGMENT */
    Ok(contribution)
}

fn candidate_error(error: &'static str) -> u64 {
    match error {
        "EVOLUTION_ENCODING" => 1100,
        "STATE" => 1101,
        "RANGE" => 1102,
        "CANDIDATE_WINDOW_FULL" => 1103,
        "LIMIT" => 1104,
        "DUPLICATE" => 1105,
        other => model_error(other),
    }
}

fn candidate_run(s: &mut impl FactorState, data: &[u8], height: u64, limits: [u64; 3])
    -> Result<Vec<u8>> {
    let mut cfg = model_config(&data[..160]);
    assert_eq!(cfg.params["max_candidate_history_per_round"], 16);
    assert_eq!(cfg.params["max_model_candidates"], 16);
    assert_eq!(cfg.params["candidate_lifetime_blocks"], 64);
    // Ordinary typed diagnostic inputs; these do not grant installed authority.
    cfg.params["max_candidate_history_per_round"] = json!(limits[0]);
    cfg.params["max_model_candidates"] = json!(limits[1]);
    cfg.params["candidate_lifetime_blocks"] = json!(limits[2]);
    let tx = CandidateCommand { sender: model_hash(&data[96..128]), payload: data[160..].to_vec() };
    let contribution = candidate_original_stage(CandidateState(s), &cfg, &tx, height)?;
    assert!(contribution.get("model_evidence_v5").is_none());
    assert!(contribution.get("public_evaluation").is_none());
    Ok(encode_value(&contribution))
}

impl Registry {
    fn candidate_step(&mut self, step: &Value, sequence: u64) -> Value {
        if step["op"].as_str().unwrap() != "candidate.stage" {
            return self.model_step(step, sequence);
        }
        let a = self.label(step, "a");
        let data = hex::decode(step["data_hex"].as_str().unwrap()).unwrap();
        let height = step.get("arg").and_then(Value::as_u64).unwrap_or(0);
        let limits = step.get("limits").map_or([16,16,64], |value| {
            let rows = value.as_array().unwrap(); assert_eq!(rows.len(), 3);
            [rows[0].as_u64().unwrap(), rows[1].as_u64().unwrap(), rows[2].as_u64().unwrap()]
        });
        let mut status = 0_u64; let mut error = None; let mut output = Vec::new();
        if !(160..=1968).contains(&data.len()) {
            status = 64; error = Some("LOCAL_FRAME");
        } else if !self.objects.contains_key(&a) {
            status = 65; error = Some("LOCAL_STALE_HANDLE");
        } else if !matches!(self.objects[&a], Item::State(_) | Item::View(_)) {
            status = 68; error = Some("LOCAL_HANDLE_KIND");
        } else if matches!(self.objects[&a], Item::State(_))
            && self.objects.values().any(|item| matches!(item, Item::View(view) if view._base_id == a)) {
            status = 66; error = Some("LOCAL_BORROWED_STATE");
        } else {
            self.called("actual tag24 captured candidate prefix and model_evolution_v5::admit");
            if matches!(self.objects[&a], Item::View(_)) {
                let view = self.view(a);
                let base = view.base.clone(); let writes = view.writes.clone();
                match candidate_run(view, &data, height, limits) {
                    Ok(value) => output = value,
                    Err(original) => {
                        status = candidate_error(original); error = Some(original);
                        assert_eq!(view.writes, writes, "refused candidate stage changed View writes");
                    },
                }
                assert_eq!(*view.base, base, "candidate stage changed immutable base");
            } else {
                let state = self.state_mut(a); let before = state.clone();
                match candidate_run(&mut ModelState(&mut *state), &data, height, limits) {
                    Ok(value) => output = value,
                    Err(original) => {
                        status = candidate_error(original); error = Some(original);
                        assert_eq!(*state, before, "refused candidate stage changed State");
                    },
                }
            }
        }
        json!({"observation":{"op":31,"sequence":sequence,"status":status,"result":0,
            "data_hex":hex::encode(output),"live_objects":self.objects.len()},"original_error":error})
    }
}

#[test]
fn candidate_evaluate() {
    let path = std::env::var("TRNM_HIA_MODEL_CANDIDATE_CORPUS").expect("required exact candidate corpus");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let case: Value = serde_json::from_str(&line.unwrap()).unwrap();
        assert!(matches!(case["schema"].as_str(), Some("trnm.model-state-history.v1" | "trnm.model-candidate-history.v1")));
        let mut registry = Registry::new(); let mut observations = Vec::new(); let mut errors = Vec::new();
        for (index, step) in case["commands"].as_array().unwrap().iter().enumerate() {
            let row = registry.candidate_step(step, (index+1) as u64);
            observations.push(row["observation"].clone()); errors.push(row["original_error"].clone());
        }
        assert!(registry.objects.is_empty());
        println!("MCP_ORIGINAL:{}", serde_json::to_string(&json!({
            "name":case["name"],"observations":observations,"original_errors":errors,
            "actual_method_calls":registry.calls,"borrowed_base_materializations":registry.borrowed_base_materializations,
            "safe_test_base_clone":true,"native_runtime_host_proxy":false,
            "outer_transactional_atomicity":false,"full_tag24_accepted":false,
        })).unwrap());
        std::io::stdout().flush().unwrap(); count += 1;
    }
    assert!(count > 0);
}
