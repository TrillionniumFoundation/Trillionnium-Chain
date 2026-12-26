use ed25519_dalek::{Signer, SigningKey};
use serde::{Deserialize, Serialize};
use trnm_research_protocol::*;

const NAKAMA_SEED: [u8; 32] = [0x11; 32];
const HEPTA_SEED: [u8; 32] = [0x22; 32];

fn digest(byte: u8) -> Digest32 {
    [byte; 32]
}

fn hepta_admission() -> HeptaArtifactAdmissionV1 {
    HeptaArtifactAdmissionV1 {
        operation_id: key("hepta.operation", "publish-001"),
        artifact_digest: digest(0x80),
        owner_admission_digest: digest(0x81),
        family_digest: digest(0x82),
        source_digest_profile_digest: digest(0x83),
        parent_artifact_digest: None,
        generation: 1,
        withdrawal_scope_digest: digest(0x84),
        withdrawal_head_digest: digest(0x85),
        registry_head_digest: digest(0x86),
        evaluation_plan_digest: digest(0x87),
        task_scope_digest: digest(0x88),
        export_permission_digest: digest(0x89),
        payload_digest: digest(0x8a),
        payload_len: 4096,
        created_at_unix_s: 1_753_451_000,
        expires_at_unix_s: 1_753_451_600,
    }
}

fn key(namespace: &str, id: &str) -> ExternalKey {
    ExternalKey::from_external_id(namespace, id).unwrap()
}

fn fixture_commands() -> Vec<ResearchCommandV1> {
    let match_payload = MatchEvidenceCommitmentV1 {
        commitment_id: key("nakama.commitment", "commitment-001"),
        match_id: key("nakama.match", "match-001"),
        challenge_id: key("hepta.challenge", "research-challenge-001"),
        event_root: digest(0x10),
        roster_root: digest(0x11),
        ruleset_hash: digest(0x12),
        dataset_hash: digest(0x13),
        archive_hash: digest(0x14),
        event_count: 42,
        completed_at_unix_s: 1_753_449_600,
    };
    let evaluation_payload = EvaluationCommitmentV1 {
        evaluation_id: key("hepta.evaluation", "evaluation-001"),
        match_evidence_ref: match_payload.object_ref(),
        submission_hash: digest(0x20),
        rubric_hash: digest(0x21),
        evaluation_hash: digest(0x22),
        reproduction_hash: Some(digest(0x23)),
        score_bps: 9_250,
        accepted: true,
        completed_at_unix_s: 1_753_449_700,
    };

    let researcher = key("hepta.contributor", "researcher-001");
    let reproducer = key("hepta.contributor", "reproducer-001");
    let mut contributors = vec![
        ContributorWorkV1 {
            contributor: researcher,
            role: ContributionRole::Researcher,
            accepted_work_units: 700,
            contribution_hash: digest(0x30),
        },
        ContributorWorkV1 {
            contributor: reproducer,
            role: ContributionRole::Reproducer,
            accepted_work_units: 300,
            contribution_hash: digest(0x31),
        },
    ];
    contributors.sort_by_key(|entry| entry.contributor);
    let workload_payload = IssueWorkloadReceiptV1 {
        receipt_id: key("hepta.workload", "workload-001"),
        evaluation_ref: evaluation_payload.object_ref(),
        contributors,
        total_accepted_work_units: 1_000,
        policy_hash: digest(0x32),
        issued_at_unix_s: 1_753_449_800,
    };

    let mut claimants = vec![
        ClaimShareV1 {
            contributor: researcher,
            share_bps: 7_000,
        },
        ClaimShareV1 {
            contributor: reproducer,
            share_bps: 3_000,
        },
    ];
    claimants.sort_by_key(|entry| entry.contributor);
    let claim_payload = CreateResearchClaimV1 {
        claim_id: key("hepta.claim", "claim-001"),
        workload_receipt_ref: workload_payload.object_ref(),
        evidence_refs: vec![match_payload.object_ref(), evaluation_payload.object_ref()],
        artifact_hash: digest(0x40),
        claim_scope_hash: digest(0x41),
        claimants: claimants.clone(),
        created_at_unix_s: 1_753_449_900,
    };
    let license_payload = DeclareLicenseV1 {
        declaration_id: key("hepta.license", "license-001"),
        claim_ref: claim_payload.object_ref(),
        licensor: researcher,
        scope: LicenseScope::AllClaimedMaterial,
        spdx_expression: "Apache-2.0".into(),
        additional_terms_hash: Some(digest(0x50)),
        effective_at_unix_s: 1_753_450_000,
    };
    let challenge_payload = ChallengeResearchClaimV1 {
        challenge_id: key("hepta.claim-challenge", "claim-challenge-001"),
        claim_ref: claim_payload.object_ref(),
        challenger: key("hepta.contributor", "challenger-001"),
        reason: ChallengeReason::ContributionAllocation,
        evidence_hash: digest(0x60),
        opened_at_unix_s: 1_753_450_100,
    };
    let resolution_payload = ResolveResearchClaimV1 {
        resolution_id: key("hepta.claim-resolution", "claim-resolution-001"),
        challenge_ref: challenge_payload.object_ref(),
        decision: ClaimResolutionDecision::AmendContributorShares,
        resolution_hash: digest(0x70),
        amended_claimants: claimants,
        decided_at_unix_s: 1_753_450_200,
    };

    vec![
        ResearchCommandV1::MatchEvidenceCommitment(match_payload),
        ResearchCommandV1::EvaluationCommitment(evaluation_payload),
        ResearchCommandV1::IssueWorkloadReceipt(workload_payload),
        ResearchCommandV1::CreateResearchClaim(claim_payload),
        ResearchCommandV1::DeclareLicense(license_payload),
        ResearchCommandV1::ChallengeResearchClaim(challenge_payload),
        ResearchCommandV1::ResolveResearchClaim(resolution_payload),
    ]
}

fn sign(
    index: usize,
    command: ResearchCommandV1,
) -> Result<SignedResearchCommandV1, SignedResearchCommandValidationError> {
    let (role, did, key_seed) = if matches!(command, ResearchCommandV1::MatchEvidenceCommitment(_))
    {
        (
            AuthorityRole::NakamaAuthority,
            "did:trnm:nakama-authority",
            NAKAMA_SEED,
        )
    } else {
        (
            AuthorityRole::HeptaAuthority,
            "did:trnm:hepta-authority",
            HEPTA_SEED,
        )
    };
    SignedResearchCommandV1::sign(
        "trnm-devnet-v1".into(),
        key("trnm.command", &format!("command-{index:03}")),
        did.into(),
        role,
        index as u64 + 1,
        command,
        &SigningKey::from_bytes(&key_seed),
    )
}

fn test_authorities() -> AuthoritySetV1 {
    AuthoritySetV1::new(
        vec![AuthorityIdentityV1::new(
            "did:trnm:nakama-authority".into(),
            SigningKey::from_bytes(&NAKAMA_SEED)
                .verifying_key()
                .to_bytes(),
        )
        .unwrap()],
        vec![AuthorityIdentityV1::new(
            "did:trnm:hepta-authority".into(),
            SigningKey::from_bytes(&HEPTA_SEED)
                .verifying_key()
                .to_bytes(),
        )
        .unwrap()],
    )
    .unwrap()
}

fn test_state() -> ResearchProtocolState {
    ResearchProtocolState::with_chain_id("trnm-devnet-v1", test_authorities()).unwrap()
}

#[test]
fn every_typed_command_strictly_round_trips() {
    for command in fixture_commands() {
        command.validate().unwrap();
        let encoded = command.canonical_bytes();
        let decoded = ResearchCommandV1::from_canonical_bytes(&encoded).unwrap();
        assert_eq!(decoded, command);
        assert_eq!(decoded.canonical_bytes(), encoded);
    }
}

#[test]
fn every_signed_envelope_strictly_round_trips() {
    for (index, command) in fixture_commands().into_iter().enumerate() {
        let signed = sign(index, command).unwrap();
        let encoded = signed.canonical_bytes();
        let decoded = SignedResearchCommandV1::from_canonical_bytes(&encoded).unwrap();
        assert_eq!(decoded, signed);

        let mut trailing = encoded;
        trailing.push(0);
        assert!(matches!(
            SignedResearchCommandV1::from_canonical_bytes(&trailing),
            Err(SignedResearchCommandValidationError::CanonicalDecode(
                CanonicalDecodeError::TrailingBytes
            ))
        ));
    }
}

#[test]
fn hepta_admission_requires_owner_facts_and_authority() {
    let signing_key = SigningKey::from_bytes(&HEPTA_SEED);
    let signed = SignedHeptaAdmissionV1::sign(
        "trnm-devnet-v1".into(),
        "did:trnm:hepta-authority".into(),
        hepta_admission(),
        &signing_key,
    )
    .unwrap();
    signed.verify_with_authorities(&test_authorities()).unwrap();
    signed
        .verify_with_authorities_at(&test_authorities(), 1_753_451_300)
        .unwrap();

    let bytes = signed.canonical_bytes();
    let decoded = SignedHeptaAdmissionV1::from_canonical_bytes(&bytes).unwrap();
    assert_eq!(decoded, signed);

    let mut changed = signed.clone();
    changed.admission.withdrawal_head_digest = digest(0x99);
    assert!(matches!(
        changed.verify_signature(),
        Err(HeptaHandoffError::InvalidSignature)
    ));

    let wrong_authority = AuthoritySetV1::default();
    wrong_authority
        .validate()
        .expect("empty authority set is a valid test fixture");
    assert!(matches!(
        signed.verify_with_authorities(&wrong_authority),
        Err(HeptaHandoffError::UnauthorizedAuthority)
    ));
}

#[test]
fn hepta_admission_rejects_missing_parent_and_unbounded_payload() {
    for parent_artifact_digest in [None, Some(digest(0x90))] {
        let mut zero = hepta_admission();
        zero.generation = 0;
        zero.parent_artifact_digest = parent_artifact_digest;
        assert!(matches!(
            zero.validate(),
            Err(HeptaHandoffError::InvalidAdmission("generation"))
        ));
    }
    let mut admission = hepta_admission();
    admission.generation = 2;
    assert!(matches!(
        admission.validate(),
        Err(HeptaHandoffError::InvalidAdmission(
            "missing_parent_artifact"
        ))
    ));

    let mut admission = hepta_admission();
    admission.payload_len = MAX_HANDOFF_PAYLOAD_BYTES + 1;
    assert!(matches!(
        admission.validate(),
        Err(HeptaHandoffError::InvalidAdmission("payload_len"))
    ));

    let admission = hepta_admission();
    assert!(matches!(
        admission.validate_at(admission.created_at_unix_s - 1),
        Err(HeptaHandoffError::AdmissionNotYetValid)
    ));
    assert!(matches!(
        admission.validate_at(admission.expires_at_unix_s + 1),
        Err(HeptaHandoffError::AdmissionExpired)
    ));
}

#[test]
fn hepta_handoff_rechecks_the_destination_and_fresh_owner_snapshot() {
    let admission = hepta_admission();
    let signed = SignedHeptaAdmissionV1::sign(
        "trnm-devnet-v1".into(),
        "did:trnm:hepta-authority".into(),
        admission.clone(),
        &SigningKey::from_bytes(&HEPTA_SEED),
    )
    .unwrap();
    let now = admission.created_at_unix_s + 1;
    signed
        .verify_for_context(&test_authorities(), "trnm-devnet-v1", &admission, now)
        .unwrap();
    // The same authorized signer may sign for another destination. Signature
    // validity is insufficient for this receiving chain.
    let foreign = SignedHeptaAdmissionV1::sign(
        "other-chain".into(),
        signed.signer_did.clone(),
        admission.clone(),
        &SigningKey::from_bytes(&HEPTA_SEED),
    )
    .unwrap();
    foreign.verify_signature().unwrap();
    assert!(matches!(
        foreign.verify_for_context(&test_authorities(), "trnm-devnet-v1", &admission, now),
        Err(HeptaHandoffError::ContextMismatch("chain_id"))
    ));

    let mut current = Vec::new();
    let mut withdrawal = admission.clone();
    withdrawal.withdrawal_head_digest = digest(0x91);
    current.push(withdrawal);
    let mut registry = admission.clone();
    registry.registry_head_digest = digest(0x92);
    current.push(registry);
    let mut generation = admission.clone();
    generation.generation = 2;
    generation.parent_artifact_digest = Some(admission.artifact_digest);
    current.push(generation);
    let mut operation = admission.clone();
    operation.operation_id = key("hepta.operation", "publish-002");
    current.push(operation);
    let mut owner_receipt = admission.clone();
    owner_receipt.owner_admission_digest = digest(0x93);
    current.push(owner_receipt);
    let mut task = admission.clone();
    task.task_scope_digest = digest(0x94);
    current.push(task);
    let mut export = admission.clone();
    export.export_permission_digest = digest(0x95);
    current.push(export);
    let mut source_profile = admission.clone();
    source_profile.source_digest_profile_digest = digest(0x96);
    current.push(source_profile);
    for expected in current {
        expected.validate_at(now).unwrap();
        assert!(matches!(
            signed.verify_for_context(&test_authorities(), "trnm-devnet-v1", &expected, now),
            Err(HeptaHandoffError::ContextMismatch("owner_admission"))
        ));
    }
    assert!(matches!(
        signed.verify_for_context(
            &test_authorities(),
            "trnm-devnet-v1",
            &admission,
            admission.expires_at_unix_s + 1
        ),
        Err(HeptaHandoffError::AdmissionExpired)
    ));
}

#[test]
fn hepta_handoff_limits_wire_before_decode_and_requires_its_signature_domain() {
    assert!(matches!(
        SignedHeptaAdmissionV1::from_canonical_bytes(&vec![0; MAX_HANDOFF_ENVELOPE_BYTES + 1]),
        Err(HeptaHandoffError::EnvelopeTooLarge)
    ));
    let key = SigningKey::from_bytes(&HEPTA_SEED);
    let signed = SignedHeptaAdmissionV1::sign(
        "trnm-devnet-v1".into(),
        "did:trnm:hepta-authority".into(),
        hepta_admission(),
        &key,
    )
    .unwrap();
    assert!(signed.canonical_bytes().len() < MAX_HANDOFF_ENVELOPE_BYTES);
    let mut trailing = signed.canonical_bytes();
    trailing.push(0);
    assert!(matches!(
        SignedHeptaAdmissionV1::from_canonical_bytes(&trailing),
        Err(HeptaHandoffError::Canonical(
            CanonicalDecodeError::TrailingBytes
        ))
    ));
    // Before this unshipped profile acquired a domain tag, these six values
    // constituted its signing tuple. Such a signature must not verify now.
    let mut previous_tuple = Encoder::default();
    previous_tuple.array(6);
    previous_tuple.uint(HEPTA_HANDOFF_VERSION as u64);
    previous_tuple.text(CANONICAL_ENCODING);
    previous_tuple.text(&signed.chain_id);
    previous_tuple.text(&signed.signer_did);
    previous_tuple.bytes(&signed.public_key);
    signed.admission.encode_canonical(&mut previous_tuple);
    let mut missing_domain = signed;
    missing_domain.signature = key.sign(&previous_tuple.finish()).to_bytes().to_vec();
    assert!(matches!(
        missing_domain.verify_signature(),
        Err(HeptaHandoffError::InvalidSignature)
    ));
}

#[test]
fn strict_decoder_rejects_noncanonical_unknown_and_trailing_forms() {
    let encoded = fixture_commands()[0].canonical_bytes();

    let mut trailing = encoded.clone();
    trailing.push(0);
    assert!(matches!(
        ResearchCommandV1::from_canonical_bytes(&trailing),
        Err(ResearchCommandDecodeError::Canonical(
            CanonicalDecodeError::TrailingBytes
        ))
    ));

    let mut wrong_version = encoded.clone();
    wrong_version[1] = 2;
    assert!(matches!(
        ResearchCommandV1::from_canonical_bytes(&wrong_version),
        Err(ResearchCommandDecodeError::Canonical(
            CanonicalDecodeError::UnsupportedVersion(2)
        ))
    ));

    let mut unknown_tag = encoded.clone();
    unknown_tag[2] = 23;
    assert!(matches!(
        ResearchCommandV1::from_canonical_bytes(&unknown_tag),
        Err(ResearchCommandDecodeError::Canonical(
            CanonicalDecodeError::UnknownDiscriminant {
                name: "ResearchCommandV1",
                value: 23
            }
        ))
    ));

    let mut nonminimal_version = vec![encoded[0], 0x18, 0x01];
    nonminimal_version.extend_from_slice(&encoded[2..]);
    assert!(matches!(
        ResearchCommandV1::from_canonical_bytes(&nonminimal_version),
        Err(ResearchCommandDecodeError::Canonical(
            CanonicalDecodeError::NonMinimalEncoding
        ))
    ));

    let mut wrong_array_len = encoded;
    wrong_array_len[0] = 0x84;
    assert!(matches!(
        ResearchCommandV1::from_canonical_bytes(&wrong_array_len),
        Err(ResearchCommandDecodeError::Canonical(
            CanonicalDecodeError::ArrayLengthMismatch {
                expected: 3,
                got: 4
            }
        ))
    ));
}

#[test]
fn nakama_is_limited_to_match_fact_commitments() {
    let evaluation = fixture_commands()[1].clone();
    let result = SignedResearchCommandV1::sign(
        "trnm-devnet-v1".into(),
        key("trnm.command", "unauthorized-nakama"),
        "did:trnm:nakama-authority".into(),
        AuthorityRole::NakamaAuthority,
        1,
        evaluation,
        &SigningKey::from_bytes(&NAKAMA_SEED),
    );
    assert!(matches!(
        result,
        Err(SignedResearchCommandValidationError::UnauthorizedCommand {
            role: AuthorityRole::NakamaAuthority,
            command_type: "evaluation_commitment_v1"
        })
    ));
}

#[test]
fn protocol_state_rejects_self_asserted_unregistered_authorities() {
    let command = fixture_commands()[0].clone();
    let attacker_seed = [0x77; 32];
    let forged = SignedResearchCommandV1::sign(
        "trnm-devnet-v1".into(),
        key("trnm.command", "forged-authority"),
        "did:trnm:nakama-authority".into(),
        AuthorityRole::NakamaAuthority,
        1,
        command,
        &SigningKey::from_bytes(&attacker_seed),
    )
    .unwrap();
    assert!(matches!(
        test_state().apply(&forged),
        Err(ProtocolStateError::UnauthorizedAuthority {
            role: AuthorityRole::NakamaAuthority,
            ..
        })
    ));
}

#[test]
fn signed_command_detects_payload_and_identity_tampering() {
    let mut signed = sign(0, fixture_commands()[0].clone()).unwrap();
    signed.validate().unwrap();
    signed.signer_did.push_str("-tampered");
    assert_eq!(
        signed.validate().unwrap_err(),
        SignedResearchCommandValidationError::InvalidSignature
    );
}

#[test]
fn workload_requires_sorted_unique_contributors_and_exact_accepted_units() {
    let ResearchCommandV1::IssueWorkloadReceipt(mut workload) = fixture_commands()[2].clone()
    else {
        unreachable!()
    };
    workload.total_accepted_work_units += 1;
    assert!(matches!(
        workload.validate(),
        Err(ResearchPayloadValidationError::WorkUnitTotalMismatch { .. })
    ));

    workload.total_accepted_work_units -= 1;
    workload.contributors.reverse();
    assert_eq!(
        workload.validate().unwrap_err(),
        ResearchPayloadValidationError::NonCanonicalOrdering("contributors")
    );
}

#[test]
fn complete_state_machine_handles_idempotency_challenge_and_resolution() {
    let commands = fixture_commands();
    let signed: Vec<_> = commands
        .iter()
        .cloned()
        .enumerate()
        .map(|(index, command)| sign(index, command).unwrap())
        .collect();
    let mut state = test_state();

    assert!(matches!(
        state.apply(&signed[0]).unwrap(),
        ApplyOutcome::Applied { .. }
    ));
    assert!(matches!(
        state.apply(&signed[0]).unwrap(),
        ApplyOutcome::Idempotent { .. }
    ));
    for (index, command) in signed[1..].iter().enumerate() {
        let outcome = state.apply(command).unwrap();
        let ApplyOutcome::Applied {
            changed_object_refs,
            ..
        } = outcome
        else {
            unreachable!()
        };
        let command_index = index + 1;
        let expected_changed = match command_index {
            5 => 2,
            6 => 3,
            _ => 1,
        };
        assert_eq!(changed_object_refs.len(), expected_changed);
        for object_ref in changed_object_refs {
            assert!(!state.object_canonical_bytes(object_ref).unwrap().is_empty());
            assert_ne!(state.object_leaf_hash(object_ref).unwrap(), [0; 32]);
        }
    }

    let claim_key = commands[3].primary_object_ref().key;
    let claim = state.get_claim(claim_key).unwrap();
    assert_eq!(claim.status, ClaimStatus::Amended);
    assert_eq!(claim.object_ref.object_version, 3);
    assert_eq!(claim.active_challenge, None);

    let challenge_key = commands[5].primary_object_ref().key;
    let challenge = state.get_challenge(challenge_key).unwrap();
    assert_eq!(challenge.status, ClaimChallengeStatus::Resolved);
    assert_eq!(challenge.object_ref.object_version, 2);
    assert!(challenge.resolution_ref.is_some());
}

#[test]
fn altered_replay_is_rejected_even_when_new_payload_is_validly_signed() {
    let original = fixture_commands()[0].clone();
    let signed = sign(0, original.clone()).unwrap();
    let mut state = test_state();
    state.apply(&signed).unwrap();

    let ResearchCommandV1::MatchEvidenceCommitment(mut altered) = original else {
        unreachable!()
    };
    altered.event_count += 1;
    let altered = SignedResearchCommandV1::sign(
        signed.chain_id.clone(),
        signed.command_id,
        signed.signer_did.clone(),
        signed.signer_role,
        signed.nonce,
        ResearchCommandV1::MatchEvidenceCommitment(altered),
        &SigningKey::from_bytes(&NAKAMA_SEED),
    )
    .unwrap();
    assert_ne!(signed.command_fingerprint(), altered.command_fingerprint());
    assert!(matches!(
        state.apply(&altered),
        Err(ProtocolStateError::AlteredReplay { .. })
    ));
}

#[test]
fn state_machine_rejects_missing_and_stale_references() {
    let commands = fixture_commands();
    let mut state = test_state();
    let evaluation = sign(1, commands[1].clone()).unwrap();
    assert!(matches!(
        state.apply(&evaluation),
        Err(ProtocolStateError::MissingReferencedObject(_))
    ));

    for (index, command) in commands[..6].iter().cloned().enumerate() {
        state.apply(&sign(index, command).unwrap()).unwrap();
    }
    let ResearchCommandV1::ChallengeResearchClaim(mut second_challenge) = commands[5].clone()
    else {
        unreachable!()
    };
    second_challenge.challenge_id = key("hepta.claim-challenge", "claim-challenge-002");
    let second = sign(
        20,
        ResearchCommandV1::ChallengeResearchClaim(second_challenge),
    )
    .unwrap();
    assert!(matches!(
        state.apply(&second),
        Err(ProtocolStateError::ObjectVersionMismatch { actual: 2, .. })
    ));
}

#[test]
fn rejected_evaluation_cannot_mint_accepted_workload() {
    let mut commands = fixture_commands();
    let ResearchCommandV1::EvaluationCommitment(evaluation) = &mut commands[1] else {
        unreachable!()
    };
    evaluation.accepted = false;

    let mut state = test_state();
    state.apply(&sign(0, commands[0].clone()).unwrap()).unwrap();
    state.apply(&sign(1, commands[1].clone()).unwrap()).unwrap();
    assert_eq!(
        state
            .apply(&sign(2, commands[2].clone()).unwrap())
            .unwrap_err(),
        ProtocolStateError::RejectedEvaluationCannotIssueWorkload
    );
}

#[test]
fn snapshots_round_trip_and_fail_closed_on_corruption() {
    let mut state = test_state();
    for (index, command) in fixture_commands().into_iter().enumerate() {
        state.apply(&sign(index, command).unwrap()).unwrap();
    }
    let snapshot = state.export_snapshot();
    let json = serde_json::to_vec(&snapshot).unwrap();
    let decoded: ResearchProtocolSnapshotV1 = serde_json::from_slice(&json).unwrap();
    let restored =
        ResearchProtocolState::from_snapshot_for_chain("trnm-devnet-v1", decoded).unwrap();
    assert_eq!(restored, state);
    assert_eq!(
        restored.canonical_snapshot_bytes(),
        state.canonical_snapshot_bytes()
    );
    assert_eq!(
        restored.canonical_snapshot_hash(),
        state.canonical_snapshot_hash()
    );
    assert_eq!(restored.current_object_refs().len(), 7);

    let claim = restored
        .current_object_refs()
        .into_iter()
        .find(|object_ref| object_ref.kind == ResearchObjectKind::ResearchClaim)
        .unwrap();
    let mut stale_claim = claim;
    stale_claim.object_version -= 1;
    assert!(matches!(
        restored.object_canonical_bytes(stale_claim),
        Err(ProtocolStateError::ObjectVersionMismatch { .. })
    ));

    let mut corrupted = snapshot;
    corrupted.protocol_version = 99;
    assert_eq!(
        ResearchProtocolState::from_snapshot(corrupted).unwrap_err(),
        ProtocolStateError::UnsupportedSnapshotVersion(99)
    );
}

#[derive(Debug, Serialize, Deserialize)]
struct GoldenFixture {
    protocol: String,
    canonical_encoding: String,
    nakama_test_seed_hex: String,
    hepta_test_seed_hex: String,
    external_keys: Vec<GoldenExternalKey>,
    commands: Vec<GoldenCommand>,
}

#[derive(Debug, Serialize, Deserialize)]
struct GoldenExternalKey {
    namespace: String,
    external_id: String,
    key_hex: String,
}

#[derive(Debug, Serialize, Deserialize)]
struct GoldenCommand {
    command_type: String,
    canonical_cbor_hex: String,
    payload_hash_hex: String,
    command_fingerprint_hex: String,
    signature_hex: String,
}

fn generated_golden_fixture() -> GoldenFixture {
    let commands = fixture_commands();
    GoldenFixture {
        protocol: "trnm-research-protocol-v1".into(),
        canonical_encoding: CANONICAL_ENCODING.into(),
        nakama_test_seed_hex: hex::encode(NAKAMA_SEED),
        hepta_test_seed_hex: hex::encode(HEPTA_SEED),
        external_keys: vec![
            (
                "nakama.match",
                "match-001",
                key("nakama.match", "match-001"),
            ),
            ("hepta.claim", "claim-001", key("hepta.claim", "claim-001")),
            (
                "hepta.match",
                "550e8400-e29b-41d4-a716-446655440000",
                ExternalKey::from_uuid("hepta.match", "550e8400-e29b-41d4-a716-446655440000")
                    .unwrap(),
            ),
        ]
        .into_iter()
        .map(|(namespace, external_id, key)| GoldenExternalKey {
            namespace: namespace.into(),
            external_id: external_id.into(),
            key_hex: key.to_hex(),
        })
        .collect(),
        commands: commands
            .into_iter()
            .enumerate()
            .map(|(index, command)| {
                let signed = sign(index, command.clone()).unwrap();
                GoldenCommand {
                    command_type: command.command_type().into(),
                    canonical_cbor_hex: hex::encode(command.canonical_bytes()),
                    payload_hash_hex: hex::encode(signed.payload_hash()),
                    command_fingerprint_hex: hex::encode(signed.command_fingerprint()),
                    signature_hex: hex::encode(signed.signature),
                }
            })
            .collect(),
    }
}

#[test]
fn canonical_bytes_match_cross_implementation_golden_fixture() {
    let expected: GoldenFixture =
        serde_json::from_str(include_str!("../fixtures/protocol-v1-golden.json")).unwrap();
    let actual = generated_golden_fixture();
    assert_eq!(
        serde_json::to_value(actual).unwrap(),
        serde_json::to_value(expected).unwrap()
    );
}

#[test]
#[ignore = "fixture regeneration helper"]
fn print_golden_fixture_for_regeneration() {
    println!(
        "{}",
        serde_json::to_string_pretty(&generated_golden_fixture()).unwrap()
    );
}

#[test]
fn state_rejects_signed_commands_for_another_chain() {
    let command = sign(0, fixture_commands()[0].clone()).unwrap();
    let mut state =
        ResearchProtocolState::with_chain_id("trnm-otherchain", test_authorities()).unwrap();
    assert_eq!(
        state.apply(&command).unwrap_err(),
        ProtocolStateError::ChainMismatch {
            expected: "trnm-otherchain".into(),
            got: "trnm-devnet-v1".into(),
        }
    );
}

#[path = "protocol_v1/security_cases.rs"]
mod security_cases;

#[test]
fn authority_set_rejects_weak_ed25519_trust_anchor() {
    // Identity is a valid Ed25519 encoding but a small-order point. Such a
    // key must not be admitted as a genesis authority trust anchor.
    let mut weak_key = [0u8; 32];
    weak_key[0] = 1;
    assert!(matches!(
        AuthorityIdentityV1::new("did:trnm:weak".into(), weak_key),
        Err(ProtocolStateError::InvalidAuthoritySet)
    ));
}

#[test]
fn authority_identity_serde_rejects_weak_trust_anchor() {
    let value = serde_json::json!({
        "signer_did": "did:trnm:weak",
        "public_key": [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    });
    assert!(serde_json::from_value::<AuthorityIdentityV1>(value).is_err());
}

#[test]
fn authority_set_serde_rejects_duplicate_identity_entries() {
    let identity = test_authorities().nakama_authorities[0].clone();
    let value = serde_json::json!({
        "nakama_authorities": [identity.clone(), identity],
        "hepta_authorities": []
    });
    assert!(serde_json::from_value::<AuthoritySetV1>(value).is_err());
}

#[test]
fn signed_command_serde_revalidates_signature_and_identity() {
    let signed = sign(0, fixture_commands()[0].clone()).unwrap();
    let encoded = serde_json::to_vec(&signed).unwrap();
    let decoded: SignedResearchCommandV1 = serde_json::from_slice(&encoded).unwrap();
    assert_eq!(decoded, signed);

    let mut forged = serde_json::to_value(&signed).unwrap();
    forged["signer_did"] = serde_json::json!("did:trnm:other-authority");
    assert!(serde_json::from_value::<SignedResearchCommandV1>(forged).is_err());

    let mut oversized = serde_json::to_value(&signed).unwrap();
    oversized["signature"] = serde_json::json!(vec![0_u8; 65]);
    assert!(serde_json::from_value::<SignedResearchCommandV1>(oversized).is_err());

    let mut oversized_chain = serde_json::to_value(&signed).unwrap();
    oversized_chain["chain_id"] = serde_json::json!("x".repeat(65));
    assert!(serde_json::from_value::<SignedResearchCommandV1>(oversized_chain).is_err());
}

#[test]
fn signed_decoder_rejects_oversized_signature_before_copying() {
    let signed = sign(0, fixture_commands()[0].clone()).unwrap();
    let mut encoded = signed.canonical_bytes();
    // The final field is the 64-byte Ed25519 signature encoded as a
    // one-byte-length CBOR byte string (0x58, 0x40).
    let header = encoded.len() - 64 - 2;
    assert_eq!(&encoded[header..header + 2], &[0x58, 0x40]);
    encoded[header + 1] = 128;
    encoded.extend_from_slice(&[0_u8; 64]);
    assert!(matches!(
        SignedResearchCommandV1::from_canonical_bytes(&encoded),
        Err(SignedResearchCommandValidationError::CanonicalDecode(
            CanonicalDecodeError::ByteLengthMismatch {
                expected: 64,
                got: 128
            }
        ))
    ));
}

#[test]
fn signed_decoder_rejects_oversized_text_before_copying() {
    let signed = sign(0, fixture_commands()[0].clone()).unwrap();
    let mut encoded = signed.canonical_bytes();
    // The chain ID is the canonical one-byte-length text field immediately
    // following the encoding marker. Replace it with a 256-byte text header;
    // the bounded decoder must reject before allocating/copying the text.
    let marker = [
        0x6e, b't', b'r', b'n', b'm', b'-', b'd', b'e', b'v', b'n', b'e', b't', b'-', b'v', b'1',
    ];
    let start = encoded
        .windows(marker.len())
        .position(|window| window == marker)
        .expect("chain ID marker");
    let mut replacement = vec![0x79, 0x01, 0x00];
    replacement.extend(vec![0_u8; 256]);
    encoded.splice(start..start + marker.len(), replacement);
    assert!(matches!(
        SignedResearchCommandV1::from_canonical_bytes(&encoded),
        Err(SignedResearchCommandValidationError::CanonicalDecode(
            CanonicalDecodeError::ByteLengthMismatch {
                expected: 64,
                got: 256
            }
        ))
    ));
}

#[test]
fn signer_nonce_replay_is_rejected_for_a_distinct_command_id() {
    let original = fixture_commands()[0].clone();
    let first = sign(0, original.clone()).unwrap();
    let mut state = test_state();
    state.apply(&first).unwrap();

    let ResearchCommandV1::MatchEvidenceCommitment(mut altered) = original else {
        unreachable!()
    };
    altered.event_count += 1;
    let replay = SignedResearchCommandV1::sign(
        first.chain_id.clone(),
        key("trnm.command", "distinct-command-same-nonce"),
        first.signer_did.clone(),
        first.signer_role,
        first.nonce,
        ResearchCommandV1::MatchEvidenceCommitment(altered),
        &SigningKey::from_bytes(&NAKAMA_SEED),
    )
    .unwrap();

    assert!(matches!(
        state.apply(&replay),
        Err(ProtocolStateError::SignerNonceReplay {
            nonce: 1,
            last_nonce: 1,
            ..
        })
    ));
}

#[test]
fn state_rejects_commands_from_a_different_chain() {
    let first = sign(0, fixture_commands()[0].clone()).unwrap();
    let mut state = test_state();
    state.apply(&first).unwrap();

    let ResearchCommandV1::MatchEvidenceCommitment(mut payload) = fixture_commands()[0].clone()
    else {
        unreachable!()
    };
    payload.event_count += 1;
    let other_chain = SignedResearchCommandV1::sign(
        "trnm-othernet-v1".into(),
        key("trnm.command", "command-other-chain"),
        first.signer_did.clone(),
        first.signer_role,
        2,
        ResearchCommandV1::MatchEvidenceCommitment(payload),
        &SigningKey::from_bytes(&NAKAMA_SEED),
    )
    .unwrap();

    assert_eq!(
        state.apply(&other_chain).unwrap_err(),
        ProtocolStateError::ChainMismatch {
            expected: "trnm-devnet-v1".into(),
            got: "trnm-othernet-v1".into(),
        }
    );
}

#[test]
fn signer_nonce_floor_survives_snapshot_restore() {
    let original = fixture_commands()[0].clone();
    let first = sign(0, original.clone()).unwrap();
    let mut state = test_state();
    state.apply(&first).unwrap();
    let mut restored =
        ResearchProtocolState::from_snapshot_for_chain("trnm-devnet-v1", state.export_snapshot())
            .unwrap();

    let ResearchCommandV1::MatchEvidenceCommitment(mut altered) = original else {
        unreachable!()
    };
    altered.event_count += 1;
    let replay = SignedResearchCommandV1::sign(
        first.chain_id.clone(),
        key("trnm.command", "distinct-command-after-restore"),
        first.signer_did.clone(),
        first.signer_role,
        first.nonce,
        ResearchCommandV1::MatchEvidenceCommitment(altered),
        &SigningKey::from_bytes(&NAKAMA_SEED),
    )
    .unwrap();

    assert!(matches!(
        restored.apply(&replay),
        Err(ProtocolStateError::SignerNonceReplay {
            nonce: 1,
            last_nonce: 1,
            ..
        })
    ));
}

#[test]
fn snapshot_v2_empty_state_has_fixed_namespace_bytes() {
    let state =
        ResearchProtocolState::with_chain_id("trnm-devnet-v1", AuthoritySetV1::default()).unwrap();
    assert_eq!(state.export_snapshot().protocol_version, 2);
    // Canonical array(10), version2, authority array(3)/version1/two empty
    // buckets, then the eight empty object/journal arrays. This literal is an
    // independent encoding oracle, not the implementation's encoder output.
    assert_eq!(
        state.canonical_snapshot_bytes(),
        vec![0x8a, 0x02, 0x83, 0x01, 0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0x80,]
    );
    let restored =
        ResearchProtocolState::from_snapshot_for_chain("trnm-devnet-v1", state.export_snapshot())
            .unwrap();
    assert_eq!(restored, state);
}

#[test]
fn snapshot_v2_bound_restart_preserves_normal_command_and_exact_retry() {
    let mut state = test_state();
    let first = sign(0, fixture_commands()[0].clone()).unwrap();
    state.apply(&first).unwrap();
    let snapshot = state.export_snapshot();
    assert_eq!(snapshot.protocol_version, 2);
    assert_eq!(snapshot.applied_commands.len(), 1);
    assert_eq!(snapshot.applied_commands[0].nonce, first.nonce);
    assert_eq!(snapshot.applied_commands[0].chain_id, first.chain_id);
    let bytes = serde_json::to_vec(&snapshot).unwrap();
    let decoded: ResearchProtocolSnapshotV1 = serde_json::from_slice(&bytes).unwrap();
    let mut restored =
        ResearchProtocolState::from_snapshot_for_chain("trnm-devnet-v1", decoded).unwrap();
    assert_eq!(restored, state);
    assert!(matches!(
        restored.apply(&first).unwrap(),
        ApplyOutcome::Idempotent { .. }
    ));
    let second = sign(1, fixture_commands()[1].clone()).unwrap();
    assert_eq!(
        restored.apply(&second).unwrap(),
        state.apply(&second).unwrap()
    );
    assert_eq!(restored, state);
}

// RFC8032 canonical coordinates are a consensus trust-anchor boundary. The
// pinned dalek parser accepts ZIP-215-style field reductions, including
// non-small-order aliases. Research must match the Chain's strict key owner.
fn noncanonical_research_key(y: u8, negative: bool) -> [u8; 32] {
    assert!(y < 19);
    let mut key = [255_u8; 32];
    key[0] = 237 + y;
    key[31] = if negative { 255 } else { 127 };
    key
}

#[test]
fn strict_research_ed25519_trust_anchors_reject_noncanonical_aliases() {
    let mut aliases = 0;
    for y in 0..19 {
        for negative in [false, true] {
            let raw = noncanonical_research_key(y, negative);
            // These are genuinely accepted *non-weak* points at the current
            // dependency boundary, not merely invalid/identity fixtures.
            let Ok(parsed) = ed25519_dalek::VerifyingKey::from_bytes(&raw) else {
                continue;
            };
            if parsed.is_weak() {
                continue;
            }
            aliases += 1;
            assert!(trnm_crypto_primitives::verifying_key_from_hex(&hex::encode(raw)).is_err());
            let mut canonical = [0_u8; 32];
            canonical[0] = y;
            canonical[31] = u8::from(negative) << 7;
            assert!(AuthorityIdentityV1::new("did:trnm:canonical".into(), canonical).is_ok());
            assert!(matches!(
                AuthorityIdentityV1::new("did:trnm:noncanonical".into(), raw),
                Err(ProtocolStateError::InvalidAuthoritySet)
            ));
            let value = serde_json::json!({
                "signer_did": "did:trnm:noncanonical",
                "public_key": raw,
            });
            assert!(serde_json::from_value::<AuthorityIdentityV1>(value).is_err());
        }
    }
    assert_eq!(aliases, 20);
}

#[test]
fn strict_research_ed25519_command_rejects_noncanonical_key_before_signature() {
    let original = sign(0, fixture_commands()[0].clone()).unwrap();
    original.validate().unwrap();
    for raw in [
        noncanonical_research_key(3, false),
        noncanonical_research_key(18, true),
    ] {
        let mut command = original.clone();
        command.public_key = raw;
        assert!(matches!(
            command.validate(),
            Err(SignedResearchCommandValidationError::InvalidPublicKey)
        ));
        command.signature.pop();
        assert!(matches!(
            command.validate(),
            Err(SignedResearchCommandValidationError::InvalidSignature)
        ));
    }
}

#[test]
fn strict_research_ed25519_handoff_rejects_noncanonical_key_before_signature() {
    let admission = SignedHeptaAdmissionV1::sign(
        "trnm-devnet-v1".into(),
        "did:trnm:hepta-authority".into(),
        hepta_admission(),
        &SigningKey::from_bytes(&HEPTA_SEED),
    )
    .unwrap();
    admission.verify_signature().unwrap();
    for raw in [
        noncanonical_research_key(3, false),
        noncanonical_research_key(18, true),
    ] {
        let mut handoff = admission.clone();
        handoff.public_key = raw;
        assert!(matches!(
            handoff.verify_signature(),
            Err(HeptaHandoffError::InvalidPublicKey)
        ));
        handoff.signature.pop();
        assert!(matches!(
            handoff.verify_signature(),
            Err(HeptaHandoffError::InvalidSignature)
        ));
    }
    // Preserve the old refusal class for an otherwise canonical small-order
    // key: the legacy handoff called verify_strict and returned signature error.
    let mut weak = admission;
    weak.public_key = [0; 32];
    weak.public_key[0] = 1;
    assert!(matches!(
        weak.verify_signature(),
        Err(HeptaHandoffError::InvalidSignature)
    ));
}

#[test]
fn strict_research_ed25519_envelopes_reject_noncanonical_signature_r() {
    let mut command = sign(0, fixture_commands()[0].clone()).unwrap();
    let mut handoff = SignedHeptaAdmissionV1::sign(
        "trnm-devnet-v1".into(),
        "did:trnm:hepta-authority".into(),
        hepta_admission(),
        &SigningKey::from_bytes(&HEPTA_SEED),
    )
    .unwrap();
    for raw in [
        noncanonical_research_key(3, false),
        noncanonical_research_key(18, true),
    ] {
        command.signature[..32].copy_from_slice(&raw);
        handoff.signature[..32].copy_from_slice(&raw);
        assert!(matches!(
            command.validate(),
            Err(SignedResearchCommandValidationError::InvalidSignature)
        ));
        assert!(matches!(
            handoff.verify_signature(),
            Err(HeptaHandoffError::InvalidSignature)
        ));
    }
}

#[test]
fn ordinary_hepta_admission_parser_refuses_current_foreign_q24_packets() {
    // Use the same independently authored current fixtures as the native
    // Cell/TCV/TCM parser control. No historical packets or authority inputs
    // are imported, and no dependency or wire format is added.
    let foreign: &[&[u8]] = &[
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-parent.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-candidate.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unsigned-contract.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/signed-parent.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/signed-candidate.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/signed-contract.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unique-parent.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unique-candidate.json"),
        include_bytes!("../../trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1/unique-contract.json"),
    ];
    for raw in foreign {
        assert!(SignedHeptaAdmissionV1::from_canonical_bytes(raw).is_err());
    }
}
