//! Public M09 interoperability probe. No deployment, updater or production input.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs, io,
    net::{Ipv4Addr, SocketAddr, SocketAddrV4},
    path::Path,
    sync::{atomic::AtomicBool, mpsc, RwLock, TryLockError},
    thread,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_data_availability::cell::{pq::*, *};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

const RELEASE_BYTES: u64 = 49307;
const UNION_BYTES: u64 = 82166;
static LIVE: AtomicBool = AtomicBool::new(false);
const CONFIG: CellResidencyConfigV1 = CellResidencyConfigV1 {
    max_resident_bytes: UNION_BYTES,
    max_resident_closures: 4,
    max_chunk_references: 12,
};
const TASK_LIMIT: CellResidencyConfigV1 = CellResidencyConfigV1 {
    max_resident_bytes: RELEASE_BYTES,
    max_resident_closures: 2,
    max_chunk_references: 6,
};
fn bytes<const N: usize>(v: &Value) -> [u8; N] {
    hex::decode(v.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}
fn wire(v: &Value) -> Vec<u8> {
    hex::decode(v.as_str().unwrap()).unwrap()
}
fn reason<T>(result: CellResultV1<T>) -> &'static str {
    match result {
        Err(CellErrorV1::Invalid(s)) => s,
        _ => panic!("expected exact typed boundary"),
    }
}
fn db(dir: &str) -> CellStoreV1 {
    CellStoreV1::open(
        &Path::new(dir).join("cas.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 8 << 20,
            max_logical_bytes: 1 << 20,
            max_chunk_rows: 10,
            max_manifest_rows: 6,
        },
    )
    .unwrap()
}
fn cache(store: &CellStoreV1) -> Value {
    let u = store.cache_usage().unwrap();
    json!([u.logical_bytes, u.chunk_rows, u.manifest_rows])
}

struct Release {
    n: u8,
    snapshot: CellReleaseSnapshotV1,
    content: CellVersionContentV2,
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
    version_pin: [u8; 64],
    content_pin: [u8; 64],
    snapshot_pin: [u8; 64],
}
impl Release {
    fn from(spec: &Value) -> Self {
        let n = u8::try_from(spec["generation"].as_u64().unwrap()).unwrap();
        assert!([2, 3].contains(&n));
        let loader = |model: bool| CellLoaderContextV1 {
            closure_id: bytes(&spec[if model { "model" } else { "environment" }]),
            context: CellContextV1 {
                family: "local-cell-retrieval".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: if model {
                    bytes(&spec["environment"])
                } else {
                    [5; 32]
                },
            },
            selected_generation: u64::from(n) + if model { 0 } else { 10 },
            loader_profile: [if model { 7 } else { 6 }; 32],
            required_roles: if model {
                vec![CellFileRoleV1::Base, CellFileRoleV1::Configuration]
            } else {
                vec![CellFileRoleV1::Configuration]
            },
            max_payload_bytes: if model { 32906 } else { 16401 },
            max_chunks: if model { 4 } else { 2 },
        };
        let snapshot_pin = bytes(&spec["cts1"]);
        let s = Self {
            n,
            snapshot_pin,
            snapshot: CellReleaseSnapshotV1::decode_pinned(&wire(&spec["snapshot"]), snapshot_pin)
                .unwrap(),
            content: CellVersionContentV2::decode(&wire(&spec["content"])).unwrap(),
            model: loader(true),
            env: loader(false),
            version_pin: bytes(&spec["tcv1"]),
            content_pin: bytes(&spec["tcv2"]),
        };
        assert_eq!(s.content.version(), s.snapshot.version());
        s.snapshot.verify_for_loader(&s.expected()).unwrap();
        s.content
            .pin_for_owner(&s.expected().version, s.content_pin)
            .unwrap();
        s
    }
    fn expected(&self) -> CellReleaseSnapshotLoaderContextV1<'_> {
        CellReleaseSnapshotLoaderContextV1 {
            snapshot: self.snapshot_pin,
            composition_profile: [8; 32],
            version: CellVersionLoaderContextV1 {
                commitment: self.version_pin,
                model: &self.model,
                environment: &self.env,
            },
        }
    }
    fn files(&self) -> (String, String) {
        (
            format!("owner/{}.cpk", self.n),
            format!("owner/{}.cpv", self.n),
        )
    }
    // One independent transient development publisher per retained version.
    fn issue(&self) {
        let mut seed = Zeroizing::new([0u8; 32]);
        getrandom::getrandom(&mut seed[..]).unwrap();
        let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
        let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
        let key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
        let pin = CellPqKeyPinV2 {
            key_id,
            spki,
            generation: 2,
            not_before: 100,
            expires_at: 250,
            revoked_at: None,
        };
        let pins = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap();
        let auth = CellPqContentAuthorizationV4::sign(
            CellPqContentStatementV4 {
                network: [8; 32],
                parameters: [9; 32],
                content: self.content_pin,
                signer_key_id: key_id,
                signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&pin.spki),
                generation: 2,
                sequence: 1,
                issued_at: 110,
                expires_at: 180,
                withdrawn: false,
            },
            &key,
        )
        .unwrap();
        let (roster, statement) = self.files();
        fs::write(roster, pins.encode()).unwrap();
        fs::write(statement, auth.encode().unwrap()).unwrap();
    }
    fn authorize(&self, store: &CellStoreV1, now: u64, deadline: Instant) -> Value {
        let (roster, statement) = self.files();
        let pins = CellPqKeyPinsV2::decode(&fs::read(roster).unwrap()).unwrap();
        let key = pins.pins().next().unwrap();
        let auth = CellPqContentAuthorizationV4::decode(&fs::read(statement).unwrap()).unwrap();
        let expected = CellPqContentExpectationV4 {
            authority: CellPqReleaseExpectationV2 {
                network: [8; 32],
                parameters: [9; 32],
                key,
                sequence: 1,
                now,
            },
            loader: self.expected().version,
            content: self.content_pin,
        };
        let mut budget = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {
                deadline,
                max_payload_bytes: RELEASE_BYTES,
                max_chunks: 6,
            },
            1,
        )
        .unwrap();
        let proof = auth
            .verify_cached_at_with_pins(&self.content, store, &expected, &mut budget, &pins)
            .unwrap();
        assert_eq!(proof.content_at(&expected).unwrap(), &self.content);
        let u = proof.usage();
        json!([
            self.n,
            now,
            u.attempted_scans,
            u.reserved_payload_bytes,
            u.reserved_chunks
        ])
    }
}
fn endpoint(v: &Value) -> SocketAddrV4 {
    let p = u16::try_from(v.as_u64().unwrap()).unwrap();
    assert!(p > 0);
    SocketAddrV4::new(Ipv4Addr::LOCALHOST, p)
}
fn transfer(r: &Release, spec: &Value, req: &Value) -> Value {
    let end = Instant::now() + Duration::from_secs(20);
    let store = db("receiver");
    let prior = cache(&store);
    let scope: Vec<_> = req["scope"]
        .as_array()
        .unwrap()
        .iter()
        .map(endpoint)
        .collect();
    let policy = CellBep52DhtEndpointPolicyV1::explicit(&scope).unwrap();
    let boot = endpoint(&req["bootstrap"]);
    let expected = r.expected();
    let pin = r
        .content
        .pin_for_owner(&expected.version, r.content_pin)
        .unwrap();
    let mut components = Vec::new();
    // Two independent finite work orders fixed before any network request.
    // No renewal between members, and unused reservations cannot be transferred.
    let session = |i: usize, max_connections| {
        CellBep52PeerSessionV1::new(
            bytes(&req["operations"][i]),
            CellBep52PeerLimitsV1 {
                deadline: end,
                request_timeout: Duration::from_secs(3),
                max_connections,
                max_received_bytes: 1 << 20,
                max_sent_bytes: 1 << 20,
                max_messages: 256,
            },
        )
        .unwrap()
    };
    let mut budgets = [session(0, 6), session(1, 3)];
    for (i, m) in r.content.version().manifests().iter().enumerate() {
        let slot = usize::from(m.context() == &r.env.context);
        let ctx = if slot == 0 {
            &r.model.context
        } else {
            &r.env.context
        };
        let s = &mut budgets[slot];
        let binding = CellBep52BindingV1::from_pinned_manifest(m, m.id(), ctx).unwrap();
        let id = hex::encode(m.id());
        binding
            .verify_magnet(spec["magnets"][&id].as_str().unwrap())
            .unwrap();
        pin.verify_manifest(m).unwrap();
        let mut peers = vec![];
        let mut route = vec![];
        if m.chunks()
            .iter()
            .any(|c| store.chunk(c.sha256).unwrap().is_none())
        {
            let tx = [
                bytes(&req["transactions"][2 * i]),
                bytes(&req["transactions"][2 * i + 1]),
            ];
            let found =
                lookup_cell_bep52_dht_peers(&binding, &[boot], [99; 20], &tx, &policy, s).unwrap();
            assert_eq!(found.stop, CellBep52DhtLookupStopV1::FrontierExhausted);
            assert_eq!(found.successful_queries, 2);
            assert_eq!(found.info_hash, binding.info_hash());
            assert_eq!(found.peer_candidates.len(), 1);
            route.extend(found.queried_endpoints.iter().map(|p| p.port()));
            let candidate = found.peer_candidates[0];
            assert!(scope.contains(&candidate) && *candidate.ip() == Ipv4Addr::LOCALHOST);
            peers.push(SocketAddr::V4(candidate));
        }
        let report =
            fetch_cell_bep52_with_content(&store, &binding, &pin, &peers, [77; 20], s).unwrap();
        assert_eq!(
            report.supplying_peers.iter().copied().collect::<Vec<_>>(),
            peers
        );
        components.push(json!([
            slot,
            id,
            route,
            peers.first().map(|p| p.port()),
            report.cached_chunks,
            report.downloaded_chunks,
            report.downloaded_bytes
        ]));
    }
    let usage: Vec<_> = budgets
        .iter()
        .map(|s| {
            assert!(s.refusals().is_empty());
            let u = s.usage();
            assert_eq!(u.refused_dht_queries + u.refused_connections, 0);
            json!([
                u.dht_query_attempts,
                u.connection_attempts,
                u.received_bytes,
                u.sent_bytes,
                u.completed_fetches
            ])
        })
        .collect();
    let scan = r.authorize(&store, 120, end);
    json!({"n":r.n,"before":prior,"after":cache(&store),"members":components,
           "sessions":usage,"authorized":scan,"tcv2":hex::encode(r.content_pin),"cts1":hex::encode(r.snapshot_pin)})
}

fn retention_config() -> CellVersionRetentionConfigV3 {
    CellVersionRetentionConfigV3 {
        retention: CellRetentionConfigV1 {
            store_id: [77; 32],
            capacity_bytes: 30 * 4096,
            maximum_obligations: 6,
        },
        maximum_versions: 2,
        maximum_metadata_bytes: 1 << 20,
    }
}
fn contract(r: &Release, until: u64) -> CellVersionRetentionContractV3 {
    let base = r.n * 10;
    let objects = r
        .content
        .version()
        .manifests()
        .iter()
        .enumerate()
        .map(|(i, m)| CellRetentionContractV1 {
            operation: [base + i as u8 + 1; 32],
            funding_operation: [base + i as u8 + 101; 32],
            manifest: m.clone(),
            retain_from_height: 10,
            retain_until_height: until,
            maximum_repair_bytes: m.size(),
            successor: None,
        })
        .collect();
    CellVersionRetentionContractV3 {
        operation: [base; 32],
        funding_operation: [base + 100; 32],
        responsible_owner: [8; 32],
        failure_domain: [9; 32],
        replica_index: 0,
        required_replicas: 1,
        retain_from_height: 10,
        retain_until_height: until,
        repair_deadline_height: until - 1,
        version: r.content.version().clone(),
        model: CellVersionLoaderPinV3::from_context(&r.model),
        environment: CellVersionLoaderPinV3::from_context(&r.env),
        tensor_model: Some(r.snapshot.tensors().clone()),
        snapshot: None,
        objects,
    }
}
fn inventory(owner: &CellVersionRetentionStoreV3, h: u64, end: Instant) -> Value {
    let v = owner.inventory(h, end).unwrap();
    let u = v.usage;
    assert_eq!(u.promised_unallocated_bytes + u.repair_bytes_committed, 0);
    json!([
        v.anchor.generation(),
        u.active_versions,
        u.expired_unretired_versions,
        u.occupied_bytes,
        u.retired_version_occupied_bytes,
        u.initial_copy_bytes_committed,
        u.historical_objects
    ])
}
fn retain(pair: &[Release; 2]) -> Value {
    let end = Instant::now() + Duration::from_secs(20);
    let mut owner = CellVersionRetentionStoreV3::create(
        &std::env::current_dir().unwrap().join("retained"),
        retention_config(),
    )
    .unwrap();
    let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
    let mut scans = vec![];
    let mut states = vec![];
    for (i, r) in pair.iter().enumerate() {
        scans.push(r.authorize(&store, 121, end));
        let duty = contract(r, 100 + i as u64 * 100);
        let anchor = owner.anchor(end).unwrap();
        owner.reserve_version(duty.clone(), anchor, end).unwrap();
        let ack = owner
            .acknowledge_version(duty.operation, &store, end)
            .unwrap();
        assert!(ack.acknowledged && !ack.retired);
        assert_eq!(ack.version, r.version_pin);
        states.push(inventory(&owner, 20, end));
    }
    fs::write("owner/floor", owner.anchor(end).unwrap().encode()).unwrap();
    json!({"inventory":states,"authorized":scans})
}
include!("readers.rs");

fn main() {
    let q: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let spec = q["owners"].as_array().unwrap();
    let pair = [Release::from(&spec[0]), Release::from(&spec[1])];
    assert_ne!(pair[0].n, pair[1].n);
    let result = match std::env::args().nth(1).as_deref() {
        Some("issue") => {
            pair[0].issue();
            pair[1].issue();
            json!({"issued":2})
        }
        Some("transfer") => {
            let i = q["index"].as_u64().unwrap() as usize;
            transfer(&pair[i], &spec[i], &q)
        }
        Some("retain") => retain(&pair),
        Some("reopen") => reopen(&pair),
        _ => panic!("unknown stage"),
    };
    println!("{}", result);
}
