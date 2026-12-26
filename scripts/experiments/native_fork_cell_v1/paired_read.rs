//! Drive the existing V6 historical controls through ordinary PNW1 packets.
//! This is local development consensus and the same 25 public rows throughout.
use super::*;

type View = (Hash, u64, State);

struct Paid {
    release: Hash,
    artifact: Hash,
    fork_point: Hash,
    view: View,
}

fn generation(node: &mut Node, cfg: &Config, round: u64, f: &Fixture) -> Paid {
    let mut tip = node.read_active().unwrap().0;
    let start = 128 * round;
    let mut release = None;
    let mut fork_point = None;
    for slot in 1..=76 {
        let height = start + slot;
        let txs = match slot {
            1 => f.submissions(&node.state_at(tip).unwrap(), cfg),
            16 | 32 => attestations(
                &node.state_at(tip).unwrap(),
                cfg,
                &f.ids(),
                if slot == 16 { 14 } else { 15 },
            ),
            56 => {
                let before = node.state_at(tip).unwrap();
                for cid in f.ids() {
                    let e = evaluation::read_evaluation(&before, cid).unwrap();
                    assert_eq!(e["closed"]["matching_reveal_count"], 2);
                    assert_eq!(e["closed"]["missing_reveal_count"], 1);
                    assert_eq!(e["plan"]["generation"], round);
                }
                fork_point = Some(tip);
                let (id, tx) = f.release(&before, cfg, 1000);
                release = Some(id);
                vec![tx]
            }
            76 => f.claims(&node.state_at(tip).unwrap(), cfg, release.unwrap()),
            _ => vec![],
        };
        tip = append(node, tip, height, txs);
        assert_eq!(node.active().unwrap().0, tip);
    }
    let release = release.unwrap();
    let view = node.read_active().unwrap();
    assert_eq!(view.0, tip);
    assert_eq!(read_hash(&view.2["model:current"]), release);
    let record = &view.2[&format!("release:{}", hex::encode(release))];
    assert_eq!(record["remaining"], 0);
    assert_eq!(record["budget"], 1000);
    for allocation in &f.allocations {
        assert_eq!(record["claims"][hex::encode(allocation.cid)], 500);
    }
    let artifact = read_hash(&record["artifact"]);
    assert_eq!(artifact, f.bundle.candidate_artifact);
    Paid {
        release,
        artifact,
        fork_point: fork_point.unwrap(),
        view,
    }
}

fn reopen(old: Node, path: &std::path::Path, settings: &Settings, expected: &View) -> Node {
    drop(old);
    let new = Node::open(path, settings.clone(), 2).unwrap();
    assert_eq!(new.read_active().unwrap(), *expected);
    new
}

#[test]
fn two_paid_generations_reopen_and_select_the_surviving_model() {
    let cfg = Config::installed_with_model_profiles(
        evaluation::QUORUM_PROFILE,
        continuity_v1::PROFILE,
        composition::PROFILE,
    )
    .unwrap();
    let settings = Settings::development_with_model_profiles(
        None,
        evaluation::QUORUM_PROFILE,
        continuity_v1::PROFILE,
        composition::PROFILE,
    )
    .unwrap();
    let dir = tempfile::tempdir().unwrap();
    let mut node = Node::open(dir.path(), settings.clone(), 4).unwrap();
    let a = trained(0, 10);
    let b = trained(16, 10);
    let parent = add(&a, &b);
    let target = add(&trained(0, 25), &trained(1, 25));
    assert_eq!(
        [correct(&a), correct(&b), correct(&parent), correct(&target)],
        [21, 21, 24, 25]
    );
    let f = Fixture::new(
        &node.read_active().unwrap().2,
        &cfg,
        0,
        &[a, b],
        &parent,
        &[1, 1],
    );
    let first = generation(&mut node, &cfg, 0, &f);
    assert_eq!(
        stored_model(&first.view.2, &cfg, first.artifact),
        full_model(&cfg, &parent)
    );
    node = reopen(node, dir.path(), &settings, &first.view);
    let mut tip = first.view.0;
    for h in 77..=128 {
        tip = append(&mut node, tip, h, vec![]);
    }
    let prior = node.read_active().unwrap();
    assert_eq!(prior.0, tip);
    assert_eq!(read_hash(&prior.2["model:current"]), first.release);
    let mut z = vec![0_i16; 2 * FEATURES];
    z[FEATURES - 1] = -32;
    let parts = [add(&parent, &z), subtract(&target, &z)];
    assert_eq!([correct(&parts[0]), correct(&parts[1])], [23, 23]);
    let deltas = parts.map(|x| subtract(&x, &parent));
    let second_fixture = Fixture::new(
        &prior.2,
        &cfg,
        1,
        &deltas,
        &subtract(&target, &parent),
        &[1, 1],
    );
    assert_eq!(second_fixture.bundle.parent_ref, first.release);
    let second = generation(&mut node, &cfg, 1, &second_fixture);
    assert_ne!(first.release, second.release);
    assert_eq!(
        stored_model(&second.view.2, &cfg, second.artifact),
        full_model(&cfg, &target)
    );
    node = reopen(node, dir.path(), &settings, &second.view);
    let mut fork = second.fork_point;
    for height in 184..=205 {
        fork = append(&mut node, fork, height, vec![]);
        if height == 204 {
            assert_eq!(node.read_active().unwrap(), second.view);
        }
    }
    let surviving = node.read_active().unwrap();
    assert_eq!(surviving.0, fork);
    assert!(surviving.1 > second.view.1);
    assert_eq!(read_hash(&surviving.2["model:current"]), first.release);
    let first_key = format!("release:{}", hex::encode(first.release));
    let second_key = format!("release:{}", hex::encode(second.release));
    // The V6 executor retires fully claimed non-current records. The
    // current row on the surviving branch must match the prior paid state.
    assert!(!second.view.2.contains_key(&first_key));
    assert_eq!(surviving.2[&first_key], first.view.2[&first_key]);
    assert!(!surviving.2.contains_key(&second_key));
    let cold = reopen(node, dir.path(), &settings, &surviving);
    assert_eq!(cold.state_at(second.view.0).unwrap(), second.view.2);
    drop(cold);
    dir.close().unwrap();
    let observation = exchange(&cfg, &first, &second, &surviving);
    eprintln!("FORKCELL{observation}");
}

use std::{
    fs,
    net::TcpListener,
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::*;

const RUNTIME: &[u8] = b"ILM2/5x3x257/i16le/argmax-first/router-zero/expert-0";
const SPLIT: usize = 46 + 2 * 7 * FEATURES;
const END: usize = SPLIT + 4 * FEATURES;
const PIECE: u32 = 16384;

struct Version {
    release: Hash,
    artifact: Hash,
    version: CellVersionManifestV1,
    commitment: CellVersionCommitmentV1,
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
}

fn pins(
    closure: &CellReleaseClosureV1,
    required_roles: Vec<CellFileRoleV1>,
) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles,
        max_payload_bytes: 16384,
        max_chunks: 8,
    }
}

impl Version {
    fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.commitment,
            model: &self.model,
            environment: &self.env,
        }
    }

    fn matches(&self, view: &View) -> bool {
        let Some(release) = view
            .2
            .get(&format!("release:{}", hex::encode(self.release)))
        else {
            return false;
        };
        view.2.get("model:current") == Some(&json!(hex::encode(self.release)))
            && release["artifact"] == hex::encode(self.artifact)
            && release["family"] == hex::encode(self.model.context.base)
    }
}

fn cache(path: &Path) -> CellStoreV1 {
    CellStoreV1::open(
        path,
        CellCacheConfigV4 {
            max_database_bytes: 32 << 20,
            max_logical_bytes: 16 << 20,
            max_chunk_rows: 256,
            max_manifest_rows: 32,
        },
    )
    .unwrap()
}

fn package(cfg: &Config, paid: &Paid, parent: Option<&Version>, peers: &[CellStoreV1]) -> Version {
    let raw = stored_model(&paid.view.2, cfg, paid.artifact).encode();
    assert_eq!(raw.len(), factor::MODEL_BYTES);
    assert_eq!(peers.len(), 3);
    let dir = tempfile::tempdir().unwrap();
    let owner = cache(&dir.path().join("pack.sqlite"));
    let mut manifests = Vec::new();
    let mut file = |name: &str,
                    role: CellFileRoleV1,
                    ctx: &CellContextV1,
                    bytes: &[u8],
                    peer: usize,
                    dependencies: Vec<u16>| {
        let src = dir.path().join("input");
        fs::write(&src, bytes).unwrap();
        let manifest = owner.pack_file(&src, ctx.clone(), PIECE).unwrap();
        assert_eq!(manifest.chunks().len(), 1);
        for store in peers {
            store
                .put_manifest(manifest.id(), &manifest.encode())
                .unwrap();
        }
        peers[peer].put_chunk(&manifest.chunks()[0], bytes).unwrap();
        let entry = CellClosureFileV1 {
            path: name.into(),
            role,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies,
        };
        manifests.push(manifest);
        entry
    };
    let runtime = hash(b"experiment-v6-ilm2-runtime-v1", &[RUNTIME]);
    let env_ctx = CellContextV1 {
        family: "native-v6-ilm2".into(),
        base: cfg.family,
        parent: cfg.plan,
        tokenizer: hash(b"experiment-fixed-features-v1", &[&cfg.plan]),
        layout: hash(b"experiment-v6-ilm2-layout-v1", &[factor::NUMERIC]),
        runtime,
    };
    let environment = CellReleaseClosureV1::new(
        env_ctx.clone(),
        1,
        runtime,
        vec![0],
        vec![file(
            "numeric.txt",
            CellFileRoleV1::Configuration,
            &env_ctx,
            RUNTIME,
            0,
            vec![],
        )],
    )
    .unwrap();
    let ancestors: Vec<_> = parent.iter().map(|v| v.version.model().clone()).collect();
    let ctx = CellContextV1 {
        parent: parent.map_or(cfg.plan, |v| v.version.model().id()),
        runtime: environment.id(),
        ..env_ctx
    };
    let profile = hash(
        b"experiment-v6-release-to-ilm2-v1",
        &[&paid.release, &paid.artifact, &runtime],
    );
    let closure = CellReleaseClosureV1::new(
        ctx.clone(),
        1 + ancestors.len() as u64,
        profile,
        vec![1],
        vec![
            file(
                "00-prefix.bin",
                CellFileRoleV1::Base,
                &ctx,
                &raw[..SPLIT],
                0,
                vec![],
            ),
            file(
                "01-expert.bin",
                CellFileRoleV1::Adapter,
                &ctx,
                &raw[SPLIT..END],
                1,
                vec![0, 2],
            ),
            file(
                "02-suffix.bin",
                CellFileRoleV1::Base,
                &ctx,
                &raw[END..],
                2,
                vec![],
            ),
        ],
    )
    .unwrap();
    let root = CellModelReleaseRootV1::new(
        closure,
        ancestors.iter().map(CellModelReleaseRootV1::id).collect(),
    )
    .unwrap();
    root.verify_parent_roots(&ancestors).unwrap();
    manifests.sort_by_key(CellManifestV1::id);
    let v = CellVersionManifestV1::new(root, environment, manifests).unwrap();
    drop(owner);
    dir.close().unwrap();
    Version {
        release: paid.release,
        artifact: paid.artifact,
        commitment: v.commitment(),
        model: pins(
            v.model().closure(),
            vec![CellFileRoleV1::Adapter, CellFileRoleV1::Base],
        ),
        env: pins(v.environment(), vec![CellFileRoleV1::Configuration]),
        version: CellVersionManifestV1::decode(&v.encode()).unwrap(),
    }
}

fn limits(deadline: Instant) -> CellReleaseLimitsV1 {
    CellReleaseLimitsV1 {
        max_payload_bytes: 16384,
        max_chunks: 8,
        deadline,
    }
}

fn fetch(target: &Version, dest: &CellStoreV1, dbs: &[PathBuf]) -> Value {
    let stopped = AtomicBool::new(false);
    thread::scope(|scope| {
        let mut workers = vec![];
        let mut addresses = vec![];
        let stop = &stopped;
        for path in dbs {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            addresses.push(listener.local_addr().unwrap());
            let (ready, rx) = std::sync::mpsc::sync_channel(1);
            workers.push(scope.spawn(move || {
                serve_cells_persistent_rarest_first_with_ready(
                    &listener,
                    path,
                    stop,
                    CellPersistentServeLimitsV2 {
                        serving: CellServeLimitsV1 {
                            request_timeout: Duration::from_secs(3),
                            overall_timeout: Duration::from_secs(15),
                            max_workers: 2,
                            max_connections: 32,
                            max_response_bytes: 131072,
                        },
                        max_requests: 64,
                        max_requests_per_connection: 32,
                    },
                    &|| {
                        ready
                            .send(())
                            .map_err(|_| CellErrorV1::Invalid("fork experiment readiness"))
                    },
                )
            }));
            rx.recv_timeout(Duration::from_secs(5)).unwrap();
        }
        let options = CellReleaseFetchOptionsV2 {
            limits: CellReleaseFetchLimitsV1 {
                peer: CellPeerLimitsV1 {
                    request_timeout: Duration::from_secs(3),
                    overall_timeout: Duration::from_secs(10),
                    max_cell_bytes: 16384,
                    parallelism: 1,
                    max_connections: 32,
                    max_response_bytes: 131072,
                },
                release: limits(Instant::now() + Duration::from_secs(12)),
            },
            transport: CellFetchTransportV2::PersistentRarestFirstV3 {
                max_requests: 64,
                max_requests_per_connection: 32,
            },
        };
        let observation = fetch_complete_version(
            dest,
            &target.version,
            &target.expected(),
            &addresses,
            options,
            None,
        );
        stopped.store(true, Ordering::Release);
        let receipts: Vec<_> = workers
            .into_iter()
            .map(|w| w.join().unwrap().unwrap().serving)
            .collect();
        let got = observation.unwrap();
        let sent: u64 = receipts.iter().map(|s| s.sent_response_bytes).sum();
        let accepts: u64 = receipts.iter().map(|s| s.accepted_connections).sum();
        assert_eq!(got.transport().received_response_bytes, Some(sent));
        assert_eq!(got.transport().connection_attempts, accepts);
        assert_eq!(got.readback().commitment, target.commitment);
        assert_eq!(got.readback().manifests, 4);
        assert_eq!(got.readback().chunks, 4);
        assert_eq!(
            got.readback().payload_bytes,
            (factor::MODEL_BYTES + RUNTIME.len()) as u64
        );
        assert_eq!(got.rejected_responses(), 0);
        assert!(!got.cache_only());
        json!({"response_bytes":sent,"accepts":accepts,"requests":got.transport().request_attempts,
           "suppliers":got.supplying_peers().len(),"cached":got.cached_chunks(),"payload":got.downloaded_bytes()})
    })
}

fn classify(view: CellResidentVersionViewV1<'_>, cfg: &Config, target: &Version) -> Vec<usize> {
    assert_eq!(view.commitment(), target.commitment);
    let bytes = |f: &CellResidentFileV1| f.chunks().flatten().copied().collect::<Vec<_>>();
    let env = view.environment().files();
    assert_eq!(env.len(), 1);
    assert_eq!(bytes(&env[0]), RUNTIME);
    let files = view.model().files();
    assert_eq!(files.len(), 3);
    let raw = files.iter().flat_map(bytes).collect::<Vec<_>>();
    let model = factor::IntegerModelV2::decode(&raw, cfg.family).unwrap();
    assert_eq!(model.id(), target.artifact);
    assert_eq!(model.encode(), raw);
    let c = model.coefficients();
    assert!(c[..7 * FEATURES]
        .iter()
        .chain(&c[9 * FEATURES..])
        .all(|x| *x == 0));
    rows()
        .iter()
        .map(|(x, _)| {
            argmax(&[
                0,
                dot(x, &c[7 * FEATURES..8 * FEATURES]),
                dot(x, &c[8 * FEATURES..9 * FEATURES]),
            ])
        })
        .collect()
}

fn exchange(cfg: &Config, first: &Paid, second: &Paid, surviving: &View) -> Value {
    let source = tempfile::tempdir().unwrap();
    let dbs: Vec<_> = (0..3)
        .map(|i| source.path().join(format!("peer-{i}.sqlite")))
        .collect();
    let peers: Vec<_> = dbs.iter().map(|p| cache(p)).collect();
    let a = package(cfg, first, None, &peers);
    let b = package(cfg, second, Some(&a), &peers);
    assert_eq!(a.env.closure_id, b.env.closure_id);
    assert_ne!(a.commitment, b.commitment);
    let deadline = Instant::now() + Duration::from_secs(45);
    for v in [&a, &b] {
        for peer in &peers {
            assert!(v
                .version
                .verify_cached(peer, &v.expected(), limits(deadline))
                .is_err());
        }
    }
    drop(peers);
    let tmp = tempfile::tempdir().unwrap();
    let path = tmp.path().join("receiver.sqlite");
    let receiver = cache(&path);
    let cold = fetch(&a, &receiver, &dbs);
    let warm = fetch(&b, &receiver, &dbs);
    assert_eq!(cold["suppliers"], 3);
    assert_eq!(cold["cached"], 0);
    assert_eq!(warm["cached"], 3);
    assert_eq!(warm["payload"], (END - SPLIT) as u64);
    drop(receiver);
    source.close().unwrap();
    let local = CellStoreV1::open_read_only(&path).unwrap();
    let stopped = AtomicBool::new(false);
    let cap = CellResidencyConfigV1 {
        max_resident_bytes: 65536,
        max_resident_closures: 3,
        max_chunk_references: 8,
    };
    let mut ram = CellResidencyV1::new(cap).unwrap();
    for v in [&a, &b] {
        v.version
            .verify_cached(&local, &v.expected(), limits(deadline))
            .unwrap();
        ram.prepare_cached(&local, v.version.environment(), &v.env, deadline, &stopped)
            .unwrap();
        ram.prepare_cached(
            &local,
            v.version.model().closure(),
            &v.model,
            deadline,
            &stopped,
        )
        .unwrap();
    }
    drop(local);
    tmp.close().unwrap();
    assert_eq!(ram.usage().unique_chunks, 5);
    let select = |snapshot: &View| {
        let candidates: Vec<_> = [&a, &b]
            .into_iter()
            .filter(|x| x.matches(snapshot))
            .collect();
        assert_eq!(candidates.len(), 1);
        let v = candidates[0];
        let other = if a.commitment == v.commitment { &b } else { &a };
        let task = hash(
            b"experiment-v6-tip-model-v1",
            &[&snapshot.0, &v.release, &v.artifact],
        );
        let handle = ram
            .admit_local_version(task, &v.version, &v.expected(), cap, deadline, &stopped)
            .unwrap();
        assert!(handle.with_local(task, &other.expected(), |_| ()).is_err());
        let predictions = handle
            .with_local(task, &v.expected(), |m| classify(m, cfg, v))
            .unwrap();
        let hits = predictions
            .iter()
            .zip(rows())
            .filter(|(y, (_, label))| **y == *label)
            .count();
        json!({"tip":hex::encode(snapshot.0),"generation":snapshot.1,
           "state_root":hex::encode(pon_executor::root(&snapshot.2).unwrap()),"release":hex::encode(v.release),
           "artifact":hex::encode(v.artifact),"version":hex::encode(v.commitment),
           "predictions":predictions,"public_row_hits":hits})
    };
    let timeline = [select(&first.view), select(&second.view), select(surviving)];
    assert_eq!(timeline[0]["public_row_hits"], 24);
    assert_eq!(timeline[1]["public_row_hits"], 25);
    assert_eq!(timeline[0]["predictions"], timeline[2]["predictions"]);
    assert_eq!(timeline[0]["version"], timeline[2]["version"]);
    json!({"schema":"native-fork-cell-observation-v1","main_packets":204,"alternate_packets":22,
       "cold":cold,"warm":warm,"timeline":timeline,"public_rows":25,"claims_per_release":[500,500],
       "independent_evaluation":false,"hepta_execution":false,"production_activation":false,
       "wan_custody":false,"external_settlement":false})
}
