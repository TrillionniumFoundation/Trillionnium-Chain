// Independent authored current fixture diagnostic. No original historical data.
mod consumption;
pub(crate) mod external_floor;
use crate::cell_adoption_floor_v1::PftAdoptionUseV1;
use crate::{
    pft_native_loader_v1 as l, pft_readout_f64_v1 as c, pft_selected_inspection_v1 as i,
    pft_selected_readout_v1 as r,
};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::path::PathBuf;
use trnm_data_availability::cell::{
    CellAdoptionActionV1, CellAdoptionOwnerV1, CellAdoptionPolicyV1, CellAdoptionSnapshotV1,
    CellAdoptionUseV1, CellCandidateEvidenceV1, CellExecutionBoundaryV1, CellFileRoleV1,
    CellModelUpdateBoundaryV1, CellVersionManifestV1,
};
fn data(name: &str) -> Vec<u8> {
    let bytes: &[u8] = match name {
        "fresh-candidate.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-candidate.json")
        }
        "fresh-first.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-first.json")
        }
        "fresh-first-expected.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-first-expected.json")
        }
        "fresh-second.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-second.json")
        }
        "fresh-second-expected.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-second-expected.json")
        }
        "fresh-readout-wire.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-readout-wire.json")
        }
        "fresh-successor-wire.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-successor-wire.json")
        }
        "fresh-inspection-wire.json" => {
            include_bytes!("../tests/fixtures/pft-fresh-current-v1/fresh-inspection-wire.json")
        }
        _ => panic!("unknown current authored fixture"),
    };
    bytes.to_vec()
}

fn json(name: &str) -> Value {
    serde_json::from_slice(&data(name)).unwrap()
}
fn pin<const N: usize>(x: &Value) -> [u8; N] {
    hex::decode(x.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}
fn hash(x: &[u8]) -> [u8; 32] {
    Sha256::digest(x).into()
}
fn candidate() -> Vec<u8> {
    data("fresh-candidate.json")
}
fn features(tag: &str) -> Vec<u8> {
    data(&format!("fresh-{tag}.json"))
}
fn expectation(tag: &str) -> l::PftNativeExpectationsV1 {
    let e = json(&format!("fresh-{tag}-expected.json"));
    let p = |k: &str| pin::<32>(&e[k]);
    l::PftNativeExpectationsV1 {
        profile: l::PROFILE.into(),
        model: c::PftModelDescriptorV1 {
            schema: c::MODEL_SCHEMA.into(),
            family: c::FAMILY.into(),
            numeric_profile: c::PROFILE.into(),
            candidate_sha256: p("candidate_sha256"),
            contract_sha256: p("contract_sha256"),
            head: p("head"),
            weight_sha256: p("weight_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            dimension: 2,
            outputs: 2,
        },
        input: c::PftInputDescriptorV1 {
            schema: c::INPUT_SCHEMA.into(),
            candidate_sha256: p("candidate_sha256"),
            weight_sha256: p("weight_sha256"),
            contract_sha256: p("contract_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            request_id: p("request_id"),
            source_sha256: p("source_sha256"),
            row_ids_sha256: p("row_ids_sha256"),
            feature_packet_sha256: p("feature_packet_sha256"),
            rows: 2,
            dimension: 2,
        },
        parent_model_sha256: p("parent_model_sha256"),
        objective_sha256: p("objective_sha256"),
        feature_binary_sha256: p("feature_binary_sha256"),
    }
}
fn check(pred: &c::PftPredictionV1, tag: &str) {
    let oracle = json(&format!("fresh-{tag}-expected.json"))["integer_oracle"]
        .as_array()
        .unwrap()
        .iter()
        .map(|x| x.as_i64().unwrap() as f64)
        .collect::<Vec<_>>();
    assert_eq!(pred.shape(), [2, 2]);
    assert_eq!(pred.values(), oracle.as_slice());
    let independently_encoded = oracle
        .iter()
        .flat_map(|x| x.to_le_bytes())
        .collect::<Vec<_>>();
    assert_eq!(pred.to_le_bytes(), independently_encoded);
}
fn version(name: &str) -> CellVersionManifestV1 {
    let e = json(&format!("fresh-{name}-wire.json"));
    let wire = hex::decode(e["wire_hex"].as_str().unwrap()).unwrap();
    assert_eq!(hash(&wire), pin::<32>(&e["wire_sha256"]));
    let v = CellVersionManifestV1::decode(&wire).unwrap();
    assert_eq!(v.encode(), wire);
    assert_eq!(v.model().id(), pin::<32>(&e["model_root_sha256"]));
    assert_eq!(v.commitment(), pin::<64>(&e["commitment_sha512"]));
    v
}
fn exec() -> CellExecutionBoundaryV1 {
    CellExecutionBoundaryV1 {
        network: [121; 32],
        consensus: [122; 32],
        fees: [123; 32],
        root_authority: [124; 32],
        node_software: [125; 32],
        protocol_configuration: [126; 32],
    }
}
struct F {
    _temp: tempfile::TempDir,
    path: PathBuf,
    policy: CellAdoptionPolicyV1,
    owner: CellAdoptionOwnerV1,
    version: CellVersionManifestV1,
    floor: external_floor::TestFloor,
}
fn setup(name: &str) -> F {
    let tmp = tempfile::tempdir().unwrap();
    let parent = tmp.path().canonicalize().unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700)).unwrap();
    }
    let path = parent.join("fresh-adoption.sqlite");
    let v = version(name);
    let boundary =
        CellModelUpdateBoundaryV1::new(&v, vec![CellFileRoleV1::Base], exec(), 1_000_000, 64)
            .unwrap();
    let policy = CellAdoptionPolicyV1::new([111; 32], [112; 32], [113; 32], boundary).unwrap();
    let mut owner = CellAdoptionOwnerV1::create(&path, &policy).unwrap();
    owner
        .observe_candidate(&v, None, CellCandidateEvidenceV1::default())
        .unwrap();
    let floor = external_floor::TestFloor::new(&policy);
    floor.binding.enroll_initial(&mut owner).unwrap();
    F {
        _temp: tmp,
        path,
        policy,
        owner,
        version: v,
        floor,
    }
}
fn select(f: &mut F) -> CellAdoptionSnapshotV1 {
    let before = f.owner.snapshot().unwrap();
    let after = f
        .owner
        .decide(
            [111; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            f.version.commitment(),
            [171; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [111; 32])
        .unwrap();
    after
}
fn use_owner<'a>(
    f: &'a mut F,
    snap: &'a CellAdoptionSnapshotV1,
    exec: &'a CellExecutionBoundaryV1,
) -> CellAdoptionUseV1<'a> {
    CellAdoptionUseV1 {
        owner: &mut f.owner,
        snapshot: snap,
        execution: exec,
    }
}
fn use_selected_owner<'a>(
    f: &'a mut F,
    snap: &'a CellAdoptionSnapshotV1,
    execution: &'a CellExecutionBoundaryV1,
) -> PftAdoptionUseV1<'a> {
    PftAdoptionUseV1 {
        selection: CellAdoptionUseV1 {
            owner: &mut f.owner,
            snapshot: snap,
            execution,
        },
        recovery: &f.floor.binding,
    }
}
#[test]
fn loader_two_independent_integer_oracles() {
    for tag in ["first", "second"] {
        let p = l::load_pinned_pft(&candidate(), &features(tag), &expectation(tag)).unwrap();
        check(&p.predict().unwrap(), tag);
    }
}
#[test]
fn loader_refuses_wrong_hash_shape_duplicate_and_resource() {
    let e = expectation("first");
    let mut altered = candidate();
    altered.push(b' ');
    assert!(matches!(
        l::load_pinned_pft(&altered, &features("first"), &e),
        Err(l::NativePftErrorV1::Pin)
    ));
    let mut v: Value = serde_json::from_slice(&features("first")).unwrap();
    v["features"] = serde_json::json!([[11, 13, 99], [-17, 19, 99]]);
    let bytes = serde_json::to_vec(&v).unwrap();
    let mut e2 = e.clone();
    e2.input.feature_packet_sha256 = hash(&bytes);
    assert!(matches!(
        l::load_pinned_pft(&candidate(), &bytes, &e2),
        Err(l::NativePftErrorV1::Shape)
    ));
    let mut duplicate = candidate();
    assert_eq!(duplicate.pop(), Some(b'}'));
    duplicate.extend_from_slice(b",\"schema\":\"pft-online-candidate-v1\"}");
    let mut e3 = e.clone();
    e3.model.candidate_sha256 = hash(&duplicate);
    e3.input.candidate_sha256 = hash(&duplicate);
    assert!(matches!(
        l::load_pinned_pft(&duplicate, &features("first"), &e3),
        Err(l::NativePftErrorV1::DuplicateKey)
    ));
    let loaded = l::load_pinned_pft(&candidate(), &features("first"), &e).unwrap();
    assert!(matches!(
        loaded.predict_checked(|| false),
        Err(c::PftErrorV1::ResourceBoundary)
    ));
}
#[test]
fn actual_owner_readout_cold_reopen_and_selection_metadata() {
    let mut f = setup("readout");
    let before = f.owner.snapshot().unwrap();
    let ex = exec();
    assert!(matches!(
        r::predict_selected_pft(
            use_selected_owner(&mut f, &before, &ex),
            b"{",
            b"{",
            &expectation("first"),
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::Owner(_))
    ));
    let selected = select(&mut f);
    let actual = r::predict_selected_pft(
        use_selected_owner(&mut f, &selected, &ex),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true,
    )
    .unwrap();
    assert_eq!(actual.version_commitment(), f.version.commitment());
    assert_eq!(actual.selection_revision(), 1);
    assert_eq!(actual.model_generation(), 2);
    assert_eq!(actual.model_descriptor(), &expectation("first").model);
    assert_eq!(actual.input_descriptor(), &expectation("first").input);
    check(actual.prediction(), "first");
    assert_eq!(f.owner.snapshot().unwrap(), selected);
    drop(f.owner);
    f.owner = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
    let cold = r::predict_selected_pft(
        use_selected_owner(&mut f, &selected, &ex),
        &candidate(),
        &features("second"),
        &expectation("second"),
        || true,
    )
    .unwrap();
    check(cold.prediction(), "second");
    assert_eq!(f.owner.snapshot().unwrap(), selected);
}
#[test]
fn actual_owner_live_fence_refusals_and_resident_cache_clear() {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let mut resident = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    for tag in ["first", "second"] {
        let p = resident
            .predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features(tag),
                &expectation(tag),
                || true,
            )
            .unwrap();
        check(p.prediction(), tag);
        assert_eq!(resident.retained_weight_bytes(), 32);
    }
    assert!(matches!(
        resident.predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || false
        ),
        Err(r::PftSelectedReadoutErrorV1::Numeric(
            c::PftErrorV1::ResourceBoundary
        ))
    ));
    assert_eq!(resident.retained_weight_bytes(), 0);
    let mut changed = ex.clone();
    changed.network = [191; 32];
    assert!(matches!(
        resident.predict_selected(
            use_selected_owner(&mut f, &selected, &changed),
            b"{",
            b"{",
            &expectation("first"),
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::Owner(_))
    ));
    assert_eq!(resident.retained_weight_bytes(), 0);
    let mut bad = expectation("first");
    bad.model.contract_sha256 = [199; 32];
    assert!(matches!(
        resident.predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &bad,
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::ModelIdentity)
    ));
    assert_eq!(resident.retained_weight_bytes(), 0);
    let mut small = r::PftResidentSelectedReadoutV1::new(16).unwrap();
    assert!(matches!(
        small.predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::Numeric(
            c::PftErrorV1::Capacity
        ))
    ));
    assert_eq!(small.retained_weight_bytes(), 0);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
}
#[test]
fn actual_owner_successor_stale_fence_and_rebind() {
    let mut f = setup("readout");
    let before = select(&mut f);
    let ex = exec();
    let next = version("successor");
    f.owner
        .observe_candidate(
            &next,
            Some(f.version.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let after = f
        .owner
        .decide(
            [112; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            next.commitment(),
            [172; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [112; 32])
        .unwrap();
    assert!(matches!(
        r::predict_selected_pft(
            use_selected_owner(&mut f, &before, &ex),
            b"{",
            b"{",
            &expectation("first"),
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::Owner(_))
    ));
    let p = r::predict_selected_pft(
        use_selected_owner(&mut f, &after, &ex),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || true,
    )
    .unwrap();
    check(p.prediction(), "first");
    assert_eq!(p.version_commitment(), next.commitment());
    assert_eq!(p.selection_revision(), 2);
    assert_eq!(p.model_generation(), 3);
}
#[test]
fn actual_owner_inspection_is_distinct_from_readout() {
    let mut f = setup("inspection");
    let selected = select(&mut f);
    let ex = exec();
    let observed =
        i::inspect_selected_pft(use_owner(&mut f, &selected, &ex), &candidate()).unwrap();
    assert_eq!(observed.version_commitment(), f.version.commitment());
    assert_eq!(observed.model_descriptor(), &expectation("first").model);
    assert!(matches!(
        r::predict_selected_pft(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true
        ),
        Err(r::PftSelectedReadoutErrorV1::Profile)
    ));
    let mut changed = candidate();
    changed[0] ^= 1;
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &selected, &ex), &changed),
        Err(i::PftSelectedInspectionErrorV1::Binding(
            i::PftSelectedBindingErrorV1::Candidate(l::NativePftErrorV1::Pin)
        ))
    ));
    assert_eq!(f.owner.snapshot().unwrap(), selected);
}

#[test]
fn actual_writer_fence_spans_arithmetic_and_stale_owner_refuses_before_guard() {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let next = version("successor");
    f.owner
        .observe_candidate(
            &next,
            Some(f.version.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let mut other = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
    let ex = exec();
    let mut checks = 0;
    let output = r::predict_selected_pft(
        use_selected_owner(&mut f, &selected, &ex),
        &candidate(),
        &features("first"),
        &expectation("first"),
        || {
            checks += 1;
            assert!(other
                .decide(
                    [112; 32],
                    &selected,
                    CellAdoptionActionV1::Adopt,
                    next.commitment(),
                    [172; 64]
                )
                .is_err());
            true
        },
    )
    .unwrap();
    assert!(checks >= 6);
    check(output.prediction(), "first");
    assert_eq!(output.version_commitment(), f.version.commitment());
    let after = other
        .decide(
            [112; 32],
            &selected,
            CellAdoptionActionV1::Adopt,
            next.commitment(),
            [172; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [112; 32])
        .unwrap();
    assert!(matches!(
        r::predict_selected_pft(
            use_selected_owner(&mut f, &selected, &ex),
            b"{",
            b"{",
            &expectation("first"),
            || panic!("stale selection ran caller guard")
        ),
        Err(r::PftSelectedReadoutErrorV1::Owner(_))
    ));
    assert_eq!(f.owner.snapshot().unwrap(), after);
}

#[test]
fn actual_mid_and_final_arithmetic_refusal_releases_writer_fence() {
    for refusal in [6, 10] {
        let mut f = setup("readout");
        let selected = select(&mut f);
        let next = version("successor");
        f.owner
            .observe_candidate(
                &next,
                Some(f.version.commitment()),
                CellCandidateEvidenceV1::default(),
            )
            .unwrap();
        let ex = exec();
        let mut checks = 0;
        assert!(matches!(
            r::predict_selected_pft(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || {
                    checks += 1;
                    checks < refusal
                }
            ),
            Err(r::PftSelectedReadoutErrorV1::Numeric(
                c::PftErrorV1::ResourceBoundary
            ))
        ));
        assert_eq!(checks, refusal);
        assert_eq!(f.owner.snapshot().unwrap(), selected);
        let mut other = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
        assert!(other
            .decide(
                [112; 32],
                &selected,
                CellAdoptionActionV1::Adopt,
                next.commitment(),
                [172; 64]
            )
            .is_ok());
    }
}

#[test]
fn actual_resident_cache_refuses_every_guard_and_descriptor_mutation() {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let mut cache = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    for refusal in 1..=11 {
        cache
            .predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || true,
            )
            .unwrap();
        let mut checks = 0;
        assert!(matches!(
            cache.predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || {
                    checks += 1;
                    checks < refusal
                }
            ),
            Err(r::PftSelectedReadoutErrorV1::Numeric(
                c::PftErrorV1::ResourceBoundary
            ))
        ));
        assert_eq!(checks, refusal);
        assert_eq!(cache.retained_weight_bytes(), 0);
        assert_eq!(f.owner.snapshot().unwrap(), selected);
    }
    for index in 0..32 {
        cache
            .predict_selected(
                use_selected_owner(&mut f, &selected, &ex),
                &candidate(),
                &features("first"),
                &expectation("first"),
                || true,
            )
            .unwrap();
        let mut pins = expectation("first");
        match index {
            0 => pins.model.candidate_sha256 = [91; 32],
            1 => pins.model.contract_sha256 = [91; 32],
            2 => pins.model.head = [91; 32],
            3 => pins.model.weight_sha256 = [91; 32],
            4 => pins.model.feature_program_sha256 = [91; 32],
            5 => pins.model.normalization_sha256 = [91; 32],
            6 => pins.model.time_semantics_sha256 = [91; 32],
            7 => pins.input.candidate_sha256 = [91; 32],
            8 => pins.input.weight_sha256 = [91; 32],
            9 => pins.input.contract_sha256 = [91; 32],
            10 => pins.input.feature_program_sha256 = [91; 32],
            11 => pins.input.normalization_sha256 = [91; 32],
            12 => pins.input.time_semantics_sha256 = [91; 32],
            13 => pins.input.request_id = [91; 32],
            14 => pins.input.source_sha256 = [91; 32],
            15 => pins.input.row_ids_sha256 = [91; 32],
            16 => pins.input.feature_packet_sha256 = [91; 32],
            17 => pins.parent_model_sha256 = [91; 32],
            18 => pins.objective_sha256 = [91; 32],
            19 => pins.feature_binary_sha256 = [91; 32],
            20 => pins.model.schema.push('x'),
            21 => pins.model.family.push('x'),
            22 => pins.model.numeric_profile.push('x'),
            23 => pins.model.dimension += 1,
            24 => pins.model.outputs += 1,
            25 => pins.input.schema.push('x'),
            26 => pins.input.rows += 1,
            27 => pins.input.dimension += 1,
            28 => pins.profile.push('x'),
            29 => pins.feature_binary_sha256 = [0; 32],
            30 => pins.objective_sha256 = [0; 32],
            _ => pins.parent_model_sha256 = [0; 32],
        }
        assert!(
            cache
                .predict_selected(
                    use_selected_owner(&mut f, &selected, &ex),
                    &candidate(),
                    &features("first"),
                    &pins,
                    || true
                )
                .is_err(),
            "descriptor mutation {index}"
        );
        assert_eq!(
            cache.retained_weight_bytes(),
            0,
            "descriptor mutation {index}"
        );
        assert_eq!(f.owner.snapshot().unwrap(), selected);
    }
}

#[test]
fn actual_resident_concurrent_switch_distinct_payload_and_rollback() {
    use trnm_data_availability::cell::{
        CellCacheConfigV4, CellClosureFileV1, CellModelReleaseRootV1, CellReleaseClosureV1,
        CellStoreV1,
    };
    let mut f = setup("readout");
    let selected = select(&mut f);
    let ex = exec();
    let original = f.version.clone();
    let mut resident = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    let initial = resident
        .predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true,
        )
        .unwrap();
    check(initial.prediction(), "first");
    let original_bytes = initial.prediction().to_le_bytes();
    let mut document: Value = serde_json::from_slice(&candidate()).unwrap();
    document["weight"][0][0] = serde_json::json!(4);
    let weights: Vec<_> = [4.0_f64, -3.0, 5.0, 7.0]
        .into_iter()
        .flat_map(f64::to_le_bytes)
        .collect();
    let weight_pin = hash(&weights);
    document["weight_sha256"] = hex::encode(weight_pin).into();
    let changed = serde_json::to_vec(&document).unwrap();
    let changed_pin = hash(&changed);
    let path = f._temp.path().join("distinct-candidate.json");
    std::fs::write(&path, &changed).unwrap();
    let store = CellStoreV1::open(
        &f._temp.path().join("distinct-content.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 4 * 1024 * 1024,
            max_logical_bytes: 1024 * 1024,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let mut context = original.model().closure().release().context().clone();
    context.parent = original.model().id();
    let manifest = store.pack_file(&path, context.clone(), 16_384).unwrap();
    let closure = CellReleaseClosureV1::new(
        context,
        original.model().closure().selected_generation() + 1,
        original.model().closure().loader_profile(),
        original.model().closure().roots().to_vec(),
        vec![CellClosureFileV1 {
            path: original.model().closure().files()[0].path.clone(),
            role: original.model().closure().files()[0].role,
            manifest: manifest.id(),
            payload_sha256: changed_pin,
            payload_bytes: changed.len() as u64,
            dependencies: original.model().closure().files()[0].dependencies.clone(),
        }],
    )
    .unwrap();
    let model = CellModelReleaseRootV1::new(closure, vec![original.model().id()]).unwrap();
    let mut manifests: Vec<_> = original
        .manifests()
        .iter()
        .filter(|m| original.environment().release().cells().contains(&m.id()))
        .cloned()
        .collect();
    manifests.push(manifest);
    manifests.sort_by_key(|m| m.id());
    let successor =
        CellVersionManifestV1::new(model, original.environment().clone(), manifests).unwrap();
    let mut pins = expectation("first");
    pins.model.candidate_sha256 = changed_pin;
    pins.model.weight_sha256 = weight_pin;
    pins.input.candidate_sha256 = changed_pin;
    pins.input.weight_sha256 = weight_pin;
    f.owner
        .observe_candidate(
            &successor,
            Some(original.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let mut other = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
    let mut checks = 0;
    resident
        .predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || {
                checks += 1;
                assert!(other
                    .decide(
                        [112; 32],
                        &selected,
                        CellAdoptionActionV1::Adopt,
                        successor.commitment(),
                        [172; 64]
                    )
                    .is_err());
                true
            },
        )
        .unwrap();
    assert_eq!(checks, 11);
    let after = other
        .decide(
            [112; 32],
            &selected,
            CellAdoptionActionV1::Adopt,
            successor.commitment(),
            [172; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [112; 32])
        .unwrap();
    assert!(matches!(
        resident.predict_selected(
            use_selected_owner(&mut f, &selected, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || panic!("stale cache cannot run caller")
        ),
        Err(r::PftSelectedReadoutErrorV1::Owner(_))
    ));
    assert_eq!(resident.retained_weight_bytes(), 0);
    let next = resident
        .predict_selected(
            use_selected_owner(&mut f, &after, &ex),
            &changed,
            &features("first"),
            &pins,
            || true,
        )
        .unwrap();
    assert_eq!(next.prediction().values(), &[109.0, 58.0, 27.0, 184.0]);
    assert_eq!(next.selection_revision(), 2);
    assert_eq!(resident.retained_weight_bytes(), 32);
    let restored = f
        .owner
        .decide(
            [113; 32],
            &after,
            CellAdoptionActionV1::Rollback,
            original.commitment(),
            [173; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [113; 32])
        .unwrap();
    let result = resident
        .predict_selected(
            use_selected_owner(&mut f, &restored, &ex),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true,
        )
        .unwrap();
    assert_eq!(result.prediction().to_le_bytes(), original_bytes);
    assert_eq!(result.selection_revision(), 3);
    assert_eq!(resident.retained_weight_bytes(), 32);
}

#[test]
fn actual_inspection_owner_cold_reopen_preserves_metadata_and_selection() {
    let mut f = setup("inspection");
    let selected = select(&mut f);
    let execution = exec();
    let observed =
        i::inspect_selected_pft(use_owner(&mut f, &selected, &execution), &candidate()).unwrap();
    assert_eq!(observed.selection_revision(), selected.revision());
    assert_eq!(
        observed.model_generation(),
        f.version.model().closure().selected_generation()
    );
    assert_eq!(observed.model_descriptor(), &expectation("first").model);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
    drop(f.owner);
    f.owner = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
    let reopened =
        i::inspect_selected_pft(use_owner(&mut f, &selected, &execution), &candidate()).unwrap();
    assert_eq!(reopened, observed);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
}

/// Build a new, independently authored manifest under the same inspection anchor.
/// The real owner binds the selected payload; the caller cannot choose its pins.
fn current_inspection_successor(f: &F, payload: &[u8]) -> CellVersionManifestV1 {
    use trnm_data_availability::cell::{
        CellCacheConfigV4, CellClosureFileV1, CellModelReleaseRootV1, CellReleaseClosureV1,
        CellStoreV1,
    };
    let original = &f.version;
    let path = f._temp.path().join("fresh-inspection-successor.json");
    std::fs::write(&path, payload).unwrap();
    let store = CellStoreV1::open(
        &f._temp.path().join("fresh-inspection-content.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 4 * 1024 * 1024,
            max_logical_bytes: 1024 * 1024,
            max_chunk_rows: 64,
            max_manifest_rows: 16,
        },
    )
    .unwrap();
    let previous = original.model().closure();
    let mut context = previous.release().context().clone();
    context.parent = original.model().id();
    let manifest = store.pack_file(&path, context.clone(), 16_384).unwrap();
    let file = &previous.files()[0];
    let closure = CellReleaseClosureV1::new(
        context,
        previous.selected_generation() + 1,
        previous.loader_profile(),
        previous.roots().to_vec(),
        vec![CellClosureFileV1 {
            path: file.path.clone(),
            role: file.role,
            manifest: manifest.id(),
            payload_sha256: hash(payload),
            payload_bytes: payload.len() as u64,
            dependencies: file.dependencies.clone(),
        }],
    )
    .unwrap();
    let model = CellModelReleaseRootV1::new(closure, vec![original.model().id()]).unwrap();
    let mut manifests: Vec<_> = original
        .manifests()
        .iter()
        .filter(|m| original.environment().release().cells().contains(&m.id()))
        .cloned()
        .collect();
    manifests.push(manifest);
    manifests.sort_by_key(|m| m.id());
    CellVersionManifestV1::new(model, original.environment().clone(), manifests).unwrap()
}

#[test]
fn actual_inspection_owner_checks_empty_stale_and_changed_execution_before_parse() {
    use i::PftSelectedInspectionErrorV1 as Error;
    let mut f = setup("inspection");
    let execution = exec();
    let empty = f.owner.snapshot().unwrap();
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &empty, &execution), b"{"),
        Err(Error::Owner(_))
    ));
    assert_eq!(f.owner.snapshot().unwrap(), empty);
    let before = select(&mut f);
    let mut changed = execution.clone();
    changed.root_authority[0] ^= 1;
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &before, &changed), b"{"),
        Err(Error::Owner(_))
    ));
    assert_eq!(f.owner.snapshot().unwrap(), before);
    let next = current_inspection_successor(&f, &candidate());
    f.owner
        .observe_candidate(
            &next,
            Some(f.version.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let after = f
        .owner
        .decide(
            [112; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            next.commitment(),
            [172; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [112; 32])
        .unwrap();
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &before, &execution), b"{"),
        Err(Error::Owner(_))
    ));
    let updated =
        i::inspect_selected_pft(use_owner(&mut f, &after, &execution), &candidate()).unwrap();
    assert_eq!(updated.version_commitment(), next.commitment());
    assert_eq!(updated.selection_revision(), after.revision());
    assert_eq!(
        updated.model_generation(),
        next.model().closure().selected_generation()
    );
    assert_eq!(updated.model_descriptor(), &expectation("first").model);
    assert_eq!(f.owner.snapshot().unwrap(), after);
}

#[test]
fn actual_inspection_owner_refuses_payload_length_and_wrong_profile() {
    use i::{PftSelectedBindingErrorV1 as Binding, PftSelectedInspectionErrorV1 as Error};
    let mut f = setup("inspection");
    let selected = select(&mut f);
    let execution = exec();
    let mut appended = candidate();
    appended.push(b' ');
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &selected, &execution), &appended),
        Err(Error::Binding(Binding::Payload))
    ));
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &selected, &execution), &[]),
        Err(Error::Binding(Binding::Payload))
    ));
    let unchanged =
        i::inspect_selected_pft(use_owner(&mut f, &selected, &execution), &candidate()).unwrap();
    assert_eq!(unchanged.model_descriptor(), &expectation("first").model);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
    let mut other = setup("readout");
    let wrong = select(&mut other);
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut other, &wrong, &execution), &candidate()),
        Err(Error::Binding(Binding::Profile))
    ));
    assert_eq!(other.owner.snapshot().unwrap(), wrong);
}

#[test]
fn actual_inspection_owner_refuses_selected_repinned_non_numeric_weight() {
    use i::{PftSelectedBindingErrorV1 as Binding, PftSelectedInspectionErrorV1 as Error};
    let mut f = setup("inspection");
    let before = select(&mut f);
    let execution = exec();
    let mut malformed: Value = serde_json::from_slice(&candidate()).unwrap();
    malformed["weight"][0][0] = serde_json::json!("not-a-number");
    let bytes = serde_json::to_vec(&malformed).unwrap();
    let next = current_inspection_successor(&f, &bytes);
    assert_eq!(
        next.model().closure().files()[0].payload_sha256,
        hash(&bytes)
    );
    f.owner
        .observe_candidate(
            &next,
            Some(f.version.commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let after = f
        .owner
        .decide(
            [112; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            next.commitment(),
            [172; 64],
        )
        .unwrap()
        .after()
        .clone();
    f.floor
        .binding
        .reconcile_committed(&mut f.owner, [112; 32])
        .unwrap();
    assert!(matches!(
        i::inspect_selected_pft(use_owner(&mut f, &after, &execution), &bytes),
        Err(Error::Binding(Binding::Candidate(
            l::NativePftErrorV1::Numeric
        )))
    ));
    assert_eq!(f.owner.snapshot().unwrap(), after);
}

#[test]
fn actual_resident_cache_survives_owner_reopen_with_new_input_and_explicit_clear() {
    let mut f = setup("readout");
    let selected = select(&mut f);
    let execution = exec();
    let mut resident = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    let first = resident
        .predict_selected(
            use_selected_owner(&mut f, &selected, &execution),
            &candidate(),
            &features("first"),
            &expectation("first"),
            || true,
        )
        .unwrap();
    check(first.prediction(), "first");
    assert_eq!(resident.retained_weight_bytes(), 32);
    drop(f.owner);
    f.owner = CellAdoptionOwnerV1::open(&f.path, &f.policy, &selected).unwrap();
    let second = resident
        .predict_selected(
            use_selected_owner(&mut f, &selected, &execution),
            &candidate(),
            &features("second"),
            &expectation("second"),
            || true,
        )
        .unwrap();
    check(second.prediction(), "second");
    assert_ne!(first.input_descriptor(), second.input_descriptor());
    assert_eq!(second.input_descriptor(), &expectation("second").input);
    assert_eq!(first.model_descriptor(), second.model_descriptor());
    assert_eq!(second.version_commitment(), first.version_commitment());
    assert_eq!(second.selection_revision(), first.selection_revision());
    assert_eq!(second.model_generation(), first.model_generation());
    assert_eq!(resident.retained_weight_bytes(), 32);
    resident.clear();
    assert_eq!(resident.retained_weight_bytes(), 0);
    let reloaded = resident
        .predict_selected(
            use_selected_owner(&mut f, &selected, &execution),
            &candidate(),
            &features("second"),
            &expectation("second"),
            || true,
        )
        .unwrap();
    check(reloaded.prediction(), "second");
    assert_eq!(resident.retained_weight_bytes(), 32);
    assert_eq!(f.owner.snapshot().unwrap(), selected);
}

#[test]
fn actual_warm_and_nonresident_readout_refuse_corrupt_bytes_and_substitution() {
    use r::PftSelectedReadoutErrorV1 as Error;
    let mut f = setup("readout");
    let selected = select(&mut f);
    let execution = exec();
    let mut resident = r::PftResidentSelectedReadoutV1::new(32).unwrap();
    let good_model = candidate();
    let good_input = features("first");
    let good_pins = expectation("first");
    let mut corrupt_model = good_model.clone();
    corrupt_model[0] ^= 1;
    let mut corrupt_input = good_input.clone();
    corrupt_input[0] ^= 1;
    let mut repinned = good_pins.clone();
    repinned.input.feature_packet_sha256 = hash(b"{");
    let mut substituted = good_pins.clone();
    substituted.model.contract_sha256[0] ^= 1;
    let alternate_input = expectation("second");
    for (model, input, pins, expected_error) in [
        (
            &corrupt_model[..],
            &good_input[..],
            &good_pins,
            Some(l::NativePftErrorV1::Pin),
        ),
        (
            &good_model[..],
            &corrupt_input[..],
            &good_pins,
            Some(l::NativePftErrorV1::Pin),
        ),
        (
            &good_model[..],
            &b"{"[..],
            &repinned,
            Some(l::NativePftErrorV1::Json),
        ),
        (&good_model[..], &good_input[..], &substituted, None),
        (
            &good_model[..],
            &good_input[..],
            &alternate_input,
            Some(l::NativePftErrorV1::Pin),
        ),
    ] {
        let warm = resident
            .predict_selected(
                use_selected_owner(&mut f, &selected, &execution),
                &good_model,
                &good_input,
                &good_pins,
                || true,
            )
            .unwrap();
        check(warm.prediction(), "first");
        assert_eq!(resident.retained_weight_bytes(), 32);
        let cached = resident.predict_selected(
            use_selected_owner(&mut f, &selected, &execution),
            model,
            input,
            pins,
            || true,
        );
        assert_eq!(resident.retained_weight_bytes(), 0);
        let cold = r::predict_selected_pft(
            use_selected_owner(&mut f, &selected, &execution),
            model,
            input,
            pins,
            || true,
        );
        for result in [cached, cold] {
            match expected_error {
                Some(expected) => {
                    assert!(matches!(result, Err(Error::Loader(actual)) if actual == expected))
                }
                None => assert!(matches!(result, Err(Error::ModelIdentity))),
            }
        }
        assert_eq!(f.owner.snapshot().unwrap(), selected);
    }
}
