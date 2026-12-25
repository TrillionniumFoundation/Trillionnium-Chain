//! Three partial loopback stores, two synthetic TCV1s, RAM-only linear evaluation.
use serde_json::{json, Value};
use std::{
    fs,
    net::{SocketAddr, TcpListener},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;
const B: usize = 16384;
const SIZE: usize = 512;
const RANK: usize = 4;
const CONFIG: &[u8] = b"little-endian f32 row major; f64 accumulators";
const RUNTIME: &[u8] = b"linear-v1: (x@W) + ((x@A)@B)";
const PROFILES: [CellFetchTransportV2; 4] = [
    CellFetchTransportV2::OrderedV1,
    CellFetchTransportV2::RarestFirstV1,
    CellFetchTransportV2::PersistentV2 {
        max_requests: 512,
        max_requests_per_connection: 256,
    },
    CellFetchTransportV2::PersistentRarestFirstV3 {
        max_requests: 512,
        max_requests_per_connection: 256,
    },
];
struct Provider {
    address: SocketAddr,
    shutdown: Arc<AtomicBool>,
    worker: Option<JoinHandle<CellResultV1<CellServeReportV1>>>,
}

impl Provider {
    fn start(path: &Path, profile: CellFetchTransportV2) -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let shutdown = Arc::new(AtomicBool::new(false));
        let stop = Arc::clone(&shutdown);
        let path = path.to_owned();
        let (ready, receiver) = mpsc::sync_channel(1);
        let worker = thread::spawn(move || {
            let serving = CellServeLimitsV1 {
                request_timeout: Duration::from_secs(5),
                overall_timeout: Duration::from_secs(15),
                max_workers: 2,
                max_connections: 512,
                max_response_bytes: 4_000_000,
            };
            let limits = CellPersistentServeLimitsV2 {
                serving,
                max_requests: 512,
                max_requests_per_connection: 256,
            };
            let ready = || {
                ready
                    .send(())
                    .map_err(|_| CellErrorV1::Invalid("version test readiness receiver"))
            };
            match profile {
                CellFetchTransportV2::OrderedV1 => {
                    serve_cells_bounded_with_ready(&listener, &path, &stop, serving, &ready)
                }
                CellFetchTransportV2::RarestFirstV1 => {
                    serve_cells_bounded_with_availability_and_ready(
                        &listener, &path, &stop, serving, &ready,
                    )
                }
                CellFetchTransportV2::PersistentV2 { .. } => {
                    serve_cells_persistent_with_ready(&listener, &path, &stop, limits, &ready)
                        .map(|report| report.serving)
                }
                CellFetchTransportV2::PersistentRarestFirstV3 { .. } => {
                    serve_cells_persistent_rarest_first_with_ready(
                        &listener, &path, &stop, limits, &ready,
                    )
                    .map(|report| report.serving)
                }
            }
        });
        receiver.recv_timeout(Duration::from_secs(5)).unwrap();
        Self {
            address,
            shutdown,
            worker: Some(worker),
        }
    }

    fn finish(mut self) -> CellServeReportV1 {
        self.shutdown.store(true, Ordering::Release);
        self.worker.take().unwrap().join().unwrap().unwrap()
    }
}

impl Drop for Provider {
    fn drop(&mut self) {
        self.shutdown.store(true, Ordering::Release);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn cache(p: &Path) -> CellStoreV1 {
    CellStoreV1::open(
        p,
        CellCacheConfigV4 {
            max_database_bytes: 32 << 20,
            max_logical_bytes: 16 << 20,
            max_chunk_rows: 256,
            max_manifest_rows: 32,
        },
    )
    .unwrap()
}
fn context(parent: CellDigestV1, runtime: CellDigestV1) -> CellContextV1 {
    CellContextV1 {
        family: "resident-linear-v1".into(),
        base: [1; 32],
        parent,
        tokenizer: [2; 32],
        layout: [3; 32],
        runtime,
    }
}
fn declare(
    body: &[u8],
    parent: Option<&CellModelReleaseRootV1>,
    peers: &[CellStoreV1],
) -> CellVersionManifestV1 {
    let dir = tempfile::tempdir().unwrap();
    let owner = cache(&dir.path().join("pack.sqlite"));
    let mut manifests = Vec::new();
    let mut placement = 0;
    let mut stage = |path: &str,
                     role: CellFileRoleV1,
                     ctx: CellContextV1,
                     bytes: &[u8],
                     dependencies: Vec<u16>| {
        let input = dir.path().join("input");
        fs::write(&input, bytes).unwrap();
        let m = owner.pack_file(&input, ctx, B as u32).unwrap();
        for peer in peers {
            peer.put_manifest(m.id(), &m.encode()).unwrap();
        }
        for (desc, row) in m.chunks().iter().zip(bytes.chunks(B)) {
            peers[placement % peers.len()].put_chunk(desc, row).unwrap();
            placement += 1;
        }
        let entry = CellClosureFileV1 {
            path: path.into(),
            role,
            manifest: m.id(),
            payload_sha256: m.payload_sha256(),
            payload_bytes: m.size(),
            dependencies,
        };
        manifests.push(m);
        entry
    };
    let ev = context([4; 32], [5; 32]);
    let environment = CellReleaseClosureV1::new(
        ev.clone(),
        1,
        [6; 32],
        vec![1],
        vec![
            stage(
                "numeric.txt",
                CellFileRoleV1::Configuration,
                ev.clone(),
                CONFIG,
                vec![],
            ),
            stage(
                "runtime.txt",
                CellFileRoleV1::Configuration,
                ev,
                RUNTIME,
                vec![0],
            ),
        ],
    )
    .unwrap();
    let gen = if parent.is_some() { 2 } else { 1 };
    let model = context(
        parent.map_or([7; 32], CellModelReleaseRootV1::id),
        environment.id(),
    );
    let tail = 64 * B;
    assert_eq!(body.len(), tail + B);
    let closure = CellReleaseClosureV1::new(
        model.clone(),
        gen,
        [8; 32],
        vec![0],
        vec![
            stage(
                "adapter.f32",
                CellFileRoleV1::Adapter,
                model.clone(),
                &body[tail..],
                vec![1],
            ),
            stage(
                "base.f32",
                CellFileRoleV1::Base,
                model,
                &body[..tail],
                vec![],
            ),
        ],
    )
    .unwrap();
    let root =
        CellModelReleaseRootV1::new(closure, parent.iter().map(|p| p.id()).collect()).unwrap();
    root.verify_parent_roots(&parent.cloned().into_iter().collect::<Vec<_>>())
        .unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(root, environment, manifests).unwrap();
    drop(owner);
    dir.close().unwrap();
    version
}
fn pins(c: &CellReleaseClosureV1, required_roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles,
        max_payload_bytes: 2 << 20,
        max_chunks: 96,
    }
}
struct Target {
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
    commit: CellVersionCommitmentV1,
    version: CellVersionManifestV1,
}
impl Target {
    fn new(local: &CellVersionManifestV1) -> Self {
        let model = pins(
            local.model().closure(),
            vec![CellFileRoleV1::Base, CellFileRoleV1::Adapter],
        );
        let env = pins(local.environment(), vec![CellFileRoleV1::Configuration]);
        let commit = local.commitment();
        let version = CellVersionManifestV1::decode(&local.encode()).unwrap();
        Self {
            model,
            env,
            commit,
            version,
        }
    }
    fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.commit,
            model: &self.model,
            environment: &self.env,
        }
    }
}
fn lim(deadline: Instant) -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: 2 << 20,
        max_chunks: 96,
        deadline,
    }
}
fn vals32(b: &[u8]) -> Vec<f64> {
    b.chunks_exact(4)
        .map(|c| f32::from_le_bytes(c.try_into().unwrap()) as f64)
        .collect()
}
fn vals64(b: &[u8]) -> Vec<f64> {
    b.chunks_exact(8)
        .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
        .collect()
}
fn mm(x: &[f64], w: &[f64], cols: usize) -> Vec<f64> {
    assert_eq!(x.len() * cols, w.len());
    let mut y = vec![0.0; cols];
    for (v, row) in x.iter().zip(w.chunks_exact(cols)) {
        for (a, b) in y.iter_mut().zip(row) {
            *a += *v * *b;
        }
    }
    y
}
fn linear(x: &[f64], v: CellResidentVersionViewV1<'_>) -> Vec<f64> {
    let bytes =
        |member: &CellResidentFileV1| member.chunks().flatten().copied().collect::<Vec<_>>();
    let env = v.environment().files();
    assert_eq!(env.len(), 2);
    assert_eq!(bytes(&env[0]), CONFIG);
    assert_eq!(bytes(&env[1]), RUNTIME);
    let model = v.model().files();
    assert_eq!(model.len(), 2);
    assert_eq!(model[0].role(), CellFileRoleV1::Adapter);
    assert_eq!(model[1].role(), CellFileRoleV1::Base);
    let w = vals32(&bytes(&model[1]));
    let ab = vals32(&bytes(&model[0]));
    let (a, b) = ab.split_at(SIZE * RANK);
    let mut out = mm(x, &w, SIZE);
    let residual = mm(&mm(x, a, RANK), b, SIZE);
    for (y, d) in out.iter_mut().zip(residual) {
        *y += d
    }
    out
}
fn retrieve(
    target: &Target,
    cache: &CellStoreV1,
    stores: &[PathBuf],
    p: CellFetchTransportV2,
    deadline: Instant,
) -> Value {
    let providers: Vec<_> = stores.iter().map(|path| Provider::start(path, p)).collect();
    let addresses: Vec<_> = providers.iter().map(|s| s.address).collect();
    let opts = CellReleaseFetchOptionsV2 {
        limits: CellReleaseFetchLimitsV1 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_secs(3),
                overall_timeout: Duration::from_secs(10),
                max_cell_bytes: 2 << 20,
                parallelism: 1,
                max_connections: 512,
                max_response_bytes: 4_000_000,
            },
            release: lim(deadline),
        },
        transport: p,
    };
    let t = Instant::now();
    let got = fetch_complete_version(
        cache,
        &target.version,
        &target.expected(),
        &addresses,
        opts,
        None,
    )
    .unwrap();
    let elapsed = t.elapsed().as_micros();
    let receipts: Vec<_> = providers.into_iter().map(Provider::finish).collect();
    assert_eq!(got.readback().commitment, target.commit);
    assert_eq!(got.readback().manifests, 4);
    assert_eq!(got.readback().chunks, 67);
    assert_eq!(
        got.readback().payload_bytes,
        (65 * B + CONFIG.len() + RUNTIME.len()) as u64
    );
    let sent: u64 = receipts.iter().map(|r| r.sent_response_bytes).sum();
    let accepts: u64 = receipts.iter().map(|r| r.accepted_connections).sum();
    assert_eq!(got.transport().received_response_bytes, Some(sent));
    assert_eq!(got.transport().connection_attempts, accepts);
    assert!(!got.cache_only());
    json!({"connections":accepts,"requests":got.transport().request_attempts,"response_bytes":sent,
  "suppliers":got.supplying_peers().len(),"downloaded":got.downloaded_bytes(),"cached_chunks":got.cached_chunks(),
  "rejected":got.rejected_responses(),"us":elapsed})
}
fn max_difference(a: &[f64], b: &[f64]) -> f64 {
    assert_eq!(a.len(), SIZE);
    assert_eq!(b.len(), SIZE);
    assert!(a.iter().chain(b).all(|x| x.is_finite()));
    a.iter()
        .zip(b)
        .map(|(v, w)| (v - w).abs())
        .fold(0.0, f64::max)
}
fn replay(input: &Path, i: usize, profile: usize, action: &str) {
    let source = tempfile::tempdir().unwrap();
    let paths: Vec<_> = (0..3)
        .map(|n| source.path().join(format!("p{n}.sqlite")))
        .collect();
    let stores: Vec<_> = paths.iter().map(|p| cache(p)).collect();
    let old = Target::new(&declare(
        &fs::read(input.join("parent")).unwrap(),
        None,
        &stores,
    ));
    let new = Target::new(&declare(
        &fs::read(input.join(format!("{i}-factored"))).unwrap(),
        Some(old.version.model()),
        &stores,
    ));
    assert_ne!(old.commit, new.commit);
    assert_eq!(old.env.closure_id, new.env.closure_id);
    let deadline = Instant::now() + Duration::from_secs(30);
    for v in [&old, &new] {
        for s in &stores {
            assert!(v
                .version
                .verify_cached(s, &v.expected(), lim(deadline))
                .is_err());
        }
    }
    drop(stores);
    let dir = tempfile::tempdir().unwrap();
    let db = dir.path().join("recv.sqlite");
    let dest = cache(&db);
    let first = retrieve(&old, &dest, &paths, PROFILES[profile], deadline);
    let next = retrieve(&new, &dest, &paths, PROFILES[profile], deadline);
    assert_eq!(first["suppliers"], 3);
    assert_eq!(first["cached_chunks"], 0);
    assert_eq!(next["cached_chunks"], 66);
    assert_eq!(next["downloaded"], B as u64);
    drop(dest);
    source.close().unwrap();
    let cold = CellStoreV1::open_read_only(&db).unwrap();
    let stopped = AtomicBool::new(false);
    let cap = CellResidencyConfigV1 {
        max_resident_bytes: 2 << 20,
        max_resident_closures: 3,
        max_chunk_references: 132,
    };
    let mut ram = CellResidencyV1::new(cap).unwrap();
    for target in [&old, &new] {
        let v = &target.version;
        v.verify_cached(&cold, &target.expected(), lim(deadline))
            .unwrap();
        ram.prepare_cached(&cold, v.environment(), &target.env, deadline, &stopped)
            .unwrap();
        ram.prepare_cached(
            &cold,
            v.model().closure(),
            &target.model,
            deadline,
            &stopped,
        )
        .unwrap();
    }
    drop(cold);
    dir.close().unwrap();
    let us = ram.usage();
    assert_eq!(us.unique_chunks, 68);
    assert_eq!(us.chunk_references, 132);
    assert_eq!(
        us.unique_payload_bytes,
        (66 * B + CONFIG.len() + RUNTIME.len()) as u64
    );
    let vectors = input.join("canary");
    let sample = |which: &str| vals64(&fs::read(vectors.join(format!("{i}-{which}"))).unwrap());
    let x = sample("input");
    let ref_a = sample("base");
    let ref_b = sample("candidate");
    let task = [11; 32];
    let active = |t: &Target| {
        let selected = ram
            .admit_local_version(task, &t.version, &t.expected(), cap, deadline, &stopped)
            .unwrap();
        assert_eq!(selected.usage().chunk_references, 67);
        assert!(selected
            .with_local([12; 32], &t.expected(), |_| ())
            .is_err());
        let other = if t.commit == old.commit { &new } else { &old };
        assert!(selected
            .with_local(task, &other.expected(), |_| ())
            .is_err());
        selected
            .with_local(task, &t.expected(), |v| linear(&x, v))
            .unwrap()
    };
    let base = active(&old);
    let candidate = active(&new);
    let chosen = match action {
        "adopt" => &new,
        "no_update" => &old,
        _ => panic!("unknown action"),
    };
    let observed = active(chosen);
    assert_eq!(
        observed,
        if action == "adopt" { &candidate } else { &base }.clone()
    );
    let error = max_difference(&base, &ref_a).max(max_difference(&candidate, &ref_b));
    assert!(error < 1e-10);
    assert!(max_difference(&base, &candidate) > 1e-6);
    stopped.store(true, Ordering::Release);
    assert!(ram
        .admit_local_version(task, &new.version, &new.expected(), cap, deadline, &stopped)
        .is_err());
    println!(
        "RAMCASE{}",
        json!({"index":i,"profile":profile,"action":action,"cold":first,"update":next,"max_abs":error,
  "unique_bytes":us.unique_payload_bytes,"unique_chunks":us.unique_chunks,"refs":us.chunk_references,
  "parent":hex::encode(old.commit),"candidate":hex::encode(new.commit),"used":hex::encode(chosen.commit)})
    );
}
#[test]
fn complete_read() {
    let root = PathBuf::from(std::env::var_os("TRNM_LAYOUT_EXPERIMENT").unwrap());
    let roster: Vec<Value> =
        serde_json::from_slice(&fs::read(root.join("roster.json")).unwrap()).unwrap();
    assert_eq!(roster.len(), 64);
    for i in 0..32 {
        let row = &roster[2 * i];
        assert_eq!(row["name"], format!("{i}-factored"));
        for j in 0..4 {
            replay(&root, i, (i + j) % 4, row["action"].as_str().unwrap());
        }
    }
}
