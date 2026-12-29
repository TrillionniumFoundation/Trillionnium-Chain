use super::*;

fn fixture() -> (PiecePlan, [u8; 32], Vec<String>, Endpoints) {
    let plan = PiecePlan {
        schema: PLAN_SCHEMA.into(),
        version: 1,
        run: "piece-boundary-fixture".into(),
        control_sha256: CONTROL_SHA.into(),
        receiver_ip: "192.168.0.9".into(),
        sources: [
            SourceSpec {
                source_id: 0,
                bind_ip: "192.168.0.4".into(),
                members: expected_members(0).unwrap(),
            },
            SourceSpec {
                source_id: 1,
                bind_ip: "192.168.0.10".into(),
                members: expected_members(1).unwrap(),
            },
        ],
    };
    let plan_pin = digest(&serde_json::to_vec(&plan).unwrap());
    let manifests: Vec<_> = (0..MEMBERS)
        .map(|index| hex::encode([index as u8; 32]))
        .collect();
    let ready = |id: usize| SourceReady {
        schema: READY_SCHEMA.into(),
        version: 1,
        run: plan.run.clone(),
        control_sha256: plan.control_sha256.clone(),
        piece_plan_sha256: hex::encode(plan_pin),
        source_id: id,
        source_operation: hex::encode(operation_id(&plan, plan_pin, Some(id)).unwrap()),
        pid: 100 + id as u32,
        members: plan.sources[id]
            .members
            .iter()
            .map(|selection| MemberEndpoint {
                member: selection.member,
                manifest: manifests[selection.member].clone(),
                pieces: selection.pieces.clone(),
                address: format!("{}:{}", plan.sources[id].bind_ip, 22000 + selection.member),
            })
            .collect(),
    };
    let endpoints = Endpoints {
        schema: ENDPOINT_SCHEMA.into(),
        version: 1,
        piece_plan_sha256: hex::encode(plan_pin),
        sources: [ready(0), ready(1)],
    };
    (plan, plan_pin, manifests, endpoints)
}

#[test]
fn fixed_piece_plan_has_exact_disjoint_33_46_partition_and_rejects_changes() {
    let (plan, _, _, _) = fixture();
    let control = pin(CONTROL_SHA).unwrap();
    validate_plan(&plan, control, MEMBERS).unwrap();
    let pieces = |id: usize| -> BTreeSet<(usize, u32)> {
        plan.sources[id]
            .members
            .iter()
            .flat_map(|row| row.pieces.iter().map(move |&piece| (row.member, piece)))
            .collect()
    };
    let a = pieces(0);
    let b = pieces(1);
    assert_eq!(a.len(), 33);
    assert_eq!(b.len(), 46);
    assert!(a.is_disjoint(&b));
    let union: BTreeSet<_> = a.union(&b).copied().collect();
    let expected: BTreeSet<_> = (0..MEMBERS)
        .flat_map(|member| {
            (0..if member == SPLIT_MEMBER { 65 } else { 1 }).map(move |piece| (member, piece))
        })
        .collect();
    assert_eq!(union, expected);
    assert_eq!(union.len(), 79);
    let m0: BTreeSet<_> = a.iter().map(|&(member, _)| member).collect();
    let m1: BTreeSet<_> = b.iter().map(|&(member, _)| member).collect();
    assert_eq!(
        m0.intersection(&m1).copied().collect::<Vec<_>>(),
        [SPLIT_MEMBER]
    );
    let mut cases = Vec::new();
    let mut bad = plan.clone();
    bad.sources[0].members[0].pieces.remove(0);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0].pieces[0] = 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0].pieces[1] = 0;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0].pieces.swap(0, 1);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0].pieces.push(65);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members[1].pieces.clear();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members[0].pieces.push(1);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members.remove(0);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[1].members.swap(0, 1);
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].members[0].member = MEMBERS;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].source_id = 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].bind_ip = plan.sources[1].bind_ip.clone();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.receiver_ip = plan.sources[0].bind_ip.clone();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.receiver_ip = "127.0.0.1".into();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.sources[0].bind_ip = "8.8.8.8".into();
    cases.push(bad);
    let mut bad = plan.clone();
    bad.schema = "trnm-cell-complete-member-union-plan-v1".into();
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
            validate_plan(bad, control, MEMBERS).is_err(),
            "invalid fixed piece roster case {index}"
        );
    }
    assert!(validate_plan(&plan, control, MEMBERS - 1).is_err());
    assert!(validate_plan(&plan, [8; 32], MEMBERS).is_err());
    assert!(expected_members(2).is_err());
}

#[test]
fn piece_endpoints_admit_exact_sixteen_connections_and_refuse_roster_substitution() {
    let (plan, plan_pin, manifests, endpoints) = fixture();
    let valid = validate_endpoints(&endpoints, &plan, plan_pin, &manifests).unwrap();
    assert_eq!(valid.len(), 15);
    assert_eq!(valid.values().map(Vec::len).sum::<usize>(), 16);
    assert_eq!(valid[&SPLIT_MEMBER].len(), 2);
    assert_eq!(valid[&SPLIT_MEMBER][0].ip().to_string(), "192.168.0.4");
    assert_eq!(valid[&SPLIT_MEMBER][1].ip().to_string(), "192.168.0.10");
    let mut cases = Vec::new();
    let mut bad = endpoints.clone();
    bad.sources[0].members.clear();
    cases.push(bad); // 15 would under-provide the split member.
    let mut bad = endpoints.clone();
    bad.sources[1]
        .members
        .push(bad.sources[1].members[0].clone());
    cases.push(bad); // 17 is not a second allowance.
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].pieces = plan.sources[1].members[1].pieces.clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].pieces[0] = 1;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].pieces.swap(0, 1);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].manifest = manifests[0].clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].member = 0;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].address = "192.168.0.10:22001".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].members[0].address = "192.168.0.4:0".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[1].members[1].address = bad.sources[1].members[0].address.clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources.swap(0, 1);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].pid = 1;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].source_id = 1;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].source_operation = bad.sources[1].source_operation.clone();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].run = "other-run".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].control_sha256 = hex::encode([8; 32]);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].piece_plan_sha256 = hex::encode([8; 32]);
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.sources[0].schema = "trnm-cell-complete-member-union-source-ready-v1".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.schema = "trnm-cell-complete-member-union-endpoints-v1".into();
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.version = 2;
    cases.push(bad);
    let mut bad = endpoints.clone();
    bad.piece_plan_sha256 = hex::encode([8; 32]);
    cases.push(bad);
    for (index, bad) in cases.iter().enumerate() {
        assert!(
            validate_endpoints(bad, &plan, plan_pin, &manifests).is_err(),
            "invalid finite endpoint case {index}"
        );
    }
}

#[test]
fn piece_metadata_is_pinned_and_rejects_unknown_fields() -> Result<()> {
    let (plan, plan_pin, _, endpoints) = fixture();
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("plan.json");
    let canonical = serde_json::to_vec(&plan)?;
    write_new(&path, &canonical)?;
    assert_eq!(bytes_pinned(&path, plan_pin, 65536)?, canonical);
    let mut changed = plan.clone();
    changed.sources[0].members[0].pieces[0] = 1;
    fs::write(&path, serde_json::to_vec(&changed)?)?;
    assert!(bytes_pinned(&path, plan_pin, 65536).is_err());
    let mut extra = serde_json::to_value(&plan)?;
    extra["sources"][0]["members"][0]["replacement"] = json!(true);
    assert!(serde_json::from_value::<PiecePlan>(extra).is_err());
    let mut extra = serde_json::to_value(&endpoints)?;
    extra["sources"][0]["budget_reset"] = json!(true);
    assert!(serde_json::from_value::<Endpoints>(extra).is_err());
    let mut extra = serde_json::to_value(&endpoints)?;
    extra["sources"][0]["members"][0]["alternative_address"] = json!("192.168.0.4:1");
    assert!(serde_json::from_value::<Endpoints>(extra).is_err());
    Ok(())
}

#[test]
fn piece_operations_keep_new_plan_and_roles_distinct_from_legacy_context() {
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
        operation(
            &plan.run,
            pin(CONTROL_SHA).unwrap(),
            b"complete-receiver-v1"
        )
        .unwrap()
    );
    let mut old_role = b"complete-member-union-v1\0".to_vec();
    old_role.push(2);
    old_role.extend(plan_pin);
    assert_ne!(
        receiver,
        operation(&plan.run, pin(CONTROL_SHA).unwrap(), &old_role).unwrap()
    );
    assert!(operation_id(&plan, plan_pin, Some(2)).is_err());
}
