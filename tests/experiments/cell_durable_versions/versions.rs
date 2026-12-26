//! Separate process per phase, using only M09 public interfaces.
//! Fixture derived from the project's version_retention/tests.rs.
//! A single shared environment and two disjoint model objects fill three slots.
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    path::Path,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(10)
}
fn identity(tag: u8, seed: u8) -> CellDigestV1 {
    Sha256::digest([0xc3, tag, seed]).into()
}

fn config(slots: u64) -> CellVersionRetentionConfigV3 {
    CellVersionRetentionConfigV3 {
        retention: CellRetentionConfigV1 {
            store_id: [73; 32],
            capacity_bytes: slots * 4096,
            maximum_obligations: 64,
        },
        maximum_versions: 32,
        maximum_metadata_bytes: 64 << 20,
    }
}

fn cache(path: &Path) -> CellStoreV1 {
    CellStoreV1::open(
        path,
        CellCacheConfigV4 {
            max_database_bytes: 64 << 20,
            max_logical_bytes: 32 << 20,
            max_chunk_rows: 128,
            max_manifest_rows: 64,
        },
    )
    .unwrap()
}

fn make_contract(source: Option<&CellStoreV1>, seed: u8) -> CellVersionRetentionContractV3 {
    let context = |runtime| CellContextV1 {
        family: "durable-version-owner".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    };
    let make = |ctx: CellContextV1, byte: u8| {
        let bytes = vec![byte; if byte == 90 { 128 } else { 4080 }];
        let digest: CellDigestV1 = Sha256::digest(&bytes).into();
        // Encode the expected one-chunk TCM1 separately from the original packer.
        let mut wire = b"TCM1".to_vec();
        wire.push(ctx.family.len() as u8);
        wire.extend_from_slice(ctx.family.as_bytes());
        for value in [ctx.base, ctx.parent, ctx.tokenizer, ctx.layout, ctx.runtime] {
            wire.extend_from_slice(&value);
        }
        wire.extend_from_slice(&(bytes.len() as u64).to_be_bytes());
        wire.extend_from_slice(&digest);
        wire.extend_from_slice(&16384u32.to_be_bytes());
        wire.extend_from_slice(&1u32.to_be_bytes());
        wire.extend_from_slice(&(bytes.len() as u32).to_be_bytes());
        wire.extend_from_slice(&digest);
        let manifest = CellManifestV1::decode(&wire).unwrap();
        if let Some(cache) = source {
            let name = Path::new("packer-input");
            assert!(!name.exists());
            fs::write(name, &bytes).unwrap();
            assert_eq!(cache.pack_file(name, ctx, 16384).unwrap(), manifest);
            fs::remove_file(name).unwrap();
        }
        manifest
    };
    let env = make(context(identity(90, 90)), 90);
    let file = |manifest: &CellManifestV1, name: &str, role| CellClosureFileV1 {
        path: name.into(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies: vec![],
    };
    let environment = CellReleaseClosureV1::new(
        env.context().clone(),
        11,
        [51; 32],
        vec![0],
        vec![file(&env, "runtime.bin", CellFileRoleV1::Configuration)],
    )
    .unwrap();
    let model = make(context(environment.id()), seed.wrapping_add(1));
    let closure = CellReleaseClosureV1::new(
        model.context().clone(),
        17 + u64::from(seed),
        [52; 32],
        vec![0],
        vec![file(&model, "base.bin", CellFileRoleV1::Base)],
    )
    .unwrap();
    let pin = |closure: &CellReleaseClosureV1, role| CellVersionLoaderPinV3 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: 4096,
        max_chunks: 4,
    };
    let model_pin = pin(&closure, CellFileRoleV1::Base);
    let env_pin = pin(&environment, CellFileRoleV1::Configuration);
    let mut manifests = vec![model, env];
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(
        CellModelReleaseRootV1::new(closure, vec![]).unwrap(),
        environment,
        manifests,
    )
    .unwrap();
    let objects = version
        .manifests()
        .iter()
        .map(|manifest| {
            let key = if manifest.size() == 128 { 90 } else { seed };
            CellRetentionContractV1 {
                operation: identity(10, key),
                funding_operation: identity(20, key),
                manifest: manifest.clone(),
                retain_from_height: 10,
                retain_until_height: 120,
                maximum_repair_bytes: 4 * manifest.size(),
                successor: None,
            }
        })
        .collect();
    CellVersionRetentionContractV3 {
        operation: identity(1, seed),
        funding_operation: identity(2, seed),
        responsible_owner: [41; 32],
        failure_domain: [42; 32],
        replica_index: 0,
        required_replicas: 1,
        retain_from_height: 10,
        retain_until_height: 100,
        repair_deadline_height: 90,
        version,
        model: model_pin,
        environment: env_pin,
        tensor_model: None,
        snapshot: None,
        objects,
    }
}

fn reserve(store: &mut CellVersionRetentionStoreV3, contract: &CellVersionRetentionContractV3) {
    let anchor = store.anchor(deadline()).unwrap();
    store
        .reserve_version(contract.clone(), anchor, deadline())
        .unwrap();
}

fn read(
    store: &mut CellVersionRetentionStoreV3,
    contract: &CellVersionRetentionContractV3,
    seed: u8,
    path: &Path,
) {
    assert!(!path.exists());
    let dest = cache(path);
    let r = store
        .verify_version(contract.operation, deadline())
        .unwrap();
    assert_eq!(r.version, contract.version.commitment());
    let p = store
        .populate_cache(contract.operation, &dest, deadline())
        .unwrap();
    assert!(p.acknowledged && !p.retired);
    assert_eq!(p.version, r.version);
    let model = contract.model.loader_context();
    let environment = contract.environment.loader_context();
    let expected = CellVersionLoaderContextV1 {
        commitment: contract.version.commitment(),
        model: &model,
        environment: &environment,
    };
    let full = contract
        .version
        .verify_cached(
            &dest,
            &expected,
            CellReleaseLimitsV1 {
                max_payload_bytes: 4208,
                max_chunks: 2,
                deadline: deadline(),
            },
        )
        .unwrap();
    assert_eq!(
        (full.manifests, full.chunks, full.payload_bytes),
        (2, 2, 4208)
    );
    for m in contract.version.manifests() {
        let byte = if m.size() == 128 { 90 } else { seed + 1 };
        assert_eq!(
            dest.chunk(m.payload_sha256()).unwrap().unwrap(),
            vec![byte; m.size() as usize]
        );
    }
}
fn main() {
    let phase: u8 = env::args().nth(1).unwrap().parse().unwrap();
    let directory = env::current_dir().unwrap().join("owner");
    let path = directory.as_path();
    let pin = Path::new("last-anchor");
    let a = make_contract(None, 1);
    let b = make_contract(None, 2);
    assert_ne!(a.version.commitment(), b.version.commitment());
    assert_eq!(a.environment, b.environment);
    assert_ne!(a.model, b.model);
    let cfg = config(3);
    let mut s = if phase == 1 {
        assert!(!pin.exists());
        CellVersionRetentionStoreV3::create(path, cfg).unwrap()
    } else {
        let anchor = CellVersionCatalogAnchorV3::decode(&fs::read(pin).unwrap()).unwrap();
        let store = CellVersionRetentionStoreV3::open(path, cfg, anchor).unwrap();
        assert_eq!(store.anchor(deadline()).unwrap(), anchor);
        store
    };
    let reconcile = |store: &mut CellVersionRetentionStoreV3, op| {
        let r = store
            .reconcile_version(op, deadline(), &mut || Ok(()))
            .unwrap();
        assert!(r.acknowledged && !r.retired);
    };
    let model_a = identity(10, 1);
    let model_b = identity(10, 2);
    let shared = identity(10, 90);
    let mut reads = 0;
    if phase >= 3 {
        assert!(!Path::new("publisher-a").exists());
    }
    if phase >= 4 {
        assert!(!Path::new("publisher-b").exists());
    }
    match phase {
        1 => {
            fs::create_dir("publisher-a").unwrap();
            let src = cache(Path::new("publisher-a/cache.sqlite"));
            assert_eq!(make_contract(Some(&src), 1), a);
            reserve(&mut s, &a);
            s.acknowledge_member(a.operation, model_a, &src, deadline())
                .unwrap();
            assert!(s.verify_version(a.operation, deadline()).is_err());
        }
        2 => {
            assert!(s.verify_version(a.operation, deadline()).is_err());
            let src = CellStoreV1::open_read_only(Path::new("publisher-a/cache.sqlite")).unwrap();
            s.acknowledge_member(a.operation, shared, &src, deadline())
                .unwrap();
            // No complete release acknowledgement has been recorded yet.
            assert!(s.verify_version(a.operation, deadline()).is_err());
        }
        3 => {
            reconcile(&mut s, a.operation);
            read(&mut s, &a, 1, Path::new("copy-a.sqlite"));
            reads += 1;
            fs::create_dir("publisher-b").unwrap();
            let src = cache(Path::new("publisher-b/cache.sqlite"));
            assert_eq!(make_contract(Some(&src), 2), b);
            reserve(&mut s, &b);
            s.acknowledge_member(b.operation, model_b, &src, deadline())
                .unwrap();
            assert!(s.verify_version(b.operation, deadline()).is_err());
        }
        4 => {
            reconcile(&mut s, b.operation);
            read(&mut s, &a, 1, Path::new("copy-b.sqlite"));
            read(&mut s, &b, 2, Path::new("copy-c.sqlite"));
            reads += 2;
        }
        5 => {
            let prior = s.inventory(150, deadline()).unwrap();
            assert_eq!(prior.usage.expired_unretired_versions, 2);
            s.retire_version(a.operation, 150, deadline()).unwrap();
            assert!(
                s.retire_object(model_a, 150, None, deadline())
                    .unwrap()
                    .retired
            );
            let before = s.inventory(150, deadline()).unwrap();
            assert!(matches!(
                s.retire_object(shared, 150, None, deadline()),
                Err(CellErrorV1::Invalid(
                    "version retention object reachable from protected duty"
                ))
            ));
            let after = s.inventory(150, deadline()).unwrap();
            assert_eq!(before.anchor, after.anchor);
            assert_eq!(before.usage, after.usage);
            assert_eq!((before.protected.len(), after.protected.len()), (1, 1));
            assert_eq!(before.protected[0].contract, b);
            assert_eq!(after.protected[0].contract, b);
        }
        6 => {
            assert!(s.verify_version(a.operation, deadline()).is_err());
            read(&mut s, &b, 2, Path::new("copy-d.sqlite"));
            reads += 1;
            s.retire_version(b.operation, 150, deadline()).unwrap();
            assert_eq!(
                s.inventory(150, deadline())
                    .unwrap()
                    .usage
                    .retired_version_occupied_bytes,
                8192
            );
            for op in [model_b, shared] {
                assert!(s.retire_object(op, 150, None, deadline()).unwrap().retired);
            }
        }
        7 => {
            for op in [a.operation, b.operation] {
                assert!(s.verify_version(op, deadline()).is_err());
            }
        }
        _ => panic!("phase out of range"),
    }
    let inv = s
        .inventory(if phase < 5 { 20 } else { 150 }, deadline())
        .unwrap();
    let u = inv.usage;
    assert_eq!(u.repair_bytes_committed, 0);
    assert_eq!(inv.anchor, s.anchor(deadline()).unwrap());
    fs::write(pin, inv.anchor.encode()).unwrap();
    println!(
        "{}",
        json!({"phase":phase,"generation":inv.anchor.generation(),"protected":u.protected_versions,
    "pending":u.pending_versions,"active":u.active_versions,"expired":u.expired_unretired_versions,
    "historical_objects":u.historical_objects,"historical_versions":u.historical_versions,
    "occupied":u.occupied_bytes,"promised":u.promised_unallocated_bytes,"copied":u.initial_copy_bytes_committed,
    "readbacks":reads})
    );
}
