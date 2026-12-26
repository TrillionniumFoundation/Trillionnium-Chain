//! Native localhost integration of two pinned model versions across three
//! incomplete SQLite stores. These synthetic providers share one host. A
//! verified tensor read grants no CURRENT selection, custody or execution.
//! From the repository root run python3 tests/experiments/cell_rolling_release/run.py

use std::{
    collections::BTreeSet,
    fs, io,
    net::{TcpListener, TcpStream},
    path::{Path, PathBuf},
    sync::atomic::AtomicBool,
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    CellBep52PeerUsageV1, CellBep52ReleaseLimitsV2, CellBep52ReleasePlanV2,
    CellBep52ReleaseSessionV2, CellBep52StorageBindingV2, CellCacheConfigV4, CellClosureFileV1,
    CellContentReadSessionV2, CellContextV1, CellErrorV1, CellFileRoleV1, CellLoaderContextV1,
    CellManifestV1, CellModelReleaseRootV1, CellReleaseClosureV1, CellReleaseLimitsV1,
    CellReleaseSnapshotLoaderContextV1, CellReleaseSnapshotV1, CellResidencyConfigV1,
    CellResidencyV1, CellResultV1, CellStoreV1, CellTensorContractV1, CellTensorDTypeV1,
    CellTensorFileV1, CellTensorModelManifestV1, CellTensorSpecV1, CellVersionContentV2,
    CellVersionLoaderContextV1, CellVersionManifestV1,
};

const ELEMENTS: u64 = 8193;
const PIECE: u32 = 16384;
const RULES: &[u8] = br#"{"format":"exact-dense-fixture-v1","weights":"base.safetensors"}"#;

// A single value changes in the short final piece. The tensor schema stays
// fixed while generation, lineage, content and snapshot pins all change.
fn snapshot(
    store: &CellStoreV1,
    directory: &Path,
    parent: Option<&CellModelReleaseRootV1>,
    last: f32,
) -> CellReleaseSnapshotV1 {
    let header = br#"{"weight":{"dtype":"F32","shape":[8193],"data_offsets":[0,32772]}}"#;
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend_from_slice(header);
    for index in 0..ELEMENTS - 1 {
        bytes.extend_from_slice(&(index as f32).to_le_bytes());
    }
    bytes.extend_from_slice(&last.to_le_bytes());
    let mut manifests = Vec::new();
    let mut pack = |name: &str, payload: &[u8], context: &CellContextV1, role, dependencies| {
        let path = directory.join(name);
        fs::write(&path, payload).unwrap();
        let manifest = store.pack_file(&path, context.clone(), PIECE).unwrap();
        let file = CellClosureFileV1 {
            path: name.to_owned(),
            role,
            manifest: manifest.id(),
            payload_bytes: manifest.size(),
            payload_sha256: manifest.payload_sha256(),
            dependencies,
        };
        manifests.push(manifest);
        file
    };
    let context = CellContextV1 {
        family: "rolling-release-test".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime: [5; 32],
    };
    let runtime = pack(
        "runtime.bin",
        b"explicit-test-runtime",
        &context,
        CellFileRoleV1::Configuration,
        vec![],
    );
    let env =
        CellReleaseClosureV1::new(context.clone(), 1, [6; 32], vec![0], vec![runtime]).unwrap();
    let model = CellContextV1 {
        runtime: env.id(),
        ..context
    };
    let files = vec![
        pack(
            "base.safetensors",
            &bytes,
            &model,
            CellFileRoleV1::Base,
            vec![1, 2],
        ),
        pack(
            "rules.json",
            RULES,
            &model,
            CellFileRoleV1::Configuration,
            vec![],
        ),
        pack(
            "tokenizer.json",
            br#"{"vocabulary":["yes","no"]}"#,
            &model,
            CellFileRoleV1::Tokenizer,
            vec![],
        ),
    ];
    let generation = parent.map_or(2, |p| p.closure().selected_generation() + 1);
    let closure = CellReleaseClosureV1::new(model, generation, [7; 32], vec![0], files).unwrap();
    let lineage = parent.into_iter().map(CellModelReleaseRootV1::id).collect();
    let root = CellModelReleaseRootV1::new(closure, lineage).unwrap();
    if let Some(parent) = parent {
        root.verify_parent_roots(std::slice::from_ref(parent))
            .unwrap();
    }
    let contract = CellTensorContractV1::new(
        root.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weight".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![ELEMENTS],
            }],
        }],
    )
    .unwrap();
    let tensors = CellTensorModelManifestV1::new(root.clone(), contract).unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(root, env, manifests).unwrap();
    CellReleaseSnapshotV1::new(version, tensors, 1, [8; 32]).unwrap()
}

// All admission inputs come from the locally staged publisher snapshot.
// Provider bytes and candidate endpoint lists cannot change these pins.
fn owner(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 1 << 20,
        max_chunks: 16,
    }
}

fn owners(snapshot: &CellReleaseSnapshotV1) -> (CellLoaderContextV1, CellLoaderContextV1) {
    (
        owner(
            snapshot.version().model().closure(),
            vec![
                CellFileRoleV1::Base,
                CellFileRoleV1::Configuration,
                CellFileRoleV1::Tokenizer,
            ],
        ),
        owner(
            snapshot.version().environment(),
            vec![CellFileRoleV1::Configuration],
        ),
    )
}

fn owner_expected<'a>(
    snapshot: &CellReleaseSnapshotV1,
    model: &'a CellLoaderContextV1,
    environment: &'a CellLoaderContextV1,
) -> CellReleaseSnapshotLoaderContextV1<'a> {
    CellReleaseSnapshotLoaderContextV1 {
        snapshot: snapshot.commitment(),
        composition_profile: snapshot.composition_profile(),
        version: CellVersionLoaderContextV1 {
            commitment: snapshot.version().commitment(),
            model,
            environment,
        },
    }
}

fn config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}

fn plan(
    store: &CellStoreV1,
    snapshot: &CellReleaseSnapshotV1,
    deadline: Instant,
) -> CellBep52ReleasePlanV2 {
    let bindings = snapshot
        .version()
        .manifests()
        .iter()
        .map(|manifest| {
            CellBep52StorageBindingV2::from_pinned_store(
                manifest,
                manifest.id(),
                manifest.context(),
                store,
                CellReleaseLimitsV1 {
                    max_payload_bytes: manifest.size(),
                    max_chunks: manifest.chunks().len() as u64,
                    deadline,
                },
            )
            .unwrap()
        })
        .collect();
    let (model, environment) = owners(snapshot);
    let expected = owner_expected(snapshot, &model, &environment);
    CellBep52ReleasePlanV2::new(snapshot.version().clone(), &expected.version, bindings).unwrap()
}

fn limits(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
    CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 4,
        max_received_bytes: 1 << 20,
        max_sent_bytes: 1 << 20,
        max_messages: 4000,
        max_readback_bytes: plan.payload_bytes(),
        max_readback_chunks: plan.chunks(),
        max_readback_attempts: 1,
    }
}

fn accept_until(listener: &TcpListener, deadline: Instant) -> CellResultV1<TcpStream> {
    loop {
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                if Instant::now() >= deadline {
                    return Err(CellErrorV1::Invalid("rolling release accept deadline"));
                }
                thread::sleep(Duration::from_millis(1));
            }
            Err(error) => return Err(error.into()),
        }
    }
}

struct Release {
    snapshot: CellReleaseSnapshotV1,
    plan: CellBep52ReleasePlanV2,
    content: CellVersionContentV2,
    last: f32,
}

fn scan(plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellContentReadSessionV2 {
    CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: plan.payload_bytes(),
            max_chunks: plan.chunks(),
            deadline,
        },
        1,
    )
    .unwrap()
}

fn stage(
    source: &CellStoreV1,
    snapshot: CellReleaseSnapshotV1,
    last: f32,
    paths: &[PathBuf; 3],
    deadline: Instant,
) -> Release {
    let plan = plan(source, &snapshot, deadline);
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let content = CellVersionContentV2::capture_cached(
        snapshot.version(),
        source,
        &expected.version,
        &mut scan(&plan, deadline),
    )
    .unwrap();
    // Stable file ordinal, independent of hash order across versions.
    for (domain, path) in paths.iter().enumerate() {
        let target = CellStoreV1::open(path, config()).unwrap();
        for (ordinal, file) in snapshot
            .version()
            .model()
            .closure()
            .files()
            .iter()
            .chain(snapshot.version().environment().files())
            .enumerate()
        {
            if ordinal % paths.len() == domain {
                assert!(target.manifest(file.manifest).unwrap().is_none());
                continue;
            }
            let manifest = source.manifest(file.manifest).unwrap().unwrap();
            target
                .put_manifest(file.manifest, &manifest.encode())
                .unwrap();
            for chunk in manifest.chunks() {
                target
                    .put_chunk(chunk, &source.chunk(chunk.sha256).unwrap().unwrap())
                    .unwrap();
            }
        }
        assert!(content
            .verify_cached(
                &target,
                &expected.version,
                content.commitment(),
                &mut scan(&plan, deadline)
            )
            .is_err());
    }
    Release {
        snapshot,
        plan,
        content,
        last,
    }
}

fn typed_readback(release: &Release, target: &CellStoreV1, deadline: Instant) {
    let snapshot = &release.snapshot;
    let (model, env) = owners(snapshot);
    let expected = owner_expected(snapshot, &model, &env);
    let budget = CellResidencyConfigV1 {
        max_resident_bytes: 1 << 20,
        max_resident_closures: 2,
        max_chunk_references: 16,
    };
    let cancel = AtomicBool::new(false);
    let mut pool = CellResidencyV1::new(budget).unwrap();
    for (closure, owner) in [
        (snapshot.version().model().closure(), &model),
        (snapshot.version().environment(), &env),
    ] {
        pool.prepare_cached(target, closure, owner, deadline, &cancel)
            .unwrap();
    }
    let task = [56; 32];
    let ready = pool
        .admit_local_release_snapshot(task, snapshot, &expected, budget, deadline, &cancel)
        .unwrap();
    ready
        .with_local(task, &expected, |view| {
            let tensor = view.tensors().tensor(0, "weight").unwrap();
            assert_eq!(tensor.shape(), &[ELEMENTS]);
            for index in 0..ELEMENTS - 1 {
                assert_eq!(tensor.read_f32(index).unwrap(), index as f32);
            }
            assert_eq!(tensor.read_f32(ELEMENTS - 1).unwrap(), release.last);
            assert_eq!(view.composition().path(), "rules.json");
            assert!(view
                .composition()
                .chunks()
                .flatten()
                .copied()
                .eq(RULES.iter().copied()));
            assert_eq!(view.version().environment().closure_id(), env.closure_id);
        })
        .unwrap();
}

// Each operation shares one immutable receiver deadline, including final
// readback. The separate strong-content scan and typed admission have
// their own finite budgets, still limited by the same absolute deadline.
fn observe(
    release: &Release,
    target: &CellStoreV1,
    online: &[PathBuf],
    deadline: Instant,
    operation: u8,
) -> (u64, u64, u64) {
    let (model, env) = owners(&release.snapshot);
    let expected = owner_expected(&release.snapshot, &model, &env);
    let plan = &release.plan;
    let pin = plan.commitment();
    let reservation = limits(plan, deadline);
    let mut reader =
        CellBep52ReleaseSessionV2::new([operation; 32], plan, pin, &expected.version, reservation)
            .unwrap();
    let mut bytes = 0;
    let mut pieces = 0;
    let mut sent = 0;
    let mut received = 0;
    let mut sources = BTreeSet::new();
    for (index, binding) in plan.bindings().iter().enumerate() {
        let manifest = binding.manifest();
        let needed = manifest
            .chunks()
            .iter()
            .any(|c| target.chunk(c.sha256).unwrap().is_none());
        let mut endpoints = Vec::new();
        let mut worker = None;
        if needed {
            let path = online
                .iter()
                .find(|path| {
                    CellStoreV1::open_read_only(path)
                        .unwrap()
                        .manifest(manifest.id())
                        .unwrap()
                        .is_some()
                })
                .expect("missing release member")
                .clone();
            sources.insert(path.clone());
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            listener.set_nonblocking(true).unwrap();
            endpoints.push(listener.local_addr().unwrap());
            let serving_plan = plan.clone();
            let snapshot = release.snapshot.clone();
            worker = Some(thread::spawn(
                move || -> CellResultV1<CellBep52PeerUsageV1> {
                    let source = CellStoreV1::open_read_only(&path)?;
                    let (model, env) = owners(&snapshot);
                    let owner = owner_expected(&snapshot, &model, &env);
                    let mut server = CellBep52ReleaseSessionV2::new(
                        [70 + 4 * operation + index as u8; 32],
                        &serving_plan,
                        pin,
                        &owner.version,
                        reservation,
                    )?;
                    server.serve_member(
                        &source,
                        index,
                        pin,
                        &owner.version,
                        accept_until(&listener, deadline)?,
                        *b"-CV2001-seed-peer001",
                    )?;
                    Ok(server.usage().clone())
                },
            ));
        }
        let result = reader.fetch_member(
            target,
            index,
            pin,
            &expected.version,
            &endpoints,
            *b"-CV2001-read-peer001",
        );
        if let Some(worker) = worker {
            let usage = worker.join().unwrap().unwrap();
            sent += usage.sent_bytes;
            received += usage.received_bytes;
        }
        let report = result.unwrap();
        assert_eq!(
            report.cached_chunks + report.downloaded_chunks,
            manifest.chunks().len()
        );
        bytes += report.downloaded_bytes;
        pieces += report.downloaded_chunks as u64;
    }
    assert_eq!(reader.usage().received_bytes, sent);
    assert_eq!(reader.usage().sent_bytes, received);
    let complete = reader
        .verify_complete(target, pin, &expected.version)
        .unwrap();
    assert_eq!(complete.commitment, release.snapshot.version().commitment());
    assert_eq!(complete.payload_bytes, plan.payload_bytes());
    assert_eq!(reader.readback_usage().completed, 1);
    let scan_result = release
        .content
        .verify_cached(
            target,
            &expected.version,
            release.content.commitment(),
            &mut scan(plan, deadline),
        )
        .unwrap();
    assert_eq!(
        scan_result.usage().reserved_payload_bytes,
        plan.payload_bytes()
    );
    typed_readback(release, target, deadline);
    assert!(Instant::now() < deadline);
    let connections = reader.usage().connection_attempts;
    if connections == 4 {
        assert_eq!(sources.len(), 2);
    }
    eprintln!("rolling operation={operation} payload={bytes} chunks={pieces} connections={connections} rx={sent} tx={received} verified={}", complete.payload_bytes);
    (bytes, pieces, connections)
}

#[test]
fn paired_providers_transfer_a_changed_tail_and_reopen_both_pinned_generations_offline() {
    let origin = tempfile::tempdir().unwrap();
    let source = CellStoreV1::open(&origin.path().join("origin.sqlite"), config()).unwrap();
    let providers = tempfile::tempdir().unwrap();
    let paths: [PathBuf; 3] =
        std::array::from_fn(|i| providers.path().join(format!("p{i}.sqlite")));
    let deadline = Instant::now() + Duration::from_secs(30);

    let first = snapshot(&source, origin.path(), None, -2.0);
    let second = snapshot(&source, origin.path(), Some(first.version().model()), 1.25);
    let old = stage(&source, first, -2.0, &paths, deadline);
    let new = stage(&source, second, 1.25, &paths, deadline);
    drop(source);
    origin.close().unwrap();
    assert_ne!(old.plan.commitment(), new.plan.commitment());
    assert_ne!(old.content.commitment(), new.content.commitment());
    let (model, env) = owners(&old.snapshot);
    let stale = owner_expected(&old.snapshot, &model, &env);
    assert!(new.snapshot.verify_for_loader(&stale).is_err());
    let (current_model, current_env) = owners(&new.snapshot);
    let current = owner_expected(&new.snapshot, &current_model, &current_env);
    let tail = new
        .plan
        .bindings()
        .iter()
        .find(|b| b.manifest().chunks().len() == 3)
        .unwrap()
        .manifest()
        .chunks()[2]
        .size as u64;
    for omitted in 0..paths.len() {
        let online: Vec<_> = paths
            .iter()
            .enumerate()
            .filter(|(i, _)| *i != omitted)
            .map(|(_, path)| path.clone())
            .collect();
        let clients = tempfile::tempdir().unwrap();
        let cache = clients.path().join("receiver.sqlite");
        let target = CellStoreV1::open(&cache, config()).unwrap();
        let op = 10 + 4 * omitted as u8;
        assert_eq!(
            observe(&old, &target, &online, deadline, op),
            (old.plan.payload_bytes(), 6, 4)
        );
        assert!(new
            .content
            .verify_cached(
                &target,
                &current.version,
                new.content.commitment(),
                &mut scan(&new.plan, deadline),
            )
            .is_err());
        assert_eq!(
            observe(&new, &target, &online, deadline, op + 1),
            (tail, 1, 1)
        );
        assert_eq!(target.cache_usage().unwrap().chunk_rows, 7);
        drop(target);
        let target = CellStoreV1::open(&cache, config()).unwrap();
        assert_eq!(observe(&new, &target, &[], deadline, op + 2), (0, 0, 0));
        assert_eq!(observe(&old, &target, &[], deadline, op + 3), (0, 0, 0));
    }
}
