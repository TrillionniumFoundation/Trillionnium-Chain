//! Normal durable publication and read-only reopen control for a fresh source run.
//! Source identity is checked by the runner; a successful fixture is no authority.
mod common;

use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1;
use common::{Cells, HeptaFixture, now};

#[test]
fn published_source_reopens_after_writer_drop_and_reads_original_content() {
    let cells = Cells::new(false, 0);
    let (directory, config, published, expected_receipt) = {
        let mut publisher = HeptaFixture::new(None);
        let published = publisher.publish("current-source-reopen", &cells.descriptor());
        let config = publisher.config(&published);
        let receipt = publisher
            .owner
            .current_registry_view(now())
            .unwrap()
            .receipt();
        // Retain only the directory lifetime and public selection inputs. The
        // actual publisher, registry and signing keys are dropped at this scope.
        (publisher.directory, config, published, receipt)
    };

    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        config.owner_trust.clone(),
        config.required_current_head.clone(),
        now(),
    )
    .unwrap();
    let reopened = reader.current_registry_view(now()).unwrap();
    assert_eq!(reopened.receipt(), expected_receipt);
    assert_eq!(
        reopened.receipt().head_digest,
        published.head.witness.head_digest
    );
    drop(reopened);
    drop(reader);

    let mut owner = cells.owner([33; 32], 5, 1);
    owner
        .admit_source(
            config,
            published.selection.clone(),
            File::open(&published.snapshot).unwrap(),
            File::open(&published.payload).unwrap(),
        )
        .unwrap();
    let readback = owner.verify_complete(&cells.store).unwrap();
    assert_eq!(readback.observation().receipt(), expected_receipt);
    assert_eq!(
        readback.observation().raw_descriptor_digest(),
        published.manifest.content_digest
    );
    assert_eq!(
        readback.observation().plan_commitment(),
        cells.plan.commitment()
    );
    assert_eq!(owner.source_usage().current_queries, 5);
    assert_eq!(owner.source_usage().returned_readbacks, 1);
    assert_eq!(owner.readback_usage().unwrap().attempts, 1);
    assert_eq!(
        owner.readback_usage().unwrap().reserved_bytes,
        cells.plan.transport().payload_bytes()
    );
    assert_eq!(owner.deadline(), cells.deadline);
    assert!(!owner.is_closed());
}
