//! Explicit local choices across retained window histories.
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
    integer_factor_candidate_v2::IntegerModelV2,
    model_evidence_v3::{evaluation_material, installed_policy},
    model_evolution_v5::PROFILE,
    model_task_windows_v1::PinnedTaskWindows,
    pon_executor::Config,
    public_evaluation::QUORUM_PROFILE,
};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;
static LIVE: AtomicBool = AtomicBool::new(false);
const ENV: u64 = 3988;
const TEST_NETWORK: [u8; 32] = [201; 32];
const TEST_PARAMETERS: [u8; 32] = [202; 32];
include!("support.rs");

struct Release {
    spec: Value,
    content: CellVersionContentV2,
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
        assert_eq!(spec["layout"], "parts");
        let root = &anchors[0]["root"];
        let content = CellVersionContentV2::decode(&wire(&owner["content"])).unwrap();
        let loader = |model: bool| CellLoaderContextV1 {
            closure_id: bytes(&spec[if model { "model" } else { "env" }]),
            context: CellContextV1 {
                family: "local-cell-retrieval".into(),
                base: [1; 32],
                parent: if model && n == 2 {
                    bytes(root)
                } else {
                    [2; 32]
                },
                tokenizer: [3; 32],
                layout: [4; 32],
                runtime: if model { bytes(&spec["env"]) } else { [5; 32] },
            },
            selected_generation: if model { n } else { 1 },
            loader_profile: [if model { 7 } else { 6 }; 32],
            required_roles: if !model {
                vec![CellFileRoleV1::Configuration]
            } else {
                vec![
                    CellFileRoleV1::Base,
                    CellFileRoleV1::Router,
                    CellFileRoleV1::Adapter,
                ]
            },
            max_payload_bytes: if !model { ENV } else { 6216 },
            max_chunks: if model { 4 } else { 1 },
        };
        let item = Self {
            spec: spec.clone(),
            content,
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
            format!(
                "owner/{}.cpk",
                self.spec["anchor"]["name"].as_str().unwrap()
            ),
            format!(
                "owner/{}.cpv",
                self.spec["anchor"]["name"].as_str().unwrap()
            ),
        )
    }

    fn checked<F: FnOnce(&CellVersionManifestV1) -> Value>(
        &self,
        store: &CellStoreV1,
        now: u64,
        end: Instant,
        consume: F,
    ) -> Value {
        assert!((120..=150).contains(&now));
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

        let result = consume(version);
        assert!(Instant::now() < end);
        json!({"scan":[self.n,now,account.attempted_scans,account.reserved_payload_bytes,account.reserved_chunks],"result":result})
    }
    fn selected(
        &self,
        store: &CellStoreV1,
        now: u64,
        owner: &mut CellAdoptionOwnerV1,
        floor: &CellAdoptionSnapshotV1,
    ) -> Value {
        let end = Instant::now() + Duration::from_secs(15);
        self.checked(store,now,end,|version|{
 let limits=self.limits(end);
 let bound=CellResidencyConfigV1{max_resident_bytes:limits.max_payload_bytes,max_resident_closures:2,max_chunk_references:limits.max_chunks as usize};
 let mut pool=CellResidencyV1::new(bound).unwrap();
 pool.prepare_cached(store,version.model().closure(),&self.model,end,&LIVE).unwrap();
 pool.prepare_cached(store,version.environment(),&self.env,end,&LIVE).unwrap();
 let ticket=pool.admit_local_version(bytes(&self.spec["anchor"]["tx"]),version,&self.expected(),bound,end,&LIVE).unwrap();
 let a=&self.spec["anchor"];
 let exec=execution(a);
 let result=ticket.with_selected(ticket.task_id(),&self.expected(),CellAdoptionUseV1{owner,snapshot:floor,execution:&exec},|view|{
 self.evaluate(view)
 }).unwrap();
 let u=ticket.usage();
 json!({"panel":result,"resident":[u.unique_payload_bytes,u.unique_chunks,u.chunk_references,u.resident_closures],
 "artifact":a["artifact"],"release":a["release"],"content":self.spec["tcv2"]})
 })
    }
    fn evaluate(&self, view: CellResidentVersionViewV1<'_>) -> Value {
        let a = &self.spec["anchor"];
        assert_eq!(view.commitment(), bytes(&self.spec["tcv1"]));
        let copy = |f: &CellResidentFileV1| f.chunks().flatten().copied().collect::<Vec<_>>();
        let env = copy(&view.environment().files()[0]);
        let pin = Some(PinnedTaskWindows {
            raw: &env,
            sha256: bytes(&a["windows"]),
            owner: bytes(&a["owner"]),
        });
        let cfg = Config::installed_with_model_profiles_and_task_windows(
            QUORUM_PROFILE,
            "legacy-task-v1",
            PROFILE,
            pin,
        )
        .unwrap();
        assert_eq!(cfg.network, bytes(&a["network"]));
        assert_eq!(cfg.family, bytes(&a["family"]));
        let mut raw = Vec::new();
        let files = view.model().files();
        assert_eq!(files.len(), 4);
        for (i, length) in [(0, 1590), (1, 1542), (2, 1542), (3, 1542), (2, 1542)] {
            let b = copy(&files[i]);
            assert_eq!(b.len(), length);
            raw.extend(b);
        }
        assert_eq!(hex::encode(Sha256::digest(&raw)), a["digest"]);
        let m = IntegerModelV2::decode_evolution(&raw, cfg.family).unwrap();
        assert_eq!(m.encode(), raw);
        assert_eq!(hex::encode(m.id()), a["artifact"]);
        let mut panels = vec![installed_policy().unwrap()];
        for round in [0u64, 1] {
            let batch = evaluation_material(&cfg, round).unwrap();
            assert_eq!(batch["tasks_root"], a["roots"][round as usize]);
            panels.push(batch);
        }
        let mut correct = vec![];
        let mut predictions = vec![];
        for panel in panels {
            let (p, c) = score(&m, panel["tasks"].as_array().unwrap());
            correct.push(c);
            predictions.push(p);
        }
        json!({"correct":correct,"predictions":predictions})
    }
}

fn score(model: &IntegerModelV2, tasks: &[Value]) -> (Vec<usize>, u64) {
    let weights = model.coefficients();
    let mask = model.active_experts();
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

    (predictions, hits)
}

fn execution(a: &Value) -> CellExecutionBoundaryV1 {
    CellExecutionBoundaryV1 {
        network: bytes(&a["network"]),
        consensus: bytes(&a["genesis"]),
        fees: [111; 32],
        root_authority: bytes(&a["owner"]),
        node_software: [112; 32],
        protocol_configuration: bytes(&a["windows"]),
    }
}

fn policy(parent: &Release) -> CellAdoptionPolicyV1 {
    let boundary = CellModelUpdateBoundaryV1::new(
        parent.content.version(),
        vec![CellFileRoleV1::Base],
        execution(&parent.spec["anchor"]),
        6216,
        4,
    )
    .unwrap();
    CellAdoptionPolicyV1::new([104; 32], [105; 32], [106; 32], boundary)
        .unwrap()
        .with_limits(4, 7)
        .unwrap()
}

fn operate(op: &str, req: &Value) -> Value {
    let t = Instant::now();
    let parent = Release::from(&req["parent"]);
    assert_eq!(parent.n, 1);
    let rules = policy(&parent);
    let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
    let path = std::env::current_dir().unwrap().join("adoption.db");
    if op == "catalog" {
        let mut owner = CellAdoptionOwnerV1::create(&path, &rules).unwrap();
        let initial = owner.snapshot().unwrap();
        let mut visits = vec![];
        for entry in req["candidates"].as_array().unwrap() {
            let r = Release::from(entry);
            let a = &r.spec["anchor"];
            let receipt = r.checked(&store, 120, t + Duration::from_secs(15), |version| {
                let parent_pin = if r.n == 1 {
                    None
                } else {
                    Some(parent.content.version().commitment())
                };
                let obs = owner
                    .observe_candidate(
                        version,
                        parent_pin,
                        CellCandidateEvidenceV1 {
                            evaluation: Some(bytes(&a["evaluation"])),
                            chain_observation: Some(bytes(&a["observation"])),
                            ..Default::default()
                        },
                    )
                    .unwrap();
                assert_eq!(owner.snapshot().unwrap(), initial);
                json!(hex::encode(obs.evidence))
            });
            visits.push(receipt);
        }
        return json!({"floor":hex::encode(initial.encode()),"visits":visits,"cache":cache(&store)});
    }
    let now = req["now"].as_u64().unwrap();
    let r = Release::from(&req["chosen"]);
    let floor = CellAdoptionSnapshotV1::decode(&wire(&req["floor"])).unwrap();
    let mut owner = CellAdoptionOwnerV1::open(&path, &rules, &floor).unwrap();
    assert_eq!(owner.snapshot().unwrap(), floor);
    let current = r.content.version().commitment();
    if op == "decide" {
        let scan = r.checked(&store, now, t + Duration::from_secs(15), |_| Value::Null);
        let action = if req["rollback"] == true {
            CellAdoptionActionV1::Rollback
        } else {
            CellAdoptionActionV1::Adopt
        };
        let receipt = owner
            .decide(
                bytes(&req["request"]),
                &floor,
                action,
                current,
                bytes(&req["review"]),
            )
            .unwrap();
        let after = owner.snapshot().unwrap();
        assert_eq!(receipt.after(), &after);
        assert_eq!(after.selected(), Some(current));
        return json!({"floor":hex::encode(after.encode()),"evidence":hex::encode(receipt.evidence_set_commitment()),
 "scan":scan["scan"],"ns":t.elapsed().as_nanos() as u64});
    }
    assert_eq!(op, "read");
    assert_eq!(floor.selected(), Some(current));
    let anchors: Value = serde_json::from_str(include_str!("pins.json")).unwrap();
    let mut visits = vec![];
    for p in anchors.as_array().unwrap() {
        let target = bytes(&p["tcv1"]);
        let mut called = false;
        let seen =
            owner.with_selected_commitment_guard(&floor, target, &execution(&p["anchor"]), || {
                called = true;
                Ok(())
            });
        if target == current {
            seen.unwrap();
            assert!(called);
        } else {
            assert!(matches!(
                seen,
                Err(CellErrorV1::Invalid("adoption selected use snapshot"))
            ));
            assert!(!called);
        }
        visits.push(called);
    }
    let loaded = r.selected(&store, now, &mut owner, &floor);
    assert_eq!(floor, owner.snapshot().unwrap());
    json!({"guards":visits,"loaded":loaded,"cache":cache(&store),"revision":floor.revision(),"history":hex::encode(floor.history_digest()),
 "ns":t.elapsed().as_nanos() as u64})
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
    assert!((1..=5).contains(&peers.len()));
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

    let done = t.elapsed().as_nanos() as u64;
    json!({"cache":[before,prepared,cache(&store)],"readback":[read.manifests,read.payload_bytes,read.chunks],
 "transport":[usage.connection_attempts,usage.request_attempts,usage.received_response_bytes,
 o.cached_chunks(),o.downloaded_chunks(),o.downloaded_bytes(),o.rejected_responses()],
 "suppliers":o.supplying_peers().iter().map(|p|p.port()).collect::<Vec<_>>(),
 "ns":[pre,after,done]})
}

fn main() {
    let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let op = std::env::args().nth(1).unwrap();
    let answer = match op.as_str() {
        "source" => {
            serve(&req);
            return;
        }
        "issue" => {
            let r = Release::from(&req["owner"]);
            r.issue();
            json!({"issued":r.n})
        }
        "fetch" => receive(&req, &Release::from(&req["owner"])),
        "catalog" | "decide" | "read" => operate(&op, &req),
        _ => unreachable!(),
    };
    println!("{}", answer);
}
