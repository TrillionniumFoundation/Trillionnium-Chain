// Test-only observer appended below unchanged original pon_executor and owners.
// The full tag24 branch is inserted as one exact contiguous original slice.
// The owned original View is returned on either success or refusal; no outer
// transaction rollback or installed configuration authority is inferred here.
fn contribution_original_stage(
    mut s: View<'static>,
    cfg: &Config,
    tx: &CandidateCommand,
    height: u64,
) -> (View<'static>, Result<Vec<u8>>) {
    let result = (|| -> Result<Vec<u8>> {
        let mut p = Payload {
            bytes: &tx.payload,
            pos: 0,
        };
        /* ORIGINAL_TAG24_COMPLETE_FRAGMENT */
        assert_eq!(p.pos, p.bytes.len());
        // Observe the actual write field after the unchanged handler fragment.
        // No extra get/scan is added to the original View observation set.
        let witness = trnm_protocol::integer_evolution_v3::EvolutionWitnessV3::decode(&tx.payload)
            .expect("successful original branch decoded its witness");
        let key = format!("contribution:{}", hex::encode(witness.contribution_id));
        let contribution = &s.writes[&key];
        assert!(contribution.get("model_evidence_v5").is_some());
        assert!(contribution.get("public_evaluation").is_some());
        Ok(encode_value(contribution))
    })();
    (s, result)
}

fn contribution_error(error: &'static str) -> u64 {
    match error {
        "PUBLIC_EVAL_CANDIDATE_PHASE" => 1300,
        "PUBLIC_EVAL_ROSTER" => 1301,
        "PUBLIC_EVAL_STATE" => 1302,
        "PUBLIC_EVAL_PROFILE" => 1303,
        "PUBLIC_EVAL_NATIVE_REPLAY_REQUIRED" => 1304,
        "PUBLIC_EVAL_GENERATION" => 1305,
        other => evidence_error(other),
    }
}

fn contribution_config(data: &[u8], limits: [u64; 3]) -> Config {
    let mut cfg = model_config(&data[..160]);
    assert!(cfg.task_windows.is_none());
    assert!(cfg.native_pq_v2.is_none());
    assert_eq!(cfg.params["candidate_round_blocks"], 128);
    assert_eq!(cfg.params["max_evidence_score"], 1000000);
    assert_eq!(cfg.params["max_candidate_history_per_round"], 16);
    assert_eq!(cfg.params["max_model_candidates"], 16);
    assert_eq!(cfg.params["candidate_lifetime_blocks"], 64);
    let expected: BTreeSet<String> = [
        "79d3023128759656479a24a9743351ec40ee968259f1ca85f3baf7d2d6b012e9",
        "79ff17be1447f408a50b56fa5816a80d8db8377ae7188f89efc0225303f1ef21",
        "9149a2c9e8a11696f5aefd686c851c27d3311e685640a66f2c1ff1cc13f1a7dc",
        "bcf78c3e466a88caea8cf400afcf0dbe72054b679a4c78d49f293c08912afbf8",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    assert_eq!(cfg.evaluators, expected);
    // Existing ordinary typed diagnostic limits remain explicitly unauthoritative.
    cfg.params["max_candidate_history_per_round"] = json!(limits[0]);
    cfg.params["max_model_candidates"] = json!(limits[1]);
    cfg.params["candidate_lifetime_blocks"] = json!(limits[2]);
    cfg
}

impl Registry {
    fn contribution_step(&mut self, step: &Value, sequence: u64) -> Value {
        if step["op"].as_str().unwrap() != "contribution.stage" {
            return self.evidence_step(step, sequence);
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
        } else if !matches!(self.objects[&a], Item::View(_)) {
            status = 68;
            error = Some("LOCAL_HANDLE_KIND");
        } else {
            self.called("actual complete tag24 branch through original exclusions, freeze, pin_evaluators and View::put");
            let item = self.objects.remove(&a).unwrap();
            let Item::View(mut borrowed) = item else {
                unreachable!("checked actual View kind");
            };
            let before_base = borrowed.value.base.clone();
            let cfg = contribution_config(&data, limits);
            let tx = CandidateCommand {
                sender: model_hash(&data[96..128]),
                payload: data[160..].to_vec(),
            };
            let (view, observed) = contribution_original_stage(borrowed.value, &cfg, &tx, height);
            borrowed.value = view;
            assert_eq!(*borrowed.value.base, before_base);
            assert!(self.objects.insert(a, Item::View(borrowed)).is_none());
            match observed {
                Ok(value) => output = value,
                Err(original) => {
                    status = contribution_error(original);
                    error = Some(original);
                }
            }
        }
        json!({"observation":{"op":33,"sequence":sequence,"status":status,"result":0,
            "data_hex":hex::encode(output),"live_objects":self.objects.len()},"original_error":error})
    }
}

#[test]
fn contribution_evaluate() {
    let path = std::env::var("TRNM_HIA_MODEL_CONTRIBUTION_CORPUS")
        .expect("required exact complete contribution corpus");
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
                    | "trnm.model-contribution-history.v1"
            )
        ));
        let mut registry = Registry::new();
        let mut observations = Vec::new();
        let mut errors = Vec::new();
        for (index, step) in case["commands"].as_array().unwrap().iter().enumerate() {
            let row = registry.contribution_step(step, (index + 1) as u64);
            observations.push(row["observation"].clone());
            errors.push(row["original_error"].clone());
        }
        assert!(registry.objects.is_empty());
        println!(
            "MCO_ORIGINAL:{}",
            serde_json::to_string(&json!({
                "name":case["name"],"observations":observations,"original_errors":errors,
                "actual_method_calls":registry.calls,
                "borrowed_base_materializations":registry.borrowed_base_materializations,
                "safe_test_base_clone":true,"native_runtime_host_proxy":false,
                "observer_inserts_exact_complete_tag24_body":true,"opcode33_actual_view_only":true,
                "outer_transactional_atomicity":false,"installed_configuration_authority":false,
                "enabled_pq_evaluator_pinning":false,"full_tag24_accepted":false
            }))
            .unwrap()
        );
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}

#[test]
fn contribution_private_materials() {
    let path = std::env::var("TRNM_HIA_MODEL_CONTRIBUTION_PRIVATE")
        .expect("required actual original complete-branch private probes");
    let reader = std::io::BufReader::new(std::fs::File::open(path).unwrap());
    let mut count = 0;
    for line in reader.lines() {
        let request: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let context = hex::decode(request["context_hex"].as_str().unwrap()).unwrap();
        let payload = hex::decode(request["witness_hex"].as_str().unwrap()).unwrap();
        let height = request["height"].as_u64().unwrap();
        let cfg = contribution_config(&context, [16, 16, 64]);
        let tx = CandidateCommand {
            sender: model_hash(&context[96..128]),
            payload,
        };
        let mut state: State = serde_json::from_value(request["state"].clone()).unwrap();
        for (key, value) in request["exclusions"].as_object().unwrap() {
            state.insert(format!("evaluation-disqualified:{key}"), value.clone());
        }
        // Produce the private intermediate through the unchanged original
        // prefix on an independent original View. This is test material only.
        let stage_base = Box::leak(Box::new(state.clone()));
        let mut stage_view = View::new(stage_base, None);
        let intermediate =
            evidence_original_stage(CandidateState(&mut stage_view), &cfg, &tx, height)
                .expect("private probes reach original freeze after evidence admission");
        let original_base = Box::leak(Box::new(state));
        let (mut view, result) =
            contribution_original_stage(View::new(original_base, None), &cfg, &tx, height);
        // Read the same original prefix mechanism for the private-kernel probe.
        // The main history oracle does not perform this extra observation.
        let excluded = evaluation_exclusions(&mut view, &cfg);
        let mut actual_mask = 0_u64;
        for (index, key) in cfg.evaluators.iter().enumerate() {
            if excluded.contains(key) {
                actual_mask |= 1 << index;
            }
        }
        let mut status = 0;
        let mut output = Vec::new();
        let mut original_error = None;
        let mut canonical_plan = Vec::new();
        match result {
            Ok(value) => {
                output = value;
                let witness =
                    trnm_protocol::integer_evolution_v3::EvolutionWitnessV3::decode(&tx.payload)
                        .unwrap();
                let key = format!("contribution:{}", hex::encode(witness.contribution_id));
                canonical_plan =
                    canonical(&view.writes[&key]["public_evaluation"]["plan"]).unwrap();
            }
            Err(error) => {
                status = contribution_error(error);
                original_error = Some(error);
            }
        }
        println!(
            "MCO_PRIVATE:{}",
            serde_json::to_string(&json!({
                "name":request["name"],"context_hex":request["context_hex"],
                "witness_hex":request["witness_hex"],"height":height,
                "mask_from_actual_original_view_scan":actual_mask,
                "intermediate_hex":hex::encode(encode_value(&intermediate)),
                "status":status,"original_error":original_error,"development_roster":cfg.evaluators,
                "output_hex":hex::encode(output),"canonical_plan_hex":hex::encode(canonical_plan),
                "complete_original_tag24_body_called":true,
                "native_pq_enabled":false,"caller_configuration_authority":false
            }))
            .unwrap()
        );
        std::io::stdout().flush().unwrap();
        count += 1;
    }
    assert!(count > 0);
}
