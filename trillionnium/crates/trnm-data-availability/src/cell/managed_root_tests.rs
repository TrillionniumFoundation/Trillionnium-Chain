use super::*;
use crate::cell::{CellChunkV1, CellContextV1, CellManifestV1};
use sha2::{Digest, Sha256};
use std::time::Duration;

fn limits() -> CellManagedRootConfigV1 {
    CellManagedRootConfigV1 {
        max_caches: 4,
        max_database_bytes: 4 * 262144,
        max_materialized_bytes: 65536,
        max_owned_bytes: 8 * 1024 * 1024,
    }
}
fn cache() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 262144,
        max_logical_bytes: 131072,
        max_chunk_rows: 8,
        max_manifest_rows: 8,
    }
}
fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}
fn context() -> CellContextV1 {
    CellContextV1 {
        family: "managed-functional".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    }
}
fn create(config: CellManagedRootConfigV1) -> (tempfile::TempDir, CellManagedRootV1) {
    let tmp = tempfile::tempdir().unwrap();
    let owner =
        CellManagedRootV1::create(&tmp.path().join("owner"), config, Some(0), deadline()).unwrap();
    (tmp, owner)
}
fn packed(tmp: &Path, store: &CellStoreV1) -> CellManifestV1 {
    let input = tmp.join("original-input");
    fs::write(&input, vec![37u8; 10664]).unwrap();
    store.pack_file(&input, context(), 16384).unwrap()
}
fn reason<T>(result: CellResultV1<T>, expected: &'static str) {
    match result {
        Err(CellErrorV1::Invalid(actual)) => assert_eq!(actual, expected),
        Err(error) => panic!("unexpected failure: {error}"),
        Ok(_) => panic!("expected refusal: {expected}"),
    }
}

#[test]
fn managed_reopen_preserves_original_bytes_and_cache_registration_is_idempotent() {
    let config = CellManagedRootConfigV1 {
        max_caches: 1,
        ..limits()
    };
    let (tmp, owner) = create(config);
    let manifest = {
        let store = owner.open_cache("alpha", cache()).unwrap();
        packed(tmp.path(), &store)
    };
    let original = owner.usage().unwrap();
    {
        let store = owner.open_cache("alpha", cache()).unwrap();
        assert_eq!(
            store.manifest(manifest.id()).unwrap(),
            Some(manifest.clone())
        );
        store.verify_complete(&manifest).unwrap();
    }
    assert_eq!(owner.usage().unwrap().registered_caches, 1);
    assert_eq!(
        owner.usage().unwrap().reserved_database_bytes,
        original.reserved_database_bytes
    );
    reason(
        owner.open_cache("beta", cache()),
        "managed cache count exhausted",
    );
    assert!(!owner.cache_path("beta").unwrap().parent().unwrap().exists());
    let root = owner.root().to_owned();
    drop(owner);
    reason(
        CellManagedRootV1::open(
            &root,
            CellManagedRootConfigV1 {
                max_caches: 2,
                ..config
            },
            Some(0),
            deadline(),
        ),
        "managed immutable root identity/config",
    );
    let owner = CellManagedRootV1::open(&root, config, Some(0), deadline()).unwrap();
    let store = owner.open_cache("alpha", cache()).unwrap();
    store.verify_complete(&manifest).unwrap();
    assert_eq!(
        fs::read(tmp.path().join("original-input")).unwrap(),
        vec![37u8; 10664]
    );
}

#[test]
fn managed_joint_admission_refuses_database_or_output_exhaustion_before_registration() {
    // Finite metadata boundary: no large on-disk population is needed.
    output_slots(10921, true).unwrap();
    output_slots(10922, false).unwrap();
    reason(
        output_slots(10922, true),
        "managed output registration slots exhausted",
    );
    reason(
        output_slots(usize::MAX, true),
        "managed output registration slots exhausted",
    );
    let config = CellManagedRootConfigV1 {
        max_database_bytes: 524288,
        max_materialized_bytes: 16384,
        ..limits()
    };
    let (_tmp, owner) = create(config);
    drop(owner.open_cache("alpha", cache()).unwrap());
    reason(
        owner.admit(
            "beta",
            CellCacheConfigV4 {
                max_database_bytes: 524288,
                ..cache()
            },
            None,
        ),
        "managed total database budget exhausted",
    );
    reason(
        owner.admit("beta", cache(), Some(("too_large", 16385))),
        "managed materialization budget exhausted",
    );
    assert!(!owner.cache_path("beta").unwrap().parent().unwrap().exists());
    assert!(!owner
        .output_path("too_large")
        .unwrap()
        .parent()
        .unwrap()
        .exists());
    assert_eq!(owner.usage().unwrap().registered_caches, 1);
    assert_eq!(owner.usage().unwrap().reserved_materialized_bytes, 0);
    let before = fs::read(owner.root().join(CONFIG)).unwrap();
    reason(
        owner.open_cache(
            "alpha",
            CellCacheConfigV4 {
                max_manifest_rows: 9,
                ..cache()
            },
        ),
        "managed immutable cache config",
    );
    assert_eq!(fs::read(owner.root().join(CONFIG)).unwrap(), before);
}

#[test]
fn managed_real_materialization_and_explicit_release_free_only_registered_bytes() {
    let config = limits();
    let (tmp, mut owner) = create(config);
    owner
        .admit("alpha", cache(), Some(("first", 10664)))
        .unwrap();
    let output = owner.reserve_output("first", 10664).unwrap();
    {
        let store = owner.open_cache("alpha", cache()).unwrap();
        let manifest = packed(tmp.path(), &store);
        store.materialize(&manifest, &output).unwrap();
        owner.finish_output("first").unwrap();
        assert_eq!(fs::read(&output).unwrap(), vec![37u8; 10664]);
    }
    assert_eq!(owner.usage().unwrap().reserved_materialized_bytes, 10664);
    reason(
        owner.reserve_output("first", 10664),
        "managed output operation already reserved",
    );
    assert!(owner.release_output("first").unwrap());
    assert!(!owner.release_output("first").unwrap());
    assert!(!output.exists());
    assert!(owner.release_cache("alpha").unwrap());
    assert!(!owner.release_cache("alpha").unwrap());
    let root = owner.root().to_owned();
    drop(owner);
    let owner = CellManagedRootV1::open(&root, config, Some(0), deadline()).unwrap();
    let usage = owner.usage().unwrap();
    assert_eq!(
        (
            usage.registered_caches,
            usage.reserved_database_bytes,
            usage.reserved_materialized_bytes
        ),
        (0, 0, 0)
    );
    drop(owner.open_cache("replacement", cache()).unwrap());
    assert_eq!(owner.usage().unwrap().registered_caches, 1);
    assert_eq!(
        fs::read(tmp.path().join("original-input")).unwrap(),
        vec![37u8; 10664]
    );
}

#[test]
fn managed_failed_materialization_keeps_reservation_and_unknown_partial_on_reopen() {
    let config = CellManagedRootConfigV1 {
        max_materialized_bytes: 16384,
        ..limits()
    };
    let (_tmp, mut owner) = create(config);
    owner
        .admit("alpha", cache(), Some(("failed", 16384)))
        .unwrap();
    let output = owner.reserve_output("failed", 16384).unwrap();
    {
        let store = owner.open_cache("alpha", cache()).unwrap();
        let raw = vec![99u8; 8192];
        let digest = Sha256::digest(&raw).into();
        let manifest = CellManifestV1::new(
            context(),
            8192,
            digest,
            16384,
            vec![CellChunkV1 {
                size: 8192,
                sha256: digest,
            }],
        )
        .unwrap();
        store
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
        assert!(matches!(
            store.materialize(&manifest, &output),
            Err(CellErrorV1::Unavailable)
        ));
        assert!(!output.exists());
    }
    // Explicit fault fixture: an interrupted filesystem cleanup leaves one
    // bounded partial. This is not a deployed failure or a performance sample.
    let partial = output
        .parent()
        .unwrap()
        .join(".trnm-cell-interrupted.partial");
    fs::write(&partial, b"retained original partial").unwrap();
    let original_record = fs::read(owner.parent(true).join("failed.record-v1")).unwrap();
    reason(
        owner.release_output("failed"),
        "managed unresolved partial or foreign file",
    );
    assert_eq!(fs::read(&partial).unwrap(), b"retained original partial");
    assert_eq!(
        fs::read(owner.parent(true).join("failed.record-v1")).unwrap(),
        original_record
    );
    let root = owner.root().to_owned();
    drop(owner);
    let owner = CellManagedRootV1::open(&root, config, Some(0), deadline()).unwrap();
    assert_eq!(owner.usage().unwrap().reserved_materialized_bytes, 16384);
    reason(
        owner.reserve_output("next", 1),
        "managed materialization budget exhausted",
    );
    reason(
        owner.reserve_output("failed", 16384),
        "managed output operation already reserved",
    );
}

#[test]
fn managed_root_uses_the_existing_runtime_scope_lock_and_unknown_cost_refuses() {
    let config = limits();
    let (tmp, owner) = create(config);
    reason(
        CellManagedRootV1::open(owner.root(), config, Some(0), deadline()),
        "runtime scope owner busy",
    );
    reason(
        runtime_root::scope_lock(owner.root()),
        "runtime scope owner busy",
    );
    let root = owner.root().to_owned();
    drop(owner);
    reason(
        CellManagedRootV1::open(&root, config, None, deadline()),
        "managed unresolved owned cost",
    );
    let new = tmp.path().join("unknown");
    reason(
        CellManagedRootV1::create(&new, config, None, deadline()),
        "managed unresolved owned cost",
    );
    assert!(!new.exists());
    let runtime_lock = runtime_root::scope_lock(&root).unwrap();
    reason(
        CellManagedRootV1::open(&root, config, Some(0), deadline()),
        "runtime scope owner busy",
    );
    drop(runtime_lock);
    assert!(CellManagedRootV1::open(&root, config, Some(0), deadline()).is_ok());
}

#[test]
fn managed_census_accounts_for_multiple_databases_existing_partial_and_outstanding() {
    let config = limits();
    let (_tmp, owner) = create(config);
    drop(owner.open_cache("alpha", cache()).unwrap());
    drop(owner.open_cache("beta", cache()).unwrap());
    let output = owner.reserve_output("partial", 16384).unwrap();
    let before = owner.usage().unwrap();
    fs::write(
        output.parent().unwrap().join(".trnm-cell-held.partial"),
        vec![61u8; 8192],
    )
    .unwrap();
    let after = owner.usage().unwrap();
    assert_eq!(after.registered_caches, 2);
    assert_eq!(after.reserved_database_bytes, 524288);
    assert_eq!(
        after.reserved_materialized_bytes,
        before.reserved_materialized_bytes
    );
    assert!(after.census_bytes >= before.census_bytes + 8192);
    assert!(after.projected_peak_bytes >= before.projected_peak_bytes + 8192);
    let root = owner.root().to_owned();
    let config_bytes = fs::read(root.join(CONFIG)).unwrap();
    drop(owner);
    reason(
        CellManagedRootV1::open(&root, config, Some(config.max_owned_bytes), deadline()),
        "managed same-owner peak admission",
    );
    assert_eq!(fs::read(root.join(CONFIG)).unwrap(), config_bytes);
    let mut release = CellManagedRootV1::open_for_release(
        &root,
        config,
        Some(config.max_owned_bytes),
        deadline(),
    )
    .unwrap();
    assert!(!release.usage().unwrap().within_configured_limits);
    assert!(release.release_cache("alpha").unwrap());
    let remaining = release.usage().unwrap();
    assert_eq!(remaining.registered_caches, 1);
    assert_eq!(remaining.reserved_database_bytes, 262144);
    assert_eq!(remaining.reserved_materialized_bytes, 16384);
    assert!(!remaining.within_configured_limits);
    assert!(root.join("caches/beta/cache.db").exists());
    assert_eq!(
        fs::read(root.join("outputs/partial/.trnm-cell-held.partial")).unwrap(),
        vec![61u8; 8192]
    );
    drop(release);
    reason(
        CellManagedRootV1::open(&root, config, Some(config.max_owned_bytes), deadline()),
        "managed same-owner peak admission",
    );
    assert!(CellManagedRootV1::open(&root, config, Some(0), deadline()).is_ok());
}

#[test]
fn managed_release_refuses_replaced_file_and_reopen_refuses_replaced_registry_parent() {
    let config = limits();
    let (tmp, mut owner) = create(config);
    drop(owner.open_cache("alpha", cache()).unwrap());
    let db = owner.cache_path("alpha").unwrap();
    let original_db = tmp.path().join("original-cache.db");
    fs::rename(&db, &original_db).unwrap();
    fs::copy(&original_db, &db).unwrap();
    let replacement = fs::read(&db).unwrap();
    reason(
        owner.open_cache("alpha", cache()),
        "managed registered cache file identity",
    );
    reason(
        owner.release_cache("alpha"),
        "managed registered file identity",
    );
    assert_eq!(fs::read(&db).unwrap(), replacement);
    assert!(original_db.exists());
    let root = owner.root().to_owned();
    drop(owner);
    fs::rename(root.join("caches"), tmp.path().join("retained-caches")).unwrap();
    fs::DirBuilder::new()
        .mode(0o700)
        .create(root.join("caches"))
        .unwrap();
    reason(
        CellManagedRootV1::open(&root, config, Some(0), deadline()),
        "managed immutable root identity/config",
    );
    reason(
        CellManagedRootV1::open_for_release(&root, config, Some(0), deadline()),
        "managed immutable root identity/config",
    );
    assert!(tmp.path().join("retained-caches/alpha/cache.db").exists());
}

#[test]
fn managed_durable_release_retry_does_not_recreate_deleted_directory_or_cross_root() {
    let config = limits();
    let (tmp, mut owner) = create(config);
    drop(owner.open_cache("alpha", cache()).unwrap());
    let (dir, record, _) = owner.paths("alpha", false).unwrap();
    // Crash-state fixture: physical deletion completed but immutable charge
    // remains. Release must sync absence before removing that final charge.
    fs::remove_dir_all(&dir).unwrap();
    assert!(record.exists());
    assert_eq!(owner.usage().unwrap().registered_caches, 1);
    assert!(owner.release_cache("alpha").unwrap());
    assert!(!record.exists());
    assert!(!dir.exists());
    let neighbor = tmp.path().join("neighbor");
    fs::write(&neighbor, b"other owner's bytes").unwrap();
    reason(owner.release_cache("../neighbor"), "managed entry basename");
    assert_eq!(fs::read(&neighbor).unwrap(), b"other owner's bytes");
    assert!(!owner.release_cache("alpha").unwrap());
}

#[test]
fn managed_fresh_init_never_adopts_existing_directory_and_output_overrun_stays_charged() {
    let config = limits();
    let (tmp, owner) = create(config);
    let root = owner.root().to_owned();
    let original_config = fs::read(root.join(CONFIG)).unwrap();
    reason(
        CellManagedRootV1::open(
            &root,
            config,
            Some(0),
            Instant::now()
                .checked_sub(Duration::from_millis(1))
                .unwrap(),
        ),
        "managed original deadline",
    );
    assert!(CellManagedRootV1::create(&root, config, Some(0), deadline()).is_err());
    assert_eq!(fs::read(root.join(CONFIG)).unwrap(), original_config);
    let output = owner.reserve_output("overrun", 4).unwrap();
    fs::write(&output, b"too many bytes").unwrap();
    reason(
        owner.finish_output("overrun"),
        "managed output declared bound",
    );
    assert!(owner.parent(true).join("overrun.record-v1").exists());
    assert_eq!(fs::read(&output).unwrap(), b"too many bytes");
    assert!(tmp.path().join("owner").exists());
}
