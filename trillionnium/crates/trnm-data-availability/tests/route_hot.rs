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

fn originate<const N: usize>(root: &Path, role: usize, slots: [u8; N]) -> Pins {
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
    client_path: &Path,
) -> (Vec<Vec<u8>>, Traffic) {
    let paths = slots.map(|i| prepare(root, dir, &pins.shards[i as usize]));
    let sockets = slots.map(|_| listen());
    let peers = sockets.each_ref().map(address);
    assert_eq!(peers.into_iter().collect::<BTreeSet<_>>().len(), 4);
    let client = cache(client_path);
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
    let (wires, traffic) = transfer(root, dir, pins, slots, false, &dir.join("client.sqlite"));
    assert_eq!(traffic.connections, 8);
    assert_eq!(traffic.control_request, 0);
    assert_eq!(traffic.announce_response, 0);
    assert_eq!(traffic.lookup_response, 0);
    recover_from_inputs(dir, pins, role, slots, &wires, Some(&traffic))
}

fn recover_from_inputs(
    dir: &Path,
    pins: &Pins,
    role: usize,
    slots: [u8; 4],
    wires: &[Vec<u8>],
    traffic: Option<&Traffic>,
) -> Release {
    assert_eq!(wires.len(), slots.len());
    let input_bytes = wires.iter().map(|w| w.len() as u64).sum::<u64>();
    let inputs: Vec<_> = slots
        .into_iter()
        .zip(wires)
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
    let mut budget =
        CellRs46RepairBudgetV1::new_with_cache(deadline(), 1, input_bytes, reconstruction, 2 * len);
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
    assert_eq!(usage.input_bytes_committed, input_bytes);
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
    let Some(traffic) = traffic else {
        return release;
    };
    assert_eq!(usage.input_bytes_committed, traffic.downloaded);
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

// The real local adoption journal is the only selector in this test.
// The historical reader has no authority to issue a current-version receipt.
#[cfg(unix)]
mod adopted {
    mod route_delta;
    mod route_resume;

    use super::*;
    use std::{os::unix::fs::PermissionsExt, process::Command};

    const RULES: &[u8] = br#"{"tensor":"weights","layout":"class-major"}"#;
    const LIMITS: CellResidencyConfigV1 = CellResidencyConfigV1 {
        max_resident_bytes: CAP,
        max_resident_closures: 3,
        max_chunk_references: 5,
    };
    const EXECUTION: CellExecutionBoundaryV1 = CellExecutionBoundaryV1 {
        network: [31; 32],
        consensus: [32; 32],
        fees: [33; 32],
        root_authority: [34; 32],
        node_software: [35; 32],
        protocol_configuration: [36; 32],
    };

    fn make_release(
        dir: &Path,
        store: &CellStoreV1,
        parent: Option<&CellReleaseSnapshotV1>,
    ) -> CellReleaseSnapshotV1 {
        make_release_in_environment(dir, store, parent, ENV)
    }

    fn make_release_in_environment(
        dir: &Path,
        store: &CellStoreV1,
        parent: Option<&CellReleaseSnapshotV1>,
        environment: &[u8],
    ) -> CellReleaseSnapshotV1 {
        let pack = |name: &str, bytes: &[u8], ctx| {
            let path = dir.join(name);
            fs::write(&path, bytes).unwrap();
            let ready = store.pack_file_batched(&path, ctx, 16_384).unwrap();
            fs::remove_file(path).unwrap();
            ready
        };
        let env = pack("env", environment, context([5; 32]));
        let runtime = closure(
            &env,
            "runtime/config.json",
            CellFileRoleV1::Configuration,
            1,
        );
        let mut ctx = context(runtime.id());
        let mut lineage = vec![];
        if let Some(old) = parent {
            ctx.parent = old.version().model().id();
            lineage.push(ctx.parent);
        }
        let role = usize::from(parent.is_some());
        let weights = pack("weights", &payload(role), ctx.clone());
        let rules = pack("rules", RULES, ctx.clone());
        let file = |m: &CellManifestV1, path: &str, role, dependencies| CellClosureFileV1 {
            path: path.into(),
            role,
            manifest: m.id(),
            payload_sha256: m.payload_sha256(),
            payload_bytes: m.size(),
            dependencies,
        };
        let files = vec![
            file(&weights, "base.safetensors", CellFileRoleV1::Base, vec![1]),
            file(&rules, "rules.json", CellFileRoleV1::Configuration, vec![]),
        ];
        let base =
            CellReleaseClosureV1::new(ctx, 2 + role as u64, [7; 32], vec![0], files).unwrap();
        let model = CellModelReleaseRootV1::new(base, lineage).unwrap();
        let contract = CellTensorContractV1::new(
            model.id(),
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
        let tensors = CellTensorModelManifestV1::new(model.clone(), contract).unwrap();
        let mut manifests = vec![env, weights, rules];
        manifests.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(model, runtime, manifests).unwrap();
        CellReleaseSnapshotV1::new(version, tensors, 1, [8; 32]).unwrap()
    }

    fn policy(first: &CellReleaseSnapshotV1) -> CellAdoptionPolicyV1 {
        let boundary = CellModelUpdateBoundaryV1::new(
            first.version(),
            vec![CellFileRoleV1::Base],
            EXECUTION,
            CAP,
            16,
        )
        .unwrap();
        CellAdoptionPolicyV1::new([41; 32], [42; 32], [43; 32], boundary).unwrap()
    }

    fn choice<'a>(
        owner: &'a mut CellAdoptionOwnerV1,
        snapshot: &'a CellAdoptionSnapshotV1,
    ) -> CellAdoptionUseV1<'a> {
        CellAdoptionUseV1 {
            owner,
            snapshot,
            execution: &EXECUTION,
        }
    }

    fn check(
        view: &CellResidentReleaseSnapshotViewV1<'_, '_>,
        route: &CellReleaseSnapshotV1,
        role: usize,
    ) {
        assert_eq!(view.version().commitment(), route.version().commitment());
        assert_eq!(view.tensors().model_root(), route.version().model().id());
        assert_eq!(view.composition().chunks().next().unwrap(), RULES);
        assert_eq!(
            view.version().environment().files()[0]
                .chunks()
                .next()
                .unwrap(),
            ENV
        );
        let tensor = view.tensors().tensor(0, "weights").unwrap();
        assert_eq!(tensor.shape(), &[3, 257]);
        let mut bytes = [0; PARAMS * 4];
        tensor.copy_bytes(0, &mut bytes).unwrap();
        // Independently pinned integer digest, including the fitted transpose.
        Release::from_verified(role, &bytes);
    }

    fn exercise(
        root: &Path,
        first: &CellReleaseSnapshotV1,
        next: &CellReleaseSnapshotV1,
        floor: Option<CellAdoptionSnapshotV1>,
    ) -> CellAdoptionSnapshotV1 {
        let path = root.join("adoption.sqlite");
        let disk = root.join("consumer.sqlite");
        let policy = policy(first);
        let old_model = owner(first.version().model().closure(), CellFileRoleV1::Base);
        let new_model = owner(next.version().model().closure(), CellFileRoleV1::Base);
        let env = owner(first.version().environment(), CellFileRoleV1::Configuration);
        let pins = |s: &CellReleaseSnapshotV1, model| CellReleaseSnapshotLoaderContextV1 {
            snapshot: s.commitment(),
            composition_profile: [8; 32],
            version: CellVersionLoaderContextV1 {
                commitment: s.version().commitment(),
                model,
                environment: &env,
            },
        };
        let old = pins(first, &old_model);
        let new = pins(next, &new_model);
        let live = AtomicBool::new(false);
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        let mut journal;
        let selected = if let Some(recovery) = floor {
            journal = CellAdoptionOwnerV1::open(&path, &policy, &recovery).unwrap();
            let selected = journal.snapshot().unwrap();
            assert_eq!(selected, recovery);
            let cache = CellStoreV1::open_read_only(&disk).unwrap();
            pool.prepare_cached(
                &cache,
                next.version().environment(),
                &env,
                deadline(),
                &live,
            )
            .unwrap();
            pool.prepare_cached(
                &cache,
                next.version().model().closure(),
                &new_model,
                deadline(),
                &live,
            )
            .unwrap();
            selected
        } else {
            let store = cache(&disk);
            pool.prepare_cached(
                &store,
                first.version().environment(),
                &env,
                deadline(),
                &live,
            )
            .unwrap();
            pool.prepare_cached(
                &store,
                first.version().model().closure(),
                &old_model,
                deadline(),
                &live,
            )
            .unwrap();
            {
                let task = pool
                    .admit_local_release_snapshot([1; 32], first, &old, LIMITS, deadline(), &live)
                    .unwrap();
                task.with_local([1; 32], &old, |v| check(&v, first, 0))
                    .unwrap();
            }
            journal = CellAdoptionOwnerV1::create(&path, &policy).unwrap();
            journal
                .observe_candidate(first.version(), None, CellCandidateEvidenceV1::default())
                .unwrap();
            let initial = journal.snapshot().unwrap();
            journal
                .decide(
                    [1; 32],
                    &initial,
                    CellAdoptionActionV1::Adopt,
                    old.version.commitment,
                    [51; 64],
                )
                .unwrap();
            let before = journal.snapshot().unwrap();
            journal
                .observe_candidate(
                    next.version(),
                    Some(old.version.commitment),
                    CellCandidateEvidenceV1::default(),
                )
                .unwrap();
            // Transfer metadata first. Rules and environment are shared, only the
            // fitted weight chunk is absent from this consumer's cache.
            for m in next.version().manifests() {
                store.put_manifest(m.id(), &m.encode()).unwrap();
            }
            let usage = pool.usage();
            let prepare = |pool: &mut CellResidencyV1| {
                pool.prepare_cached(
                    &store,
                    next.version().model().closure(),
                    &new_model,
                    deadline(),
                    &live,
                )
            };
            assert!(matches!(prepare(&mut pool), Err(CellErrorV1::Unavailable)));
            assert_eq!(pool.usage(), usage);
            assert_eq!(journal.snapshot().unwrap(), before);
            let current = pool
                .admit_local_release_snapshot([2; 32], first, &old, LIMITS, deadline(), &live)
                .unwrap();
            current
                .with_adopted_version([2; 32], &old, choice(&mut journal, &before), |v| {
                    check(&v, first, 0)
                })
                .unwrap();
            let id = next.version().model().closure().files()[0].manifest;
            let manifest = store.manifest(id).unwrap().unwrap();
            assert_eq!(manifest.chunks().len(), 1);
            store.put_chunk(&manifest.chunks()[0], &payload(1)).unwrap();
            prepare(&mut pool).unwrap();
            assert_eq!(pool.usage().unique_chunks, 4);
            assert_eq!(pool.usage().chunk_references, 5);
            let staged = pool
                .admit_local_release_snapshot([3; 32], next, &new, LIMITS, deadline(), &live)
                .unwrap();
            staged
                .with_local([3; 32], &new, |v| check(&v, next, 1))
                .unwrap();
            let history = pool
                .admit_local_release_snapshot([4; 32], first, &old, LIMITS, deadline(), &live)
                .unwrap();
            let mut writer = CellAdoptionOwnerV1::open(&path, &policy, &before).unwrap();
            let mut adopt = || {
                writer.decide(
                    [2; 32],
                    &before,
                    CellAdoptionActionV1::Adopt,
                    new.version.commitment,
                    [52; 64],
                )
            };
            let old_ref = &old;
            history.with_adopted_version([4; 32], &old, choice(&mut journal, &before), |v| {
                check(&v, first, 0);
                assert!(matches!(adopt(), Err(CellErrorV1::Sql(e)) if e.sqlite_error_code() == Some(rusqlite::ErrorCode::DatabaseBusy)));
            }).unwrap();
            // Historical access uses the immutable local handle only. The two
            // typed consumers overlap without holding two current selections.
            let selected = thread::scope(|scope| {
                let (start, ready) = mpsc::sync_channel(0);
                let (resume, wait) = mpsc::sync_channel(0);
                let reader = scope.spawn(move || {
                    history
                        .with_local([4; 32], old_ref, |v| {
                            check(&v, first, 0);
                            start.send(()).unwrap();
                            wait.recv().unwrap();
                            check(&v, first, 0);
                        })
                        .unwrap();
                });
                ready.recv().unwrap();
                let after = adopt().unwrap().after().clone();
                staged
                    .with_adopted_version([3; 32], &new, choice(&mut journal, &after), |v| {
                        check(&v, next, 1);
                        resume.send(()).unwrap();
                        reader.join().unwrap();
                    })
                    .unwrap();
                after
            });
            let historical = pool
                .admit_local_release_snapshot([6; 32], first, &old, LIMITS, deadline(), &live)
                .unwrap();
            assert!(matches!(
                historical.with_adopted_version(
                    [6; 32],
                    &old,
                    choice(&mut journal, &before),
                    |_| panic!("stale selection reached consumer")
                ),
                Err(CellErrorV1::Invalid("adoption selected use snapshot"))
            ));
            selected
        };
        assert_eq!(selected.revision(), 2);
        assert_eq!(selected.selected(), Some(new.version.commitment));
        let request = pool
            .admit_local_release_snapshot([5; 32], next, &new, LIMITS, deadline(), &live)
            .unwrap();
        request
            .with_adopted_version([5; 32], &new, choice(&mut journal, &selected), |v| {
                check(&v, next, 1)
            })
            .unwrap();
        assert_eq!(journal.snapshot().unwrap(), selected);
        selected
    }

    #[test]
    fn typed_route_tracks_adoption_over_partial_staging_history_and_restart() {
        assert_eq!(digest(FIXTURE), BLOB);
        if let Some(root) = std::env::var_os("ROUTE_ADOPTED_READBACK") {
            let root = PathBuf::from(root);
            let decode = |key| hex::decode(std::env::var(key).unwrap()).unwrap();
            let restore = |key| {
                CellReleaseSnapshotV1::decode_pinned(
                    &fs::read(root.join(key)).unwrap(),
                    decode(key).try_into().unwrap(),
                )
                .unwrap()
            };
            let floor = CellAdoptionSnapshotV1::decode(&decode("ROUTE_ADOPTED_FLOOR")).unwrap();
            exercise(
                &root,
                &restore("CTS_FIRST"),
                &restore("CTS_NEXT"),
                Some(floor),
            );
            println!("COLD_ADOPTED_OK");
            return;
        }
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().canonicalize().unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
        let first = make_release(&root, &cache(&root.join("consumer.sqlite")), None);
        let remote = tempfile::tempdir().unwrap();
        let next = make_release(
            remote.path(),
            &cache(&remote.path().join("source.sqlite")),
            Some(&first),
        );
        remote.close().unwrap();
        let floor = exercise(&root, &first, &next, None);
        fs::write(root.join("CTS_FIRST"), first.encode()).unwrap();
        fs::write(root.join("CTS_NEXT"), next.encode()).unwrap();
        let child = Command::new(std::env::current_exe().unwrap())
            .args([
                "adopted::typed_route_tracks_adoption_over_partial_staging_history_and_restart",
                "--exact",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("ROUTE_ADOPTED_READBACK", &root)
            .env("ROUTE_ADOPTED_FLOOR", hex::encode(floor.encode()))
            .env("CTS_FIRST", hex::encode(first.commitment()))
            .env("CTS_NEXT", hex::encode(next.commitment()))
            .output()
            .unwrap();
        let stdout = String::from_utf8(child.stdout).unwrap();
        assert!(
            child.status.success() && stdout.contains("COLD_ADOPTED_OK"),
            "{stdout}\n{}",
            String::from_utf8_lossy(&child.stderr)
        );
        println!(
            "ADOPTED_ROUTE {}",
            json!({
                "fixture": BLOB, "integer_sha256": [BASE, TRANSPOSE],
                "tcv1": [hex::encode(first.version().commitment()), hex::encode(next.version().commitment())],
                "cts1": [hex::encode(first.commitment()), hex::encode(next.commitment())],
                "revision": floor.revision(), "child_reopened": true,
            })
        );
    }

    // The two public release pins were recorded before this consumer test.
    // The score digests also occur in the independent route_retained fixture.
    const TYPED: [&str; 2] = [
        "8feba75faa83360341fe64459d74fb04de9643c4da5593141ecca4a4455528f893e9a190be28b8df5c8797062e5eed04adb94eed0c51fe7e07c0d8d54debc816",
        "954076e6bd3253ed7dd3d2166abc880c9959b81e4b3fef9094bc26bffa7c8168d8c2ba07eaec3f4f0a0a8e40dce7283397118acea660ac01306e4a166c7341ec",
    ];
    pub(super) const SCORES: [&str; 2] = [
        "47b7f3fed2d96c2c4399f43aef0931fb0c6805dadfa6442f7a93d3f880107645",
        "27e5627577108980d69ba85a532c81dd94c0e3e46340bd2cb9ae10b749a87ff6",
    ];

    struct TypedRoute<'a> {
        release: &'a CellReleaseSnapshotV1,
        model: CellLoaderContextV1,
        environment: CellLoaderContextV1,
        role: usize,
    }

    impl<'a> TypedRoute<'a> {
        fn load(
            pool: &mut CellResidencyV1,
            store: &CellStoreV1,
            release: &'a CellReleaseSnapshotV1,
            role: usize,
        ) -> Self {
            assert_eq!(hex::encode(release.commitment()), TYPED[role]);
            let version = release.version();
            let model = owner(version.model().closure(), CellFileRoleV1::Base);
            let environment = owner(version.environment(), CellFileRoleV1::Configuration);
            let end = deadline();
            let stop = AtomicBool::new(false);
            pool.prepare_cached(store, version.environment(), &environment, end, &stop)
                .unwrap();
            pool.prepare_cached(store, version.model().closure(), &model, end, &stop)
                .unwrap();
            let route = Self {
                release,
                model,
                environment,
                role,
            };
            // Validate both the rules and the real typed weights before adoption.
            let task = [71 + role as u8; 32];
            let pins = route.pins();
            pool.admit_local_release_snapshot(task, release, &pins, LIMITS, end, &stop)
                .unwrap()
                .with_local(task, &pins, |v| check(&v, release, role))
                .unwrap();
            route
        }

        fn pins(&self) -> CellReleaseSnapshotLoaderContextV1<'_> {
            CellReleaseSnapshotLoaderContextV1 {
                snapshot: self.release.commitment(),
                composition_profile: [8; 32],
                version: CellVersionLoaderContextV1 {
                    commitment: self.release.version().commitment(),
                    model: &self.model,
                    environment: &self.environment,
                },
            }
        }

        fn select(
            &self,
            pool: &mut CellResidencyV1,
            prior: Option<CellLocalSelectionStateV1>,
            task: CellDigestV1,
        ) -> CellLocalReleaseSelectionV1 {
            pool.select_local_release_snapshot(
                prior,
                task,
                self.release,
                &self.pins(),
                LIMITS,
                deadline(),
                &AtomicBool::new(false),
            )
            .unwrap()
        }

        fn infer(
            &self,
            pool: &CellResidencyV1,
            ticket: CellLocalReleaseSelectionV1,
            task: CellDigestV1,
            adoption: CellAdoptionUseV1<'_>,
            calls: &std::cell::Cell<usize>,
        ) -> CellResultV1<Response> {
            let pins = self.pins();
            let end = deadline();
            let stop = AtomicBool::new(false);
            let resident = pool.admit_selected_local_release_snapshot(
                ticket,
                task,
                self.release,
                &pins,
                LIMITS,
                end,
                &stop,
            )?;
            let result = resident.with_adopted_version(task, &pins, adoption, |view| {
                calls.set(calls.get() + 1);
                check(&view, self.release, self.role);
                // Only resident F32 values supply the scorer. The original
                // training arrays are read separately by the per-case oracle.
                let t = view.tensors().tensor(0, "weights").unwrap();
                let weights = (0..PARAMS as u64)
                    .map(|i| {
                        let value = t.read_f32(i).unwrap();
                        let integer = value as i16;
                        assert_eq!(value.to_bits(), f32::from(integer).to_bits());
                        integer
                    })
                    .collect();
                let model = Release {
                    role: self.role,
                    weights,
                };
                let response = verify_request(&model, self.role);
                assert_eq!(response.score_sha256, SCORES[self.role]);
                response
            })?;
            assert!(Instant::now() < end);
            Ok(result)
        }
    }

    #[test]
    fn adopted_route_scores_only_matching_local_and_durable_versions() {
        assert_eq!(digest(FIXTURE), BLOB);
        assert_eq!(digest(training(0)), BASE);
        assert_eq!(digest(training(1)), FIT);
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().canonicalize().unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
        let disk = root.join("consumer.sqlite");
        let db = root.join("owner.sqlite");
        let store = cache(&disk);
        let first = make_release(&root, &store, None);
        let next = make_release(&root, &store, Some(&first));
        let policy = policy(&first);
        let calls = std::cell::Cell::new(0);
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        let parent = TypedRoute::load(&mut pool, &store, &first, 0);
        let candidate = TypedRoute::load(&mut pool, &store, &next, 1);
        let mut journal = CellAdoptionOwnerV1::create(&db, &policy).unwrap();
        let a = first.version().commitment();
        let b = next.version().commitment();
        journal
            .observe_candidate(first.version(), None, CellCandidateEvidenceV1::default())
            .unwrap();
        let genesis = journal.snapshot().unwrap();
        let initial = journal
            .decide([1; 32], &genesis, CellAdoptionActionV1::Adopt, a, [51; 64])
            .unwrap();
        let old = parent.select(&mut pool, None, [73; 32]);
        let before = parent
            .infer(
                &pool,
                old,
                [74; 32],
                choice(&mut journal, initial.after()),
                &calls,
            )
            .unwrap();
        journal
            .observe_candidate(next.version(), Some(a), CellCandidateEvidenceV1::default())
            .unwrap();
        let switch = journal
            .decide(
                [2; 32],
                initial.after(),
                CellAdoptionActionV1::Adopt,
                b,
                [52; 64],
            )
            .unwrap();
        let floor = switch.after();
        assert_eq!(floor.revision(), 2);
        // The local ticket still matches its own pool. It cannot override
        // the new durable selection during this explicit handoff interval.
        assert_eq!(pool.release_selection(), Some(old));
        assert!(matches!(
            parent.infer(&pool, old, [75; 32], choice(&mut journal, floor), &calls),
            Err(CellErrorV1::Invalid("adoption selected use snapshot"))
        ));
        assert_eq!(calls.get(), 1);
        let active = candidate.select(
            &mut pool,
            Some(CellLocalSelectionStateV1::Release(old)),
            [76; 32],
        );
        let after = candidate
            .infer(&pool, active, [77; 32], choice(&mut journal, floor), &calls)
            .unwrap();
        assert_eq!(
            before
                .predictions
                .iter()
                .zip(&after.predictions)
                .filter(|(a, b)| a != b)
                .count(),
            103
        );
        assert_eq!(journal.snapshot().unwrap(), *floor);
        drop(journal);
        drop(pool);
        drop(store);

        let mut reopened = CellAdoptionOwnerV1::open(&db, &policy, floor).unwrap();
        let disk_only = CellStoreV1::open_read_only(&disk).unwrap();
        let mut fresh = CellResidencyV1::new(LIMITS).unwrap();
        let restored = TypedRoute::load(&mut fresh, &disk_only, &next, 1);
        assert!(fresh.local_selection().is_none());
        let ticket = restored.select(&mut fresh, None, [78; 32]);
        assert_ne!(ticket, active);
        let repeat = restored
            .infer(
                &fresh,
                ticket,
                [79; 32],
                choice(&mut reopened, floor),
                &calls,
            )
            .unwrap();
        assert_eq!(repeat, after);
        assert_eq!(reopened.snapshot().unwrap(), *floor);
        assert_eq!(calls.get(), 3);
        println!(
            "ADOPTED_INFERENCE {}",
            json!({
                "fixture": BLOB, "cts1": TYPED, "tcv1": [hex::encode(a), hex::encode(b)],
                "score_sha256": [before.score_sha256, after.score_sha256, repeat.score_sha256],
                "correct_by_role": [before.correct, after.correct],
                "local_revisions": [old.revision(), active.revision(), ticket.revision()],
                "durable_revision": floor.revision(), "calls": calls.get(),
                "distinct_predictions": 2 * (HISTORY + ARCHIVE),
                "distinct_scores": 2 * CLASSES * (HISTORY + ARCHIVE),
                "same_process_reopen": true, "production_activation": false,
            })
        );
    }

    // A fresh owner must authorize this environment separately. Its dimensional
    // contract matches ENV; the release identity and exact bytes do not.
    const ALT_ENV: &[u8] = br#"{"fixture":"route-hot","classes":3,"inputs":257,"revision":2}"#;

    impl<'a> TypedRoute<'a> {
        fn descriptor(release: &'a CellReleaseSnapshotV1, role: usize) -> Self {
            let v = release.version();
            Self {
                release,
                model: owner(v.model().closure(), CellFileRoleV1::Base),
                environment: owner(v.environment(), CellFileRoleV1::Configuration),
                role,
            }
        }

        fn warm(
            &self,
            store: &CellStoreV1,
            pool: &mut CellResidencyV1,
            task: u8,
        ) -> CellResultV1<()> {
            let end = deadline();
            let result = pool.prepare_cached_release_snapshot(
                store,
                [task; 32],
                self.release,
                &self.pins(),
                LIMITS,
                end,
                &AtomicBool::new(false),
            );
            assert!(Instant::now() < end);
            result
        }
    }

    #[test]
    fn cached_route_staging_preserves_scores_through_handoff_and_rollback() {
        assert_eq!(digest(FIXTURE), BLOB);
        assert_eq!(digest(training(0)), BASE);
        assert_eq!(digest(training(1)), FIT);
        let dir = tempfile::tempdir().unwrap();
        let root = dir.path().canonicalize().unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
        let disk = root.join("consumer.sqlite");
        let db = root.join("owner.sqlite");
        let store = cache(&disk);
        let first = make_release(&root, &store, None);
        let next = make_release(&root, &store, Some(&first));
        let other = make_release_in_environment(&root, &store, Some(&first), ALT_ENV);
        drop(store);
        let store = CellStoreV1::open_read_only(&disk).unwrap();
        let a = TypedRoute::descriptor(&first, 0);
        let b = TypedRoute::descriptor(&next, 1);
        let alt = TypedRoute::descriptor(&other, 1);
        assert_eq!(hex::encode(first.commitment()), TYPED[0]);
        assert_eq!(hex::encode(next.commitment()), TYPED[1]);
        // Fixed at fixture generation, before running the pinned regression.
        assert_eq!(hex::encode(other.commitment()), "ad91a019b796c7596b2fab258daf656142d7fc40c015fc6e7df7fb65635aa1c5ba9d916cf959bf0a23df46f4519cbc4c74b60580fc322298fb7655f41020be64");
        assert_ne!(other.commitment(), next.commitment());
        assert_ne!(a.environment.closure_id, alt.environment.closure_id);
        assert_ne!(a.model.closure_id, alt.model.closure_id);
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        let calls = std::cell::Cell::new(0);
        let authority = policy(&first);
        let mut journal = CellAdoptionOwnerV1::create(&db, &authority).unwrap();
        journal
            .observe_candidate(first.version(), None, CellCandidateEvidenceV1::default())
            .unwrap();
        a.warm(&store, &mut pool, 1).unwrap();
        let genesis = journal.snapshot().unwrap();
        let initial = journal
            .decide(
                [1; 32],
                &genesis,
                CellAdoptionActionV1::Adopt,
                first.version().commitment(),
                [51; 64],
            )
            .unwrap();
        let old = a.select(&mut pool, None, [2; 32]);
        let before = a
            .infer(
                &pool,
                old,
                [3; 32],
                choice(&mut journal, initial.after()),
                &calls,
            )
            .unwrap();

        // Two of three slots in use. ALT_ENV fits, but the next mapping
        // cannot fit. Unwind the environment and leave A fully usable.
        let baseline = pool.usage();
        assert_eq!(baseline.resident_closures, 2);
        assert!(matches!(
            alt.warm(&store, &mut pool, 4),
            Err(CellErrorV1::Invalid("resident closure budget"))
        ));
        assert_eq!(pool.usage(), baseline);
        assert_eq!(pool.release_selection(), Some(old));
        assert_eq!(journal.snapshot().unwrap(), *initial.after());
        let continued = a
            .infer(
                &pool,
                old,
                [5; 32],
                choice(&mut journal, initial.after()),
                &calls,
            )
            .unwrap();
        assert_eq!(continued, before);

        // The original owner can admit a successor sharing ENV.
        journal
            .observe_candidate(
                next.version(),
                Some(first.version().commitment()),
                CellCandidateEvidenceV1::default(),
            )
            .unwrap();
        b.warm(&store, &mut pool, 6).unwrap();
        assert_eq!(pool.usage().resident_closures, 3);
        assert_eq!(pool.usage().chunk_references, 5);
        assert_eq!(pool.usage().unique_chunks, 4);
        assert_eq!(pool.release_selection(), Some(old));
        let adopted = journal
            .decide(
                [2; 32],
                initial.after(),
                CellAdoptionActionV1::Adopt,
                next.version().commitment(),
                [52; 64],
            )
            .unwrap();
        let current = b.select(
            &mut pool,
            Some(CellLocalSelectionStateV1::Release(old)),
            [7; 32],
        );
        let fitted = b
            .infer(
                &pool,
                current,
                [8; 32],
                choice(&mut journal, adopted.after()),
                &calls,
            )
            .unwrap();
        assert_eq!(
            before
                .predictions
                .iter()
                .zip(&fitted.predictions)
                .filter(|(l, r)| l != r)
                .count(),
            103
        );

        // B is no longer current in the durable owner, even before the
        // local ticket changes. A fresh task must not reach the B consumer.
        let rollback = journal
            .decide(
                [3; 32],
                adopted.after(),
                CellAdoptionActionV1::Rollback,
                first.version().commitment(),
                [53; 64],
            )
            .unwrap();
        let floor = rollback.after();
        assert_eq!(floor.revision(), 3);
        assert_eq!(floor.selected(), Some(first.version().commitment()));
        assert_eq!(calls.get(), 3);
        assert!(matches!(
            b.infer(&pool, current, [9; 32], choice(&mut journal, floor), &calls),
            Err(CellErrorV1::Invalid("adoption selected use snapshot"))
        ));
        assert_eq!(calls.get(), 3);
        let back = a.select(
            &mut pool,
            Some(CellLocalSelectionStateV1::Release(current)),
            [10; 32],
        );
        assert_eq!(back.revision(), 3);
        pool.evict(b.model.closure_id).unwrap();
        assert_eq!(pool.usage(), baseline);
        drop(journal);
        drop(pool);
        drop(store);

        let store = CellStoreV1::open_read_only(&disk).unwrap();
        let mut journal = CellAdoptionOwnerV1::open(&db, &authority, floor).unwrap();
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        a.warm(&store, &mut pool, 11).unwrap();
        assert_eq!(pool.local_selection(), None);
        let restored = a.select(&mut pool, None, [12; 32]);
        let replay = a
            .infer(
                &pool,
                restored,
                [13; 32],
                choice(&mut journal, floor),
                &calls,
            )
            .unwrap();
        assert_eq!(replay, before);
        assert_eq!(calls.get(), 4);
        // The old bytes still exist on disk. History remains readable after
        // restart, but the recovered floor still excludes B from current use.
        b.warm(&store, &mut pool, 17).unwrap();
        assert_eq!(pool.release_selection(), Some(restored));
        {
            let task = [18; 32];
            let pins = b.pins();
            let live = AtomicBool::new(false);
            let end = deadline();
            let history = pool
                .admit_local_release_snapshot(task, &next, &pins, LIMITS, end, &live)
                .unwrap();
            history
                .with_local(task, &pins, |view| check(&view, &next, 1))
                .unwrap();
            let result =
                history.with_adopted_version(task, &pins, choice(&mut journal, floor), |_| {
                    calls.set(calls.get() + 1)
                });
            assert!(matches!(
                result,
                Err(CellErrorV1::Invalid("adoption selected use snapshot"))
            ));
            assert!(Instant::now() < end);
            assert_eq!(calls.get(), 4);
        }
        drop(pool);

        // No permission carries over. This separate owner bootstraps from
        // the exact non-origin checkpoint with the second environment.
        let mut independent =
            CellAdoptionOwnerV1::create(&root.join("other.sqlite"), &policy(&other)).unwrap();
        independent
            .observe_candidate(other.version(), None, CellCandidateEvidenceV1::default())
            .unwrap();
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        alt.warm(&store, &mut pool, 14).unwrap();
        let origin = independent.snapshot().unwrap();
        let separate = independent
            .decide(
                [4; 32],
                &origin,
                CellAdoptionActionV1::Adopt,
                other.version().commitment(),
                [54; 64],
            )
            .unwrap();
        let ticket = alt.select(&mut pool, None, [15; 32]);
        let end = deadline();
        let live = AtomicBool::new(false);
        let pins = alt.pins();
        let task = [16; 32];
        assert_eq!(separate.after().revision(), 1);
        let selected = pool
            .admit_selected_local_release_snapshot(ticket, task, &other, &pins, LIMITS, end, &live)
            .unwrap();
        let alternate = selected
            .with_adopted_version(
                task,
                &pins,
                choice(&mut independent, separate.after()),
                |view| {
                    calls.set(calls.get() + 1);
                    assert_eq!(view.version().commitment(), other.version().commitment());
                    assert_eq!(
                        view.version().environment().files()[0]
                            .chunks()
                            .next()
                            .unwrap(),
                        ALT_ENV
                    );
                    assert_eq!(view.composition().chunks().next().unwrap(), RULES);
                    let tensor = view.tensors().tensor(0, "weights").unwrap();
                    assert_eq!(tensor.shape(), &[3, 257]);
                    let mut bytes = [0; PARAMS * 4];
                    tensor.copy_bytes(0, &mut bytes).unwrap();
                    verify_request(&Release::from_verified(1, &bytes), 1)
                },
            )
            .unwrap();
        assert!(Instant::now() < end);
        assert_eq!(alternate, fitted);
        assert_eq!(calls.get(), 5);
        assert_eq!(journal.snapshot().unwrap(), *floor);
        println!(
            "CACHED_HANDOFF {}",
            json!({
                "fixture": BLOB, "cts1": TYPED, "other_cts1": hex::encode(other.commitment()),
                "environments": [digest(ENV), digest(ALT_ENV)],
                "score_sha256": [before.score_sha256,continued.score_sha256,fitted.score_sha256,replay.score_sha256,alternate.score_sha256],
                "correct_by_role": [before.correct,fitted.correct],
                "distinct_predictions": 2*(HISTORY+ARCHIVE), "distinct_scores": 2*CLASSES*(HISTORY+ARCHIVE),
                "resident_closures_after_cut": baseline.resident_closures, "durable_revision": floor.revision(),
                "other_owner_revision":separate.after().revision(), "calls": calls.get(),
                "blocked_before_local_switch": true, "blocked_after_reopen": true,
                "history_after_reopen": true, "same_process_reopen": true, "production_activation": false,
            })
        );
    }

    // Only the writer creates model bytes. The next process begins with two
    // pinned CTS1 files, the cache, the journal and the owner's recovery floor.
    fn rollback_process(root: &Path, write: bool, via_delta: bool) {
        let db = root.join("owner.sqlite");
        let disk = root.join("consumer.sqlite");
        let checkpoint = root.join("rollback.tas1");
        // Fixed from a prior fixture generation, independent of the reopened files.
        const FLOOR_SHA256: &str =
            "4d58a18432b35fb39726f25215efbacf77e4fc82920b3d9fdb180885d9bb3986";
        let mut blocked = 0;
        let mut historical = 0;
        let store = if write {
            cache(&disk)
        } else {
            CellStoreV1::open_read_only(&disk).unwrap()
        };
        let releases = if write {
            let first = make_release(root, &store, None);
            let next = if via_delta {
                route_delta::stage(root, &store, &first)
            } else {
                make_release(root, &store, Some(&first))
            };
            [first, next]
        } else {
            std::array::from_fn(|i| {
                CellReleaseSnapshotV1::decode_pinned(
                    &fs::read(root.join(format!("{i}.cts1"))).unwrap(),
                    hex::decode(TYPED[i]).unwrap().try_into().unwrap(),
                )
                .unwrap()
            })
        };
        let store = if via_delta && write {
            drop(store);
            CellStoreV1::open_read_only(&disk).unwrap()
        } else {
            store
        };
        let [a, b] = releases.each_ref().map(|r| r.version().commitment());
        let policy = policy(&releases[0]);
        let mut pool = CellResidencyV1::new(LIMITS).unwrap();
        let calls = std::cell::Cell::new(0);
        let mut scores = Vec::new();
        let routes = [
            TypedRoute::descriptor(&releases[0], 0),
            TypedRoute::descriptor(&releases[1], 1),
        ];
        for (i, route) in routes.iter().enumerate() {
            assert_eq!(hex::encode(route.release.commitment()), TYPED[i]);
            route.warm(&store, &mut pool, 31 + i as u8).unwrap();
        }
        assert!(pool.local_selection().is_none());

        let floor = if write {
            let mut journal = CellAdoptionOwnerV1::create(&db, &policy).unwrap();
            let mut head = journal.snapshot().unwrap();
            for (i, route) in routes.iter().enumerate() {
                let version = route.release.version();
                journal
                    .observe_candidate(version, head.selected(), CellCandidateEvidenceV1::default())
                    .unwrap();
                let n = i as u8;
                head = journal
                    .decide(
                        [1 + n; 32],
                        &head,
                        CellAdoptionActionV1::Adopt,
                        version.commitment(),
                        [51 + n; 64],
                    )
                    .unwrap()
                    .after()
                    .clone();
                let prior = pool.local_selection();
                let ticket = route.select(&mut pool, prior, [33 + n; 32]);
                let live = route
                    .infer(
                        &pool,
                        ticket,
                        [35 + n; 32],
                        choice(&mut journal, &head),
                        &calls,
                    )
                    .unwrap();
                scores.push(live.score_sha256);
                fs::write(root.join(format!("{i}.cts1")), route.release.encode()).unwrap();
            }
            assert_eq!(head.selected(), Some(b));
            let reverted = journal
                .decide([3; 32], &head, CellAdoptionActionV1::Rollback, a, [53; 64])
                .unwrap();
            let floor = journal.snapshot().unwrap();
            assert_eq!(reverted.after(), &floor);
            // Exit in the handoff interval, before replacing B's local hint.
            assert_eq!(pool.release_selection().unwrap().version(), b);
            assert_eq!(calls.get(), 2);
            fs::write(&checkpoint, floor.encode()).unwrap();
            floor
        } else {
            let bytes = fs::read(&checkpoint).unwrap();
            assert_eq!(digest(&bytes), FLOOR_SHA256);
            let floor = CellAdoptionSnapshotV1::decode(&bytes).unwrap();
            assert_eq!(floor.revision(), 3);
            assert_eq!(floor.selected(), Some(a));
            let mut journal = CellAdoptionOwnerV1::open(&db, &policy, &floor).unwrap();
            assert_eq!(journal.snapshot().unwrap(), floor);
            let ticket = routes[0].select(&mut pool, None, [37; 32]);
            let current = routes[0]
                .infer(
                    &pool,
                    ticket,
                    [38; 32],
                    choice(&mut journal, &floor),
                    &calls,
                )
                .unwrap();
            scores.push(current.score_sha256);
            let task = [39; 32];
            let pins = routes[1].pins();
            let end = deadline();
            let live = AtomicBool::new(false);
            let history = pool
                .admit_local_release_snapshot(task, &releases[1], &pins, LIMITS, end, &live)
                .unwrap();
            let refused =
                history.with_adopted_version(task, &pins, choice(&mut journal, &floor), |_| {
                    calls.set(calls.get() + 1)
                });
            assert!(matches!(
                refused,
                Err(CellErrorV1::Invalid("adoption selected use snapshot"))
            ));
            blocked += 1;
            assert_eq!(calls.get(), 1);
            let old = history
                .with_local(task, &pins, |view| {
                    historical += 1;
                    check(&view, &releases[1], 1);
                    let mut buf = [0; PARAMS * 4];
                    view.tensors()
                        .tensor(0, "weights")
                        .unwrap()
                        .copy_bytes(0, &mut buf)
                        .unwrap();
                    verify_request(&Release::from_verified(1, &buf), 1)
                })
                .unwrap();
            assert!(Instant::now() < end);
            scores.push(old.score_sha256);
            assert_eq!(pool.release_selection(), Some(ticket));
            assert_eq!(journal.snapshot().unwrap(), floor);
            floor
        };
        assert_eq!(floor.selected(), Some(a));
        assert_eq!(floor.revision(), 3);
        assert_eq!(floor.policy_digest(), policy.digest());
        assert_eq!(digest(&floor.encode()), FLOOR_SHA256);
        assert_eq!((blocked, historical), if write { (0, 0) } else { (1, 1) });
        assert_eq!(scores, SCORES);
        println!(
            "ROLLBACK_PHASE {}",
            json!({
                "pid": std::process::id(), "writer": write, "tas1": hex::encode(floor.encode()),
                "tcv1": [hex::encode(a), hex::encode(b)], "score_sha256": scores,
                "current_calls": calls.get(), "blocked_current": blocked, "history_calls": historical,
            })
        );
    }

    #[test]
    fn cached_route_replays_rollback_after_writer_exit() {
        restart_rollback(
            "TRNM_ROUTE_ROLLBACK_PHASE",
            "adopted::cached_route_replays_rollback_after_writer_exit",
            false,
        );
    }

    #[test]
    fn tcx1_route_fetches_one_changed_tensor_and_replays_rollback() {
        restart_rollback(
            "TRNM_ROUTE_TCX1_PHASE",
            "adopted::tcx1_route_fetches_one_changed_tensor_and_replays_rollback",
            true,
        );
    }

    fn restart_rollback(phase_var: &str, selector: &str, via_delta: bool) {
        assert_eq!(digest(FIXTURE), BLOB);
        assert_eq!(digest(training(0)), BASE);
        assert_eq!(digest(training(1)), FIT);
        if let Ok(phase) = std::env::var(phase_var) {
            assert!(matches!(phase.as_str(), "write" | "read"));
            rollback_process(
                &std::env::current_dir().unwrap(),
                phase == "write",
                via_delta,
            );
            return;
        }
        let dir = tempfile::tempdir().unwrap();
        fs::set_permissions(dir.path(), fs::Permissions::from_mode(0o700)).unwrap();
        let mut rows = Vec::new();
        for phase in ["write", "read"] {
            let child = Command::new(std::env::current_exe().unwrap())
                .args([selector, "--exact", "--nocapture", "--test-threads=1"])
                .env(phase_var, phase)
                .current_dir(dir.path())
                .stdout(std::process::Stdio::piped())
                .stderr(std::process::Stdio::piped())
                .spawn()
                .unwrap();
            let pid = child.id();
            let output = child.wait_with_output().unwrap();
            let stdout = String::from_utf8(output.stdout).unwrap();
            assert!(
                output.status.success(),
                "{stdout}\n{}",
                String::from_utf8_lossy(&output.stderr)
            );
            assert_eq!(
                stdout
                    .matches("test result: ok. 1 passed; 0 failed")
                    .count(),
                1
            );
            let mut lines = stdout
                .lines()
                .filter_map(|line| line.split_once("ROLLBACK_PHASE "));
            let row: serde_json::Value = serde_json::from_str(lines.next().unwrap().1).unwrap();
            assert!(lines.next().is_none());
            assert_eq!(row["pid"], pid);
            assert_eq!(row["writer"], phase == "write");
            if via_delta && phase == "write" {
                let (_, traffic) = stdout
                    .lines()
                    .find_map(|s| s.split_once("TCX1_BYTES "))
                    .unwrap();
                let report: serde_json::Value = serde_json::from_str(traffic).unwrap();
                assert_eq!(report["connections"], 1);
                assert_eq!(report["cached_after_shutdown"], 2);
                println!("TCX1_TRANSFER {report}");
            }
            assert_eq!(
                row["tas1"],
                hex::encode(fs::read(dir.path().join("rollback.tas1")).unwrap())
            );
            rows.push(row);
        }
        assert_ne!(rows[0]["pid"], rows[1]["pid"]);
        for field in ["tas1", "tcv1", "score_sha256"] {
            assert_eq!(rows[0][field], rows[1][field]);
        }
        println!(
            "ROLLBACK_RESTART {}",
            json!({
                "fixture": BLOB, "cts1": TYPED, "phases": rows,
                "distinct_predictions": 2 * (HISTORY + ARCHIVE),
                "distinct_scores": 2 * CLASSES * (HISTORY + ARCHIVE),
                "production_activation": false
            })
        );
    }
}

// All two-provider absences, once per representation. The origin store is
// already gone. Move only the four serving arenas into a fresh root, leaving
// the other two outside the recovery workspace. Each round creates a new
// consumer cache, reopens its materialized model and recomputes every score.
// Six fixture slots on one machine do not attest to operator independence.
#[test]
#[ignore = "30 loopback transfers with newly opened provider arenas and empty consumer caches"]
fn route_reopens_each_four_of_six_subset_from_one_publication_per_version() {
    const ALL: [u8; 6] = [0, 1, 2, 3, 4, 5];
    assert_eq!(digest(FIXTURE), BLOB);
    for role in 0..2 {
        let depot = tempfile::tempdir().unwrap();
        let pins = originate(depot.path(), role, ALL);
        let mut covered = BTreeSet::new();
        let mut reads = [0_usize; 6];
        let mut reference = None;
        for left in ALL {
            for right in (left + 1)..6 {
                let mut selected = ALL.into_iter().filter(|&s| s != left && s != right);
                let online = std::array::from_fn(|_| selected.next().unwrap());
                assert!(selected.next().is_none());
                assert!(covered.insert(online));
                let workspace = tempfile::tempdir_in(depot.path()).unwrap();
                let active = workspace.path();
                for slot in online {
                    fs::rename(arena(depot.path(), slot), arena(active, slot)).unwrap();
                }
                assert_eq!(fs::read_dir(active).unwrap().count(), 4);
                for slot in [left, right] {
                    assert!(!arena(active, slot).try_exists().unwrap());
                    assert!(arena(depot.path(), slot).try_exists().unwrap());
                }
                let release = recover(active, &pins, role, online);
                let observed = verify_request(&release, role);
                if let Some(previous) = &reference {
                    assert_eq!(previous, &observed);
                } else {
                    reference = Some(observed);
                }
                for slot in online {
                    fs::rename(arena(active, slot), arena(depot.path(), slot)).unwrap();
                    reads[usize::from(slot)] += 1;
                }
                workspace.close().unwrap();
            }
        }
        assert_eq!(covered.len(), 15);
        assert_eq!(reads, [10; 6]);
        let checked = reference.unwrap();
        println!(
            "ROUTE_SUBSETS {}",
            json!({
                "role": role,
                "slots_per_transfer": 4,
                "publications": 1,
                "distinct_subsets": covered.len(),
                "reads_by_provider": reads,
                "rows_per_subset": HISTORY + ARCHIVE,
                "correct_per_subset": checked.correct,
                "score_sha256": checked.score_sha256,
                "wan": false,
                "independent_operators": false,
                "production_activation": false,
            })
        );
        depot.close().unwrap();
    }
}

// A cold reader receives descriptors and independent pins from the fixture
// owner, never model bytes, served files or a pre-repaired target. The local
// configuration and scoring oracle remain part of the public test binary.
type ColdPins = (
    usize,
    String,
    String,
    CellDigestV1,
    String,
    [(CellDigestV1, String); 6],
);

fn cold_from_cached_shards(raw: &str) {
    let (role, pin, tcv2, tensor_id, tmt1, descriptors): ColdPins =
        serde_json::from_str(raw).unwrap();
    let slots = [FIRST, NEXT][role];
    let content = CellVersionContentV2::decode(&hex::decode(tcv2).unwrap()).unwrap();
    assert_eq!(hex::encode(content.commitment()), pin);
    let tensor = CellTensorContractV1::decode(&hex::decode(tmt1).unwrap()).unwrap();
    assert_eq!(tensor.id(), tensor_id);
    let version = content.version();
    let manifest = |id: CellDigestV1| {
        version
            .manifests()
            .iter()
            .find(|m| m.id() == id)
            .unwrap()
            .clone()
    };
    let model = manifest(version.model().closure().files()[0].manifest);
    let environment = manifest(version.environment().files()[0].manifest);
    let binding =
        CellRs46ChunkBindingV1::from_pinned_manifest(&model, model.id(), model.context(), 0)
            .unwrap();
    let shards = descriptors.map(|(operation, encoded)| {
        CellRs46ShardContractV1::decode_pinned(&hex::decode(encoded).unwrap(), &binding, operation)
            .unwrap()
    });
    let pins = Pins {
        content,
        model,
        environment,
        tensor,
        shards,
    };
    let source = CellStoreV1::open_read_only(Path::new("client.sqlite")).unwrap();
    let usage = source.cache_usage().unwrap();
    assert_eq!((usage.chunk_rows, usage.manifest_rows), (4, 4));
    assert!(source.manifest(pins.model.id()).unwrap().is_none());
    assert!(source.chunk(pins.model.payload_sha256()).unwrap().is_none());
    let wires = slots.map(|slot| {
        let descriptor = &pins.shards[usize::from(slot)];
        assert_eq!(descriptor.owner().slot, slot);
        let expected = descriptor.manifest();
        let file = source.manifest(expected.id()).unwrap().unwrap();
        assert_eq!(&file, expected);
        source.verify_complete(&file).unwrap();
        assert_eq!(file.chunks().len(), 1);
        source.chunk(file.chunks()[0].sha256).unwrap().unwrap()
    });
    drop(source);
    let output = tempfile::tempdir().unwrap();
    let active = recover_from_inputs(output.path(), &pins, role, slots, &wires, None);
    let checked = verify_request(&active, role);
    assert_eq!(checked.score_sha256, adopted::SCORES[role]);
    println!(
        "ROUTE_COLD {}",
        json!({
            "pid": std::process::id(),
            "role": role, "slots": slots, "pin": pin,
            "source_sha256": hex::encode(pins.model.payload_sha256()),
            "cache_input_bytes": wires.iter().map(Vec::len).sum::<usize>(),
            "rows": checked.predictions.len(), "score_sha256": checked.score_sha256,
            "correct": checked.correct,
        })
    );
}

#[test]
#[ignore = "two loopback transfers and two cold readers with only the consumer shard cache"]
fn route_cold_reader_after_provider_shutdown() {
    const META: &str = "TRNM_ROUTE_COLD_DESCRIPTOR_PINS";
    assert_eq!(digest(FIXTURE), BLOB);
    if let Ok(raw) = std::env::var(META) {
        cold_from_cached_shards(&raw);
        return;
    }
    for (role, slots) in [FIRST, NEXT].into_iter().enumerate() {
        let saved = tempfile::tempdir().unwrap();
        let database = saved.path().join("client.sqlite");
        // Keep the cache and all its original SQLite sidecars in place.
        let depot = tempfile::tempdir().unwrap();
        let pins = originate(depot.path(), role, slots);
        let meta: ColdPins = (
            role,
            hex::encode(pins.content.commitment()),
            hex::encode(pins.content.encode()),
            pins.tensor.id(),
            hex::encode(pins.tensor.encode()),
            pins.shards
                .each_ref()
                .map(|c| (c.operation(), hex::encode(c.encode()))),
        );
        let expected = hex::encode(pins.model.payload_sha256());
        let (wires, traffic) = transfer(depot.path(), depot.path(), &pins, slots, false, &database);
        assert_eq!(traffic.connections, 8);
        assert_eq!(traffic.control_request, 0);
        assert_eq!(traffic.lookup_response, 0);
        assert_eq!(traffic.announce_response, 0);
        assert_eq!(
            traffic.downloaded,
            wires.iter().map(|w| w.len() as u64).sum::<u64>()
        );
        drop(wires);
        drop(pins);
        // transfer joined all four servers. Delete every provider, staging
        // cache and exported CRS1 file before launching the reader.
        let gone = depot.path().to_owned();
        depot.close().unwrap();
        assert!(!gone.try_exists().unwrap());
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "route_cold_reader_after_provider_shutdown",
                "--ignored",
                "--exact",
                "--nocapture",
                "--test-threads=1",
            ])
            .current_dir(saved.path())
            .env(META, serde_json::to_string(&meta).unwrap())
            .output()
            .unwrap();
        let stdout = String::from_utf8(output.stdout).unwrap();
        assert!(
            output.status.success(),
            "{stdout}\n{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            stdout
                .matches("test result: ok. 1 passed; 0 failed")
                .count(),
            1
        );
        assert!(!stdout.contains("ROUTE_LOAD "));
        let mut rows = stdout.lines().filter_map(|s| s.split_once("ROUTE_COLD "));
        let (_, line) = rows.next().unwrap();
        assert!(rows.next().is_none());
        let row: serde_json::Value = serde_json::from_str(line).unwrap();
        assert_ne!(row["pid"], std::process::id());
        assert_eq!(row["role"], role);
        assert_eq!(row["slots"], json!(slots));
        assert_eq!(row["pin"], meta.1);
        assert_eq!(row["source_sha256"], expected);
        assert_eq!(row["cache_input_bytes"], traffic.downloaded);
        assert_eq!(row["rows"], HISTORY + ARCHIVE);
        println!("ROUTE_COLD {line}");
    }
}
