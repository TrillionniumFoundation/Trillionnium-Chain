//! Requires the separate reviewed private-ci Revoke candidate, not a324 alone.
//! Exercises original owners and original persisted bytes; no training claim.
mod common;

use codex_hepta_learning_artifacts::{
    ArtifactOwnerCurrentReaderV1, ArtifactState, DatasetRevocationRequest,
    DatasetWithdrawalNoticeV1, LearningArtifactOwnerService, LearningArtifactOwnerServiceConfigV1,
};
use codex_hepta_types::{Digest32, StableId};
use common::{Cells, HeptaFixture, now};
use hepta_ed25519::{Signer, SigningKey};
use trnm_hepta_selected_cell_source_v1::SelectedCellSourceErrorV1;

#[test]
fn authorized_durable_dataset_revocation_closes_original_selected_cell_owner() {
    let cells = Cells::new(false, 0);
    let mut publisher = HeptaFixture::new(None);
    let published = publisher.publish("durable-revocation-source", &cells.descriptor());
    let mut source = cells.owner([34; 32], 16, 2);
    publisher.admit(&mut source, &published).unwrap();
    source.verify_complete(&cells.store).unwrap();
    let readback_before = source.readback_usage().unwrap();
    let source_before = source.source_usage();
    let config = publisher.config(&published);
    let HeptaFixture {
        directory,
        owner,
        withdrawals,
        trust,
        writer_lease,
        ..
    } = publisher;
    drop(owner);
    let clock = now();
    let service_config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust,
        writer_lease,
        required_current_head: Some(published.head.clone()),
        withdrawal_registry: withdrawals,
        storage_binding: published.head.binding,
        now: clock,
    };
    let mut service = LearningArtifactOwnerService::open(service_config.clone()).unwrap();
    let mut frontier = service.withdrawal_registry().clone();
    let notice = frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: StableId::new("source-revocation-control").unwrap(),
            dataset_digest: Digest32::of_bytes(b"source-test-dataset"),
            source_tombstone_digest: Digest32::of_bytes(b"source-test-tombstone"),
            authority_id: StableId::new("source-test-dataset-authority").unwrap(),
            credential_chain_digest: Digest32::of_bytes(b"host-authenticated-fixture-credential"),
            signing_key_digest: Digest32::of_bytes(b"host-authenticated-fixture-key"),
            authority_epoch: 1,
            issued_at: clock,
        })
        .unwrap();
    // The fixture host installs its authenticated source input. The artifact
    // transaction below, rather than this memory update, must commit Revoke.
    service
        .install_withdrawal_frontier(frontier.clone())
        .unwrap();
    let request = DatasetRevocationRequest {
        operation_id: StableId::new("durable-source-revocation").unwrap(),
        dataset_digest: Digest32::of_bytes(b"source-test-dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: published.head.witness.signer_id.clone(),
    };
    let prepared = service.prepare_dataset_revocation(&request, now()).unwrap();
    let mut head = published.head.clone();
    head.witness.predecessor_head_digest = published.head.witness.head_digest;
    head.witness.head_digest = prepared.summary().after_head;
    head.witness.generation = published.head.witness.generation.next().unwrap();
    head.witness.issued_at = clock;
    // This is the pre-existing public fixture's actual publisher key.
    let key = SigningKey::from_bytes(&[31; 32]);
    assert_eq!(
        Digest32::of_bytes(&key.verifying_key().to_bytes()),
        head.witness.signing_key_digest
    );
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    let receipt = service
        .publish_dataset_revocation(request.clone(), head.clone(), now())
        .unwrap();
    let current = service.current_registry_view(now()).unwrap();
    assert_eq!(current.receipt(), receipt.registry_receipt);
    assert_eq!(
        current.registry().state(&published.manifest.artifact_id),
        Some(ArtifactState::Revoked)
    );
    assert!(
        !current
            .registry()
            .is_eligible(&published.manifest.artifact_id)
    );

    let failure = source.verify_complete(&cells.store).err().unwrap();
    assert!(
        matches!(
            failure,
            SelectedCellSourceErrorV1::Source {
                stage: "strict original CURRENT",
                ..
            }
        ),
        "{failure}"
    );
    assert!(source.is_closed());
    assert_eq!(source.readback_usage().unwrap(), readback_before);
    assert_eq!(
        source.source_usage().current_queries,
        source_before.current_queries + 1
    );
    let charged = source.source_usage();
    assert!(source.verify_complete(&cells.store).is_err());
    assert_eq!(source.source_usage(), charged);

    drop(service);
    let mut reopened = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        required_current_head: Some(head.clone()),
        withdrawal_registry: frontier,
        now: now(),
        ..service_config
    })
    .unwrap();
    assert_eq!(
        reopened
            .publish_dataset_revocation(request, head, now())
            .unwrap(),
        receipt
    );
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        config.owner_trust,
        config.required_current_head,
        now(),
    )
    .unwrap();
    assert_eq!(
        reader
            .current_registry_view(now())
            .unwrap()
            .registry()
            .state(&published.manifest.artifact_id),
        Some(ArtifactState::Revoked)
    );
}
