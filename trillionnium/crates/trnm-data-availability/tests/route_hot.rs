//! Loopback-only, public fitted weights. Integration target 81a04a20.
//! The fixture owns every listener, directory, key and content pin. All
//! placement labels are synthetic. No claims about WAN or operator identity.
use std::{
    collections::BTreeSet,
    fs,
    net::{Ipv4Addr, SocketAddr, TcpListener},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc, RwLock,
    },
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use ed25519_dalek::SigningKey;
use serde_json::json;
use sha2::{Digest, Sha256};
use trnm_data_availability::cell::{discovery::*, *};

const FIRST: [u8; 4] = [0, 2, 4, 5];
const NEXT: [u8; 4] = [1, 2, 4, 5];
const CAP: u64 = 1_048_576;
const ENV: &[u8] = br#"{"fixture":"route-hot","classes":3,"inputs":257}"#;

fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(20)
}

fn cache(path: &Path) -> CellStoreV1 {
    CellStoreV1::open(
        path,
        CellCacheConfigV4 {
            max_database_bytes: 16 * CAP,
            max_logical_bytes: CAP,
            max_chunk_rows: 16,
            max_manifest_rows: 16,
        },
    )
    .unwrap()
}

fn context(runtime: [u8; 32]) -> CellContextV1 {
    CellContextV1 {
        family: "route-hot-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}

// All three columns are whole signed integers. F32 is the exact transport
// representation accepted by TMT1. The runtime consumes the recovered data.
const FIXTURE: &[u8] = include_bytes!("route_hot.bin");
const INPUTS: usize = 257;
const CLASSES: usize = 3;
const PARAMS: usize = INPUTS * CLASSES;
const TRAINING_BYTES: usize = PARAMS * 2;
const HISTORY: usize = 190;
const ARCHIVE: usize = 81;
const RECORD: usize = 3 + INPUTS;
const BLOB: &str = "63499d2249517e30d4344d2ed2c7a1717da94574f2d8880373caaecb365a3d7c";
const BASE: &str = "cbddbf5b3b2f6185975c9fcdf7225c4e52122f61fe394f704e2664a13226a141";
const FIT: &str = "855e9e53172f943af065718ad2b9ad7288c2cc6514ef7a1c99bfb5a1d8fd3fdc";
const TRANSPOSE: &str = "d856027634af63dc89ad773598687fb59b80330e4ebf85bdcf1d08e1cc6324b2";

fn digest(input: &[u8]) -> String {
    hex::encode(Sha256::digest(input))
}

// Role 0 is [3,257]. Role 1 is the original fitted [257,3] array.
fn training(role: usize) -> &'static [u8] {
    assert!(role < 2);
    let start = 8 + role * TRAINING_BYTES;
    &FIXTURE[start..start + TRAINING_BYTES]
}

fn payload(role: usize) -> Vec<u8> {
    let header = br#"{"weights":{"dtype":"F32","shape":[3,257],"data_offsets":[0,3084]}}"#;
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend(header);
    let original: Vec<i16> = training(role)
        .chunks_exact(2)
        .map(|b| i16::from_le_bytes(b.try_into().unwrap()))
        .collect();
    for class in 0..CLASSES {
        for i in 0..INPUTS {
            let pos = match role {
                0 => class * INPUTS + i,
                1 => i * CLASSES + class,
                _ => unreachable!(),
            };
            bytes.extend(f32::from(original[pos]).to_le_bytes());
        }
    }
    bytes
}

struct Release {
    role: usize,
    weights: Vec<i16>,
}

impl Release {
    fn from_verified(role: usize, data: &[u8]) -> Self {
        assert_eq!(data.len(), PARAMS * 4);
        let weights: Vec<_> = data
            .chunks_exact(4)
            .map(|b| {
                let value = f32::from_le_bytes(b.try_into().unwrap());
                let raw = value as i16;
                assert_eq!(f32::from(raw).to_bits(), value.to_bits());
                raw
            })
            .collect();
        let bytes: Vec<_> = weights.iter().flat_map(|w| w.to_le_bytes()).collect();
        assert_eq!(digest(&bytes), [BASE, TRANSPOSE][role]);
        Self { role, weights }
    }

    // Only the byte vector from the reopened, verified file enters scoring.
    fn scores(&self, x: &[u8]) -> [i64; CLASSES] {
        assert_eq!(x.len(), INPUTS);
        std::array::from_fn(|k| {
            self.weights[k * INPUTS..(k + 1) * INPUTS]
                .iter()
                .zip(x)
                .map(|(&w, &v)| i64::from(w) * i64::from(v as i8))
                .sum()
        })
    }
}

// Separate feature-major accumulation. Read original on-disk layouts directly,
// including fitted q before the runtime transpose. No scoring helper is shared.
fn oracle(role: usize, x: &[u8]) -> [i64; CLASSES] {
    let source = training(role);
    let mut sums = [0_i64; CLASSES];
    for (i, &v) in x.iter().enumerate() {
        let value = i64::from(v as i8);
        assert!((-8..=8).contains(&value));
        for (class, total) in sums.iter_mut().enumerate() {
            let at = if role == 0 {
                class * 514 + i * 2
            } else {
                i * 6 + class * 2
            };
            let original = i16::from_le_bytes([source[at], source[at + 1]]);
            *total += value * i64::from(original);
        }
    }
    sums
}

#[derive(Debug, PartialEq, Eq)]
struct Response {
    correct: [usize; 2],
    predictions: Vec<u8>,
    score_sha256: String,
}

fn verify_request(model: &Release, expected_role: usize) -> Response {
    assert_eq!(model.role, expected_role);
    let mut correct = [0, 0];
    let mut predictions = Vec::with_capacity(HISTORY + ARCHIVE);
    let mut scores = Sha256::new();
    let cases = &FIXTURE[8 + 2 * TRAINING_BYTES..];
    assert_eq!(cases.len(), (HISTORY + ARCHIVE) * RECORD);
    for (i, row) in cases.chunks_exact(RECORD).enumerate() {
        let x = &row[3..];
        assert_eq!(x[INPUTS - 1], 8);
        let result = model.scores(x);
        assert_eq!(
            result,
            oracle(expected_role, x),
            "role={expected_role} row={i}"
        );
        let mut best = 0;
        for (k, score) in result.iter().enumerate() {
            scores.update(score.to_le_bytes());
            if *score > result[best] {
                best = k;
            }
        }
        assert_eq!(
            best as u8,
            row[1 + expected_role],
            "role={expected_role} row={i}"
        );
        predictions.push(best as u8);
        correct[usize::from(i >= HISTORY)] += usize::from(best as u8 == row[0]);
    }
    assert_eq!(correct, [[100, 48], [132, 38]][expected_role]);
    Response {
        correct,
        predictions,
        score_sha256: hex::encode(scores.finalize()),
    }
}

fn owner(closure: &CellReleaseClosureV1, role: CellFileRoleV1) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: CAP,
        max_chunks: 16,
    }
}

fn scan() -> CellContentReadSessionV2 {
    CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: CAP,
            max_chunks: 16,
            deadline: deadline(),
        },
        1,
    )
    .unwrap()
}

fn closure(
    manifest: &CellManifestV1,
    path: &str,
    role: CellFileRoleV1,
    generation: u8,
) -> CellReleaseClosureV1 {
    CellReleaseClosureV1::new(
        manifest.context().clone(),
        generation.into(),
        [5 + generation; 32],
        vec![0],
        vec![CellClosureFileV1 {
            path: path.into(),
            role,
            manifest: manifest.id(),
            payload_sha256: manifest.payload_sha256(),
            payload_bytes: manifest.size(),
            dependencies: vec![],
        }],
    )
    .unwrap()
}

struct Pins {
    content: CellVersionContentV2,
    model: CellManifestV1,
    environment: CellManifestV1,
    tensor: CellTensorContractV1,
    shards: [CellRs46ShardContractV1; 6],
}

fn config(placement: &CellRs46PlacementPolicyV1, slot: u8) -> CellRs46ShardProviderConfigV1 {
    CellRs46ShardProviderConfigV1 {
        placement: placement.placements[slot as usize].clone(),
        owner_generation: 7,
        capacity_bytes: CAP,
        maximum_obligations: 16,
    }
}

fn arena(root: &Path, slot: u8) -> PathBuf {
    root.join(format!("arena-{slot}"))
}

// Keep the disposable staging CAS separate from every later serving cache.
fn publish(root: &Path, contract: &CellRs46ShardContractV1, wire: &[u8]) {
    let slot = contract.owner().slot;
    let dir = tempfile::tempdir_in(root).unwrap();
    let staging = cache(&dir.path().join("stage.sqlite"));
    let op = contract.operation();
    let end = deadline();
    CellRs46ShardProviderV1::cache_shard(contract, op, wire, &staging, end).unwrap();
    let mut provider =
        CellRs46ShardProviderV1::create(&arena(root, slot), config(contract.placement(), slot))
            .unwrap();
    let (_, stored) = provider.publish(contract, op, &staging, end).unwrap();
    assert_eq!(stored.shard().encode(), wire);
}

fn originate(root: &Path, role: usize, slots: [u8; 4]) -> Pins {
    let dir = tempfile::tempdir_in(root).unwrap();
    let store = cache(&dir.path().join("origin.sqlite"));
    let pack = |name: &str, data: &[u8], runtime| {
        let file = dir.path().join(name);
        fs::write(&file, data).unwrap();
        store.pack_file(&file, context(runtime), 16_384).unwrap()
    };
    let environment = pack("config.json", ENV, [5; 32]);
    let env = closure(
        &environment,
        "runtime/config.json",
        CellFileRoleV1::Configuration,
        1,
    );
    let bytes = payload(role);
    let model = pack("model.safetensors", &bytes, env.id());
    assert_eq!(model.chunks().len(), 1);
    let base = closure(
        &model,
        "base/model.safetensors",
        CellFileRoleV1::Base,
        2 + role as u8,
    );
    let release = CellModelReleaseRootV1::new(base, vec![]).unwrap();
    let tensor = CellTensorContractV1::new(
        release.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weights".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![3, 257],
            }],
        }],
    )
    .unwrap();
    let mut files = vec![model.clone(), environment.clone()];
    files.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(release, env, files).unwrap();
    let loader = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &owner(version.model().closure(), CellFileRoleV1::Base),
        environment: &owner(version.environment(), CellFileRoleV1::Configuration),
    };
    let content =
        CellVersionContentV2::capture_cached(&version, &store, &loader, &mut scan()).unwrap();
    let binding =
        CellRs46ChunkBindingV1::from_pinned_manifest(&model, model.id(), model.context(), 0)
            .unwrap();
    let word = CellRs46CodewordV1::from_verified_chunk(&binding, &bytes).unwrap();
    let placement = CellRs46PlacementPolicyV1 {
        codeword: word.id(),
        placements: std::array::from_fn(|i| CellRs46ShardPlacementV1 {
            provider_id: [10 + i as u8; 32],
            responsible_owner: [20 + i as u8; 32],
            administrator: [30 + i as u8; 32],
            failure_domain: [40 + i as u8; 32],
            domain_evidence: [50 + i as u8; 32],
            repair_owner: [60 + i as u8; 32],
        }),
    };
    let shards = binding.encode_chunk(&bytes).unwrap().map(|shard| {
        let slot = shard.index();
        let cfg = config(&placement, slot);
        let wire = shard.encode();
        let contract = CellRs46ShardContractV1::from_verified_shard(
            CellRs46ShardOwnerV1 {
                original_operation: [9 + role as u8; 32],
                provider_store: cfg.store_id().unwrap(),
                owner_generation: cfg.owner_generation,
                funding_operation: [100 + 10 * role as u8 + slot; 32],
                codeword: word.id(),
                placement: placement.id().unwrap(),
                slot,
                context: model.context().clone(),
                retain_from_height: 10,
                retain_until_height: 20,
                maximum_repair_bytes: 2 * wire.len() as u64,
            },
            &binding,
            &word,
            &placement,
            &wire,
        )
        .unwrap();
        if slots.contains(&slot) {
            publish(root, &contract, &wire);
        }
        contract
    });
    drop(store);
    dir.close().unwrap();
    Pins {
        content,
        model,
        environment,
        tensor,
        shards,
    }
}

// The provider arena is reopened for each round. TCQ1 reads from a separate
// one-shard cache freshly populated from that provider's verified readback.
fn prepare(root: &Path, round: &Path, contract: &CellRs46ShardContractV1) -> PathBuf {
    let slot = contract.owner().slot;
    let mut provider =
        CellRs46ShardProviderV1::open(&arena(root, slot), config(contract.placement(), slot))
            .unwrap();
    let op = contract.operation();
    let end = deadline();
    let observed = provider
        .read(contract.binding(), op, end, &mut || Ok(()))
        .unwrap();
    assert_eq!(observed.shard().index(), slot);
    let path = round.join(format!("serve-{slot}.sqlite"));
    let serving = cache(&path);
    CellRs46ShardProviderV1::cache_shard(contract, op, &observed.shard().encode(), &serving, end)
        .unwrap();
    let usage = serving.cache_usage().unwrap();
    assert_eq!((usage.chunk_rows, usage.manifest_rows), (1, 1));
    path
}

fn listen() -> TcpListener {
    TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap()
}

fn address(listener: &TcpListener) -> SocketAddr {
    let addr = listener.local_addr().unwrap();
    assert_eq!(addr.ip(), Ipv4Addr::LOCALHOST);
    addr
}

struct Stop<'a>(&'a AtomicBool);

impl Drop for Stop<'_> {
    fn drop(&mut self) {
        self.0.store(true, Ordering::Relaxed);
    }
}

fn limits() -> CellPeerLimitsV1 {
    CellPeerLimitsV1 {
        request_timeout: Duration::from_millis(200),
        overall_timeout: Duration::from_secs(10),
        max_cell_bytes: CAP,
        parallelism: 2,
        max_connections: 3,
        max_response_bytes: 4 * CAP,
    }
}

struct Directory {
    context: CellDiscoveryContextV1,
    policy: CellDiscoveryAddressPolicyV1,
    bootstrap: SocketAddr,
    client: CellProviderDirectoryV1,
}

impl Directory {
    fn fetch(
        &self,
        cache: &CellStoreV1,
        contract: &CellRs46ShardContractV1,
        endpoint: SocketAddr,
        out: &Path,
    ) -> (CellManifestV1, CellFetchReportV1, u64, u64) {
        let request = CellDiscoveryRequestV1 {
            context: self.context,
            cell_context: cell_discovery_context_digest(contract.manifest().context()).unwrap(),
            manifest: contract.manifest().id(),
        };
        // Public deterministic development fixture. This signs an endpoint
        // statement, not the publisher's content or provider arrangement.
        let key = SigningKey::from_bytes(&[17 + contract.owner().slot; 32]);
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs();
        let signed = CellProviderRecordV1::sign(
            CellProviderStatementV1 {
                request,
                owner: key.verifying_key().to_bytes(),
                endpoint,
                sequence: 1,
                issued_unix_seconds: now,
                expires_unix_seconds: now + 300,
            },
            &key,
        )
        .unwrap();
        let ack = announce_cell_provider(
            &signed,
            self.bootstrap,
            &self.policy,
            limits(),
            Instant::now() + limits().overall_timeout,
        )
        .unwrap();
        assert_eq!(ack.connection_attempts, 1);
        assert_eq!(ack.received_response_bytes, 41);
        let options = CellDiscoveryOptionsV1 {
            request,
            bootstraps: vec![self.bootstrap],
            addresses: self.policy.clone(),
        };
        let (manifest, report) = fetch_discovered_cell_to_file(
            cache,
            &self.client,
            &options,
            limits(),
            Instant::now() + limits().overall_timeout,
            out,
        )
        .unwrap();
        assert_eq!(report.discovered_providers, vec![endpoint]);
        assert!(!report.manifest_initial_cache_hit);
        let lookup = report.discovery;
        assert_eq!(lookup.connection_attempts, 1);
        assert_eq!(lookup.rejected_bootstraps, 0);
        assert_eq!(lookup.rejected_records, 0);
        assert_eq!(lookup.record_validation_attempts, 1);
        assert_eq!(
            lookup.received_response_bytes,
            9 + 1 + signed.encode().len() as u64
        );
        (
            manifest,
            report.fetch,
            ack.received_response_bytes,
            lookup.received_response_bytes,
        )
    }
}

#[derive(Default)]
struct Traffic {
    data_response: u64,
    lookup_response: u64,
    announce_response: u64,
    data_request: u64,
    control_request: u64,
    manifest: u64,
    downloaded: u64,
    connections: u64,
}

fn transfer(
    root: &Path,
    dir: &Path,
    pins: &Pins,
    slots: [u8; 4],
    discover: bool,
) -> (Vec<Vec<u8>>, Traffic) {
    let paths = slots.map(|i| prepare(root, dir, &pins.shards[i as usize]));
    let sockets = slots.map(|_| listen());
    let peers = sockets.each_ref().map(address);
    assert_eq!(peers.into_iter().collect::<BTreeSet<_>>().len(), 4);
    let client = cache(&dir.join("client.sqlite"));
    assert_eq!(client.cache_usage().unwrap().chunk_rows, 0);
    let shutdown = AtomicBool::new(false);
    thread::scope(|scope| {
        let _stop = Stop(&shutdown);
        let stop = &shutdown;
        let servers = sockets
            .iter()
            .zip(paths.iter())
            .map(|(listener, path)| {
                let (ready, start) = mpsc::sync_channel(1);
                let server = scope.spawn(move || {
                    serve_cells_bounded_with_ready(
                        listener,
                        path,
                        stop,
                        CellServeLimitsV1 {
                            request_timeout: Duration::from_millis(200),
                            overall_timeout: Duration::from_secs(30),
                            max_workers: 2,
                            max_connections: 2,
                            max_response_bytes: 4 * CAP,
                        },
                        &|| {
                            ready.send(()).unwrap();
                            Ok(())
                        },
                    )
                    .unwrap()
                });
                start.recv_timeout(Duration::from_secs(10)).unwrap();
                server
            })
            .collect::<Vec<_>>();

        let directory = discover.then(|| {
            let listener = listen();
            let bootstrap = address(&listener);
            let mut ports = peers.map(|p| p.port()).to_vec();
            ports.push(bootstrap.port());
            ports.sort_unstable();
            let policy = CellDiscoveryAddressPolicyV1::LoopbackDevOnly { ports };
            let context = CellDiscoveryContextV1 {
                namespace: [slots.iter().fold(64_u8, |mask, &s| mask | (1_u8 << s)); 32],
                network: [82; 32],
                parameters: [83; 32],
                genesis: [84; 32],
            };
            let open =
                |name: &str| CellProviderDirectoryV1::open(&dir.join(name), context).unwrap();
            let client = open("lookup.sqlite");
            let rendezvous = open("rendezvous.sqlite");
            let allowed = policy.clone();
            let server = scope.spawn(move || {
                let report = serve_cell_rendezvous(
                    &listener,
                    &rendezvous,
                    &allowed,
                    stop,
                    CellRendezvousLimitsV1 {
                        request_timeout: Duration::from_millis(250),
                        lifetime: Duration::from_secs(30),
                        max_connections: 8,
                    },
                )
                .unwrap();
                assert_eq!(report.connections, 8);
                assert_eq!(report.rejected_requests, 0);
                assert_eq!(rendezvous.usage().unwrap().retained_identities, 4);
            });
            (
                Directory {
                    context,
                    policy,
                    bootstrap,
                    client,
                },
                server,
            )
        });
        let mut traffic = Traffic::default();
        let mut wires = Vec::new();
        for ((slot, peer), server) in slots.into_iter().zip(peers).zip(servers) {
            let contract = &pins.shards[slot as usize];
            let expected = contract.manifest();
            let out = dir.join(format!("{slot}.crs1"));
            assert!(client.manifest(expected.id()).unwrap().is_none());
            let (manifest, fetched, ack, lookup) = match &directory {
                Some((directory, _)) => directory.fetch(&client, contract, peer, &out),
                None => {
                    let (m, f) =
                        fetch_cell_to_file(&client, expected.id(), &[peer], limits(), &out)
                            .unwrap();
                    (m, f, 0, 0)
                }
            };
            let served = server.join().unwrap();
            assert_eq!(&manifest, expected);
            assert_eq!(fetched.supplying_peers, BTreeSet::from([peer]));
            assert_eq!(fetched.cached_chunks, 0);
            assert_eq!(fetched.downloaded_chunks, 1);
            assert_eq!(fetched.rejected_responses, 0);
            assert_eq!(fetched.downloaded_bytes, expected.size());
            assert_eq!(fetched.connection_attempts, 2 + u64::from(discover));
            assert_eq!(served.completed_requests, 2);
            assert_eq!(served.accepted_connections, 2);
            assert_eq!(served.overloaded_connections, 0);
            let meta = manifest.encode().len() as u64;
            assert_eq!(served.sent_response_bytes, expected.size() + meta + 2 * 9);
            // Native discovery and fetch share response counters. ACK belongs
            // to a different session. Count the lookup exactly once.
            assert_eq!(
                fetched.received_response_bytes,
                served.sent_response_bytes + lookup
            );
            traffic.data_response += served.sent_response_bytes;
            traffic.data_request += 37 * served.completed_requests;
            traffic.lookup_response += lookup;
            traffic.announce_response += ack;
            traffic.manifest += meta;
            traffic.downloaded += fetched.downloaded_bytes;
            traffic.connections += fetched.connection_attempts + u64::from(discover);
            if discover {
                traffic.control_request += 7 + 192 + 7 + CELL_PROVIDER_RECORD_BYTES_V1 as u64;
            }
            let wire = fs::read(out).unwrap();
            let actual = client.chunk(manifest.chunks()[0].sha256).unwrap().unwrap();
            assert_eq!(actual, wire);
            wires.push(wire);
        }
        if let Some((directory, server)) = directory {
            server.join().unwrap();
            assert_eq!(directory.client.usage().unwrap().retained_identities, 4);
        }
        assert_eq!(client.cache_usage().unwrap().chunk_rows, 4);
        assert!(client.manifest(pins.model.id()).unwrap().is_none());
        assert!(client.chunk(pins.model.payload_sha256()).unwrap().is_none());
        (wires, traffic)
    })
}

fn recover(root: &Path, pins: &Pins, role: usize, slots: [u8; 4]) -> Release {
    let round_dir = tempfile::tempdir_in(root).unwrap();
    let dir = round_dir.path();
    let (wires, traffic) = transfer(root, dir, pins, slots, false);
    assert_eq!(traffic.connections, 8);
    assert_eq!(traffic.control_request, 0);
    assert_eq!(traffic.announce_response, 0);
    assert_eq!(traffic.lookup_response, 0);
    let inputs: Vec<_> = slots
        .into_iter()
        .zip(&wires)
        .map(|(index, wire)| CellRs46ShardInputV1 { index, wire })
        .collect();
    let version = pins.content.version();
    let loader = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &owner(version.model().closure(), CellFileRoleV1::Base),
        environment: &owner(version.environment(), CellFileRoleV1::Configuration),
    };
    let pin = pins.content.commitment();
    let decoded = CellVersionContentV2::decode(&pins.content.encode()).unwrap();
    let pinned = decoded.pin_for_owner(&loader, pin).unwrap();
    let target_file = dir.join("repaired.sqlite");
    let target = cache(&target_file);
    assert_eq!(target.cache_usage().unwrap().chunk_rows, 0);
    let len = pins.model.size();
    let reconstruction = len + pins.shards.iter().map(|s| s.manifest().size()).sum::<u64>();
    let mut budget = CellRs46RepairBudgetV1::new_with_cache(
        deadline(),
        1,
        traffic.downloaded,
        reconstruction,
        2 * len,
    );
    let word = pins.shards[0].codeword();
    let repaired = word
        .repair_chunk_to_cache(
            pins.shards[0].binding(),
            word.id(),
            &inputs,
            CellRs46CacheTargetV1 {
                store: &target,
                content: &pinned,
            },
            &mut budget,
        )
        .unwrap();
    assert_eq!(repaired.verified_slots(), slots.as_slice());
    assert!(repaired.rejected_slots().is_empty());
    let missing: Vec<_> = (0_u8..6).filter(|s| !slots.contains(s)).collect();
    assert_eq!(missing.len(), 2);
    assert_eq!(repaired.missing_slots(), missing.as_slice());
    assert!(repaired.cache_readback_observed());
    let usage = budget.usage();
    assert_eq!(usage.attempts_committed, 1);
    assert_eq!(usage.input_bytes_committed, traffic.downloaded);
    assert_eq!(usage.reconstruction_bytes_committed, reconstruction);
    assert_eq!(usage.cache_bytes_committed, 2 * len);
    for file in [&pins.model, &pins.environment] {
        target.put_manifest(file.id(), &file.encode()).unwrap();
    }
    // Local test configuration is supplied out of band. Only the model
    // travels over the four data sockets.
    target
        .put_chunk(&pins.environment.chunks()[0], ENV)
        .unwrap();
    drop(target);
    let reopened = CellStoreV1::open_read_only(&target_file).unwrap();
    decoded
        .verify_cached(&reopened, &loader, pin, &mut scan())
        .unwrap();
    let output = dir.join("model.safetensors");
    reopened.materialize(&pins.model, &output).unwrap();
    let mut reader = fs::File::open(&output).unwrap();
    let verified = pins
        .tensor
        .verify_reader(
            version.model(),
            pins.tensor.id(),
            0,
            &mut reader,
            deadline(),
        )
        .unwrap();
    assert_eq!(verified.tensor_count, 1);
    assert_eq!(verified.payload_bytes, len);
    assert_eq!(verified.payload_sha256, pins.model.payload_sha256());
    let bytes = fs::read(output).unwrap();
    assert_eq!(bytes, repaired.source());
    let header_size = u64::from_le_bytes(bytes[..8].try_into().unwrap()) as usize;
    let release = Release::from_verified(role, &bytes[8 + header_size..]);
    println!(
        "ROUTE_LOAD {}",
        json!({
            "role": role,
            "slots": slots,
            "missing": missing,
            "source_sha256": hex::encode(verified.payload_sha256),
            "runtime_le16_sha256": ([BASE, TRANSPOSE][role]),
            "source_bytes": len,
            "parameters": release.weights.len(),
            "tcv2_reopened": true,
            "profile": "configured",
            "data_listeners": 4,
            "connections": traffic.connections,
            "crs1_bytes": traffic.downloaded,
            "manifest_bytes": traffic.manifest,
            "data_response_bytes": traffic.data_response,
            "data_request_bytes_calculated": traffic.data_request,
            "application_bytes_calculated": traffic.data_response + traffic.data_request,
            "reconstruction_bytes_reserved": usage.reconstruction_bytes_committed,
            "cache_bytes_reserved": usage.cache_bytes_committed,
        })
    );
    release
}

fn load(role: usize, slots: [u8; 4]) -> Arc<Release> {
    let dir = tempfile::tempdir().unwrap();
    let pins = originate(dir.path(), role, slots);
    let active = recover(dir.path(), &pins, role, slots);
    drop(pins);
    dir.close().unwrap();
    Arc::new(active)
}

fn snapshot(current: &RwLock<Arc<Release>>) -> Arc<Release> {
    Arc::clone(&current.read().unwrap())
}

#[test]
fn native_route_hot_after_rs46() {
    assert_eq!(&FIXTURE[..8], b"ROUTEv1\0");
    assert_eq!(digest(FIXTURE), BLOB);
    assert_eq!(digest(training(0)), BASE);
    assert_eq!(digest(training(1)), FIT);
    let current = RwLock::new(load(0, FIRST));

    let (old, new) = thread::scope(|scope| {
        let (admitted, ready) = mpsc::sync_channel(0);
        let (resume, run) = mpsc::sync_channel(0);
        let active = &current;
        let pending = scope.spawn(move || {
            let held = snapshot(active);
            admitted.send(()).unwrap();
            run.recv().unwrap();
            verify_request(&held, 0)
        });
        ready.recv().unwrap();
        // No write lock is held during provider startup, transport or validation.
        let next = load(1, NEXT);
        let previous = std::mem::replace(&mut *current.write().unwrap(), next);
        let new = verify_request(&snapshot(&current), 1);
        resume.send(()).unwrap();
        let old = pending.join().unwrap();
        *current.write().unwrap() = previous;
        assert_eq!(verify_request(&snapshot(&current), 0), old);
        (old, new)
    });

    let mut changed = [0_usize; 2];
    for (i, (a, b)) in old.predictions.iter().zip(&new.predictions).enumerate() {
        changed[usize::from(i >= HISTORY)] += usize::from(a != b);
    }
    assert_eq!(changed, [68, 35]);
    let prediction_digests = [&old, &new].map(|result| {
        let (history, archive) = result.predictions.split_at(HISTORY);
        [digest(history), digest(archive)]
    });
    println!(
        "ROUTE_HOT {}",
        json!({
            "fixture": BLOB,
            "rows": [HISTORY, ARCHIVE],
            "correct_by_role": [old.correct, new.correct],
            "changed": changed,
            "prediction_sha256": prediction_digests,
            "score_sha256": [old.score_sha256, new.score_sha256],
            "distinct_prediction_checks": 2 * (HISTORY + ARCHIVE),
            "distinct_score_checks": 2 * CLASSES * (HISTORY + ARCHIVE),
            "pending_parent": true,
            "next_candidate": true,
            "rollback_replayed": true,
            "production_activation": false,
            "wan": false,
            "independent_operators": false,
        })
    );
}
