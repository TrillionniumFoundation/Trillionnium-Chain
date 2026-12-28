//! Actual two-generation V6 adoption and claims, followed by an explicitly
//! scoped application-only expiry continuation. All evaluation rows are the
//! original public fixture; this is lifecycle conformance, not future utility.
use super::*;

fn append(node: &mut Node, parent: Hash, height: u64, txs: Vec<Vec<u8>>) -> Hash {
    assert_eq!(node.parent_height(parent).unwrap() + 1, height);
    let packet = node
        .make_consensus_maintenance(
            parent,
            txs,
            development_public(3).unwrap(),
            node.settings().genesis_time() + height * 10,
            4096,
        )
        .unwrap();
    assert_eq!(packet.header.height, height);
    assert_eq!(
        packet.header.work_task,
        continuity_v1::maintenance_task().unwrap()
    );
    let id = node.admit(&packet, CLOCK).unwrap();
    assert_eq!(node.activate(id).unwrap(), id);
    id
}

fn assert_record(
    state: &State,
    c: &Config,
    fixture: &Fixture,
    released: Hash,
    models: &[Vec<i16>],
    source_ids: &[Hash],
    expected_scores: [u64; 2],
) {
    let [correct_count, strongest] = expected_scores;
    assert_eq!(source_ids.len(), fixture.components.len());
    let release = &state[&format!("release:{}", hex::encode(released))];
    let record = composition_record(state, release);
    assert_eq!(record["parent"], hex::encode(fixture.bundle.parent_ref));
    assert_eq!(
        record["parent_artifact"],
        hex::encode(fixture.bundle.parent_artifact)
    );
    assert_eq!(record["round"], fixture.bundle.round);
    assert_eq!(record["correct"], correct_count);
    assert_eq!(record["strongest_correct"], strongest);
    assert_eq!(record["rows"], 25);
    assert_eq!(record["observed_rows"], 25);
    assert_eq!(record["evaluation_status"], "complete-scored");
    assert_eq!(record["zero_source_subset_checks"], 1);
    assert_eq!(
        record["total_weight"],
        fixture.allocations.iter().map(|a| a.weight).sum::<u64>()
    );
    let sources = record["sources"].as_array().unwrap();
    assert_eq!(sources.len(), 2);
    for (index, component) in fixture.components.iter().enumerate() {
        let source = hex::encode(source_ids[index]);
        let group = sources.iter().find(|row| row["source"] == source).unwrap();
        assert_eq!(
            group["aggregate_artifact"],
            hex::encode(full_model(c, &models[index]).id())
        );
        assert_eq!(group["aggregate_correct"], correct(&models[index]));
        assert_eq!(
            group["without_artifact"],
            hex::encode(full_model(c, &models[1 - index]).id())
        );
        assert_eq!(group["without_correct"], correct(&models[1 - index]));
        assert_eq!(
            group["payee"],
            hex::encode(development_public(fixture.authors[index]).unwrap())
        );
        assert_eq!(
            group["representative"],
            hex::encode(component.contribution_id)
        );
        assert_eq!(
            group["weight"],
            (correct_count - correct(&models[1 - index])) * 40_000
        );
    }
    for flag in [
        "prospective_accepted",
        "independent_accepted",
        "public_reward_eligible",
        "unknown_common_control_discovered",
        "shapley_fairness_accepted",
    ] {
        assert_eq!(record[flag], false);
    }
}

#[test]
fn two_native_generations_bind_nonzero_parent_claims_and_application_refund() {
    let directory = tempfile::tempdir().unwrap();
    let (c, settings) = context();
    let mut node = Node::open(directory.path(), settings.clone(), 4).unwrap();
    let initial = node.read_active().unwrap().2;
    let first_models = [trained(0, 10), trained(16, 10)];
    let parent_model = add(&first_models[0], &first_models[1]);
    let target = add(&trained(0, 25), &trained(1, 25));
    assert_eq!(
        [
            correct(&first_models[0]),
            correct(&first_models[1]),
            correct(&parent_model),
            correct(&target)
        ],
        [21, 21, 24, 25]
    );
    let first = Fixture::new(
        &initial,
        &c,
        &[0, 2],
        &first_models,
        &parent_model,
        &[120_000, 120_000],
        &[0, 2],
    );
    let mut bias = vec![0_i16; 2 * FEATURES];
    bias[FEATURES - 1] = -32;
    let second_models = [add(&parent_model, &bias), subtract(&target, &bias)];
    assert_eq!(
        second_models
            .iter()
            .map(|model| correct(model))
            .collect::<Vec<_>>(),
        [23, 23]
    );
    assert_eq!(
        subtract(&add(&second_models[0], &second_models[1]), &parent_model),
        target
    );
    // A one-unit remainder exercises the existing refund owner without changing
    // limits. Each known source receives 50,000, below its original 100,000 cap.
    let second_budget = BUDGET + 1;
    let mut second = None;
    let mut second_sources: Option<Vec<Hash>> = None;
    let mut first_release = [0; 32];
    let mut second_release = [0; 32];
    let mut tip = settings.genesis();
    for height in 1..=204 {
        let state = node.read_active().unwrap().2;
        if height == 129 {
            assert_eq!(state["model:current"], hex::encode(first_release));
            assert_eq!(
                stored_model(&state, &c, first.bundle.candidate_artifact),
                full_model(&c, &parent_model)
            );
            let authors = vec![0, 2];
            let components: Vec<_> = second_models
                .iter()
                .zip(&authors)
                .map(|(model, &who)| {
                    witness(&state, &c, who, 1, &subtract(model, &parent_model), [8; 32])
                })
                .collect();
            let mut allocations: Vec<_> = components
                .iter()
                .zip(&authors)
                .map(|(component, &who)| Allocation {
                    cid: component.contribution_id,
                    who,
                    weight: 80_000,
                })
                .collect();
            allocations.sort_by_key(|allocation| allocation.cid);
            let bundle = witness(
                &state,
                &c,
                3,
                1,
                &subtract(&target, &parent_model),
                allocation_root(&c, &allocations),
            );
            for item in components.iter().chain(std::iter::once(&bundle)) {
                assert_eq!(item.parent_ref, first_release);
                assert_eq!(item.parent_artifact, first.bundle.candidate_artifact);
                assert_eq!((item.round, item.rank, item.slot), (1, 2, 0));
            }
            assert_eq!(bundle.candidate_artifact, full_model(&c, &target).id());
            second = Some(Fixture {
                authors,
                components,
                bundle,
                allocations,
            });
        }
        let txs = match height {
            1 => first.submissions(&state, &c),
            16 => attestations(&state, &c, &first.ids(), 14),
            32 => attestations(&state, &c, &first.ids(), 15),
            56 => {
                let (id, tx) = first.release(&state, &c);
                first_release = id;
                vec![tx]
            }
            76 => first.all_claims(&state, &c, first_release),
            129 => second.as_ref().unwrap().submissions(&state, &c),
            144 => attestations(&state, &c, &second.as_ref().unwrap().ids(), 14),
            160 => attestations(&state, &c, &second.as_ref().unwrap().ids(), 15),
            184 => {
                let (id, tx) =
                    second
                        .as_ref()
                        .unwrap()
                        .release_with_budget(&state, &c, second_budget);
                second_release = id;
                vec![tx]
            }
            204 => second
                .as_ref()
                .unwrap()
                .all_claims(&state, &c, second_release),
            _ => vec![],
        };
        tip = append(&mut node, tip, height, txs.clone());
        let after = node.read_active().unwrap().2;
        continuity_v1::check_state(&after, height, &c).unwrap();
        if height == 56 {
            let source_ids: Vec<_> = first
                .components
                .iter()
                .map(|component| {
                    read_hash(
                        &object(&after, component.contribution_id)["model_evidence_v6"]["source"],
                    )
                })
                .collect();
            assert_record(
                &after,
                &c,
                &first,
                first_release,
                &first_models,
                &source_ids,
                [24, 21],
            );
            assert_eq!(after["model:current"], hex::encode(first_release));
        }
        if height == 76 {
            let release = &after[&format!("release:{}", hex::encode(first_release))];
            assert_eq!(release["remaining"], 0);
            assert_eq!(release["claims"].as_object().unwrap().len(), 2);
            assert!(release["claims"]
                .as_object()
                .unwrap()
                .values()
                .all(|v| *v == 50_000));
        }
        if height == 128 {
            assert!(!after.keys().any(|key| key.starts_with("model-source-v6:")));
            let before_reopen = node.read_active().unwrap();
            drop(node);
            node = Node::open(directory.path(), settings.clone(), 2).unwrap();
            assert_eq!(node.read_active().unwrap(), before_reopen);
        }
        if [129, 176].contains(&height) {
            let fixture = second.as_ref().unwrap();
            for (index, cid) in fixture.ids().into_iter().enumerate() {
                let evidence = composition::evidence(&after, cid).unwrap();
                assert_eq!(evidence["parent_correct"], 24);
                assert_eq!(evidence["strongest_correct"], 24);
                assert_eq!(
                    evidence["candidate_correct"],
                    if index < 2 { 23 } else { 25 }
                );
                assert_eq!(evidence["score"], if index < 2 { 0 } else { 40_000 });
                if height == 176 {
                    let evaluated = evaluation::read_evaluation(&after, cid).unwrap();
                    assert_eq!(evaluated["closed"]["status"], "complete-scored");
                    assert_eq!(evaluated["closed"]["closed_height"], 176);
                    assert_eq!(evaluated["closed"]["score"], evidence["score"]);
                }
            }
        }
        if height == 176 {
            // Bind the source identities to real, complete-scored contributions
            // before adoption changes the current parent and retires them.
            let source_ids: Vec<_> = second
                .as_ref()
                .unwrap()
                .components
                .iter()
                .map(|component| {
                    read_hash(
                        &object(&after, component.contribution_id)["model_evidence_v6"]["source"],
                    )
                })
                .collect();
            assert_eq!(source_ids.len(), 2);
            assert_ne!(source_ids[0], source_ids[1]);
            assert!(second_sources.replace(source_ids).is_none());
        }
        if [185, 204].contains(&height) {
            // The ordinary mandatory owner retires a contribution when its
            // parent differs from model:current, beginning after adoption.
            let fixture = second.as_ref().unwrap();
            assert_ne!(
                hex::encode(fixture.bundle.parent_ref),
                after["model:current"]
            );
            for cid in fixture.ids() {
                assert!(!after.contains_key(&format!("contribution:{}", hex::encode(cid))));
            }
        }
        if [184, 204].contains(&height) {
            let fixture = second.as_ref().unwrap();
            let source_ids = second_sources.as_ref().unwrap();
            if height == 184 {
                for (component, source) in fixture.components.iter().zip(source_ids) {
                    assert_eq!(
                        read_hash(
                            &object(&after, component.contribution_id)["model_evidence_v6"]
                                ["source"],
                        ),
                        *source
                    );
                }
            }
            assert_record(
                &after,
                &c,
                fixture,
                second_release,
                &second_models,
                source_ids,
                [25, 24],
            );
            assert_eq!(after["model:current"], hex::encode(second_release));
            assert_eq!(
                stored_model(&after, &c, fixture.bundle.candidate_artifact),
                full_model(&c, &target)
            );
            let release = &after[&format!("release:{}", hex::encode(second_release))];
            assert_eq!(release["budget"], second_budget);
            assert_eq!(
                release["remaining"],
                if height == 184 { second_budget } else { 1 }
            );
            for &source in source_ids {
                assert_eq!(
                    after[&composition::source_key(1, source)]["reserved_units"],
                    50_000
                );
            }
            if height == 204 {
                assert_eq!(release["claims"].as_object().unwrap().len(), 2);
                for (allocation, raw) in fixture.allocations.iter().zip(&txs) {
                    assert_eq!(release["claims"][hex::encode(allocation.cid)], 50_000);
                    let fee =
                        c.fees[9] + raw.len() as u64 * c.params["byte_fee_units"].as_u64().unwrap();
                    assert_eq!(
                        account(&after, allocation.who)["balance"].as_u64().unwrap(),
                        account(&state, allocation.who)["balance"].as_u64().unwrap() + 50_000 - fee
                    );
                }
            }
        }
        if [56, 76, 128, 129, 176, 184, 204].contains(&height) {
            eprintln!(
                "native-v6-two-generation height={height} current={}",
                after["model:current"]
            );
        }
    }
    let completed = node.read_active().unwrap();
    assert_eq!(completed.0, tip);
    drop(node);
    let reopened = Node::open(directory.path(), settings, 1).unwrap();
    assert_eq!(reopened.read_active().unwrap(), completed);
    // Keep the native Node result intact. These subsequent states are a separate
    // application continuation; no synthetic consensus blocks or cold database
    // observations are claimed for the remaining original expiry window.
    let key = format!("release:{}", hex::encode(second_release));
    let deadline = completed.2[&key]["deadline"].as_u64().unwrap();
    assert!(deadline > 204);
    let before_refund = advance(&completed.2, &c, 204, deadline - 1);
    let owner = hex::encode(development_public(3).unwrap());
    let maturing: u64 = before_refund
        .iter()
        .filter(|(key, row)| {
            key.starts_with("reward:")
                && row["owner"] == owner
                && row["maturity"].as_u64().unwrap() <= deadline
        })
        .map(|(_, row)| row["amount"].as_u64().unwrap())
        .sum();
    let refunded = step(&before_refund, &c, deadline, &[]);
    assert_eq!(refunded[&key]["status"], "expired");
    assert_eq!(refunded[&key]["remaining"], 0);
    assert_eq!(refunded[&key]["claims"], completed.2[&key]["claims"]);
    assert_eq!(
        composition_record(&refunded, &refunded[&key]),
        composition_record(&completed.2, &completed.2[&key])
    );
    assert_eq!(
        account(&refunded, 3)["balance"].as_u64().unwrap(),
        account(&before_refund, 3)["balance"].as_u64().unwrap() + maturing + 1
    );
    continuity_v1::check_state(&refunded, deadline, &c).unwrap();
    eprintln!(
        "native-v6-two-generation-summary {}",
        json!({
            "schema":"native-model-source-two-generation-observation-v1",
            "native_packets":204,"native_cold_reopens":[128,204],
            "first_generation_correct":24,"second_generation_correct":25,
            "second_generation_source_claims":[50000,50000],"second_generation_budget":second_budget,
            "application_only_expiry_transitions":deadline-204,"application_refund_units":1,
            "native_final_root":hex::encode(pon_executor::root(&completed.2).unwrap()),
            "application_refund_root":hex::encode(pon_executor::root(&refunded).unwrap()),
            "independent_future_task_gain":false,"unknown_common_control_discovered":false,
            "production_activation":false
        })
    );
}
