// Extra tests for the composed owner, appended only to its private test module.
#[test]
fn bridge_drain_blocks_preparation_and_publication_even_after_restart() {
    let Fixture {
        directory,
        owner,
        withdrawals,
        request,
        before,
        after,
    } = fixture();
    let scope = withdrawals.scope_digest().fixture("scope");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&signer(), scope),
        writer_lease: lease(&signer(), scope),
        required_current_head: Some(before.clone()),
        withdrawal_registry: withdrawals,
        storage_binding: before.binding,
        now: 20,
    };
    drop(owner);
    for restart in [false, true] {
        let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open");
        if !restart {
            let prepared = service
                .prepare_dataset_revocation(&request, 20)
                .fixture("preview");
            assert_eq!(prepared.summary().after_head, after.witness.head_digest);
            service.begin_drain_durable().fixture("stop");
        }
        assert!(matches!(
            service.prepare_dataset_revocation(&request, 20),
            Err(LearningArtifactOwnerServiceError::ShuttingDown)
        ));
        assert!(matches!(
            service.publish_dataset_revocation(request.clone(), after.clone(), 20),
            Err(LearningArtifactOwnerServiceError::ShuttingDown)
        ));
        assert_eq!(
            service.registry().snapshot().head_digest,
            before.witness.head_digest
        );
        assert!(service.recovery_required().is_none());
    }
}

#[cfg(unix)]
#[test]
fn bridge_retry_checks_the_original_registry_and_witness_files() {
    use std::os::unix::fs::PermissionsExt;
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        after,
        ..
    } = fixture();
    let (receipt, retry) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, 20)
        .fixture("commit");
    assert!(!retry);
    let registry = receipt.registry_receipt;
    let snapshot = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        registry.head_digest, registry.file_digest
    ));
    let witness = directory
        .path()
        .join(LearningArtifactOwnerHost::witness_path(
            after.witness.generation,
            receipt.witness_receipt.witness_digest,
        ));
    for path in [snapshot, witness] {
        let original = fs::metadata(&path).fixture("metadata").permissions();
        let mode = original.mode();
        fs::set_permissions(&path, fs::Permissions::from_mode(mode | 0o040)).fixture("change");
        assert!(matches!(
            owner.publish_dataset_revocation(&request, &after, &withdrawals, 20),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
        fs::set_permissions(&path, original).fixture("restore");
        let (same, replayed) = owner
            .publish_dataset_revocation(&request, &after, &withdrawals, 20)
            .fixture("exact retry");
        assert!(replayed);
        assert_eq!(same, receipt);
    }
}
