//! Application adapter for two pinned development observations. No production entry point.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{self, Write},
    net::{Ipv4Addr, SocketAddr, TcpListener},
    path::Path,
    sync::atomic::AtomicBool,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_data_availability::cell::{pq::*, *};
use trnm_mvcc_fee::{
    integer_factor_candidate_v2::IntegerModelV2, model_evidence_v3::installed_policy,
};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

static LIVE: AtomicBool = AtomicBool::new(false);
const ENV: u64 = 416;
const TEST_NETWORK: [u8; 32] = [241; 32];
const TEST_PARAMETERS: [u8; 32] = [242; 32];
fn wire(v: &Value) -> Vec<u8> {
    hex::decode(v.as_str().unwrap()).unwrap()
}
fn bytes<const N: usize>(v: &Value) -> [u8; N] {
    wire(v).try_into().unwrap()
}
fn db(path: &str) -> CellStoreV1 {
    CellStoreV1::open(
        &Path::new(path).join("cas.sqlite"),
        CellCacheConfigV4 {
            max_database_bytes: 16 << 20,
            max_logical_bytes: 4 << 20,
            max_chunk_rows: 16,
            max_manifest_rows: 16,
        },
    )
    .unwrap()
}
fn cache(store: &CellStoreV1) -> Value {
    let u = store.cache_usage().unwrap();
    json!([u.logical_bytes, u.chunk_rows, u.manifest_rows])
}

struct Release {
    spec: Value,
    content: CellVersionContentV2,
    parts: bool,
    n: u64,
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
}
impl Release {
    fn from(owner: &Value) -> Self {
        let spec = &owner["pins"];
        let anchors: Value = serde_json::from_str(include_str!("pins.json")).unwrap();
        assert!(anchors.as_array().unwrap().contains(spec));
        let n = spec["anchor"]["n"].as_u64().unwrap();
        assert!(n == 1 || n == 2);
        let parts = spec["layout"] == "parts";
        let content = CellVersionContentV2::decode(&wire(&owner["content"])).unwrap();
        let loader = |model: bool| CellLoaderContextV1 {
            closure_id: bytes(&spec[if model { "model" } else { "env" }]),
            context: CellContextV1 {
                family: "local-cell-retrieval".into(),
                base: [1; 32],
                parent: [2; 32],
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: if model { bytes(&spec["env"]) } else { [5; 32] },
            },
            selected_generation: n,
            loader_profile: [if model { 7 } else { 6 }; 32],
            required_roles: if !model {
                vec![CellFileRoleV1::Configuration]
            } else if parts {
                vec![
                    CellFileRoleV1::Base,
                    CellFileRoleV1::Router,
                    CellFileRoleV1::Adapter,
                ]
            } else {
                vec![CellFileRoleV1::Base]
            },
            max_payload_bytes: if !model {
                ENV
            } else if parts {
                6216
            } else {
                7758
            },
            max_chunks: if model && parts { 4 } else { 1 },
        };
        let item = Self {
            spec: spec.clone(),
            content,
            parts,
            n,
            model: loader(true),
            env: loader(false),
        };
        item.content
            .pin_for_owner(&item.expected(), bytes(&item.spec["tcv2"]))
            .unwrap();
        let root = item.content.version().model();
        assert_eq!(root.id(), bytes(&spec["root"]));
        if n == 1 {
            assert!(owner["parent"].is_null());
            root.verify_parent_roots(&[]).unwrap();
        } else {
            let prev = CellModelReleaseRootV1::decode(&wire(&owner["parent"])).unwrap();
            let before = anchors
                .as_array()
                .unwrap()
                .iter()
                .find(|p| p["layout"] == spec["layout"] && p["anchor"]["n"] == 1)
                .unwrap();
            assert_eq!(prev.id(), bytes(&before["root"]));
            assert_eq!(before["anchor"]["release"], spec["anchor"]["parent"]);
            prev.verify_parent_roots(&[]).unwrap();
            root.verify_parent_roots(&[prev]).unwrap();
        }
        item
    }
    fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: bytes(&self.spec["tcv1"]),
            model: &self.model,
            environment: &self.env,
        }
    }
    fn limits(&self, deadline: Instant) -> CellReleaseLimitsV1 {
        CellReleaseLimitsV1 {
            deadline,
            max_payload_bytes: self.model.max_payload_bytes + ENV,
            max_chunks: self.model.max_chunks + 1,
        }
    }
    fn files(&self) -> (String, String) {
        (
            format!("owner/{}.cpk", self.n),
            format!("owner/{}.cpv", self.n),
        )
    }
    fn issue(&self) {
        let mut seed = Zeroizing::new([0u8; 32]);
        getrandom::getrandom(&mut seed[..]).unwrap();
        let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
        let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
        let key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
        let pin = CellPqKeyPinV2 {
            key_id,
            spki,
            generation: 1,
            not_before: 100,
            expires_at: 250,
            revoked_at: None,
        };
        let pins = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap();
        let auth = CellPqContentAuthorizationV4::sign(
            CellPqContentStatementV4 {
                network: TEST_NETWORK,
                parameters: TEST_PARAMETERS,
                content: bytes(&self.spec["tcv2"]),
                signer_key_id: key_id,
                signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&pin.spki),
                generation: 1,
                sequence: 1,
                issued_at: 110,
                expires_at: 180,
                withdrawn: false,
            },
            &key,
        )
        .unwrap();
        let (a, b) = self.files();
        assert!(!Path::new(&a).exists() && !Path::new(&b).exists());
        fs::write(a, pins.encode()).unwrap();
        fs::write(b, auth.encode().unwrap()).unwrap();
    }
    fn load(&self, store: &CellStoreV1, now: u64, end: Instant) -> Value {
        assert!((120..=123).contains(&now));
        let (a, b) = self.files();
        let pins = CellPqKeyPinsV2::decode(&fs::read(a).unwrap()).unwrap();
        let auth = CellPqContentAuthorizationV4::decode(&fs::read(b).unwrap()).unwrap();
        let expected = CellPqContentExpectationV4 {
            authority: CellPqReleaseExpectationV2 {
                network: TEST_NETWORK,
                parameters: TEST_PARAMETERS,
                key: pins.pins().next().unwrap(),
                sequence: 1,
                now,
            },
            loader: self.expected(),
            content: bytes(&self.spec["tcv2"]),
        };
        let limits = self.limits(end);
        let mut usage = CellContentReadSessionV2::new(limits, 1).unwrap();
        let proof = auth
            .verify_cached_at_with_pins(&self.content, store, &expected, &mut usage, &pins)
            .unwrap();
        let version = proof.content_at(&expected).unwrap().version();
        let account = proof.usage();
        let bound = CellResidencyConfigV1 {
            max_resident_bytes: limits.max_payload_bytes,
            max_resident_closures: 2,
            max_chunk_references: limits.max_chunks as usize,
        };
        let mut pool = CellResidencyV1::new(bound).unwrap();
        pool.prepare_cached(store, version.model().closure(), &self.model, end, &LIVE)
            .unwrap();
        pool.prepare_cached(store, version.environment(), &self.env, end, &LIVE)
            .unwrap();
        let admitted = pool
            .admit_local_version(
                bytes(&self.spec["anchor"]["tx"]),
                version,
                &self.expected(),
                bound,
                end,
                &LIVE,
            )
            .unwrap();
        let result = admitted
            .with_local(admitted.task_id(), &self.expected(), |view| {
                let copy =
                    |f: &CellResidentFileV1| f.chunks().flatten().copied().collect::<Vec<_>>();
                let a = &self.spec["anchor"];
                let env = copy(&view.environment().files()[0]);
                let mut wanted = b"LOCAL-ILM3-v1\0".to_vec();
                wanted.extend([u8::from(self.parts), self.n as u8]);
                for k in ["included", "confirmed"] {
                    wanted.extend(a[k].as_u64().unwrap().to_be_bytes());
                }
                for k in [
                    "network",
                    "parameters",
                    "family",
                    "release",
                    "parent",
                    "artifact",
                    "contribution",
                    "tx",
                    "block",
                    "observed",
                    "tasks",
                    "digest",
                ] {
                    wanted.extend(bytes::<32>(&a[k]));
                }
                assert_eq!(env, wanted);
                let files = view.model().files();
                let mut raw = Vec::new();
                if self.parts {
                    assert_eq!(files.len(), 4);
                    for (i, length) in [(0, 1590), (1, 1542), (2, 1542), (3, 1542), (2, 1542)] {
                        let data = copy(&files[i]);
                        assert_eq!(data.len(), length);
                        raw.extend(data);
                    }
                } else {
                    assert_eq!(files.len(), 1);
                    raw = copy(&files[0]);
                }
                let result = infer(&raw, bytes(&a["family"]));
                assert_eq!(result["digest"], a["digest"]);
                assert_eq!(result["artifact"], a["artifact"]);
                result
            })
            .unwrap();
        assert!(Instant::now() < end);
        let u = admitted.usage();
        json!({"result":result,"release":self.spec["anchor"]["release"],"version":self.spec["tcv1"],"content":self.spec["tcv2"],
 "cpv4":[self.n,now,account.attempted_scans,account.reserved_payload_bytes,account.reserved_chunks],
 "resident":[u.unique_payload_bytes,u.unique_chunks,u.chunk_references,u.resident_closures]})
    }
}

// The native V3 scoring helper is private. This consumer uses the public
// integer decoder, the installed development task table and checked logits.
fn infer(raw: &[u8], family: [u8; 32]) -> Value {
    let model = IntegerModelV2::decode_evolution(raw, family).unwrap();
    assert_eq!(raw, model.encode());
    let mask = model.active_experts();
    let weights = model.coefficients();
    let policy = installed_policy().unwrap();
    let tasks = policy["tasks"].as_array().unwrap();
    assert_eq!(tasks.len(), 25);
    let mut predictions = vec![];
    let mut hits = 0;
    for row in tasks {
        let xs = row["features"].as_array().unwrap();
        assert_eq!(xs.len(), 257);
        assert_eq!(xs[256], 8);
        let dot = |k: usize, r: usize| {
            let start = (k * 3 + r) * 257;
            xs.iter()
                .zip(&weights[start..start + 257])
                .fold(0i64, |s, (x, w)| {
                    let v = x.as_i64().unwrap();
                    assert!((-8..=8).contains(&v));
                    s.checked_add(v.checked_mul(i64::from(*w)).unwrap())
                        .unwrap()
                })
        };
        // Rust's max_by_key keeps the last equal index. Reverse for low-index ties.
        let slot = (0usize..3)
            .rev()
            .filter(|i| mask & (1u8 << *i) != 0)
            .max_by_key(|i| dot(1, *i))
            .unwrap();
        let y = (0usize..3)
            .rev()
            .max_by_key(|i| dot(0, *i).checked_add(dot(2 + slot, *i)).unwrap())
            .unwrap();
        predictions.push(y);
        if row["label"] == y {
            hits += 1;
        }
    }
    json!({"mask":mask,"correct":hits,"predictions":predictions,"artifact":hex::encode(model.id()),
 "digest":hex::encode(Sha256::digest(raw)),"bytes":raw.len(),"coefficients":weights.len()})
}

fn serve(req: &Value) {
    let store = db(".");
    let slot = req["slot"].as_u64().unwrap() as usize;
    let files = req["manifests"]
        .as_array()
        .unwrap()
        .iter()
        .map(|s| CellManifestV1::decode(&wire(s)).unwrap())
        .collect::<Vec<_>>();
    assert!(matches!(files.len(), 2 | 5));
    for m in &files {
        assert_eq!(m.chunks().len(), 1);
        store.put_manifest(m.id(), &m.encode()).unwrap();
    }
    let target = &files[slot];
    store
        .put_chunk(&target.chunks()[0], &wire(&req["piece"]))
        .unwrap();
    drop(store);
    let path = Path::new("cas.sqlite");
    let store = CellStoreV1::open_read_only(path).unwrap();
    for (i, m) in files.iter().enumerate() {
        assert_eq!(
            store.chunk(m.chunks()[0].sha256).unwrap().is_some(),
            i == slot
        );
    }
    let ready_state = cache(&store);
    drop(store);
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let limits = CellPersistentServeLimitsV2 {
        serving: CellServeLimitsV1 {
            request_timeout: Duration::from_secs(3),
            overall_timeout: Duration::from_secs(15),
            max_workers: 1,
            max_connections: 1,
            max_response_bytes: 8192,
        },
        max_requests: 8,
        max_requests_per_connection: 8,
    };
    let ready = || {
        println!(
            "{}",
            json!({"cache":ready_state,"id":hex::encode(target.id()),
 "slot":slot,"port":listener.local_addr().unwrap().port()})
        );
        io::stdout().flush().unwrap();
        Ok(())
    };
    let x = serve_cells_persistent_rarest_first_with_ready(&listener, path, &LIVE, limits, &ready)
        .unwrap();
    let y = x.serving;
    println!(
        "{}",
        json!([
            y.accepted_connections,
            y.peak_active_workers,
            y.overloaded_connections,
            x.request_attempts,
            y.completed_requests,
            y.sent_response_bytes
        ])
    );
}

fn receive(req: &Value, r: &Release) -> Value {
    let t = Instant::now();
    let end = t + Duration::from_secs(15);
    let peers = req["ports"]
        .as_array()
        .unwrap()
        .iter()
        .map(|p| {
            SocketAddr::from((
                Ipv4Addr::LOCALHOST,
                u16::try_from(p.as_u64().unwrap()).unwrap(),
            ))
        })
        .collect::<Vec<_>>();
    assert!((2..=5).contains(&peers.len()));
    let store = db("receiver");
    let before = cache(&store);
    for m in r.content.version().manifests() {
        store.put_manifest(m.id(), &m.encode()).unwrap();
    }
    let prepared = cache(&store);
    let limits = CellReleaseFetchOptionsV2 {
        limits: CellReleaseFetchLimitsV1 {
            peer: CellPeerLimitsV1 {
                request_timeout: Duration::from_secs(3),
                overall_timeout: Duration::from_secs(10),
                max_cell_bytes: 7758,
                parallelism: 2,
                max_connections: 5,
                max_response_bytes: 16384,
            },
            release: r.limits(end),
        },
        transport: CellFetchTransportV2::PersistentRarestFirstV3 {
            max_requests: 40,
            max_requests_per_connection: 8,
        },
    };
    let pre = t.elapsed().as_nanos() as u64;
    let o = fetch_complete_version(
        &store,
        r.content.version(),
        &r.expected(),
        &peers,
        limits,
        Some(&LIVE),
    )
    .unwrap();
    let after = t.elapsed().as_nanos() as u64;
    assert_eq!(o.supplying_peers(), &peers.iter().copied().collect());
    let usage = o.transport();
    let read = o.readback();
    let result = r.load(&store, 120, end);
    let done = t.elapsed().as_nanos() as u64;
    json!({"cache":[before,prepared,cache(&store)],"readback":[read.manifests,read.payload_bytes,read.chunks],
 "transport":[usage.connection_attempts,usage.request_attempts,usage.received_response_bytes,
 o.cached_chunks(),o.downloaded_chunks(),o.downloaded_bytes(),o.rejected_responses()],
 "suppliers":o.supplying_peers().iter().map(|p|p.port()).collect::<Vec<_>>(),
 "loaded":result,"ns":[pre,after,done]})
}

fn main() {
    let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let op = std::env::args().nth(1).unwrap();
    if op == "source" {
        serve(&req);
        return;
    }
    if op == "neutral-control" {
        let answer = infer(&wire(&req["model"]), bytes(&req["family"]));
        println!("{}", answer);
        return;
    }
    let r = Release::from(&req["owner"]);
    let answer = match op.as_str() {
        "issue" => {
            r.issue();
            json!({"issued":r.n})
        }
        "receive" => receive(&req, &r),
        "read" => {
            let t = Instant::now();
            let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
            let loaded = r.load(
                &store,
                req["now"].as_u64().unwrap(),
                t + Duration::from_secs(15),
            );
            json!({"cache":cache(&store),"loaded":loaded,"ns":t.elapsed().as_nanos() as u64})
        }
        _ => unreachable!(),
    };
    println!("{}", answer);
}
