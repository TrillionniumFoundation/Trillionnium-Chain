// Exact contiguous tag24 source through original evidence admission; no outer rollback.
fn evidence_original_stage<T: FactorState>(
    mut s: CandidateState<'_, T>,
    cfg: &Config,
    tx: &CandidateCommand,
    height: u64,
) -> Result<Value> {
    /* ORIGINAL_TAG24_EVIDENCE_FRAGMENT */
    Ok(contribution)
}

fn evidence_error(error: &'static str) -> u64 {
    match error {
        "MODEL_EVIDENCE_STATE" => 1200,
        "MODEL_EVIDENCE_HASH" => 1201,
        "MODEL_EVIDENCE_SOURCE" => 1202,
        "MODEL_EVIDENCE_SOURCE_LIMIT" => 1203,
        "MODEL_EVIDENCE_DUPLICATE" => 1204,
        "MODEL_EVIDENCE_ARITHMETIC" => 1205,
        other => candidate_error(other),
    }
}

fn evidence_run(
    s: &mut impl FactorState,
    data: &[u8],
    height: u64,
    limits: [u64; 3],
) -> Result<Vec<u8>> {
    let mut cfg = model_config(&data[..160]);
    assert_eq!(cfg.params["max_candidate_history_per_round"], 16);
    assert_eq!(cfg.params["max_model_candidates"], 16);
    assert_eq!(cfg.params["candidate_lifetime_blocks"], 64);
    // Ordinary typed diagnostic inputs; these do not grant installed authority.
    cfg.params["max_candidate_history_per_round"] = json!(limits[0]);
    cfg.params["max_model_candidates"] = json!(limits[1]);
    cfg.params["candidate_lifetime_blocks"] = json!(limits[2]);
    let tx = CandidateCommand {
        sender: model_hash(&data[96..128]),
        payload: data[160..].to_vec(),
    };
    let contribution = evidence_original_stage(CandidateState(s), &cfg, &tx, height)?;
    assert!(contribution.get("model_evidence_v5").is_some());
    assert!(contribution.get("public_evaluation").is_none());
    Ok(encode_value(&contribution))
}

impl Registry {
    fn evidence_step(&mut self, step: &Value, sequence: u64) -> Value {
        if step["op"].as_str().unwrap() != "evidence.stage" {
            return self.candidate_step(step, sequence);
        }
        let a = self.label(step, "a");
        let data = hex::decode(step["data_hex"].as_str().unwrap()).unwrap();
        let height = step.get("arg").and_then(Value::as_u64).unwrap_or(0);
        let limits = step.get("limits").map_or([16, 16, 64], |value| {
            let rows = value.as_array().unwrap();
            assert_eq!(rows.len(), 3);
            [
                rows[0].as_u64().unwrap(),
                rows[1].as_u64().unwrap(),
                rows[2].as_u64().unwrap(),
            ]
        });
        let mut status = 0_u64;
        let mut error = None;
        let mut output = Vec::new();
        if !(160..=1968).contains(&data.len()) {
            status = 64;
            error = Some("LOCAL_FRAME");
        } else if !self.objects.contains_key(&a) {
            status = 65;
            error = Some("LOCAL_STALE_HANDLE");
        } else if !matches!(self.objects[&a], Item::State(_) | Item::View(_)) {
            status = 68;
            error = Some("LOCAL_HANDLE_KIND");
        } else if matches!(self.objects[&a], Item::State(_))
            && self
                .objects
                .values()
                .any(|item| matches!(item, Item::View(view) if view._base_id == a))
        {
            status = 66;
            error = Some("LOCAL_BORROWED_STATE");
        } else {
            self.called("actual tag24 captured candidate prefix, model_evolution_v5::admit, model_evidence_v3::admit");
            if matches!(self.objects[&a], Item::View(_)) {
                let view = self.view(a);
                let base = view.base.clone();
                match evidence_run(view, &data, height, limits) {
                    Ok(value) => output = value,
                    Err(original) => {
                        status = evidence_error(original);
                        error = Some(original);
                    }
                }
                assert_eq!(*view.base, base, "candidate stage changed immutable base");
            } else {
                let state = self.state_mut(a);
                match evidence_run(&mut ModelState(&mut *state), &data, height, limits) {
                    Ok(value) => output = value,
                    Err(original) => {
                        status = evidence_error(original);
                        error = Some(original);
                    }
                }
            }
        }
        json!({"observation":{"op":32,"sequence":sequence,"status":status,"result":0,
            "data_hex":hex::encode(output),"live_objects":self.objects.len()},"original_error":error})
    }
}

#[test]
fn evidence_evaluate() {
    let path =
        std::env::var("TRNM_HIA_MODEL_EVIDENCE_CORPUS").expect("required exact candidate corpus");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let case: Value = serde_json::from_str(&line.unwrap()).unwrap();
        assert!(matches!(
            case["schema"].as_str(),
            Some(
                "trnm.model-state-history.v1"
                    | "trnm.model-candidate-history.v1"
                    | "trnm.model-evidence-stage-history.v1"
            )
        ));
        let mut registry = Registry::new();
        let mut observations = Vec::new();
        let mut errors = Vec::new();
        for (index, step) in case["commands"].as_array().unwrap().iter().enumerate() {
            let row = registry.evidence_step(step, (index + 1) as u64);
            observations.push(row["observation"].clone());
            errors.push(row["original_error"].clone());
        }
        assert!(registry.objects.is_empty());
        println!("MEA_ORIGINAL:{}", serde_json::to_string(&json!({
            "name":case["name"],"observations":observations,"original_errors":errors,
            "actual_method_calls":registry.calls,"borrowed_base_materializations":registry.borrowed_base_materializations,
            "safe_test_base_clone":true,"native_runtime_host_proxy":false,
            "outer_transactional_atomicity":false,"full_tag24_accepted":false,
        })).unwrap());
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}

#[test]
fn evidence_materials() {
    let path = std::env::var("TRNM_HIA_MODEL_EVIDENCE_MATERIALS")
        .expect("required actual original material inputs");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let request: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let context = hex::decode(request["context_hex"].as_str().unwrap()).unwrap();
        let cfg = model_config(&context);
        assert!(cfg.task_windows.is_none());
        let witness_bytes = hex::decode(request["witness_hex"].as_str().unwrap()).unwrap();
        let witness = EvolutionWitnessV3::decode(&witness_bytes).unwrap();
        let height = witness.round.checked_mul(128).unwrap();
        let parent = IntegerModelV2::decode_evolution(
            &hex::decode(request["parent_hex"].as_str().unwrap()).unwrap(),
            cfg.family,
        )
        .unwrap();
        let candidate_bytes =
            hex::decode(request["verify_hex"].as_str().unwrap()).unwrap()[128..].to_vec();
        let candidate = IntegerModelV2::decode_evolution(&candidate_bytes, cfg.family).unwrap();
        let mut state: State = serde_json::from_value(request["state"].clone()).unwrap();
        let mut control_state = State::new();
        let mut controls = Vec::new();
        for (role, model) in ["current", "best_single", "mean_merge", "pooled"]
            .iter()
            .zip(crate::model_evidence_v3::controls(&cfg).unwrap())
        {
            factor::store_model(&mut ModelState(&mut state), &model).unwrap();
            factor::store_model(&mut ModelState(&mut control_state), &model).unwrap();
            let (rows, correct) =
                crate::model_evidence_v3::complete_model_evaluation(&cfg, &model).unwrap();
            controls.push(json!({"role":role,"artifact":hex::encode(model.id()),
                "bytes_hex":hex::encode(model.encode()),"rows":rows,"correct":correct}));
        }
        let parent_evaluation =
            crate::model_evidence_v3::complete_model_evaluation(&cfg, &parent).unwrap();
        let candidate_evaluation =
            crate::model_evidence_v3::complete_model_evaluation(&cfg, &candidate).unwrap();
        let source = crate::model_evidence_v3::source(&cfg, model_hash(&context[96..128])).unwrap();
        let source_key = crate::model_evidence_v3::context_source_key(&cfg, witness.round, source);
        let evidence_key = evolution::evidence_key(witness.contribution_id);
        let tx = CandidateCommand {
            sender: model_hash(&context[96..128]),
            payload: witness_bytes,
        };
        let mut admitted = state.clone();
        let contribution = evidence_original_stage(
            CandidateState(&mut ModelState(&mut admitted)),
            &cfg,
            &tx,
            height,
        )
        .unwrap();
        let evidence = admitted[&evidence_key].clone();
        let mut unsigned = evidence.clone();
        unsigned.as_object_mut().unwrap().remove("digest");
        let unsigned_canonical = canonical(&unsigned).unwrap();
        let quota = admitted[&source_key].clone();
        assert!(contribution.get("public_evaluation").is_none());
        assert!(!admitted.contains_key(&format!(
            "contribution:{}",
            hex::encode(witness.contribution_id)
        )));
        println!("MEA_MATERIAL:{}",serde_json::to_string(&json!({
            "name":request["name"],"context_hex":request["context_hex"],"witness_hex":request["witness_hex"],
            "parent_hex":request["parent_hex"],"candidate_hex":hex::encode(candidate_bytes),
            "parent_id":hex::encode(parent.id()),"candidate_id":hex::encode(candidate.id()),
            "state":state,"control_state":control_state,"controls":controls,"height":height,
            "parent_evaluation":parent_evaluation,"candidate_evaluation":candidate_evaluation,
            "source":hex::encode(source),"source_key":source_key,"evidence_key":evidence_key,
            "admitted_state":admitted,"contribution":contribution,"contribution_hex":hex::encode(encode_value(&contribution)),
            "evidence":evidence,"evidence_hex":hex::encode(encode_value(&evidence)),
            "evidence_unsigned_canonical_hex":hex::encode(unsigned_canonical),"quota_hex":hex::encode(encode_value(&quota)),
            "plan":hex::encode(cfg.plan),"actual_full_stage":true,"full_tag24_accepted":false
        })).unwrap());
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}
