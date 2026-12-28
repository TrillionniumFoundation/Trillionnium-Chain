//! Loopback-only, public fitted weights. Integration target 81a04a20.
//! The fixture owns every listener, directory, key and content pin. All
//! placement labels are synthetic. No claims about WAN or operator identity.
use std::{
    collections::BTreeSet,
    fs,
    net::{Ipv4Addr, SocketAddr, TcpListener},
    path::{Path, PathBuf},
    process::Command,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc, RwLock,
    },
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use ed25519_dalek::SigningKey;
use rusqlite::{params, Connection, TransactionBehavior};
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

fn recover(
    root: &Path,
    pins: &Pins,
    role: usize,
    slots: [u8; 4],
    catalog: &mut CellVersionRetentionStoreV3,
) -> Release {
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
    retain(catalog, pins, &reopened, role);
    release
}

// Existing TCA3 obligations remain active for both model versions. Serving
// authority is deliberately separate from retention in this test harness.
fn storage() -> CellVersionRetentionConfigV3 {
    CellVersionRetentionConfigV3 {
        retention: CellRetentionConfigV1 {
            store_id: [41; 32],
            capacity_bytes: 8 * 4096,
            maximum_obligations: 16,
        },
        maximum_versions: 4,
        maximum_metadata_bytes: 64 << 20,
    }
}

fn operation(role: usize) -> [u8; 32] {
    assert!(role < 2);
    [110 + role as u8; 32]
}

fn retain(
    catalog: &mut CellVersionRetentionStoreV3,
    pins: &Pins,
    source: &CellStoreV1,
    role: usize,
) {
    let version = pins.content.version();
    let model = owner(version.model().closure(), CellFileRoleV1::Base);
    let environment = owner(version.environment(), CellFileRoleV1::Configuration);
    let plan =
        CellTensorModelManifestV1::new(version.model().clone(), pins.tensor.clone()).unwrap();
    let contract = CellVersionRetentionContractV3 {
        operation: operation(role),
        funding_operation: [120 + role as u8; 32],
        responsible_owner: [42; 32],
        failure_domain: [43; 32],
        replica_index: 0,
        required_replicas: 1,
        retain_from_height: 10,
        retain_until_height: 100,
        repair_deadline_height: 90,
        model: CellVersionLoaderPinV3::from_context(&model),
        environment: CellVersionLoaderPinV3::from_context(&environment),
        version: version.clone(),
        tensor_model: Some(plan),
        snapshot: None,
        objects: version
            .manifests()
            .iter()
            .map(|manifest| {
                // Both contracts refer to exactly the same environment obligation.
                let key = if manifest.id() == pins.environment.id() {
                    0
                } else {
                    assert_eq!(manifest.id(), pins.model.id());
                    1 + role as u8
                };
                CellRetentionContractV1 {
                    operation: [130 + key; 32],
                    funding_operation: [140 + key; 32],
                    manifest: manifest.clone(),
                    retain_from_height: 10,
                    retain_until_height: 120,
                    maximum_repair_bytes: 4 * manifest.size(),
                    successor: None,
                }
            })
            .collect(),
    };
    let before = catalog.anchor(deadline()).unwrap();
    catalog
        .reserve_version(contract, before, deadline())
        .unwrap();
    let readback = catalog
        .acknowledge_version(operation(role), source, deadline())
        .unwrap();
    assert!(readback.acknowledged && !readback.retired);
    assert_eq!(readback.version, version.commitment());
    assert_eq!(readback.anchor.generation(), before.generation() + 2);
}

fn publish_model(
    root: &Path,
    catalog: &mut CellVersionRetentionStoreV3,
    role: usize,
) -> (Release, String) {
    let dir = tempfile::tempdir_in(root).unwrap();
    let slots = [FIRST, NEXT][role];
    let pins = originate(dir.path(), role, slots);
    let commitment = hex::encode(pins.content.commitment());
    let model = recover(dir.path(), &pins, role, slots, catalog);
    drop(pins);
    dir.close().unwrap();
    (model, commitment)
}

fn restore_model(
    root: &Path,
    catalog: &mut CellVersionRetentionStoreV3,
    role: usize,
    pins: &[String; 2],
) -> Release {
    let op = operation(role);
    let contract = catalog.contract(op, deadline()).unwrap();
    let verified = catalog.verify_version(op, deadline()).unwrap();
    assert!(verified.acknowledged && !verified.retired);
    assert_eq!(verified.version, contract.version.commitment());
    let tmp = tempfile::tempdir_in(root).unwrap();
    let path = tmp.path().join("cold.sqlite");
    let fresh = cache(&path);
    assert_eq!(fresh.cache_usage().unwrap().chunk_rows, 0);
    let readback = catalog.populate_cache(op, &fresh, deadline()).unwrap();
    assert_eq!(readback.contract_commitment, verified.contract_commitment);
    assert_eq!(fresh.cache_usage().unwrap().chunk_rows, 2);
    drop(fresh);
    let cold = CellStoreV1::open_read_only(&path).unwrap();
    let version = &contract.version;
    let loader = CellVersionLoaderContextV1 {
        commitment: version.commitment(),
        model: &contract.model.loader_context(),
        environment: &contract.environment.loader_context(),
    };
    let content =
        CellVersionContentV2::capture_cached(version, &cold, &loader, &mut scan()).unwrap();
    let pin: [u8; 64] = hex::decode(&pins[role]).unwrap().try_into().unwrap();
    assert_eq!(content.commitment(), pin);
    content
        .verify_cached(&cold, &loader, pin, &mut scan())
        .unwrap();
    let file_id = version.model().closure().files()[0].manifest;
    let file = version
        .manifests()
        .iter()
        .find(|m| m.id() == file_id)
        .unwrap();
    let tensor = contract.tensor_model.as_ref().unwrap().contract();
    let output = tmp.path().join("model.safetensors");
    cold.materialize(file, &output).unwrap();
    let mut reader = fs::File::open(&output).unwrap();
    let checked = tensor
        .verify_reader(version.model(), tensor.id(), 0, &mut reader, deadline())
        .unwrap();
    assert_eq!(checked.tensor_count, 1);
    assert_eq!(checked.payload_sha256, file.payload_sha256());
    let bytes = fs::read(output).unwrap();
    let header_size = u64::from_le_bytes(bytes[..8].try_into().unwrap()) as usize;
    Release::from_verified(role, &bytes[8 + header_size..])
}

fn checked(model: &Release, expected: usize) -> Response {
    let answer = verify_request(model, expected);
    let scores = [
        "47b7f3fed2d96c2c4399f43aef0931fb0c6805dadfa6442f7a93d3f880107645",
        "27e5627577108980d69ba85a532c81dd94c0e3e46340bd2cb9ae10b749a87ff6",
    ];
    assert_eq!(answer.score_sha256, scores[expected]);
    assert_eq!(answer.predictions.len(), HISTORY + ARCHIVE);
    assert_eq!(answer.correct, [[100, 48], [132, 38]][expected]);
    answer
}

// Test-local selector, separate from the physical catalog. Only this process
// admits requests between commits. There is no cross-store atomic transaction.
type Current = RwLock<Option<Arc<Release>>>;
type Epoch = (i64, Option<u8>, u8);

fn journal(root: &Path, create: bool) -> Connection {
    let path = root.join("selection.sqlite");
    assert_eq!(path.exists(), !create);
    let db = Connection::open(path).unwrap();
    db.pragma_update(None, "journal_mode", "WAL").unwrap();
    db.pragma_update(None, "synchronous", "FULL").unwrap();
    if create {
        db.execute_batch(
            "CREATE TABLE epochs(
                revision INTEGER PRIMARY KEY CHECK(revision>0),
                active INTEGER CHECK(active IN (0,1)),
                blocked INTEGER NOT NULL CHECK(blocked BETWEEN 0 AND 3),
                CHECK(active IS NULL OR ((1 << active) & blocked) = 0)
             ) STRICT",
        )
        .unwrap();
    }
    db
}

fn epochs(db: &Connection) -> Vec<Epoch> {
    db.prepare("SELECT revision,active,blocked FROM epochs ORDER BY revision")
        .unwrap()
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .unwrap()
        .collect::<rusqlite::Result<Vec<_>>>()
        .unwrap()
}

fn select(
    db: &mut Connection,
    current: &Current,
    revision: i64,
    next: Option<Release>,
    blocked: u8,
) {
    let choice = next.as_ref().map(|m| m.role as u8);
    let mut slot = current.write().unwrap();
    let tx = db
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .unwrap();
    let prior = epochs(&tx).last().copied().unwrap_or((0, None, 0));
    assert_eq!(prior.0 + 1, revision);
    assert_eq!(prior.1, slot.as_ref().map(|m| m.role as u8));
    assert_eq!(prior.2 & blocked, prior.2);
    let changed = tx
        .execute(
            "INSERT INTO epochs(revision,active,blocked) VALUES (?1,?2,?3)",
            params![revision, choice, blocked],
        )
        .unwrap();
    assert_eq!(changed, 1);
    tx.commit().unwrap();
    *slot = next.map(Arc::new);
}

fn admit(current: &Current) -> Option<Arc<Release>> {
    current.read().unwrap().clone()
}

// A history lookup has no write handle to the selector. It cannot publish a model.
fn historical(
    db: &Connection,
    root: &Path,
    catalog: &mut CellVersionRetentionStoreV3,
    pins: &[String; 2],
    revision: i64,
    expected: usize,
) {
    let role: u8 = db
        .query_row(
            "SELECT active FROM epochs WHERE revision=?1",
            [revision],
            |r| r.get(0),
        )
        .unwrap();
    let model = restore_model(root, catalog, usize::from(role), pins);
    checked(&model, expected);
}

const PHASES: [&str; 4] = ["publish", "withdraw", "disable", "history"];
const EPOCHS: [Epoch; 4] = [
    (1, Some(0), 0),
    (2, Some(1), 0),
    (3, Some(0), 2),
    (4, None, 3),
];

fn switch(
    root: &Path,
    catalog: &mut CellVersionRetentionStoreV3,
    db: &mut Connection,
    current: &Current,
) -> [String; 2] {
    let (parent, first) = publish_model(root, catalog, 0);
    select(db, current, 1, Some(parent), 0);
    let second = thread::scope(|scope| {
        let (ready, admitted) = mpsc::sync_channel(0);
        let (resume, wait) = mpsc::sync_channel(0);
        let pending = scope.spawn(move || {
            let held = admit(current).unwrap();
            let start = 8 + 2 * TRAINING_BYTES + 3;
            let x = &FIXTURE[start..start + INPUTS];
            let before = held.scores(x);
            assert_eq!(before, oracle(0, x));
            ready.send(()).unwrap();
            wait.recv().unwrap();
            assert_eq!(before, held.scores(x));
            checked(&held, 0)
        });
        admitted.recv().unwrap();
        let (candidate, content) = publish_model(root, catalog, 1);
        select(db, current, 2, Some(candidate), 0);
        let new = checked(&admit(current).unwrap(), 1);
        resume.send(()).unwrap();
        let old = pending.join().unwrap();
        let changes = old
            .predictions
            .iter()
            .zip(&new.predictions)
            .filter(|(a, b)| a != b)
            .count();
        assert_eq!(changes, 103);
        content
    });
    assert_ne!(first, second);
    [first, second]
}

fn run_phase(root: &Path, phase: &str) {
    let create = phase == "publish";
    let store = root.join("obligations");
    let mut db = journal(root, create);
    let current = RwLock::new(None);
    let mut catalog;
    let pins;
    let before = epochs(&db);
    let boot = before.last().and_then(|row| row.1);
    let mut history = Vec::<i64>::new();
    let final_index = match phase {
        "publish" => 2,
        "withdraw" => 3,
        "disable" | "history" => 4,
        _ => unreachable!(),
    };
    if create {
        assert!(before.is_empty());
        catalog = CellVersionRetentionStoreV3::create(&store, storage()).unwrap();
        pins = switch(root, &mut catalog, &mut db, &current);
    } else {
        let state: (String, [String; 2]) =
            serde_json::from_str(&std::env::var("ROUTE_RETAINED_PINS").unwrap()).unwrap();
        let expected = CellVersionCatalogAnchorV3::decode(&hex::decode(state.0).unwrap()).unwrap();
        pins = state.1;
        catalog = CellVersionRetentionStoreV3::open(&store, storage(), expected).unwrap();
        assert_eq!(catalog.anchor(deadline()).unwrap(), expected);
        let count = if phase == "history" {
            4
        } else {
            final_index - 1
        };
        assert_eq!(before.as_slice(), &EPOCHS[..count]);
        // Reconstruct the selected release solely from the durable arena and
        // externally held pins. The provider directories no longer exist.
        if let Some(id) = boot {
            let restored = restore_model(root, &mut catalog, usize::from(id), &pins);
            *current.write().unwrap() = Some(Arc::new(restored));
        }
        match phase {
            "withdraw" => {
                let prior = admit(&current).unwrap();
                let served = checked(&prior, 1);
                let parent = restore_model(root, &mut catalog, 0, &pins);
                select(&mut db, &current, 3, Some(parent), 2);
                checked(&admit(&current).unwrap(), 0);
                assert_eq!(checked(&prior, 1), served);
                historical(&db, root, &mut catalog, &pins, 2, 1);
                history.push(2);
                checked(&admit(&current).unwrap(), 0);
            }
            "disable" => {
                let prior = admit(&current).unwrap();
                let parent = checked(&prior, 0);
                select(&mut db, &current, 4, None, 3);
                assert!(admit(&current).is_none());
                assert_eq!(checked(&prior, 0), parent);
            }
            "history" => {
                assert!(admit(&current).is_none());
                for (revision, role) in [(1, 0), (2, 1), (3, 0)] {
                    historical(&db, root, &mut catalog, &pins, revision, role);
                    history.push(revision);
                    assert!(admit(&current).is_none());
                }
                assert_eq!(epochs(&db), before);
            }
            _ => unreachable!(),
        }
    }
    let after = epochs(&db);
    assert_eq!(after.as_slice(), &EPOCHS[..final_index]);
    let head = admit(&current).map(|model| model.role as u8);
    assert_eq!(head, after.last().unwrap().1);
    let snapshot = catalog.inventory(20, deadline()).unwrap();
    assert_eq!(snapshot.anchor.generation(), 4);
    assert_eq!(snapshot.usage.active_versions, 2);
    assert_eq!(snapshot.usage.historical_objects, 3);
    assert_eq!(snapshot.usage.pending_versions, 0);
    assert_eq!(
        snapshot.usage.initial_copy_bytes_committed,
        6318 + ENV.len() as u64
    );
    let checkpoint = (hex::encode(snapshot.anchor.encode()), pins);
    println!(
        "RETAIN_STEP {}",
        json!({
            "phase": phase,
            "pid": std::process::id(),
            "checkpoint": checkpoint,
            "boot": boot,
            "epochs": after,
            "selected": head,
            "old_in_flight_preserved": create,
            "history_checked": history,
            "active_retained": snapshot.usage.active_versions,
            "physical_objects": snapshot.usage.historical_objects,
            "initial_copy_bytes": snapshot.usage.initial_copy_bytes_committed,
        })
    );
}

#[test]
fn native_route_retention_after_rs46() {
    assert_eq!(digest(FIXTURE), BLOB);
    assert_eq!(digest(training(0)), BASE);
    assert_eq!(digest(training(1)), FIT);
    if let Ok(phase) = std::env::var("ROUTE_RETAINED_PHASE") {
        let root = std::env::var_os("ROUTE_RETAINED_ROOT").unwrap();
        run_phase(Path::new(&root), &phase);
        return;
    }
    let dir = tempfile::tempdir().unwrap();
    let mut checkpoint = String::new();
    let mut processes = BTreeSet::new();
    for phase in PHASES {
        let output = Command::new(std::env::current_exe().unwrap())
            .args([
                "native_route_retention_after_rs46",
                "--exact",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("ROUTE_RETAINED_ROOT", dir.path())
            .env("ROUTE_RETAINED_PHASE", phase)
            .env("ROUTE_RETAINED_PINS", &checkpoint)
            .output()
            .unwrap();
        let stdout = String::from_utf8(output.stdout).unwrap();
        assert!(
            output.status.success(),
            "{phase}\n{stdout}\n{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            stdout
                .matches("test result: ok. 1 passed; 0 failed")
                .count(),
            1
        );
        let loads: Vec<_> = stdout
            .lines()
            .filter_map(|s| s.split_once("ROUTE_LOAD "))
            .collect();
        assert_eq!(loads.len(), if phase == "publish" { 2 } else { 0 });
        for (_, receipt) in loads {
            println!("ROUTE_LOAD {receipt}");
        }
        let mut steps = stdout.lines().filter_map(|s| s.split_once("RETAIN_STEP "));
        let (_, receipt) = steps.next().unwrap();
        assert!(steps.next().is_none());
        let row: serde_json::Value = serde_json::from_str(receipt).unwrap();
        assert_eq!(row["phase"].as_str().unwrap(), phase);
        assert!(processes.insert(row["pid"].as_u64().unwrap()));
        if phase == "publish" {
            checkpoint = row["checkpoint"].to_string();
        }
        assert_eq!(checkpoint, row["checkpoint"].to_string());
        println!("RETAIN_STEP {receipt}");
    }
    assert_eq!(processes.len(), 4);
    println!("RETAIN_DONE process_reopens=3 distinct_releases=2 production_activation=false");
}
