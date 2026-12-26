//! Public M09 interoperability probe. No deployment, updater or production input.
use rustix::time::{clock_gettime, ClockId};
use serde_json::{json, Value};
use sha2::{Digest, Sha512};
use std::sync::Barrier;

use std::{
    fs, io,
    net::{Ipv4Addr, SocketAddr, SocketAddrV4},
    path::Path,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_data_availability::cell::{pq::*, *};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

const RELEASE_BYTES: u64 = 1_573_202;
static LIVE: AtomicBool = AtomicBool::new(false);
const TASK_LIMIT: CellResidencyConfigV1 = CellResidencyConfigV1 {
    max_resident_bytes: RELEASE_BYTES,
    max_resident_closures: 2,
    max_chunk_references: 101,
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
fn db(dir: &str) -> CellStoreV1 {
    CellStoreV1::open(
        &Path::new(dir).join("cas.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 16 << 20,
            max_logical_bytes: 4 << 20,
            max_chunk_rows: 134,
            max_manifest_rows: 10,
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
            selected_generation: u64::from(n),
            loader_profile: [if model { 7 } else { 6 }; 32],
            required_roles: if model {
                vec![CellFileRoleV1::Base, CellFileRoleV1::Configuration]
            } else {
                vec![CellFileRoleV1::Configuration]
            },
            max_payload_bytes: if model { 1_573_172 } else { 30 },
            max_chunks: if model { 100 } else { 1 },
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
    // Separate transient development publisher per delivered version.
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
        assert!(!Path::new(&roster).exists() && !Path::new(&statement).exists());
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
                max_chunks: 101,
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
fn cpu_ns() -> u64 {
    let now = clock_gettime(ClockId::ProcessCPUTime);
    now.tv_sec as u64 * 1_000_000_000 + now.tv_nsec as u64
}

fn elapsed(start: Instant) -> u64 {
    start.elapsed().as_nanos() as u64
}

fn typed(r: &Release, store: &CellStoreV1, end: Instant) -> Value {
    let mut pool = CellResidencyV1::new(TASK_LIMIT).unwrap();
    pool.prepare_cached(
        store,
        r.content.version().model().closure(),
        &r.model,
        end,
        &LIVE,
    )
    .unwrap();
    pool.prepare_cached(store, r.content.version().environment(), &r.env, end, &LIVE)
        .unwrap();
    let ticket = pool
        .select_local_release_snapshot(
            pool.local_selection(),
            [48; 32],
            &r.snapshot,
            &r.expected(),
            TASK_LIMIT,
            end,
            &LIVE,
        )
        .unwrap();
    let handle = pool
        .admit_selected_local_release_snapshot(
            ticket,
            [88; 32],
            &r.snapshot,
            &r.expected(),
            TASK_LIMIT,
            end,
            &LIVE,
        )
        .unwrap();
    let results = handle
        .with_local(handle.task_id(), &r.expected(), |view| {
            let bytes_of =
                |f: &CellResidentFileV1| f.chunks().flatten().copied().collect::<Vec<_>>();
            let rules: Value = serde_json::from_slice(&bytes_of(view.composition())).unwrap();
            let env: Value =
                serde_json::from_slice(&bytes_of(&view.version().environment().files()[0]))
                    .unwrap();
            assert_eq!(rules, json!({"profile":"three-matrices","files":[0,1,2]}));
            assert_eq!(env, json!({"generation":r.n,"dtype":"F32"}));
            let mut digests = vec![];
            for i in 0..3 {
                let t = view.tensors().tensor(i, "weight").unwrap();
                assert_eq!(t.dtype(), CellTensorDTypeV1::F32);
                assert_eq!(t.shape(), [128, 1024]);
                let mut digest = Sha512::new();
                for j in 0..128 * 1024 {
                    digest.update(t.read_f32(j).unwrap().to_le_bytes());
                }
                digests.push(hex::encode(digest.finalize()));
            }
            digests
        })
        .unwrap();
    let usage = pool.usage();
    json!({"values":3*128*1024,"tensors":results,"selected":hex::encode(ticket.snapshot()),
        "revision":ticket.revision(),"pool":[usage.unique_payload_bytes,usage.unique_chunks,
                   usage.chunk_references,usage.resident_closures]})
}

fn item<'a>(r: &'a Release, spec: &Value, i: usize) -> &'a CellManifestV1 {
    let key = bytes(&spec["keys"][i]);
    let m = r
        .content
        .version()
        .manifests()
        .iter()
        .find(|m| m.id() == key)
        .unwrap();
    let actual = if i < 4 {
        r.content.version().model().closure()
    } else {
        r.content.version().environment()
    };
    assert_eq!(actual.files()[if i < 4 { i } else { 0 }].manifest, key);
    m
}

fn one(
    req: &Value,
    r: &Release,
    store: &CellStoreV1,
    i: usize,
    start: Instant,
    end: Instant,
) -> Value {
    let begin = elapsed(start);
    let spec = &req["owner"];
    let m = item(r, spec, i);
    let binding = CellBep52BindingV1::from_pinned_manifest(
        m,
        m.id(),
        if i == 4 {
            &r.env.context
        } else {
            &r.model.context
        },
    )
    .unwrap();
    binding
        .verify_magnet(spec["magnets"][i].as_str().unwrap())
        .unwrap();
    let content = r
        .content
        .pin_for_owner(&r.expected().version, r.content_pin)
        .unwrap();
    content.verify_manifest(m).unwrap();
    let port = u16::try_from(req["ports"][i].as_u64().unwrap()).unwrap();
    let peers = if port == 0 {
        vec![]
    } else {
        vec![SocketAddr::V4(SocketAddrV4::new(Ipv4Addr::LOCALHOST, port))]
    };
    let mut session = CellBep52PeerSessionV1::new(
        bytes(&req["operations"][i]),
        CellBep52PeerLimitsV1 {
            deadline: end,
            request_timeout: Duration::from_secs(3),
            max_connections: 1,
            max_received_bytes: 1 << 20,
            max_sent_bytes: 1 << 20,
            max_messages: 256,
        },
    )
    .unwrap();
    let request = elapsed(start);
    let report =
        fetch_cell_bep52_with_content(store, &binding, &content, &peers, [77; 20], &mut session)
            .unwrap();
    let stop = elapsed(start);
    let u = session.usage();
    assert!(session.refusals().is_empty() && u.refused_connections + u.refused_dht_queries == 0);
    assert_eq!(
        report.supplying_peers.into_iter().collect::<Vec<_>>(),
        peers
    );
    json!({"i":i,"id":hex::encode(m.id()),"port":port,"window":[begin,request,stop],
        "pieces":[report.cached_chunks,report.downloaded_chunks,report.downloaded_bytes],
        "tcp":[u.connection_attempts,u.dht_query_attempts,u.completed_fetches,u.received_bytes,
               u.sent_bytes,u.received_messages,u.sent_messages]})
}

fn work(req: &Value) -> Value {
    let start = Instant::now();
    let cpu = cpu_ns();
    let deadline = start + Duration::from_secs(20);
    let spec = &req["owner"];
    let r = Release::from(spec);
    if r.n == 3 {
        let parent = CellVersionManifestV1::decode(&wire(&req["parent"])).unwrap();
        assert_eq!(parent.commitment(), bytes(&req["parent_pin"]));
        parent.model().verify_parent_roots(&[]).unwrap();
        r.content
            .version()
            .model()
            .verify_parent_roots(std::slice::from_ref(parent.model()))
            .unwrap();
    }
    let store = db("receiver");
    let before = cache(&store);
    let mode = req["mode"].as_str().unwrap();
    assert!(["direct", "serial", "parallel"].contains(&mode));
    let mut staged = Vec::new();
    let mut preload = [0u64; 2];
    let mut merged = [0u64; 2];
    if mode != "direct" {
        for i in 0..5 {
            let directory = format!("member-{i}");
            fs::create_dir(&directory).unwrap();
            let stage = db(&directory);
            for c in item(&r, spec, i).chunks() {
                if let Some(data) = store.chunk(c.sha256).unwrap() {
                    stage.put_chunk(c, &data).unwrap();
                    preload[0] += 1;
                    preload[1] += data.len() as u64;
                }
            }
            staged.push(stage);
        }
    }
    let fetch_start = elapsed(start);
    let fetch_cpu = cpu_ns();
    let events: Vec<Value> = match mode {
        "direct" => (0..5)
            .map(|i| one(req, &r, &store, i, start, deadline))
            .collect(),
        "serial" => staged
            .iter()
            .enumerate()
            .map(|(i, s)| one(req, &r, s, i, start, deadline))
            .collect(),
        "parallel" => {
            let barrier = Barrier::new(5);
            let shared = &r;
            let gate = &barrier;
            std::thread::scope(|scope| {
                let workers = staged
                    .drain(..)
                    .enumerate()
                    .map(|(i, s)| {
                        scope.spawn(move || {
                            gate.wait();
                            let event = one(req, shared, &s, i, start, deadline);
                            (s, event)
                        })
                    })
                    .collect::<Vec<_>>();
                workers
                    .into_iter()
                    .map(|w| {
                        let (s, event) = w.join().unwrap();
                        staged.push(s);
                        event
                    })
                    .collect()
            })
        }
        _ => unreachable!(),
    };
    let fetch_done = elapsed(start);
    let fetch_end_cpu = cpu_ns();
    let mut stage_states = vec![];
    for (i, s) in staged.iter().enumerate() {
        stage_states.push(cache(s));
        let manifest = item(&r, spec, i);
        let m = s.manifest(manifest.id()).unwrap().unwrap();
        assert_eq!(manifest, &m);
        store.put_manifest(m.id(), &m.encode()).unwrap();
        for c in m.chunks() {
            if store.chunk(c.sha256).unwrap().is_none() {
                let v = s.chunk(c.sha256).unwrap().unwrap();
                store.put_chunk(c, &v).unwrap();
                merged[0] += 1;
                merged[1] += v.len() as u64;
            }
        }
    }
    let merge_done = elapsed(start);
    let merge_cpu = cpu_ns();
    let scan = r.authorize(&store, 120, deadline);
    let after = cache(&store);
    let verified = elapsed(start);
    let verified_cpu = cpu_ns();
    let tensors = typed(&r, &store, deadline);
    assert!(Instant::now() < deadline);
    let complete = elapsed(start);
    let cpu_end = cpu_ns();
    json!({"state":[before,after],"sessions":events,"staged":stage_states,"prefill":preload,"merge":merged,
        "cpv4":scan,"typed":tensors,"version":hex::encode(r.version_pin),"content":hex::encode(r.content_pin),
        "wall_ns":[fetch_start,fetch_done,merge_done,verified,complete],
        "cpu_ns":[fetch_cpu-cpu,fetch_end_cpu-cpu,merge_cpu-cpu,verified_cpu-cpu,cpu_end-cpu]})
}

fn main() {
    let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let action = std::env::args().nth(1).unwrap();
    let result = match action.as_str() {
        "issue" => {
            let r = Release::from(&req["owner"]);
            r.issue();
            json!({"issued":r.n})
        }
        "fetch" => work(&req),
        "checkpoint" => cache(&db("receiver")),
        "reopen" => {
            let r = Release::from(&req["owner"]);
            let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
            let end = Instant::now() + Duration::from_secs(15);
            let scan = r.authorize(&store, 121, end);
            let tensors = typed(&r, &store, end);
            assert!(Instant::now() < end);
            json!({"state":cache(&store),"cpv4":scan,"typed":tensors})
        }
        _ => panic!("unknown action"),
    };
    println!("{result}");
}
