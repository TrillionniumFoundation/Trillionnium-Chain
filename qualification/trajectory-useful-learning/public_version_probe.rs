//! Research-only fixture. No arguments, external request, seal replay or work.
use serde_json::{json, Value};
use std::path::Path;
use trnm_crypto_primitives::{
    pon_routed_int257_grouped as grouped, public_key_hex, sign_hex, signing_key_from_hex,
};
use trnm_data_availability::cell::CellVersionManifestV1;
use trnm_pon_node::{
    grouped_fresh_admission_v0 as admission,
    grouped_fresh_admission_v0::{
        AdmissionError, ResearchLedger, VerificationMode, VerificationRequest,
    },
    grouped_verification_authority_v0::*,
    Node, Settings,
};
use trnm_protocol::pon_wire::{hash, Hash};

// Unmodified DEV-only helpers from the repository's pinned owner fixture.
// No caller-provided material reaches them.
include!(env!("PUBLIC_VERSION_FIXTURE"));

fn main() {
    let directory = tempfile::tempdir().unwrap();
    let f = fixture_at(directory.path(), 8, 4);
    let (model, requests) = material();
    let valid = verified(&f.node, &model, &requests);
    let intent = valid.body().intent();
    assert_eq!(valid.policy_id(), f.relation.admission_policy());
    let one = f.relation.candidate_for_nonce(1).unwrap();
    let claim = f.relation.canonical_claim(one).unwrap();
    assert_eq!(claim.model_commitment, intent.model_commitment);
    assert_ne!(model.version, intent.model_commitment);
    assert_eq!(valid.chainwork_awarded(), 0);

    // A different version identifier with exactly the same numerical model.
    let mut revised = model.clone();
    revised.version = [19; 32];
    let revision = verified(&f.node, &revised, &requests);
    assert_ne!(revision.policy_id(), valid.policy_id());
    assert_ne!(
        revision.body().intent().model_commitment,
        intent.model_commitment
    );
    assert_eq!(
        revision.body().intent().model_generation,
        intent.model_generation
    );
    let prep = |m, r, now| {
        FrozenRelation::prepare(verified(&f.node, &model, &requests), m, r, &f.node, now)
    };
    assert!(matches!(
        prep(revised, requests.clone(), NOW),
        Err(AuthorityError::MaterialBinding)
    ));
    let mut different = model.clone();
    different.base[0][0] += 1;
    assert!(matches!(
        prep(different, requests.clone(), NOW),
        Err(AuthorityError::MaterialBinding)
    ));
    let mut inputs = requests.clone();
    inputs[0].x[0] += 1;
    assert!(matches!(
        prep(model.clone(), inputs, NOW),
        Err(AuthorityError::MaterialBinding)
    ));
    assert!(matches!(
        prep(model.clone(), requests.clone(), intent.expires_ns),
        Err(AuthorityError::Context)
    ));

    let policy = f.policy.observation();
    assert_eq!(policy["relation"], hex::encode(f.relation.fingerprint()));
    assert_eq!(policy["receivers"].as_array().unwrap().len(), 2);
    assert_eq!(policy["global_public_network_cap"], false);
    assert_eq!(policy["anti_clone_or_rollback"], false);
    let owner_path = directory.path().join("owner.sqlite");
    let owner = VerificationAuthority::create(&owner_path, f.policy.clone()).unwrap();
    assert_eq!(owner.snapshot().unwrap()["reserved"], 0);

    let request = |capsule, mode| {
        VerificationRequest::from_digests(1, claim.statement_commitment, [24; 32], capsule, mode)
    };
    let normal = request(valid.capsule_sha256(), VerificationMode::Untrusted);
    let foreign = request(revision.capsule_sha256(), VerificationMode::Untrusted);
    let other = request(valid.capsule_sha256(), VerificationMode::Record);
    let path = directory.path().join("ledger.sqlite");
    let mut ledger = ResearchLedger::create(&path, &valid).unwrap();
    assert_eq!(
        ledger
            .reserve_verification(&valid, &normal, &f.node, intent.expires_ns)
            .unwrap_err(),
        AdmissionError::Window
    );
    for (index, mismatch) in [&foreign, &other].iter().enumerate() {
        let p = ledger
            .reserve_verification(&valid, &normal, &f.node, NOW)
            .unwrap();
        assert_eq!(p.observation()["sequence"], index + 1);
        assert_eq!(
            ledger
                .claim_verification(&valid, p.id(), mismatch)
                .unwrap_err(),
            AdmissionError::VerificationBinding
        );
        assert_eq!(
            ledger
                .claim_verification(&valid, p.id(), &normal)
                .unwrap_err(),
            AdmissionError::VerificationPermit
        );
    }

    let pending = ledger
        .reserve_verification(&valid, &normal, &f.node, NOW)
        .unwrap();
    assert_eq!(pending.observation()["sequence"], 3);
    assert_eq!(
        ledger
            .claim_verification(&revision, pending.id(), &normal)
            .unwrap_err(),
        AdmissionError::JournalContext
    );
    drop(ledger);
    assert!(matches!(
        ResearchLedger::open(&path, &revision),
        Err(AdmissionError::JournalContext)
    ));
    let mut reopened = ResearchLedger::open(&path, &valid).unwrap();
    assert_eq!(
        reopened.observation().unwrap()["verification_budget"]["spent"],
        2
    );
    // Burning a permit does not run a verifier or produce any consumer receipt.
    drop(
        reopened
            .claim_verification(&valid, pending.id(), &normal)
            .unwrap(),
    );
    drop(reopened);
    let mut reopened = ResearchLedger::open(&path, &valid).unwrap();
    assert_eq!(
        reopened
            .claim_verification(&valid, pending.id(), &normal)
            .unwrap_err(),
        AdmissionError::VerificationPermit
    );
    let seen = reopened.observation().unwrap();
    assert_eq!(seen["attempts"], json!([]));
    assert_eq!(seen["business_credit"], 0);
    assert_eq!(seen["chainwork_awarded"], 0);
    assert_eq!(seen["external_demand_authenticated"], false);
    assert_eq!(seen["production_activation"], false);
    assert_eq!(seen["verification_budget"]["reserved"], 3);
    assert_eq!(seen["verification_budget"]["spent"], 3);
    assert_eq!(owner.snapshot().unwrap()["reserved"], 0);

    let v: Value = serde_json::from_str(include_str!(env!("PUBLIC_VERSION_VECTOR"))).unwrap();
    let wire = hex::decode(v["wire_hex"].as_str().unwrap()).unwrap();
    let tcv = CellVersionManifestV1::decode(&wire).unwrap();
    assert_eq!(v["commitment_sha512"], hex::encode(tcv.commitment()));
    let bound = json!({
        "model_version":hex::encode(model.version),
        "model_commitment":hex::encode(intent.model_commitment),
        "model_generation":intent.model_generation,
        "registry_id":hex::encode(intent.registry_id),
        "registry_sequence":intent.registry_sequence,
        "registry_digest":hex::encode(intent.registry_digest),
        "withdrawal_head":hex::encode(intent.withdrawal_head),
        "authorization_scope":hex::encode(intent.authorization_scope),
        "source_record":hex::encode(intent.source_record),
        "request_precommitment":hex::encode(intent.request_precommitment),
        "capsule":hex::encode(valid.capsule_sha256()),
        "policy":hex::encode(valid.policy_id()),
        "relation":hex::encode(f.relation.fingerprint()),
        "budget_policy":policy["policy"],
        "from_ns":intent.not_before_ns,
        "until_ns":intent.expires_ns,
    });
    let report = json!({
        "schema":"research-owner-version-comparison-v1",
        "native":bound,
        "separate_tcv_fixture":{
            "commitment":hex::encode(tcv.commitment()),
            "selected_generation":tcv.model().closure().selected_generation(),
            "environment_generation":tcv.environment().selected_generation()
        },
        "same_generation_different_version_changes_commitment":true,
        "rejected_material":["version","matrix","requests","expiry"],
        "rejected_ledger":["expiry","different_capsule","different_mode","other_policy_claim",
                           "other_policy_reopen","duplicate_after_restart"],
        "charged_mismatches":2,
        "durable_reserved":seen["verification_budget"]["reserved"],
        "durable_spent":seen["verification_budget"]["spent"],
        "journal_cap":seen["verification_budget"]["fixed_limit"],
        "recorded_attempts":seen["attempts"].as_array().unwrap().len(),
        "separate_owner_receivers":policy["receivers"].as_array().unwrap().len(),
        "separate_owner_limit":policy["aggregate_limit"],
        "separate_owner_reserved":owner.snapshot().unwrap()["reserved"],
        "work":0,"credit":0,"external_demand":false,"production":false
    });
    println!("{report}");
}
