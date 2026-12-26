//! Bounded local BEP52 storage comparison for two explicit synthetic tensor layouts.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs, io,
    net::{TcpListener, TcpStream},
    path::Path,
    sync::atomic::AtomicBool,
    thread,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_data_availability::cell::{pq::*, *};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

const N: u64 = 1 << 22;
const STRIDE: u64 = N / 16;
const ACTIVE: u64 = 128;
const RUN: &[u8] = b"scale-fixture-runtime";
static LIVE: AtomicBool = AtomicBool::new(false);
const NETWORK: [u8; 32] = [233; 32];
const PARAMS: [u8; 32] = [234; 32];

#[derive(Clone, Copy)]
struct Layout {
    piece: u32,
    split: bool,
    change: u8,
}

fn db(path: &str) -> CellStoreV1 {
    CellStoreV1::open(
        Path::new(path),
        CellCacheConfigV4 {
            max_database_bytes: 96 << 20,
            max_logical_bytes: 64 << 20,
            max_chunk_rows: 4096,
            max_manifest_rows: 32,
        },
    )
    .unwrap()
}
impl Layout {
    fn rule(self) -> &'static [u8] {
        if self.split {
            br#"{"layout":"split","length":4194304,"start":128,"stride":262144}"#
        } else {
            br#"{"layout":"dense","length":4194304}"#
        }
    }
    fn value(self, i: u64) -> f32 {
        let neg = (self.change == 1 && i % STRIDE == ACTIVE)
            || (self.change == 2 && i % STRIDE == ACTIVE + 512);
        let x = (i + 1) as f32;
        if neg {
            -x
        } else {
            x
        }
    }
    fn count(self) -> u64 {
        N - if self.split { 16 } else { 0 }
    }
    fn tensor(self, hot: bool) -> Vec<u8> {
        let count = if hot { 16 } else { self.count() };
        let mut hdr = format!(
            r#"{{"w":{{"dtype":"F32","shape":[{count}],"data_offsets":[0,{}]}}}}"#,
            4 * count
        );
        while hdr.len() % 8 != 0 {
            hdr.push(' ')
        }
        let mut bytes = Vec::with_capacity(8 + hdr.len() + 4 * count as usize);
        bytes.extend((hdr.len() as u64).to_le_bytes());
        bytes.extend(hdr.as_bytes());
        if hot {
            for k in 0..16 {
                bytes.extend(self.value(k * STRIDE + ACTIVE).to_le_bytes());
            }
        } else {
            for i in 0..N {
                if !(self.split && i % STRIDE == ACTIVE) {
                    bytes.extend(self.value(i).to_le_bytes());
                }
            }
        }
        assert_eq!(bytes.len(), 8 + hdr.len() + 4 * count as usize);
        bytes
    }
    fn publish(
        self,
        store: &CellStoreV1,
        parent: Option<&CellModelReleaseRootV1>,
    ) -> CellReleaseSnapshotV1 {
        let mut manifests = Vec::new();
        let mut pack = |name: &str, data: &[u8], ctx: &CellContextV1, role, dependencies| {
            fs::write(name, data).unwrap();
            let m = store
                .pack_file(Path::new(name), ctx.clone(), self.piece)
                .unwrap();
            fs::remove_file(name).unwrap();
            let f = CellClosureFileV1 {
                path: name.into(),
                role,
                dependencies,
                manifest: m.id(),
                payload_sha256: m.payload_sha256(),
                payload_bytes: m.size(),
            };
            manifests.push(m);
            f
        };
        let envctx = CellContextV1 {
            family: "cell-scale".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime: [5; 32],
        };
        let envfile = pack(
            "runtime.bin",
            RUN,
            &envctx,
            CellFileRoleV1::Configuration,
            vec![],
        );
        let env =
            CellReleaseClosureV1::new(envctx.clone(), 1, [6; 32], vec![0], vec![envfile]).unwrap();
        let ctx = CellContextV1 {
            runtime: env.id(),
            layout: Sha256::digest(self.rule()).into(),
            parent: parent.map_or([2; 32], |r| r.id()),
            ..envctx
        };
        let spec = |file_index, count| CellTensorFileV1 {
            file_index,
            tensors: vec![CellTensorSpecV1 {
                name: "w".into(),
                dtype: CellTensorDTypeV1::F32,
                shape: vec![count],
            }],
        };
        let mut tensors = vec![spec(0, self.count())];
        let mut files = vec![pack(
            "base.safetensors",
            &self.tensor(false),
            &ctx,
            CellFileRoleV1::Base,
            if self.split { vec![1, 2] } else { vec![1] },
        )];
        if self.split {
            files.push(pack(
                "hot.safetensors",
                &self.tensor(true),
                &ctx,
                CellFileRoleV1::Adapter,
                vec![],
            ));
            tensors.push(spec(1, 16));
        }
        let rules = files.len() as u16;
        files.push(pack(
            "rules.json",
            self.rule(),
            &ctx,
            CellFileRoleV1::Configuration,
            vec![],
        ));
        let closure = CellReleaseClosureV1::new(
            ctx,
            if self.change == 0 { 1 } else { 2 },
            [7; 32],
            vec![0],
            files,
        )
        .unwrap();
        let root =
            CellModelReleaseRootV1::new(closure, parent.into_iter().map(|p| p.id()).collect())
                .unwrap();
        root.verify_parent_roots(&parent.into_iter().cloned().collect::<Vec<_>>())
            .unwrap();
        let tensor = CellTensorModelManifestV1::new(
            root.clone(),
            CellTensorContractV1::new(root.id(), tensors).unwrap(),
        )
        .unwrap();
        manifests.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(root, env, manifests).unwrap();
        CellReleaseSnapshotV1::new(version, tensor, rules, Sha256::digest(self.rule()).into())
            .unwrap()
    }
    fn inspect(
        self,
        s: &CellReleaseSnapshotV1,
        target: &CellStoreV1,
        expected: &CellReleaseSnapshotLoaderContextV1,
        plan: &CellBep52ReleasePlanV2,
        deadline: Instant,
    ) -> String {
        let cap = CellResidencyConfigV1 {
            max_resident_bytes: plan.payload_bytes(),
            max_chunk_references: plan.chunks() as usize,
            max_resident_closures: 2,
        };
        let mut pool = CellResidencyV1::new(cap).unwrap();
        for (closure, pin) in [
            (s.version().model().closure(), expected.version.model),
            (s.version().environment(), expected.version.environment),
        ] {
            pool.prepare_cached(target, closure, pin, deadline, &LIVE)
                .unwrap();
        }
        let task = [66; 32];
        let ticket = pool
            .admit_local_release_snapshot(task, s, expected, cap, deadline, &LIVE)
            .unwrap();
        ticket
            .with_local(task, expected, |view| {
                assert!(view
                    .composition()
                    .chunks()
                    .flatten()
                    .copied()
                    .eq(self.rule().iter().copied()));
                let base = view.tensors().tensor(0, "w").unwrap();
                let hot = view.tensors().tensor(1, "w");
                assert_eq!(base.shape(), &[self.count()]);
                assert_eq!(self.split, hot.is_some());
                if let Some(t) = hot {
                    assert_eq!(t.shape(), &[16]);
                }
                let (mut j, mut k) = (0, 0);
                let mut logical = Sha256::new();
                for i in 0..N {
                    let x = if self.split && i % STRIDE == ACTIVE {
                        k += 1;
                        hot.unwrap().read_f32(k - 1).unwrap()
                    } else {
                        j += 1;
                        base.read_f32(j - 1).unwrap()
                    };
                    assert_eq!(x.to_bits(), self.value(i).to_bits());
                    logical.update(x.to_le_bytes());
                }
                assert_eq!((j, k), (self.count(), N - self.count()));
                hex::encode(logical.finalize())
            })
            .unwrap()
    }
}

fn owner(c: &CellReleaseClosureV1) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: c.id(),
        context: c.release().context().clone(),
        selected_generation: c.selected_generation(),
        loader_profile: c.loader_profile(),
        required_roles: c.files().iter().map(|f| f.role).collect(),
        max_payload_bytes: c.files().iter().map(|f| f.payload_bytes).sum(),
        max_chunks: 1100,
    }
}
fn issue(content: [u8; 64]) -> (Vec<u8>, Vec<u8>) {
    let mut seed = Zeroizing::new([0u8; 32]);
    getrandom::getrandom(&mut seed[..]).unwrap();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let key = PqNativeSigningKey::from_owned_seed(seed, id).unwrap();
    let pins = CellPqKeyPinsV2::new(vec![CellPqKeyPinV2 {
        key_id: id,
        generation: 1,
        spki,
        not_before: 100,
        expires_at: 200,
        revoked_at: None,
    }])
    .unwrap();
    let auth = CellPqContentAuthorizationV4::sign(
        CellPqContentStatementV4 {
            network: NETWORK,
            parameters: PARAMS,
            content,
            signer_key_id: id,
            signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&spki),
            generation: 1,
            sequence: 1,
            issued_at: 110,
            expires_at: 170,
            withdrawn: false,
        },
        &key,
    )
    .unwrap();
    (pins.encode(), auth.encode().unwrap())
}
fn accept(listener: TcpListener, deadline: Instant) -> TcpStream {
    listener.set_nonblocking(true).unwrap();
    loop {
        match listener.accept() {
            Ok((s, addr)) => {
                assert!(addr.ip().is_loopback());
                return s;
            }
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                assert!(Instant::now() < deadline);
                thread::sleep(Duration::from_millis(1));
            }
            Err(e) => panic!("{e}"),
        }
    }
}
fn counts(u: &CellBep52PeerUsageV1) -> [u64; 5] {
    assert_eq!((u.refused_connections, u.dht_query_attempts), (0, 0));
    [
        u.connection_attempts,
        u.received_bytes,
        u.sent_bytes,
        u.received_messages,
        u.sent_messages,
    ]
}
fn transfer(
    plan: &CellBep52ReleasePlanV2,
    pin: [u8; 64],
    expected: &CellVersionLoaderContextV1,
    target: &CellStoreV1,
    wanted: &[bool],
    limits: CellBep52ReleaseLimitsV2,
) -> (Value, u64) {
    let mut reader = CellBep52ReleaseSessionV2::new([11; 32], plan, pin, expected, limits).unwrap();
    let mut rows = Vec::new();
    let start = Instant::now();
    for (j, (m, needed)) in plan.bindings().iter().zip(wanted).enumerate() {
        let mut endpoints = vec![];
        let before = counts(reader.usage());
        let result = thread::scope(|scope| {
            let server = if *needed {
                let listener = TcpListener::bind("127.0.0.1:0").unwrap();
                endpoints.push(listener.local_addr().unwrap());
                Some(scope.spawn(move || {
                    let origin = CellStoreV1::open_read_only(Path::new("source.sqlite")).unwrap();
                    let mut provider = CellBep52ReleaseSessionV2::new(
                        [51 + j as u8; 32],
                        plan,
                        pin,
                        expected,
                        limits,
                    )
                    .unwrap();
                    let socket = accept(listener, limits.deadline);
                    provider
                        .serve_member(&origin, j, pin, expected, socket, *b"-CV2001-seed-peer001")
                        .unwrap();
                    counts(provider.usage())
                }))
            } else {
                None
            };
            let report = reader
                .fetch_member(
                    target,
                    j,
                    pin,
                    expected,
                    &endpoints,
                    *b"-CV2001-read-peer001",
                )
                .unwrap();
            (report, server.map(|s| s.join().unwrap()).unwrap_or([0; 5]))
        });
        let (r, sv) = result;
        let after = counts(reader.usage());
        let delta: [u64; 5] = std::array::from_fn(|i| after[i] - before[i]);
        assert_eq!(delta, [sv[0], sv[2], sv[1], sv[4], sv[3] - sv[0]]);
        assert_eq!(r.manifest_id, m.manifest_id());
        assert_eq!(r.mapping_id, m.mapping_id());
        assert_eq!(r.info_hash, m.info_hash());
        assert_eq!(r.supplying_peers.len(), usize::from(*needed));
        assert_eq!(
            r.cached_chunks + r.downloaded_chunks,
            m.manifest().chunks().len()
        );
        rows.push(json!([
            hex::encode(r.payload_sha256),
            r.cached_chunks,
            r.downloaded_chunks,
            r.downloaded_bytes,
            sv
        ]));
    }
    assert_eq!(
        reader.usage().completed_fetches as usize,
        plan.bindings().len()
    );
    let fetch = start.elapsed().as_nanos() as u64;
    let checked = reader.verify_complete(target, pin, expected).unwrap();
    assert_eq!(checked.commitment, expected.commitment);
    assert_eq!(reader.readback_usage().completed, 1);
    let read = reader.readback_usage();
    (
        json!({"rows":rows,"client":counts(reader.usage()),"verified":[read.attempts,read.completed,read.reserved_bytes,read.reserved_chunks]}),
        fetch,
    )
}

fn scan(b: u64, n: u64, deadline: Instant) -> CellContentReadSessionV2 {
    CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: b,
            max_chunks: n,
            deadline,
        },
        1,
    )
    .unwrap()
}
fn cycle(
    layout: Layout,
    source: &CellStoreV1,
    parent: Option<&CellModelReleaseRootV1>,
) -> (CellModelReleaseRootV1, Value) {
    let publish = Instant::now();
    let limit = publish + Duration::from_secs(30);
    let s = layout.publish(source, parent);
    let v = s.version();
    let model = owner(v.model().closure());
    let env = owner(v.environment());
    let expected = CellReleaseSnapshotLoaderContextV1 {
        snapshot: s.commitment(),
        composition_profile: s.composition_profile(),
        version: CellVersionLoaderContextV1 {
            commitment: v.commitment(),
            model: &model,
            environment: &env,
        },
    };
    let mappings = v
        .manifests()
        .iter()
        .map(|m| {
            CellBep52StorageBindingV2::from_pinned_store(
                m,
                m.id(),
                m.context(),
                source,
                CellReleaseLimitsV1 {
                    max_payload_bytes: m.size(),
                    max_chunks: m.chunks().len() as u64,
                    deadline: limit,
                },
            )
            .unwrap()
        })
        .collect();
    let plan = CellBep52ReleasePlanV2::new(v.clone(), &expected.version, mappings).unwrap();
    let pin = plan.commitment();
    let n = plan.chunks();
    let b = plan.payload_bytes();
    let origin =
        CellVersionContentV2::capture_cached(v, source, &expected.version, &mut scan(b, n, limit))
            .unwrap();
    let signed = origin.commitment();
    let (roster, statement) = issue(signed);
    let metadata = origin.encode();
    let tensor = s.tensors().encode();
    let maps = plan
        .bindings()
        .iter()
        .map(|m| m.mapping_bytes())
        .collect::<Vec<_>>();
    let parent_wire = parent.map(|r| r.encode());
    let use_hot = layout.split && layout.change == 1;
    let changed = v.model().closure().files()[usize::from(use_hot)].manifest;
    let wanted: Vec<bool> = plan
        .bindings()
        .iter()
        .map(|m| layout.change == 0 || m.manifest_id() == changed)
        .collect();
    assert!(Instant::now() < limit);
    let pubtime = publish.elapsed().as_nanos() as u64;
    let begin = Instant::now();
    let deadline = begin + Duration::from_secs(30);
    let target = db("receiver.sqlite");
    // Owner inputs stay in memory. Rebuild the exact CTS1 without sending TCV1 twice.
    let content = CellVersionContentV2::decode(&metadata).unwrap();
    content.pin_for_owner(&expected.version, signed).unwrap();
    let version = content.version();
    if let Some(data) = &parent_wire {
        version
            .model()
            .verify_parent_roots(&[CellModelReleaseRootV1::decode(data).unwrap()])
            .unwrap();
    } else {
        version.model().verify_parent_roots(&[]).unwrap();
    }
    let snap = CellReleaseSnapshotV1::new(
        version.clone(),
        CellTensorModelManifestV1::decode(&tensor).unwrap(),
        s.composition_file(),
        s.composition_profile(),
    )
    .unwrap();
    snap.verify_for_loader(&expected).unwrap();
    assert_eq!(snap.encode(), s.encode());
    let imported = version
        .manifests()
        .iter()
        .zip(&maps)
        .zip(plan.bindings())
        .map(|((m, wire), original)| {
            CellBep52StorageBindingV2::from_pinned_mapping(
                m,
                m.id(),
                m.context(),
                original.mapping_id(),
                wire,
            )
            .unwrap()
        })
        .collect();
    let incoming =
        CellBep52ReleasePlanV2::new(version.clone(), &expected.version, imported).unwrap();
    assert_eq!(incoming, plan);
    let ready = begin.elapsed().as_nanos() as u64;
    let limits = CellBep52ReleaseLimitsV2 {
        deadline,
        request_timeout: Duration::from_secs(5),
        max_connections: 4,
        max_received_bytes: 18 << 20,
        max_sent_bytes: 18 << 20,
        max_messages: 2200,
        max_readback_bytes: b,
        max_readback_chunks: n,
        max_readback_attempts: 1,
    };
    let (receipt, fetch) = transfer(&incoming, pin, &expected.version, &target, &wanted, limits);
    let completed = begin.elapsed().as_nanos() as u64;
    drop(target);
    let target = CellStoreV1::open_read_only(Path::new("receiver.sqlite")).unwrap();
    let pins = CellPqKeyPinsV2::decode(&roster).unwrap();
    let auth = CellPqContentAuthorizationV4::decode(&statement).unwrap();
    let cp = CellPqContentExpectationV4 {
        authority: CellPqReleaseExpectationV2 {
            network: NETWORK,
            parameters: PARAMS,
            key: pins.pins().next().unwrap(),
            sequence: 1,
            now: 120,
        },
        loader: CellVersionLoaderContextV1 {
            commitment: expected.version.commitment,
            model: &model,
            environment: &env,
        },
        content: signed,
    };
    let mut allowance = scan(b, n, deadline);
    let proof = auth
        .verify_cached_at_with_pins(&content, &target, &cp, &mut allowance, &pins)
        .unwrap();
    assert_eq!(proof.content_at(&cp).unwrap().version(), snap.version());
    let u = allowance.usage();
    assert_eq!(
        (
            u.attempted_scans,
            u.reserved_payload_bytes,
            u.reserved_chunks
        ),
        (1, b, n)
    );
    let authorized = begin.elapsed().as_nanos() as u64;
    let sum = layout.inspect(&snap, &target, &expected, &incoming, deadline);
    let end = begin.elapsed().as_nanos() as u64;
    assert!(Instant::now() < deadline);
    let cas = target.cache_usage().unwrap();
    let out = json!({"change":layout.change,"root":hex::encode(v.model().id()),"logical":sum,"tally":receipt,
 "sizes":[b,n,v.encode().len(),metadata.len(),tensor.len(),s.encode().len(),maps.iter().map(Vec::len).sum::<usize>(),roster.len(),statement.len(),parent_wire.map_or(0,|w|w.len())],
 "cache":[cas.logical_bytes,cas.chunk_rows,cas.manifest_rows],"ns":[pubtime,ready,fetch,completed,authorized,end]});
    (v.model().clone(), out)
}
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    assert_eq!(args.len(), 3);
    let piece = args[0].parse::<u32>().unwrap();
    let split = args[1].parse::<bool>().unwrap();
    let reverse = args[2].parse::<bool>().unwrap();
    assert!([16384, 65536, 524288, 1048576, 4194304].contains(&piece));
    assert_eq!(
        (
            MAX_CELL_BEP52_RELEASE_PAYLOAD_V2,
            MAX_CELL_BEP52_RELEASE_CHUNKS_V2
        ),
        (16 << 30, 4096)
    );
    assert!(fs::read_dir(".").unwrap().next().is_none());
    let source = db("source.sqlite");
    let profile = Layout {
        piece,
        split,
        change: 0,
    };
    let (root, cold) = cycle(profile, &source, None);
    let mut rows = vec![cold];
    for change in if reverse { [2, 1] } else { [1, 2] } {
        rows.push(cycle(Layout { change, ..profile }, &source, Some(&root)).1);
    }
    drop(source);
    println!(
        "{}",
        json!({"piece":piece,"split":split,"reverse":reverse,"reads":rows,
 "files":fs::read_dir(".").unwrap().map(|f|f.unwrap().metadata().unwrap().len()).sum::<u64>()})
    );
}
