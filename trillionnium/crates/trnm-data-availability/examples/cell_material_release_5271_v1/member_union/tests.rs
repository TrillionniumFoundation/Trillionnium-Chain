use super::*;

fn fixture() -> (UnionPlan, [u8; 32], Vec<String>, Endpoints) {
    let plan = UnionPlan {
        schema: PLAN_SCHEMA.into(),
        version: 1,
        run: "union-boundary-fixture".into(),
        control_sha256: hex::encode([9; 32]),
        receiver_ip: "192.168.0.10".into(),
        sources: [
            SourceSpec {
                source_id: 0,
                bind_ip: "192.168.0.4".into(),
                members: vec![1],
            },
            SourceSpec {
                source_id: 1,
                bind_ip: "192.168.0.10".into(),
                members: (0..MEMBERS).filter(|&i| i != 1).collect(),
            },
        ],
    };
    let plan_pin = digest(&serde_json::to_vec(&plan).unwrap());
    let manifests: Vec<String> = (0..MEMBERS).map(|i| hex::encode([i as u8; 32])).collect();
    let ready = |id: usize| SourceReady {
        schema: READY_SCHEMA.into(),
        version: 1,
        run: plan.run.clone(),
        control_sha256: plan.control_sha256.clone(),
        union_plan_sha256: hex::encode(plan_pin),
        source_id: id,
        source_operation: hex::encode(operation_id(&plan, plan_pin, Some(id)).unwrap()),
        pid: 100 + id as u32,
        members: plan.sources[id]
            .members
            .iter()
            .map(|&index| MemberEndpoint {
                member: index,
                manifest: manifests[index].clone(),
                address: format!("{}:{}", plan.sources[id].bind_ip, 20000 + index),
            })
            .collect(),
    };
    let endpoints = Endpoints {
        schema: ENDPOINT_SCHEMA.into(),
        version: 1,
        union_plan_sha256: hex::encode(plan_pin),
        sources: [ready(0), ready(1)],
    };
    (plan, plan_pin, manifests, endpoints)
}

#[test]
fn plan_rejects_incomplete_duplicate_unsorted_or_wrong_context_rosters() {
    let (plan, _, _, _) = fixture();
    validate_plan(&plan, [9; 32], MEMBERS).unwrap();
    let mut cases = Vec::new();
    let mut bad = plan.clone();
    bad.sources[1].members.remove(0);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members.insert(1, 1);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members.clear();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members.swap(0, 1);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0] = MEMBERS;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].source_id = 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].bind_ip = bad.sources[1].bind_ip.clone();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].bind_ip = "8.8.8.8".into();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.receiver_ip = "192.168.0.20".into();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.schema = "smollm2-135m-base-lora-5271-material-v1".into();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.version = 2;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.control_sha256 = hex::encode([8; 32]);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.run = "has spaces".into();
    cases.push(bad);
    for (index, bad) in cases.iter().enumerate() {
        assert!(
            validate_plan(bad, [9; 32], MEMBERS).is_err(),
            "invalid roster/context case {index}"
        );
    }
    assert!(validate_plan(&plan, [9; 32], MEMBERS - 1).is_err());
    let mut extra = serde_json::to_value(&plan).unwrap();
    extra["unrecognized"] = json!(true);
    assert!(serde_json::from_value::<UnionPlan>(extra).is_err());
}

#[test]
fn endpoints_reject_stale_cross_source_missing_and_duplicate_bindings() {
    let (plan, plan_pin, manifests, endpoints) = fixture();
    let valid = validate_endpoints(&endpoints, &plan, plan_pin, &manifests).unwrap();
    assert_eq!(valid.len(), MEMBERS);
    assert_eq!(valid[&1].ip().to_string(), "192.168.0.4");
    assert_eq!(valid[&0].ip().to_string(), "192.168.0.10");
    let mut cases = Vec::new();
    let mut bad = endpoints.clone();
    bad.schema = "old-single-source-endpoints".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.version = 2;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.union_plan_sha256 = hex::encode([7; 32]);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources.swap(0, 1);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].pid = 1;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].run = "other-run".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].control_sha256 = hex::encode([8; 32]);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].source_operation = bad.sources[1].source_operation.clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].address = "192.168.0.10:20001".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].address = "192.168.0.4:0".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].manifest = manifests[0].clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[1].members.remove(0);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[1].members[1].member = 0;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[1].members[1].address = bad.sources[1].members[0].address.clone();
    cases.push(bad);
    for (index, bad) in cases.iter().enumerate() {
        assert!(
            validate_endpoints(bad, &plan, plan_pin, &manifests).is_err(),
            "invalid endpoint case {index}"
        );
    }
    let mut extra = serde_json::to_value(&endpoints).unwrap();
    extra["sources"][0]["authority"] = json!("extra");
    assert!(serde_json::from_value::<Endpoints>(extra).is_err());
}

#[test]
fn operation_context_binds_plan_shard_and_receiver_without_reusing_old_role() {
    let (plan, plan_pin, _, _) = fixture();
    let source0 = operation_id(&plan, plan_pin, Some(0)).unwrap();
    let source1 = operation_id(&plan, plan_pin, Some(1)).unwrap();
    let receiver = operation_id(&plan, plan_pin, None).unwrap();
    assert_ne!(source0, source1);
    assert_ne!(source0, receiver);
    assert_ne!(source1, receiver);
    assert_ne!(source0, operation_id(&plan, [2; 32], Some(0)).unwrap());
    assert_ne!(
        receiver,
        operation(&plan.run, [9; 32], b"complete-receiver-v1").unwrap()
    );
    assert!(operation_id(&plan, plan_pin, Some(2)).is_err());
}
