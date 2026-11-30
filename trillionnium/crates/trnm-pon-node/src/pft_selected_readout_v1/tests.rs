//! Actual SQLite owner, original typed loader and exact arithmetic on public data.
use super::*;
use serde_json::Value;
use std::path::PathBuf;
use trnm_data_availability::cell::{
    CellAdoptionActionV1, CellAdoptionOwnerV1, CellAdoptionPolicyV1, CellAdoptionSnapshotV1,
    CellCandidateEvidenceV1, CellExecutionBoundaryV1, CellModelUpdateBoundaryV1,
    CellVersionManifestV1,
};

const CANDIDATE: &[u8] = include_bytes!(
    "../../../../../evidence/pft-candidate-readback-20261128/SYNTHETIC_CANDIDATE.json"
);
const FEATURES: &[u8] =
    include_bytes!("../../../../../evidence/pft-native-loader-20261128/SYNTHETIC_FEATURES.json");
const EXPECTED: &[u8] =
    include_bytes!("../../../../../evidence/pft-native-loader-20261128/SYNTHETIC_EXPECTED.json");
const FIXTURE: &[u8] = include_bytes!(
    "../../../../../evidence/pft-selected-readout-20261128/SYNTHETIC_OWNER_FIXTURE.json"
);

fn version(name: &str) -> CellVersionManifestV1 {
    let document: Value = serde_json::from_slice(FIXTURE).unwrap();
    let item = &document[name];
    let wire = hex::decode(item["wire_hex"].as_str().unwrap()).unwrap();
    assert_eq!(hex::encode(Sha256::digest(&wire)), item["wire_sha256"]);
    let version = CellVersionManifestV1::decode(&wire).unwrap();
    assert_eq!(version.encode(), wire);
    assert_eq!(hex::encode(version.commitment()), item["commitment_sha512"]);
    version
}

fn expected() -> loader::PftNativeExpectationsV1 {
    let document: Value = serde_json::from_slice(EXPECTED).unwrap();
    let pin = |name: &str| -> [u8; 32] {
        hex::decode(document[name].as_str().unwrap())
            .unwrap()
            .try_into()
            .unwrap()
    };
    loader::PftNativeExpectationsV1 {
        profile: loader::PROFILE.into(),
        model: core::PftModelDescriptorV1 {
            schema: core::MODEL_SCHEMA.into(),
            family: core::FAMILY.into(),
            numeric_profile: core::PROFILE.into(),
            candidate_sha256: pin("candidate_sha256"),
            contract_sha256: pin("contract_sha256"),
            head: pin("head"),
            weight_sha256: pin("weight_sha256"),
            feature_program_sha256: pin("feature_program_sha256"),
            normalization_sha256: pin("normalization_sha256"),
            time_semantics_sha256: pin("time_semantics_sha256"),
            dimension: 2,
            outputs: 2,
        },
        input: core::PftInputDescriptorV1 {
            schema: core::INPUT_SCHEMA.into(),
            candidate_sha256: pin("candidate_sha256"),
            weight_sha256: pin("weight_sha256"),
            contract_sha256: pin("contract_sha256"),
            feature_program_sha256: pin("feature_program_sha256"),
            normalization_sha256: pin("normalization_sha256"),
            time_semantics_sha256: pin("time_semantics_sha256"),
            request_id: pin("request_id"),
            source_sha256: pin("source_sha256"),
            row_ids_sha256: pin("row_ids_sha256"),
            feature_packet_sha256: pin("feature_packet_sha256"),
            rows: 2,
            dimension: 2,
        },
        parent_model_sha256: pin("parent_model_sha256"),
        objective_sha256: pin("objective_sha256"),
        feature_binary_sha256: pin("feature_binary_sha256"),
    }
}

fn execution() -> CellExecutionBoundaryV1 {
    CellExecutionBoundaryV1 {
        network: [31; 32],
        consensus: [32; 32],
        fees: [33; 32],
        root_authority: [34; 32],
        node_software: [35; 32],
        protocol_configuration: [36; 32],
    }
}

struct Fixture {
    _directory: tempfile::TempDir,
    path: PathBuf,
    policy: CellAdoptionPolicyV1,
    owner: CellAdoptionOwnerV1,
    selected: CellAdoptionSnapshotV1,
}

fn setup(name: &str) -> Fixture {
    let directory = tempfile::tempdir().unwrap();
    let parent = directory.path().canonicalize().unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&parent, std::fs::Permissions::from_mode(0o700)).unwrap();
    }
    let path = parent.join("adoption.sqlite");
    let model = version(name);
    let boundary = CellModelUpdateBoundaryV1::new(
        &model,
        vec![CellFileRoleV1::Base],
        execution(),
        1_000_000,
        64,
    )
    .unwrap();
    let policy = CellAdoptionPolicyV1::new([1; 32], [2; 32], [3; 32], boundary).unwrap();
    let mut owner = CellAdoptionOwnerV1::create(&path, &policy).unwrap();
    owner
        .observe_candidate(&model, None, CellCandidateEvidenceV1::default())
        .unwrap();
    let before = owner.snapshot().unwrap();
    let selected = owner
        .decide(
            [1; 32],
            &before,
            CellAdoptionActionV1::Adopt,
            model.commitment(),
            [71; 64],
        )
        .unwrap()
        .after()
        .clone();
    Fixture {
        _directory: directory,
        path,
        policy,
        owner,
        selected,
    }
}

#[test]
fn selected_readout_uses_exact_candidate_and_input_after_cold_reopen() {
    let mut fixture = setup("selected");
    for _ in 0..2 {
        let output = predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution(),
            },
            CANDIDATE,
            FEATURES,
            &expected(),
            || true,
        )
        .unwrap();
        assert_eq!(
            output.version_commitment(),
            version("selected").commitment()
        );
        assert_eq!(
            (output.selection_revision(), output.model_generation()),
            (1, 2)
        );
        assert_eq!(output.model_descriptor(), &expected().model);
        assert_eq!(output.input_descriptor(), &expected().input);
        assert_eq!(output.prediction().shape(), [2, 2]);
        assert_eq!(
            hex::encode(output.prediction().to_le_bytes()),
            "000000000000004000000000000014c000000000000010c00000000000002440"
        );
        assert_eq!(fixture.owner.snapshot().unwrap(), fixture.selected);
        drop(fixture.owner);
        fixture.owner =
            CellAdoptionOwnerV1::open(&fixture.path, &fixture.policy, &fixture.selected).unwrap();
    }
}

#[test]
fn inspection_only_profile_and_substituted_model_or_input_refuse() {
    let mut old = setup("inspection_only");
    assert!(matches!(
        predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut old.owner,
                snapshot: &old.selected,
                execution: &execution()
            },
            CANDIDATE,
            FEATURES,
            &expected(),
            || true
        ),
        Err(PftSelectedReadoutErrorV1::Profile)
    ));
    let mut fixture = setup("selected");
    let mut changed_candidate = CANDIDATE.to_vec();
    changed_candidate[0] ^= 1;
    assert!(matches!(
        predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution(),
            },
            &changed_candidate,
            FEATURES,
            &expected(),
            || true,
        ),
        Err(PftSelectedReadoutErrorV1::Loader(
            loader::NativePftErrorV1::Pin
        ))
    ));
    let mut changed = expected();
    changed.model.weight_sha256 = [91; 32];
    assert!(matches!(
        predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution()
            },
            CANDIDATE,
            FEATURES,
            &changed,
            || true
        ),
        Err(PftSelectedReadoutErrorV1::ModelIdentity)
    ));
    let mut changed = expected();
    changed.input.request_id = [91; 32];
    assert!(matches!(
        predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution()
            },
            CANDIDATE,
            FEATURES,
            &changed,
            || true
        ),
        Err(PftSelectedReadoutErrorV1::Loader(_))
    ));
    assert!(matches!(
        predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution()
            },
            CANDIDATE,
            b"{}",
            &expected(),
            || true
        ),
        Err(PftSelectedReadoutErrorV1::Loader(_))
    ));
    assert_eq!(fixture.owner.snapshot().unwrap(), fixture.selected);
}

#[test]
fn original_writer_fence_spans_arithmetic_and_stale_selection_never_runs_guard() {
    let mut fixture = setup("selected");
    let successor = version("successor");
    fixture
        .owner
        .observe_candidate(
            &successor,
            Some(version("selected").commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let mut other =
        CellAdoptionOwnerV1::open(&fixture.path, &fixture.policy, &fixture.selected).unwrap();
    let mut checks = 0;
    let output = predict_selected_pft(
        CellAdoptionUseV1 {
            owner: &mut fixture.owner,
            snapshot: &fixture.selected,
            execution: &execution(),
        },
        CANDIDATE,
        FEATURES,
        &expected(),
        || {
            checks += 1;
            assert!(other
                .decide(
                    [2; 32],
                    &fixture.selected,
                    CellAdoptionActionV1::Adopt,
                    successor.commitment(),
                    [72; 64]
                )
                .is_err());
            true
        },
    )
    .unwrap();
    assert!(checks >= 6);
    assert_eq!(
        output.version_commitment(),
        version("selected").commitment()
    );
    let after = other
        .decide(
            [2; 32],
            &fixture.selected,
            CellAdoptionActionV1::Adopt,
            successor.commitment(),
            [72; 64],
        )
        .unwrap()
        .after()
        .clone();
    let result = predict_selected_pft(
        CellAdoptionUseV1 {
            owner: &mut fixture.owner,
            snapshot: &fixture.selected,
            execution: &execution(),
        },
        b"{",
        b"{",
        &expected(),
        || panic!("stale owner must refuse before parsing or caller check"),
    );
    assert!(matches!(result, Err(PftSelectedReadoutErrorV1::Owner(_))));
    assert_eq!(fixture.owner.snapshot().unwrap(), after);
}

#[test]
fn caller_refusal_during_and_after_arithmetic_releases_fence_without_prediction() {
    // This 2x2 fixture checks twice in the wrapper, then core entry, first row,
    // each column, second row, each column, and finally after all arithmetic.
    // Check 6 refuses after one completed output; check 10 refuses at the end.
    for refusal_at in [6, 10] {
        let mut fixture = setup("selected");
        let successor = version("successor");
        fixture
            .owner
            .observe_candidate(
                &successor,
                Some(version("selected").commitment()),
                CellCandidateEvidenceV1::default(),
            )
            .unwrap();
        let mut checks = 0;
        let result = predict_selected_pft(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution(),
            },
            CANDIDATE,
            FEATURES,
            &expected(),
            || {
                checks += 1;
                checks < refusal_at
            },
        );
        assert!(matches!(
            result,
            Err(PftSelectedReadoutErrorV1::Numeric(
                core::PftErrorV1::ResourceBoundary
            ))
        ));
        assert_eq!(checks, refusal_at);
        assert_eq!(fixture.owner.snapshot().unwrap(), fixture.selected);
        let mut other =
            CellAdoptionOwnerV1::open(&fixture.path, &fixture.policy, &fixture.selected).unwrap();
        assert!(other
            .decide(
                [2; 32],
                &fixture.selected,
                CellAdoptionActionV1::Adopt,
                successor.commitment(),
                [72; 64]
            )
            .is_ok());
    }
}

fn resident_call(
    cache: &mut PftResidentSelectedReadoutV1,
    fixture: &mut Fixture,
    candidate: &[u8],
    features: &[u8],
    pins: &loader::PftNativeExpectationsV1,
) -> Result<PftSelectedReadoutV1, PftSelectedReadoutErrorV1> {
    cache.predict_selected(
        CellAdoptionUseV1 {
            owner: &mut fixture.owner,
            snapshot: &fixture.selected,
            execution: &execution(),
        },
        candidate,
        features,
        pins,
        || true,
    )
}

#[test]
fn resident_reuses_only_model_and_reparses_each_new_request_after_owner_reopen() {
    let mut fixture = setup("selected");
    let mut cache = PftResidentSelectedReadoutV1::new(32).unwrap();
    let first = resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
    assert_eq!(cache.retained_weight_bytes(), 32);
    assert_eq!(first.prediction().values(), &[2.0, -5.0, -4.0, 10.0]);
    drop(fixture.owner);
    fixture.owner =
        CellAdoptionOwnerV1::open(&fixture.path, &fixture.policy, &fixture.selected).unwrap();
    let mut packet: Value = serde_json::from_slice(FEATURES).unwrap();
    packet["features"] = serde_json::json!([[3.0, 4.0], [-3.0, -4.0]]);
    packet["request_id"] = hex::encode([92; 32]).into();
    let features = serde_json::to_vec(&packet).unwrap();
    let mut pins = expected();
    pins.input.request_id = [92; 32];
    pins.input.feature_packet_sha256 = Sha256::digest(&features).into();
    let raw: Vec<_> = [3.0_f64, 4.0, -3.0, -4.0]
        .into_iter()
        .flat_map(f64::to_le_bytes)
        .collect();
    pins.feature_binary_sha256 = Sha256::digest(raw).into();
    let output = resident_call(&mut cache, &mut fixture, CANDIDATE, &features, &pins).unwrap();
    assert_eq!(output.input_descriptor(), &pins.input);
    assert_eq!(output.prediction().values(), &[3.0, -7.5, -3.0, 7.5]);
    assert_eq!(cache.retained_weight_bytes(), 32);
    assert_eq!(fixture.owner.snapshot().unwrap(), fixture.selected);
    cache.clear();
    assert_eq!(cache.retained_weight_bytes(), 0);
}

#[test]
fn resident_rejects_changed_model_and_input_pins_even_after_a_successful_hit() {
    let mut fixture = setup("selected");
    let mut cache = PftResidentSelectedReadoutV1::new(32).unwrap();
    for index in 0..32 {
        resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
        let mut pins = expected();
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
            resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &pins).is_err(),
            "field {index}"
        );
        assert_eq!(cache.retained_weight_bytes(), 0, "field {index}");
    }
    for corrupt_candidate in [false, true] {
        resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
        let mut candidate = CANDIDATE.to_vec();
        let mut features = FEATURES.to_vec();
        if corrupt_candidate {
            candidate[0] ^= 1;
        } else {
            features[0] ^= 1;
        }
        assert!(
            resident_call(&mut cache, &mut fixture, &candidate, &features, &expected()).is_err()
        );
        assert_eq!(cache.retained_weight_bytes(), 0);
    }
}

#[test]
fn resident_has_one_bounded_weight_slot_and_preserves_every_live_refusal() {
    for bound in [0, 7, MAX_RESIDENT_PFT_WEIGHT_BYTES + 1, usize::MAX] {
        assert!(matches!(
            PftResidentSelectedReadoutV1::new(bound),
            Err(PftSelectedReadoutErrorV1::Numeric(
                core::PftErrorV1::Capacity
            ))
        ));
    }
    let mut fixture = setup("selected");
    let mut too_small = PftResidentSelectedReadoutV1::new(31).unwrap();
    assert!(matches!(
        resident_call(
            &mut too_small,
            &mut fixture,
            CANDIDATE,
            FEATURES,
            &expected()
        ),
        Err(PftSelectedReadoutErrorV1::Numeric(
            core::PftErrorV1::Capacity
        ))
    ));
    assert_eq!(too_small.retained_weight_bytes(), 0);
    let mut cache = PftResidentSelectedReadoutV1::new(32).unwrap();
    for refusal_at in 1..=10 {
        resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
        let mut checks = 0;
        let result = cache.predict_selected(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution(),
            },
            CANDIDATE,
            FEATURES,
            &expected(),
            || {
                checks += 1;
                checks < refusal_at
            },
        );
        assert!(matches!(
            result,
            Err(PftSelectedReadoutErrorV1::Numeric(
                core::PftErrorV1::ResourceBoundary
            ))
        ));
        assert_eq!(checks, refusal_at);
        assert_eq!(cache.retained_weight_bytes(), 0);
        assert_eq!(fixture.owner.snapshot().unwrap(), fixture.selected);
    }
    resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
    let mut changed_execution = execution();
    changed_execution.node_software = [99; 32];
    let result = cache.predict_selected(
        CellAdoptionUseV1 {
            owner: &mut fixture.owner,
            snapshot: &fixture.selected,
            execution: &changed_execution,
        },
        CANDIDATE,
        FEATURES,
        &expected(),
        || panic!("execution mismatch must refuse before caller check"),
    );
    assert!(matches!(result, Err(PftSelectedReadoutErrorV1::Owner(_))));
    assert_eq!(cache.retained_weight_bytes(), 0);
}

fn different_payload_successor(
    fixture: &Fixture,
) -> (
    CellVersionManifestV1,
    Vec<u8>,
    loader::PftNativeExpectationsV1,
) {
    use trnm_data_availability::cell::{
        CellCacheConfigV4, CellClosureFileV1, CellModelReleaseRootV1, CellReleaseClosureV1,
        CellStoreV1,
    };
    let original = version("selected");
    let mut document: Value = serde_json::from_slice(CANDIDATE).unwrap();
    document["weight"][0][0] = serde_json::json!(2.0);
    let weights: Vec<_> = [2.0_f64, -2.5, 0.0, -0.0]
        .into_iter()
        .flat_map(f64::to_le_bytes)
        .collect();
    let weight_pin: [u8; 32] = Sha256::digest(weights).into();
    document["weight_sha256"] = hex::encode(weight_pin).into();
    let candidate = serde_json::to_vec(&document).unwrap();
    let candidate_pin: [u8; 32] = Sha256::digest(&candidate).into();
    let path = fixture._directory.path().join("different-candidate.json");
    std::fs::write(&path, &candidate).unwrap();
    let store = CellStoreV1::open(
        &fixture._directory.path().join("content.sqlite"),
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
        3,
        loader_profile_digest(),
        vec![0],
        vec![CellClosureFileV1 {
            path: CANDIDATE_PATH.into(),
            role: CellFileRoleV1::Base,
            manifest: manifest.id(),
            payload_sha256: candidate_pin,
            payload_bytes: candidate.len() as u64,
            dependencies: vec![],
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
    let mut pins = expected();
    pins.model.candidate_sha256 = candidate_pin;
    pins.model.weight_sha256 = weight_pin;
    pins.input.candidate_sha256 = candidate_pin;
    pins.input.weight_sha256 = weight_pin;
    (successor, candidate, pins)
}

#[test]
fn resident_checks_real_concurrent_selection_switch_and_rollback_every_time() {
    let mut fixture = setup("selected");
    let mut cache = PftResidentSelectedReadoutV1::new(32).unwrap();
    let first = resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
    let original_bytes = first.prediction().to_le_bytes();
    let (successor, candidate, pins) = different_payload_successor(&fixture);
    fixture
        .owner
        .observe_candidate(
            &successor,
            Some(version("selected").commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    let mut other =
        CellAdoptionOwnerV1::open(&fixture.path, &fixture.policy, &fixture.selected).unwrap();
    let mut checks = 0;
    cache
        .predict_selected(
            CellAdoptionUseV1 {
                owner: &mut fixture.owner,
                snapshot: &fixture.selected,
                execution: &execution(),
            },
            CANDIDATE,
            FEATURES,
            &expected(),
            || {
                checks += 1;
                assert!(other
                    .decide(
                        [2; 32],
                        &fixture.selected,
                        CellAdoptionActionV1::Adopt,
                        successor.commitment(),
                        [72; 64]
                    )
                    .is_err());
                true
            },
        )
        .unwrap();
    assert_eq!(checks, 10);
    let after = other
        .decide(
            [2; 32],
            &fixture.selected,
            CellAdoptionActionV1::Adopt,
            successor.commitment(),
            [72; 64],
        )
        .unwrap()
        .after()
        .clone();
    let result = cache.predict_selected(
        CellAdoptionUseV1 {
            owner: &mut fixture.owner,
            snapshot: &fixture.selected,
            execution: &execution(),
        },
        CANDIDATE,
        FEATURES,
        &expected(),
        || panic!("stale snapshot cannot use a warm model"),
    );
    assert!(matches!(result, Err(PftSelectedReadoutErrorV1::Owner(_))));
    assert_eq!(cache.retained_weight_bytes(), 0);
    fixture.selected = after;
    let output = resident_call(&mut cache, &mut fixture, &candidate, FEATURES, &pins).unwrap();
    assert_eq!(output.prediction().values(), &[4.0, -5.0, -8.0, 10.0]);
    assert_eq!(output.selection_revision(), 2);
    assert_eq!(cache.retained_weight_bytes(), 32);
    fixture.selected = fixture
        .owner
        .decide(
            [3; 32],
            &fixture.selected,
            CellAdoptionActionV1::Rollback,
            version("selected").commitment(),
            [73; 64],
        )
        .unwrap()
        .after()
        .clone();
    let restored =
        resident_call(&mut cache, &mut fixture, CANDIDATE, FEATURES, &expected()).unwrap();
    assert_eq!(restored.prediction().to_le_bytes(), original_bytes);
    assert_eq!(restored.selection_revision(), 3);
    assert_eq!(cache.retained_weight_bytes(), 32);
}
