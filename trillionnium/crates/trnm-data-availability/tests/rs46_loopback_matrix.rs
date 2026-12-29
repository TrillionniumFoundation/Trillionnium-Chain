//! Isolated, positive loopback integration test for Trillionnium-Chain 660e56d.
//! The fixture owns every listener, directory, key and content pin. All
//! placement labels are synthetic. No claims about WAN or operator identity.
use std::{
    collections::BTreeSet,
    fs,
    net::{Ipv4Addr, SocketAddr, TcpListener},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc,
    },
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use ed25519_dalek::SigningKey;
use serde_json::json;
use trnm_data_availability::cell::{discovery::*, *};

const FIRST: [u8; 4] = [0, 2, 4, 5];
const NEXT: [u8; 4] = [1, 2, 4, 5];
const CAP: u64 = 1_048_576;
const ENV: &[u8] = br#"{"fixture":"rs46-loopback","elements":257}"#;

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
        family: "rs46-loopback-v1".into(),
        base: [1; 32],
        parent: [2; 32],
        tokenizer: [3; 32],
        layout: [4; 32],
        runtime,
    }
}

fn payload(edit: u8) -> Vec<u8> {
    let header = br#"{"weights":{"dtype":"F32","shape":[257],"data_offsets":[0,1028]}}"#;
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend(header);
    bytes.extend((0..257).flat_map(|i| {
        (i as f32 * 0.125 + if i == 256 { f32::from(edit) } else { 0.0 }).to_le_bytes()
    }));
    bytes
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
    edit: u8,
    generation: u8,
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

fn originate(root: &Path) -> Pins {
    versioned(root, 2, 0)
}

fn versioned(root: &Path, generation: u8, edit: u8) -> Pins {
    fixture_pins(root, generation, edit, true)
}

fn fixture_pins(root: &Path, generation: u8, edit: u8, stage_providers: bool) -> Pins {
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
    let bytes = payload(edit);
    let model = pack("model.safetensors", &bytes, env.id());
    assert_eq!(model.chunks().len(), 1);
    let base = closure(
        &model,
        "base/model.safetensors",
        CellFileRoleV1::Base,
        generation,
    );
    let release = CellModelReleaseRootV1::new(base, vec![]).unwrap();
    let tensor = CellTensorContractV1::new(
        release.id(),
        vec![CellTensorFileV1 {
            file_index: 0,
            tensors: vec![CellTensorSpecV1 {
                name: "weights".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![257],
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
                original_operation: [9; 32],
                provider_store: cfg.store_id().unwrap(),
                owner_generation: cfg.owner_generation,
                funding_operation: [100 + slot; 32],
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
        if stage_providers && FIRST.contains(&slot) {
            publish(root, &contract, &wire);
        }
        contract
    });
    drop(store);
    dir.close().unwrap();
    Pins {
        edit,
        generation,
        content,
        model,
        environment,
        tensor,
        shards,
    }
}

// The provider arena is reopened for each round. TCQ1 reads from a separate
// serving cache filled only from the selected providers' verified readbacks.
fn prepare(root: &Path, path: &Path, contract: &CellRs46ShardContractV1) {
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
    let serving = cache(path);
    CellRs46ShardProviderV1::cache_shard(contract, op, &observed.shard().encode(), &serving, end)
        .unwrap();
}

// The labels here identify serving endpoints, not the four custody arenas.
// Pin the eligible slots before planning, then consume the returned order.
fn endpoints(slots: [u8; 4], paired: bool) -> [usize; 4] {
    if !paired {
        return [0, 1, 2, 3];
    }
    let ids = [[1; 32], [2; 32]];
    let masks = [
        (1 << slots[0]) | (1 << slots[2]),
        (1 << slots[1]) | (1 << slots[3]),
    ];
    let planned = CellRecoveryPlacementV1::plan_rs46_pair(ids, masks)
        .unwrap()
        .unwrap();
    assert_eq!(
        planned.map(|part| part.part),
        slots.map(CellRecoveryPartV1::Rs46)
    );
    let routes = planned.map(|p| ids.iter().position(|&id| id == p.provider_id).unwrap());
    assert_eq!(routes, [0, 1, 0, 1]);
    routes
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
    listeners: usize,
    local: u64,
    cached: u8,
    data_response: u64,
    lookup_response: u64,
    announce_response: u64,
    data_request: u64,
    control_request: u64,
    manifest: u64,
    downloaded: u64,
    connections: u64,
}

#[derive(Clone, Copy)]
enum RowSource<'a> {
    Fresh,
    Seed(u8),
    Reopen(&'a Path),
}

fn observed_rows(path: &Path, pins: &Pins, slots: [u8; 4]) -> ([Option<Vec<u8>>; 6], u8, u64) {
    let db = CellStoreV1::open_read_only(path).unwrap();
    let requested = slots.map(|i| {
        let c = &pins.shards[i as usize];
        (c, c.operation())
    });
    let rows = CellRs46ShardProviderV1::read_cached_rows(
        &db,
        pins.shards[0].codeword().id(),
        &requested,
        1428,
        deadline(),
    )
    .unwrap();
    let mask = slots
        .iter()
        .filter(|&&i| rows[i as usize].is_some())
        .fold(0u8, |v, &i| v | (1 << i));
    (rows, mask, db.cache_usage().unwrap().chunk_rows)
}

fn retained_rows(path: &Path, pins: &Pins, slots: [u8; 4]) -> (u8, u64) {
    let (_, mask, count) = observed_rows(path, pins, slots);
    (mask, count)
}

fn transfer(
    root: &Path,
    dir: &Path,
    pins: &Pins,
    slots: [u8; 4],
    discover: bool,
    paired: bool,
    source: RowSource<'_>,
) -> (Vec<Vec<u8>>, Traffic) {
    let client_path = match source {
        RowSource::Reopen(path) => path.to_path_buf(),
        _ => dir.join("client.sqlite"),
    };
    let (mut selected, cached, prior) = match source {
        RowSource::Fresh => (std::array::from_fn(|_| None), 0, 0),
        RowSource::Seed(mask) => {
            drop(cache(&client_path));
            for &slot in &slots {
                if mask & (1 << slot) != 0 {
                    prepare(root, &client_path, &pins.shards[slot as usize]);
                }
            }
            let observed = observed_rows(&client_path, pins, slots);
            assert_eq!(observed.1, mask);
            observed
        }
        RowSource::Reopen(_) => observed_rows(&client_path, pins, slots),
    };
    let local_count = u64::from(cached.count_ones());
    let missing = 4 - local_count;
    // The owner arenas supply a local cache before any listener opens.
    // The mask is scoped to these four eligible rows of this codeword.
    let routes = if !matches!(source, RowSource::Fresh) {
        let eligible = slots.iter().fold(0u8, |a, &i| a | (1 << i));
        assert_eq!(cached & !eligible, 0);
        let ids = [[1; 32], [2; 32]];
        let local = [3; 32];
        let plan =
            CellRecoveryPlacementV1::plan_rs46_pair_with_cache(ids, [eligible; 2], local, cached)
                .unwrap()
                .unwrap();
        assert_eq!(plan.map(|r| r.part), slots.map(CellRecoveryPartV1::Rs46));
        plan.map(|r| {
            if r.provider_id == local {
                None
            } else {
                let side = ids.iter().position(|&id| id == r.provider_id).unwrap();
                // With one missing row only the second source is active.
                Some(if missing == 1 {
                    assert_eq!(side, 1);
                    0
                } else {
                    side
                })
            }
        })
    } else {
        endpoints(slots, paired).map(Some)
    };
    let count = if paired { missing.min(2) as usize } else { 4 };
    let paths: Vec<_> = (0..count)
        .map(|i| dir.join(format!("serve-{i}.sqlite")))
        .collect();
    let mut rows = vec![0u64; count];
    for (slot, route) in slots.into_iter().zip(routes) {
        assert_eq!(route.is_none(), cached & (1 << slot) != 0);
        if let Some(i) = route {
            prepare(root, &paths[i], &pins.shards[slot as usize]);
            rows[i] += 1;
        }
    }
    assert_eq!(rows.iter().sum::<u64>(), missing);
    for (path, &n) in paths.iter().zip(&rows) {
        assert!((1..=2).contains(&n));
        let usage = cache(path).cache_usage().unwrap();
        assert_eq!(usage.chunk_rows, n);
        assert_eq!(usage.manifest_rows, n);
    }
    let sockets: Vec<_> = (0..count).map(|_| listen()).collect();
    let peers: Vec<_> = sockets.iter().map(address).collect();
    assert_eq!(peers.iter().copied().collect::<BTreeSet<_>>().len(), count);
    let client = cache(&client_path);
    assert_eq!(client.cache_usage().unwrap().chunk_rows, prior);
    let shutdown = AtomicBool::new(false);
    thread::scope(|scope| {
        let _stop = Stop(&shutdown);
        let stop = &shutdown;
        let servers = sockets
            .iter()
            .zip(paths.iter())
            .zip(rows.iter())
            .map(|((listener, path), &n)| {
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
                            max_connections: 2 * n,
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

        let directory = (discover && missing > 0).then(|| {
            let listener = listen();
            let bootstrap = address(&listener);
            let mut ports = peers.iter().map(|p| p.port()).collect::<Vec<_>>();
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
                        max_connections: 2 * missing,
                    },
                )
                .unwrap();
                assert_eq!(report.connections, 2 * missing);
                assert_eq!(report.rejected_requests, 0);
                assert_eq!(rendezvous.usage().unwrap().retained_identities, missing);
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
        let mut traffic = Traffic {
            listeners: count,
            cached,
            ..Traffic::default()
        };
        let mut responses = vec![0u64; count];
        let mut wires = Vec::new();
        for (slot, route) in slots.into_iter().zip(routes) {
            let contract = &pins.shards[slot as usize];
            let expected = contract.manifest();
            let Some(route) = route else {
                let bytes = selected[slot as usize].take().unwrap();
                assert_eq!(bytes.len() as u64, expected.size());
                let shard = CellRs46ShardV1::decode(&bytes).unwrap();
                assert_eq!(shard.index(), slot);
                assert_eq!(shard.id(), contract.codeword().shard_ids()[slot as usize]);
                traffic.local += bytes.len() as u64;
                wires.push(bytes);
                continue;
            };
            let peer = peers[route];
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
            assert_eq!(&manifest, expected);
            assert_eq!(fetched.supplying_peers, BTreeSet::from([peer]));
            assert_eq!(fetched.cached_chunks, 0);
            assert_eq!(fetched.downloaded_chunks, 1);
            assert_eq!(fetched.rejected_responses, 0);
            assert_eq!(fetched.downloaded_bytes, expected.size());
            assert_eq!(fetched.connection_attempts, 2 + u64::from(discover));
            let meta = manifest.encode().len() as u64;
            let response = expected.size() + meta + 2 * 9;
            responses[route] += response;
            // Native discovery and fetch share response counters. ACK belongs
            // to a different session. Count the lookup exactly once.
            assert_eq!(fetched.received_response_bytes, response + lookup);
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
        for ((server, response), n) in servers.into_iter().zip(responses).zip(rows) {
            let served = server.join().unwrap();
            let expected = 2 * n;
            assert_eq!(served.completed_requests, expected);
            assert_eq!(served.accepted_connections, expected);
            assert_eq!(served.overloaded_connections, 0);
            assert_eq!(served.sent_response_bytes, response);
            traffic.data_response += served.sent_response_bytes;
            traffic.data_request += 37 * served.completed_requests;
        }
        if let Some((directory, server)) = directory {
            server.join().unwrap();
            assert_eq!(
                directory.client.usage().unwrap().retained_identities,
                missing
            );
        }
        assert!(selected.iter().all(Option::is_none));
        assert_eq!(client.cache_usage().unwrap().chunk_rows, prior + missing);
        assert!(client.manifest(pins.model.id()).unwrap().is_none());
        assert!(client.chunk(pins.model.payload_sha256()).unwrap().is_none());
        assert_eq!(traffic.connections, missing * if discover { 4 } else { 2 });
        assert_eq!(traffic.downloaded + traffic.local, 1428);
        (wires, traffic)
    })
}

fn round(
    root: &Path,
    pins: &Pins,
    slots: [u8; 4],
    discovery: bool,
    paired: bool,
    source: RowSource<'_>,
) {
    let round_dir = tempfile::tempdir_in(root).unwrap();
    let dir = round_dir.path();
    let (wires, traffic) = transfer(root, dir, pins, slots, discovery, paired, source);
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
        traffic.downloaded + traffic.local,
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
    assert_eq!(
        usage.input_bytes_committed,
        traffic.downloaded + traffic.local
    );
    assert_eq!(usage.reconstruction_bytes_committed, reconstruction);
    assert_eq!(usage.cache_bytes_committed, 2 * len);
    for file in [&pins.model, &pins.environment] {
        target.put_manifest(file.id(), &file.encode()).unwrap();
    }
    // Local test configuration is supplied out of band. Only the model
    // travels over the data sockets.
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
    assert_eq!(bytes, payload(pins.edit));
    let header_size = u64::from_le_bytes(bytes[..8].try_into().unwrap()) as usize;
    let data = &bytes[8 + header_size..];
    assert_eq!(data.len(), 257 * 4);
    for (i, float) in data.chunks_exact(4).enumerate() {
        assert_eq!(
            f32::from_le_bytes(float.try_into().unwrap()),
            i as f32 * 0.125 + if i == 256 { f32::from(pins.edit) } else { 0.0 }
        );
    }
    // Only the first two cold rounds introduce an additional arena.
    let replacement_slot = match slots {
        _ if matches!(source, RowSource::Reopen(_)) => None,
        FIRST => Some(1_u8),
        NEXT => Some(3_u8),
        _ => None,
    };
    if let Some(slot) = replacement_slot {
        assert!(missing.contains(&slot));
        assert!(!arena(root, slot).exists());
        let replacement = repaired
            .repaired_shards()
            .iter()
            .find(|s| s.index() == slot)
            .unwrap();
        assert_eq!(replacement.id(), word.shard_ids()[slot as usize]);
        publish(root, &pins.shards[slot as usize], &replacement.encode());
    }
    if let RowSource::Reopen(path) = source {
        let (mask, rows) = retained_rows(path, pins, slots);
        assert_eq!(mask, slots.iter().fold(0u8, |v, &i| v | (1 << i)));
        println!(
            "RS46_SWITCH {}",
            json!({
                "generation":pins.generation,"edit":pins.edit,"stored_rows":rows,
                "codeword":hex::encode(word.id()),"model_release":hex::encode(version.model().id()),
                "source_sha256":hex::encode(verified.payload_sha256),
                "manifest":hex::encode(pins.model.id()), "cache_before":traffic.cached,
                "root_offline":!arena(root,0).exists(),
            })
        );
    }
    println!(
        "RS46_LOOPBACK {}",
        json!({
            "profile": if discovery { "signed-rendezvous" } else { "configured" },
            "slots": slots,
            "missing": missing,
            "source_sha256": hex::encode(verified.payload_sha256),
            "source_bytes": len,
            "values_read": data.len() / 4,
            "distinct_data_listeners": traffic.listeners,
            "connections": traffic.connections,
            "crs1_bytes": traffic.downloaded,
            "local_crs1_bytes": traffic.local,
            "cached_mask": traffic.cached,
            "repair_input_bytes": usage.input_bytes_committed,
            "manifest_bytes": traffic.manifest,
            "data_response_bytes": traffic.data_response,
            "lookup_response_bytes": traffic.lookup_response,
            "announce_response_bytes": traffic.announce_response,
            "data_request_bytes_calculated": traffic.data_request,
            "control_request_bytes_calculated": traffic.control_request,
            "application_bytes_calculated": traffic.data_response + traffic.lookup_response
                + traffic.announce_response + traffic.data_request + traffic.control_request,
            "reconstruction_bytes_reserved": usage.reconstruction_bytes_committed,
            "cache_bytes_reserved": usage.cache_bytes_committed,
            "tcv2_reopened": true,
            "replacement_published": replacement_slot.is_some(),
            "replacement_slot": replacement_slot,
        })
    );
}

fn exercise(discover: bool, paired: bool) {
    let root = tempfile::tempdir().unwrap();
    let path = root.path();
    let pins = originate(path);
    assert!(!arena(path, 1).exists() && !arena(path, 3).exists());
    round(path, &pins, FIRST, discover, paired, RowSource::Fresh);
    // The first round's stores and sockets have now gone out of scope.
    // Move the retired arena outside its lookup path before the cold run.
    fs::rename(arena(path, 0), path.join("retired")).unwrap();
    assert!(!arena(path, 0).exists() && !arena(path, 3).exists());
    assert!(arena(path, 1).is_dir());
    round(path, &pins, NEXT, discover, paired, RowSource::Fresh);
    assert!(arena(path, 3).is_dir());
    fs::rename(path.join("retired"), arena(path, 0)).unwrap();

    // Exhaust the other thirteen two-omission cases, once each. An omitted
    // provider has no active path and no listener during its case.
    let mut complete = BTreeSet::from([FIRST, NEXT]);
    for a in 0_u8..5 {
        for b in (a + 1)..6 {
            let slots: [u8; 4] = (0_u8..6)
                .filter(|&s| s != a && s != b)
                .collect::<Vec<_>>()
                .try_into()
                .unwrap();
            if slots == FIRST || slots == NEXT {
                continue;
            }
            let offline = tempfile::tempdir_in(path).unwrap();
            for excluded in [a, b] {
                fs::rename(arena(path, excluded), arena(offline.path(), excluded)).unwrap();
                assert!(!arena(path, excluded).exists());
            }
            round(path, &pins, slots, discover, paired, RowSource::Fresh);
            assert!(complete.insert(slots));
            for excluded in [a, b] {
                fs::rename(arena(offline.path(), excluded), arena(path, excluded)).unwrap();
            }
        }
    }
    assert_eq!(complete.len(), 15);
}

#[test]
fn configured_rs46_all_two_erasures() {
    exercise(false, false);
}

#[test]
fn discovered_rs46_all_two_erasures() {
    exercise(true, false);
}

#[test]
fn configured_rs46_pair_across_all_two_erasures() {
    exercise(false, true);
}

#[test]
fn discovered_rs46_pair_across_all_two_erasures() {
    exercise(true, true);
}

#[test]
fn cached_pair_keeps_full_repair_charge_and_only_fetches_misses() {
    let eligible = FIRST.iter().fold(0u8, |a, &i| a | (1 << i));
    for discover in [false, true] {
        let mut mask = eligible;
        loop {
            let dir = tempfile::tempdir().unwrap();
            let root = dir.path();
            let pins = originate(root);
            round(root, &pins, FIRST, discover, true, RowSource::Seed(mask));
            assert!(arena(root, 1).is_dir());
            if mask == 0 {
                break;
            }
            mask = (mask - 1) & eligible;
        }
    }
}

#[test]
fn switch_model_release_and_reopen_verified_rows() {
    for discover in [false, true] {
        for edits in [[0u8, 1, 0], [0, 1, 2]] {
            let d = tempfile::tempdir().unwrap();
            let client = d.path().join("persistent.sqlite");
            let owners = edits.map(|_| tempfile::tempdir_in(d.path()).unwrap());
            let releases: [Pins; 3] =
                std::array::from_fn(|i| versioned(owners[i].path(), 2 + i as u8, edits[i]));
            for i in 0..3 {
                for j in 0..i {
                    let a = &releases[i];
                    let b = &releases[j];
                    assert!(a.content.commitment() != b.content.commitment());
                    assert_eq!(a.environment.id(), b.environment.id());
                    assert_eq!(a.model.id() == b.model.id(), edits[i] == edits[j]);
                    assert_eq!(
                        a.shards[0].codeword().id() == b.shards[0].codeword().id(),
                        edits[i] == edits[j]
                    );
                    for slot in FIRST {
                        assert_eq!(
                            a.shards[slot as usize].manifest().id()
                                == b.shards[slot as usize].manifest().id(),
                            edits[i] == edits[j]
                        );
                    }
                }
            }
            drop(cache(&client));
            let mut seen = BTreeSet::new();
            for index in [0usize, 1, 2, 1, 0, 2, 0, 1] {
                let root = owners[index].path();
                let pins = &releases[index];
                let first = seen.insert(pins.edit);
                // Every previously fetched content must be usable with all
                // of its arenas absent, even under a new release commitment.
                if !first && arena(root, 0).is_dir() {
                    for slot in FIRST {
                        fs::rename(arena(root, slot), root.join(format!("offline-{slot}")))
                            .unwrap();
                    }
                }
                assert!(FIRST.iter().all(|&s| arena(root, s).exists() == first));
                let (before, _) = retained_rows(&client, pins, FIRST);
                assert_eq!(before.count_ones(), if first { 0 } else { 4 });
                round(
                    root,
                    pins,
                    FIRST,
                    discover,
                    true,
                    RowSource::Reopen(&client),
                );
                let (_, rows) = retained_rows(&client, pins, FIRST);
                assert_eq!(rows, 4 * seen.len() as u64);
            }
        }
    }
}

#[test]
fn cached_rows_use_one_read_only_view_and_keep_owned_bytes() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let a = originate(root);
    let path = root.join("partial.sqlite");
    let writer = cache(&path);
    let requests = FIRST.map(|slot| {
        let c = &a.shards[slot as usize];
        (c, c.operation())
    });
    let word = a.shards[0].codeword().id();
    let first = requests[0].0.manifest();
    writer.put_manifest(first.id(), &first.encode()).unwrap();
    drop(writer);
    let db = CellStoreV1::open_read_only(&path).unwrap();
    let read =
        |budget, end| CellRs46ShardProviderV1::read_cached_rows(&db, word, &requests, budget, end);
    assert!(read(1428, deadline()).unwrap().iter().all(Option::is_none));
    assert!(read(1427, deadline()).is_err());
    assert!(read(1428, Instant::now()).is_err());
    drop(db);
    prepare(root, &path, &a.shards[0]);
    let (owned, mask, n) = observed_rows(&path, &a, FIRST);
    assert_eq!((mask, n), (1, 1));
    for slot in &FIRST[1..] {
        prepare(root, &path, &a.shards[*slot as usize]);
    }
    let (all, mask, n) = observed_rows(&path, &a, FIRST);
    assert_eq!((mask, n), (53, 4));
    assert_eq!(all[0], owned[0]);
    assert_eq!(owned.iter().flatten().count(), 1);
    assert_eq!(all.iter().flatten().count(), 4);
    for slot in FIRST {
        let s = CellRs46ShardV1::decode(all[slot as usize].as_ref().unwrap()).unwrap();
        assert_eq!(s.id(), a.shards[0].codeword().shard_ids()[slot as usize]);
    }
    println!("RS46_SNAPSHOT manifest_only=0 partial=1 complete=4 retained=1 budget=1428");
}

// One process per release selection. The temporary source is rebuilt only
// to derive fixture pins and independently check the resulting tensor.
// Existing content never has a provider arena in this process.
#[test]
#[ignore = "started only by process_reopen_preserves_release_selection"]
fn process_reopen_child() {
    let [generation, edit, discovery, prior, missing]: [u8; 5] =
        serde_json::from_str(&std::env::var("TRNM_RS46_TEST_STEP").unwrap()).unwrap();
    assert!(
        (2..=4).contains(&generation) && edit <= 2 && discovery <= 1 && missing <= 1 && prior <= 12
    );
    let file = std::env::current_dir().unwrap().join("client.sqlite");
    assert!(file.is_file());
    let root = tempfile::tempdir().unwrap();
    let pins = fixture_pins(root.path(), generation, edit, missing == 1);
    let (mask, rows) = retained_rows(&file, &pins, FIRST);
    assert_eq!(rows, u64::from(prior));
    assert_eq!(mask.count_ones(), if missing == 1 { 0 } else { 4 });
    assert!(FIRST
        .iter()
        .all(|&slot| arena(root.path(), slot).exists() == (missing == 1)));
    round(
        root.path(),
        &pins,
        FIRST,
        discovery == 1,
        true,
        RowSource::Reopen(&file),
    );
    let (mask, rows) = retained_rows(&file, &pins, FIRST);
    assert_eq!(mask.count_ones(), 4);
    assert_eq!(rows, u64::from(prior) + 4 * u64::from(missing));
    println!(
        "RS46_PROCESS {}",
        json!({
           "pid":std::process::id(),"generation":generation,"edit":edit,
           "discovery":discovery,"prior":prior,"after":rows,"provider_rows":4*missing,
        })
    );
}

#[test]
fn process_reopen_preserves_release_selection() {
    let exe = std::env::current_exe().unwrap();
    for discovery in [0u8, 1] {
        for edits in [[0u8, 1, 0], [0, 1, 2]] {
            let dir = tempfile::tempdir().unwrap();
            let path = dir.path().join("client.sqlite");
            drop(cache(&path));
            let mut seen = BTreeSet::new();
            for index in [0usize, 1, 2, 1, 0, 2, 0, 1] {
                let prior = (4 * seen.len()) as u8;
                let first = seen.insert(edits[index]);
                let args = [
                    index as u8 + 2,
                    edits[index],
                    discovery,
                    prior,
                    u8::from(first),
                ];
                let result = std::process::Command::new(&exe)
                    .args([
                        "--ignored",
                        "--exact",
                        "process_reopen_child",
                        "--nocapture",
                        "--test-threads=1",
                    ])
                    .env("TRNM_RS46_TEST_STEP", serde_json::to_string(&args).unwrap())
                    .current_dir(dir.path())
                    .output()
                    .unwrap();
                assert!(
                    result.status.success(),
                    "{}",
                    String::from_utf8_lossy(&result.stderr)
                );
                let text = String::from_utf8(result.stdout).unwrap();
                assert!(text.contains("test result: ok. 1 passed;"));
                for marker in ["RS46_SWITCH ", "RS46_LOOPBACK ", "RS46_PROCESS "] {
                    let selected: Vec<_> = text
                        .lines()
                        .filter_map(|s| s.split_once(marker).map(|(_, rest)| rest))
                        .collect();
                    assert_eq!(selected.len(), 1);
                    let data: serde_json::Value = serde_json::from_str(selected[0]).unwrap();
                    assert!(data.is_object());
                    println!("{}{}", marker, data);
                }
                let db = CellStoreV1::open_read_only(&path).unwrap();
                assert_eq!(db.cache_usage().unwrap().chunk_rows, 4 * seen.len() as u64);
            }
        }
    }
}

// A local publish fixture. The selector holds the whole verified version,
// not a set of separately updated file names. The caller owns the old handle
// through a replacement, including when a later version reuses the same rows.
#[cfg(unix)]
fn offline_round(pins: &Pins, client: &Path) {
    let root = tempfile::tempdir().unwrap();
    assert_eq!(retained_rows(client, pins, FIRST).0, 53);
    assert!(FIRST.iter().all(|&i| !arena(root.path(), i).exists()));
    round(
        root.path(),
        pins,
        FIRST,
        false,
        true,
        RowSource::Reopen(client),
    );
}

#[cfg(unix)]
#[test]
#[ignore = "started by open_selector_survives_pinned_release_switches"]
fn isolated_selector_stage() {
    use std::io::Write;
    let [generation, edit, phase]: [u8; 3] =
        serde_json::from_str(&std::env::var("TRNM_RS46_LOCAL_STAGE").unwrap()).unwrap();
    assert!((2..=4).contains(&generation) && edit <= 2 && phase <= 4);
    let client = Path::new("rows.sqlite");
    assert!(client.is_file());
    let root = tempfile::tempdir().unwrap();
    let pins = fixture_pins(root.path(), generation, edit, phase < 4);
    let (before, prior) = retained_rows(client, &pins, FIRST);
    let expected = |n: usize| FIRST[..n].iter().fold(0u8, |bits, &s| bits | (1 << s));
    assert_eq!(before, expected(phase.into()));
    if phase < 4 {
        let slot = FIRST[usize::from(phase)];
        prepare(root.path(), client, &pins.shards[usize::from(slot)]);
    } else {
        offline_round(&pins, client);
        let tmp = Path::new("staged.version");
        let mut f = fs::File::create_new(tmp).unwrap();
        f.write_all(&pins.content.encode()).unwrap();
        f.sync_all().unwrap();
        drop(f);
        fs::rename(tmp, "active.version").unwrap();
        fs::File::open(".").unwrap().sync_all().unwrap();
    }
    let (after, rows) = retained_rows(client, &pins, FIRST);
    assert_eq!(after, expected(usize::from((phase + 1).min(4))));
    assert_eq!(rows, prior + u64::from(phase < 4));
    println!(
        "RS46_STAGE {}",
        json!({
           "generation":generation,"edit":edit,"phase":phase,"pid":std::process::id(),
           "before":before,"after":after,"prior":prior,"rows":rows,
           "release":hex::encode(pins.content.version().model().id()),
           "payload":hex::encode(pins.model.payload_sha256()),
        })
    );
}

#[cfg(unix)]
fn run_selector_stage(dir: &Path, args: [u8; 3]) {
    let child = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--ignored",
            "--exact",
            "isolated_selector_stage",
            "--test-threads=1",
            "--nocapture",
        ])
        .env(
            "TRNM_RS46_LOCAL_STAGE",
            serde_json::to_string(&args).unwrap(),
        )
        .current_dir(dir)
        .output()
        .unwrap();
    assert!(
        child.status.success(),
        "{}",
        String::from_utf8_lossy(&child.stderr)
    );
    let output = String::from_utf8(child.stdout).unwrap();
    assert!(output.contains("test result: ok. 1 passed;"));
    let mut step = 0;
    let mut checked = 0;
    for row in output.lines() {
        if let Some((_, s)) = row.split_once("RS46_STAGE ") {
            println!("RS46_STAGE {s}");
            step += 1;
        }
        if let Some((_, s)) = row.split_once("RS46_SWITCH ") {
            println!("RS46_READY {s}");
            checked += 1;
        }
    }
    assert_eq!(step, 1);
    assert_eq!(checked, usize::from(args[2] == 4));
}

#[cfg(unix)]
#[test]
fn open_selector_survives_pinned_release_switches() {
    use std::io::Read;
    for edits in [[0u8, 1, 0], [0, 1, 2]] {
        let d = tempfile::tempdir().unwrap();
        let client = d.path().join("rows.sqlite");
        let active = d.path().join("active.version");
        drop(cache(&client));
        let pins: [Pins; 3] =
            std::array::from_fn(|i| fixture_pins(d.path(), 2 + i as u8, edits[i], false));
        let mut seen = BTreeSet::new();
        let mut old: Option<&Pins> = None;
        for i in [0usize, 1, 2, 1, 0] {
            let next = &pins[i];
            let first = seen.insert(next.edit);
            let mut prior = old.map(|p| {
                assert_ne!(p.content.encode(), next.content.encode());
                (
                    fs::File::open(&active).unwrap(),
                    observed_rows(&client, p, FIRST).0,
                )
            });
            for phase in (if first { 0 } else { 4 })..=4 {
                run_selector_stage(d.path(), [next.generation, next.edit, phase]);
                if phase < 4 {
                    if let Some(p) = old {
                        assert_eq!(fs::read(&active).unwrap(), p.content.encode());
                        assert_eq!(
                            observed_rows(&client, p, FIRST).0,
                            prior.as_ref().unwrap().1
                        );
                    } else {
                        assert!(!active.exists());
                    }
                }
            }
            if let Some(p) = old {
                let (f, rows) = prior.as_mut().unwrap();
                let mut previous = Vec::new();
                f.read_to_end(&mut previous).unwrap();
                assert_eq!(previous, p.content.encode());
                assert_eq!(&observed_rows(&client, p, FIRST).0, rows);
                offline_round(p, &client);
            }
            assert_eq!(fs::read(&active).unwrap(), next.content.encode());
            offline_round(next, &client);
            let rows = retained_rows(&client, next, FIRST).1;
            assert_eq!(rows, 4 * seen.len() as u64);
            println!(
                "RS46_SELECT {}",
                json!({
                    "edits":edits,"previous":old.map(|p|p.generation),"current":next.generation,
                    "first":first,"rows":rows,"pid":std::process::id(),
                    "release":hex::encode(next.content.version().model().id()),
                    "payload":hex::encode(next.model.payload_sha256()),
                })
            );
            old = Some(next);
        }
    }
}
