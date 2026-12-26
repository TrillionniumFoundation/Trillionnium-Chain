//! Real ordinary CLI, explicit owner files and native BEP52 loopback bytes.
//! These tests establish content acquisition only, never model/use authority.
#![cfg(unix)]

use serde_json::{json, Value};
use std::{
    fs,
    net::{SocketAddr, TcpListener},
    path::{Path, PathBuf},
    process::{Child, Command, Output, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_data_availability::cell::{
    digest_hex, CellBep52PeerLimitsV1, CellBep52PeerSessionV1, CellBep52ReleasePlanV2,
    CellBep52StorageBindingV2, CellBep52StorageSeedV2, CellCacheConfigV4, CellClosureFileV1,
    CellContextV1, CellFileRoleV1, CellLoaderContextV1, CellManifestV1, CellModelReleaseRootV1,
    CellReleaseClosureV1, CellReleaseLimitsV1, CellStoreV1, CellVersionLoaderContextV1,
    CellVersionManifestV1, CELL_BEP52_RELEASE_PROFILE_V2, MAX_CELL_VERSION_BYTES_V1,
};

fn cache_config() -> CellCacheConfigV4 {
    CellCacheConfigV4 {
        max_database_bytes: 64 << 20,
        max_logical_bytes: 32 << 20,
        max_chunk_rows: 128,
        max_manifest_rows: 64,
    }
}

fn owner(closure: &CellReleaseClosureV1, roles: Vec<CellFileRoleV1>) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: closure.id(),
        context: closure.release().context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: roles,
        max_payload_bytes: 1 << 20,
        max_chunks: 64,
    }
}

fn owner_json(owner: &CellLoaderContextV1, roles: &[&str]) -> Value {
    let context = &owner.context;
    json!({
        "closure_id": digest_hex(owner.closure_id),
        "selected_generation": owner.selected_generation,
        "loader_profile": digest_hex(owner.loader_profile),
        "required_roles": roles,
        "max_payload_bytes": owner.max_payload_bytes,
        "max_chunks": owner.max_chunks,
        "context": {
            "family": context.family,
            "base": digest_hex(context.base),
            "parent": digest_hex(context.parent),
            "tokenizer": digest_hex(context.tokenizer),
            "layout": digest_hex(context.layout),
            "runtime": digest_hex(context.runtime),
        },
    })
}

struct Fixture {
    directory: tempfile::TempDir,
    plan: CellBep52ReleasePlanV2,
    model: CellLoaderContextV1,
    environment: CellLoaderContextV1,
}

impl Fixture {
    fn new() -> Self {
        let directory = tempfile::tempdir().unwrap();
        let store =
            CellStoreV1::open(&directory.path().join("origin.sqlite"), cache_config()).unwrap();
        let mut manifests = Vec::new();
        let mut file = |context: CellContextV1,
                        bytes: &[u8],
                        path: &str,
                        role: CellFileRoleV1,
                        dependencies: Vec<u16>| {
            let source = directory.path().join(path);
            fs::write(&source, bytes).unwrap();
            let manifest = store.pack_file(&source, context, 32768).unwrap();
            let entry = CellClosureFileV1 {
                path: path.into(),
                role,
                manifest: manifest.id(),
                payload_sha256: manifest.payload_sha256(),
                payload_bytes: manifest.size(),
                dependencies,
            };
            manifests.push(manifest);
            entry
        };
        let mut context = CellContextV1 {
            family: "bep52-release-cli-test".into(),
            base: [11; 32],
            parent: [12; 32],
            tokenizer: [13; 32],
            layout: [14; 32],
            runtime: [15; 32],
        };
        let runtime = file(
            context.clone(),
            b"explicit runtime data only",
            "runtime.bin",
            CellFileRoleV1::Configuration,
            vec![],
        );
        let environment =
            CellReleaseClosureV1::new(context.clone(), 1, [16; 32], vec![0], vec![runtime])
                .unwrap();
        context.runtime = environment.id();
        let payload: Vec<u8> = (0..98_317)
            .map(|i| ((i * 13 + i / 257) % 251) as u8)
            .collect();
        let base = file(
            context.clone(),
            &payload,
            "base.bin",
            CellFileRoleV1::Base,
            vec![1],
        );
        let tokenizer = file(
            context.clone(),
            br#"{"vocabulary":["yes","no"]}"#,
            "tokenizer.json",
            CellFileRoleV1::Tokenizer,
            vec![],
        );
        let closure =
            CellReleaseClosureV1::new(context, 2, [17; 32], vec![0], vec![base, tokenizer])
                .unwrap();
        let root = CellModelReleaseRootV1::new(closure, vec![]).unwrap();
        manifests.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(root, environment, manifests).unwrap();
        let model = owner(
            version.model().closure(),
            vec![CellFileRoleV1::Base, CellFileRoleV1::Tokenizer],
        );
        let environment = owner(version.environment(), vec![CellFileRoleV1::Configuration]);
        let expected = CellVersionLoaderContextV1 {
            commitment: version.commitment(),
            model: &model,
            environment: &environment,
        };
        let deadline = Instant::now() + Duration::from_secs(10);
        let bindings = version
            .manifests()
            .iter()
            .map(|manifest| {
                CellBep52StorageBindingV2::from_pinned_store(
                    manifest,
                    manifest.id(),
                    manifest.context(),
                    &store,
                    CellReleaseLimitsV1 {
                        max_payload_bytes: manifest.size(),
                        max_chunks: manifest.chunks().len() as u64,
                        deadline,
                    },
                )
                .unwrap()
            })
            .collect();
        let plan = CellBep52ReleasePlanV2::new(version, &expected, bindings).unwrap();
        fs::write(directory.path().join("owner.tcv1"), plan.version().encode()).unwrap();
        for (index, binding) in plan.bindings().iter().enumerate() {
            fs::write(
                directory.path().join(format!("member-{index}.cbm2")),
                binding.mapping_bytes(),
            )
            .unwrap();
        }
        Self {
            directory,
            plan,
            model,
            environment,
        }
    }

    fn path(&self, name: &str) -> PathBuf {
        self.directory.path().join(name)
    }

    fn owner_document(&self, peers: &[Vec<SocketAddr>]) -> Value {
        assert_eq!(peers.len(), self.plan.bindings().len());
        json!({
            "schema": "trnm.cell.bep52.release-cli-input.v1",
            "model": owner_json(&self.model, &["base", "tokenizer"]),
            "environment": owner_json(&self.environment, &["configuration"]),
            "members": self.plan.bindings().iter().enumerate().map(|(index, binding)| {
                json!({
                    "manifest": digest_hex(binding.manifest_id()),
                    "mapping": digest_hex(binding.mapping_id()),
                    "mapping_file": self.path(&format!("member-{index}.cbm2")),
                    "peers": peers[index].iter().map(ToString::to_string).collect::<Vec<_>>(),
                })
            }).collect::<Vec<_>>(),
        })
    }

    fn write_owner(&self, value: &Value) {
        fs::write(self.path("owner.json"), serde_json::to_vec(value).unwrap()).unwrap();
    }

    fn args(&self, cache: &str, output: &str) -> Vec<String> {
        let mut args = vec!["fetch-bep52-release".to_owned()];
        for (key, value) in [
            (
                "--experimental-profile",
                CELL_BEP52_RELEASE_PROFILE_V2.to_owned(),
            ),
            ("--store", self.path(cache).display().to_string()),
            (
                "--version-file",
                self.path("owner.tcv1").display().to_string(),
            ),
            ("--version", hex::encode(self.plan.version().commitment())),
            ("--plan", hex::encode(self.plan.commitment())),
            (
                "--owner-file",
                self.path("owner.json").display().to_string(),
            ),
            ("--operation", digest_hex([42; 32])),
            ("--peer-id", hex::encode([43; 20])),
            ("--output", self.path(output).display().to_string()),
            ("--cache-max-bytes", (32_u64 << 20).to_string()),
            ("--cache-max-chunks", "128".into()),
            ("--cache-max-manifests", "64".into()),
            ("--cache-max-db-bytes", (64_u64 << 20).to_string()),
            ("--overall-ms", "10000".into()),
            ("--request-ms", "1000".into()),
            ("--max-connections", "16".into()),
            ("--max-received-bytes", (1_u64 << 20).to_string()),
            ("--max-sent-bytes", (1_u64 << 20).to_string()),
            ("--max-messages", "4000".into()),
            (
                "--max-readback-bytes",
                self.plan.payload_bytes().to_string(),
            ),
            ("--max-readback-chunks", self.plan.chunks().to_string()),
        ] {
            args.extend([key.to_owned(), value]);
        }
        args
    }

    fn peers(&self) -> Vec<Peer> {
        self.plan
            .bindings()
            .iter()
            .map(|binding| Peer::new(&self.path("origin.sqlite"), Some(binding)))
            .collect()
    }

    fn empty_peers(&self) -> Vec<Vec<SocketAddr>> {
        vec![vec![]; self.plan.bindings().len()]
    }

    fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            commitment: self.plan.version().commitment(),
            model: &self.model,
            environment: &self.environment,
        }
    }
}

struct ChildOwner(Option<Child>);
impl Drop for ChildOwner {
    fn drop(&mut self) {
        if let Some(child) = &mut self.0 {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn cli(args: &[String]) -> Output {
    let child = Command::new(env!("CARGO_BIN_EXE_trnm-cell"))
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut owner = ChildOwner(Some(child));
    let deadline = Instant::now() + Duration::from_secs(20);
    loop {
        if owner.0.as_mut().unwrap().try_wait().unwrap().is_some() {
            return owner.0.take().unwrap().wait_with_output().unwrap();
        }
        assert!(
            Instant::now() < deadline,
            "BEP52 CLI child did not terminate"
        );
        thread::sleep(Duration::from_millis(5));
    }
}

fn replace(args: &mut [String], key: &str, value: String) {
    let index = args.iter().position(|arg| arg == key).unwrap();
    args[index + 1] = value;
}

fn report(output: &Output) -> Value {
    serde_json::from_slice(&output.stdout).unwrap_or_else(|error| {
        panic!(
            "{error}; stderr={}",
            String::from_utf8_lossy(&output.stderr)
        )
    })
}

#[derive(Default)]
struct PeerReport {
    accepted: usize,
    errors: Vec<String>,
}

struct Peer {
    address: SocketAddr,
    stop: Arc<AtomicBool>,
    handle: Option<thread::JoinHandle<PeerReport>>,
}

impl Peer {
    fn new(source: &Path, binding: Option<&CellBep52StorageBindingV2>) -> Self {
        Self::with_callback(source, binding, None)
    }

    fn with_callback(
        source: &Path,
        binding: Option<&CellBep52StorageBindingV2>,
        mut before_serve: Option<Box<dyn FnOnce() + Send>>,
    ) -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        let address = listener.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let stopping = stop.clone();
        let source = source.to_owned();
        let binding = binding.cloned();
        let (ready, admitted) = mpsc::sync_channel(1);
        let handle = thread::spawn(move || {
            let deadline = Instant::now() + Duration::from_secs(30);
            let store = CellStoreV1::open_read_only(&source).unwrap();
            let seed = binding.as_ref().map(|binding| {
                CellBep52StorageSeedV2::prepare(
                    &store,
                    binding,
                    CellReleaseLimitsV1 {
                        max_payload_bytes: binding.manifest().size(),
                        max_chunks: binding.manifest().chunks().len() as u64,
                        deadline,
                    },
                )
                .unwrap()
            });
            let mut session = CellBep52PeerSessionV1::new(
                [55; 32],
                CellBep52PeerLimitsV1 {
                    deadline,
                    request_timeout: Duration::from_secs(1),
                    max_connections: 8,
                    max_received_bytes: 1 << 20,
                    max_sent_bytes: 1 << 20,
                    max_messages: 4000,
                },
            )
            .unwrap();
            let mut observed = PeerReport::default();
            ready.send(()).unwrap();
            while !stopping.load(Ordering::Acquire) && Instant::now() < deadline {
                match listener.accept() {
                    Ok((stream, _)) => {
                        observed.accepted += 1;
                        if let Some(callback) = before_serve.take() {
                            callback();
                        }
                        if let Some(seed) = &seed {
                            if let Err(error) =
                                seed.serve_connection(stream, [56; 20], &mut session)
                            {
                                observed.errors.push(error.to_string());
                            }
                        }
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(1));
                    }
                    Err(error) => panic!("{error}"),
                }
            }
            observed
        });
        admitted.recv_timeout(Duration::from_secs(10)).unwrap();
        Self {
            address,
            stop,
            handle: Some(handle),
        }
    }

    fn finish(mut self) -> PeerReport {
        self.stop.store(true, Ordering::Release);
        self.handle.take().unwrap().join().unwrap()
    }
}

impl Drop for Peer {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(handle) = self.handle.take() {
            let _ = handle.join();
        }
    }
}

#[test]
fn cli_bep52_fetches_complete_version_then_cache_only_still_reads_all_content() {
    let fixture = Fixture::new();
    let peers = fixture.peers();
    let endpoints: Vec<_> = peers.iter().map(|peer| vec![peer.address]).collect();
    fixture.write_owner(&fixture.owner_document(&endpoints));
    let output = cli(&fixture.args("received.sqlite", "complete.tcv1"));
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let observed = report(&output);
    assert_eq!(observed["success"], true);
    assert_eq!(observed["content_verified"], true);
    assert_eq!(observed["marker_linked"], true);
    assert_eq!(observed["usage"]["connection_attempts"], 3);
    assert_eq!(observed["usage"]["completed_fetches"], 3);
    assert!(observed["usage"]["received_bytes"].as_u64().unwrap() > fixture.plan.payload_bytes());
    assert_eq!(observed["readback"]["attempts"], 1);
    assert_eq!(observed["readback"]["completed"], 1);
    assert_eq!(
        observed["readback"]["reserved_bytes"],
        fixture.plan.payload_bytes()
    );
    assert_eq!(
        observed["readback"]["reserved_chunks"],
        fixture.plan.chunks()
    );
    assert_eq!(observed["members"].as_array().unwrap().len(), 3);
    assert_eq!(observed["reservation_scope"], "single-invocation");
    for authority in [
        "selection_authority",
        "typed_load_authority",
        "use_authority",
        "funding_authority",
        "production_activation",
    ] {
        assert_eq!(observed[authority], false, "{authority}");
    }
    assert_eq!(
        fs::read(fixture.path("complete.tcv1")).unwrap(),
        fixture.plan.version().encode()
    );
    let store = CellStoreV1::open_read_only(&fixture.path("received.sqlite")).unwrap();
    let readback = fixture
        .plan
        .version()
        .verify_cached(
            &store,
            &fixture.expected(),
            CellReleaseLimitsV1 {
                max_payload_bytes: fixture.plan.payload_bytes(),
                max_chunks: fixture.plan.chunks(),
                deadline: Instant::now() + Duration::from_secs(10),
            },
        )
        .unwrap();
    assert_eq!(readback.commitment, fixture.plan.version().commitment());
    drop(store);
    for peer in peers {
        let served = peer.finish();
        assert_eq!(served.accepted, 1);
        assert!(served.errors.is_empty(), "{:?}", served.errors);
    }
    // A new invocation reuses bytes, not an old reservation or observation.
    fixture.write_owner(&fixture.owner_document(&fixture.empty_peers()));
    let cached = cli(&fixture.args("received.sqlite", "cached.tcv1"));
    assert!(
        cached.status.success(),
        "{}",
        String::from_utf8_lossy(&cached.stderr)
    );
    let observed = report(&cached);
    assert_eq!(observed["usage"]["connection_attempts"], 0);
    assert_eq!(observed["usage"]["received_bytes"], 0);
    assert_eq!(observed["readback"]["completed"], 1);
    assert_eq!(
        observed["readback"]["reserved_bytes"],
        fixture.plan.payload_bytes()
    );
    assert!(observed["members"]
        .as_array()
        .unwrap()
        .iter()
        .all(|member| member["downloaded_bytes"] == 0));
    assert_eq!(
        fs::read(fixture.path("cached.tcv1")).unwrap(),
        fixture.plan.version().encode()
    );
}

#[test]
fn cli_bep52_rejects_all_owner_inputs_before_cache_open_or_dial() {
    let fixture = Fixture::new();
    let peers = fixture.peers();
    let endpoints: Vec<_> = peers.iter().map(|peer| vec![peer.address]).collect();
    let baseline = fixture.owner_document(&endpoints);
    for case in 0..14 {
        let cache = format!("reject-{case}.sqlite");
        let marker = format!("reject-{case}.tcv1");
        let mut args = fixture.args(&cache, &marker);
        let mut input = baseline.clone();
        match case {
            0 => replace(&mut args, "--version", hex::encode([9; 64])),
            1 => replace(&mut args, "--plan", hex::encode([9; 64])),
            2 => input["model"]["context"]["runtime"] = json!(digest_hex([9; 32])),
            3 => input["environment"]["loader_profile"] = json!(digest_hex([9; 32])),
            4 => input["members"][0]["mapping"] = json!(digest_hex([9; 32])),
            5 => {
                input["members"].as_array_mut().unwrap().pop();
            }
            6 => {
                input["members"][1] = input["members"][0].clone();
            }
            7 => {
                input["members"].as_array_mut().unwrap().swap(0, 1);
            }
            8 => input["members"][2]["manifest"] = json!(digest_hex([9; 32])),
            9 => {
                input["members"][2]["peers"] =
                    json!([endpoints[2][0].to_string(), endpoints[2][0].to_string()])
            }
            10 => input["model"]["required_roles"] = json!(["base", "base"]),
            11 => input["unknown_authority"] = json!(true),
            12 => replace(&mut args, "--max-readback-bytes", "0".into()),
            13 => replace(&mut args, "--experimental-profile", "cell-pq-v2".into()),
            _ => unreachable!(),
        }
        fixture.write_owner(&input);
        let output = cli(&args);
        assert!(!output.status.success(), "case {case}");
        assert!(output.stdout.is_empty(), "case {case}: {:?}", output.stdout);
        assert!(!fixture.path(&cache).exists(), "case {case} created cache");
        assert!(
            !fixture.path(&marker).exists(),
            "case {case} published marker"
        );
    }
    for peer in peers {
        assert_eq!(peer.finish().accepted, 0);
    }
}

#[test]
fn cli_bep52_one_connection_budget_covers_all_members_and_reports_failure() {
    let fixture = Fixture::new();
    let peers = fixture.peers();
    let endpoints: Vec<_> = peers.iter().map(|peer| vec![peer.address]).collect();
    fixture.write_owner(&fixture.owner_document(&endpoints));
    let mut args = fixture.args("bounded.sqlite", "bounded.tcv1");
    replace(&mut args, "--max-connections", "1".into());
    let output = cli(&args);
    assert!(!output.status.success());
    let observed = report(&output);
    assert_eq!(observed["success"], false);
    assert_eq!(observed["stage"], "fetch-member");
    assert_eq!(observed["failed_member"], 1);
    assert_eq!(observed["usage"]["connection_attempts"], 1);
    assert_eq!(observed["usage"]["completed_fetches"], 1);
    assert_eq!(observed["members"].as_array().unwrap().len(), 1);
    assert!(observed["usage"]["received_bytes"].as_u64().unwrap() > 0);
    assert_eq!(observed["readback"]["attempts"], 0);
    assert_eq!(observed["content_verified"], false);
    assert_eq!(observed["marker_linked"], false);
    assert!(!fixture.path("bounded.tcv1").exists());
    assert_eq!(
        peers
            .into_iter()
            .map(|peer| peer.finish().accepted)
            .sum::<usize>(),
        1
    );
}

#[test]
fn cli_bep52_refused_endpoint_and_retry_share_the_release_reservation() {
    let fixture = Fixture::new();
    let peers = fixture.peers();
    let refusing = Peer::new(&fixture.path("origin.sqlite"), None);
    let endpoints: Vec<_> = peers
        .iter()
        .map(|peer| vec![refusing.address, peer.address])
        .collect();
    fixture.write_owner(&fixture.owner_document(&endpoints));
    let mut args = fixture.args("retried.sqlite", "retried.tcv1");
    replace(&mut args, "--max-connections", "4".into());
    let output = cli(&args);
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let observed = report(&output);
    assert_eq!(observed["usage"]["connection_attempts"], 4);
    assert_eq!(observed["usage"]["refused_connections"], 1);
    assert_eq!(observed["usage"]["completed_fetches"], 3);
    assert_eq!(observed["refusals"].as_array().unwrap().len(), 1);
    assert_eq!(
        observed["refusals"][0]["peer"],
        refusing.address.to_string()
    );
    assert!(!observed["refusals"][0]["error"]
        .as_str()
        .unwrap()
        .is_empty());
    assert_eq!(observed["readback"]["attempts"], 1);
    assert_eq!(observed["readback"]["completed"], 1);
    assert_eq!(refusing.finish().accepted, 1);
    assert_eq!(
        peers
            .into_iter()
            .map(|peer| peer.finish().accepted)
            .sum::<usize>(),
        3
    );
    assert_eq!(
        fs::read(fixture.path("retried.tcv1")).unwrap(),
        fixture.plan.version().encode()
    );
}

#[test]
fn cli_bep52_metadata_only_cache_cannot_produce_a_completion_marker() {
    let fixture = Fixture::new();
    let store = CellStoreV1::open(&fixture.path("metadata.sqlite"), cache_config()).unwrap();
    for manifest in fixture.plan.version().manifests() {
        store
            .put_manifest(manifest.id(), &manifest.encode())
            .unwrap();
    }
    drop(store);
    fixture.write_owner(&fixture.owner_document(&fixture.empty_peers()));
    let output = cli(&fixture.args("metadata.sqlite", "metadata.tcv1"));
    assert!(!output.status.success());
    let observed = report(&output);
    assert_eq!(observed["content_verified"], false);
    assert_eq!(observed["marker_linked"], false);
    assert_eq!(observed["usage"]["connection_attempts"], 0);
    assert_eq!(observed["usage"]["completed_fetches"], 0);
    assert_eq!(observed["readback"]["completed"], 0);
    assert!(!fixture.path("metadata.tcv1").exists());
}

#[test]
fn cli_bep52_publication_race_preserves_owner_file_and_completed_readback() {
    let fixture = Fixture::new();
    let peers: Vec<_> = fixture
        .plan
        .bindings()
        .iter()
        .enumerate()
        .map(|(index, binding)| {
            if index == 0 {
                let marker = fixture.path("raced.tcv1");
                Peer::with_callback(
                    &fixture.path("origin.sqlite"),
                    Some(binding),
                    Some(Box::new(move || {
                        // First TCP accept proves CLI preflight has completed. Create
                        // the competing file before serving bytes, without sleeps.
                        fs::write(marker, b"later owner publication").unwrap();
                    })),
                )
            } else {
                Peer::new(&fixture.path("origin.sqlite"), Some(binding))
            }
        })
        .collect();
    let endpoints: Vec<_> = peers.iter().map(|peer| vec![peer.address]).collect();
    fixture.write_owner(&fixture.owner_document(&endpoints));
    let output = cli(&fixture.args("raced.sqlite", "raced.tcv1"));
    assert!(!output.status.success());
    let observed = report(&output);
    assert_eq!(observed["success"], false);
    assert_eq!(observed["stage"], "marker-publication");
    assert_eq!(observed["content_verified"], true);
    assert_eq!(observed["readback"]["completed"], 1);
    assert_eq!(observed["marker_linked"], false);
    assert_eq!(observed["usage"]["completed_fetches"], 3);
    assert_eq!(
        fs::read(fixture.path("raced.tcv1")).unwrap(),
        b"later owner publication"
    );
    assert!(fs::read_dir(fixture.directory.path())
        .unwrap()
        .all(|entry| {
            !entry
                .unwrap()
                .file_name()
                .to_string_lossy()
                .starts_with(".trnm-bep52-release-")
        }));
    assert_eq!(
        peers
            .into_iter()
            .map(|peer| peer.finish().accepted)
            .sum::<usize>(),
        3
    );
}

#[test]
fn cli_bep52_bounds_descriptor_io_deadline_and_refuses_existing_marker() {
    use std::{
        ffi::CString,
        os::unix::{ffi::OsStrExt, fs::symlink},
    };
    let fixture = Fixture::new();
    let baseline = fixture.owner_document(&fixture.empty_peers());
    fixture.write_owner(&baseline);
    fs::create_dir(fixture.path("sub")).unwrap();
    symlink(fixture.path("owner.json"), fixture.path("owner-link.json")).unwrap();
    fs::File::create(fixture.path("large.tcv1"))
        .unwrap()
        .set_len(MAX_CELL_VERSION_BYTES_V1 as u64 + 1)
        .unwrap();
    fs::File::create(fixture.path("large-owner.json"))
        .unwrap()
        .set_len(1024 * 1024 + 1)
        .unwrap();
    let fifo = fixture.path("mapping.fifo");
    let fifo_name = CString::new(fifo.as_os_str().as_bytes()).unwrap();
    // The fixture creates a local FIFO to ensure an input cannot block open.
    assert_eq!(unsafe { libc::mkfifo(fifo_name.as_ptr(), 0o600) }, 0);
    fs::write(fixture.path("existing.tcv1"), b"existing owner bytes").unwrap();
    for case in 0..13 {
        let cache = format!("file-reject-{case}.sqlite");
        let marker = if case == 5 {
            "existing.tcv1".to_owned()
        } else {
            format!("file-reject-{case}.tcv1")
        };
        let mut args = fixture.args(&cache, &marker);
        let mut input = baseline.clone();
        match case {
            0 => replace(
                &mut args,
                "--owner-file",
                fixture.path("owner-link.json").display().to_string(),
            ),
            1 => replace(
                &mut args,
                "--version-file",
                fixture.path("large.tcv1").display().to_string(),
            ),
            2 => replace(
                &mut args,
                "--owner-file",
                fixture.path("large-owner.json").display().to_string(),
            ),
            3 => input["members"][0]["mapping_file"] = json!(fifo),
            4 => replace(&mut args, "--overall-ms", "0".into()),
            5 => {}
            6 => replace(
                &mut args,
                "--output",
                fixture.path(&cache).display().to_string(),
            ),
            7 => replace(
                &mut args,
                "--output",
                fixture
                    .path("sub")
                    .join("..")
                    .join(&cache)
                    .display()
                    .to_string(),
            ),
            8..=10 => replace(
                &mut args,
                "--output",
                fixture
                    .path(&format!(
                        "{cache}{}",
                        ["-wal", "-shm", "-journal"][case - 8]
                    ))
                    .display()
                    .to_string(),
            ),
            11 => replace(
                &mut args,
                "--store",
                fixture.path("sub").display().to_string(),
            ),
            12 => replace(
                &mut args,
                "--output",
                fixture.path("missing/output.tcv1").display().to_string(),
            ),
            _ => unreachable!(),
        }
        fixture.write_owner(&input);
        let output = cli(&args);
        assert!(!output.status.success(), "case {case}");
        assert!(output.stdout.is_empty(), "case {case}");
        assert!(!fixture.path(&cache).exists(), "case {case}");
        if (6..=10).contains(&case) {
            assert!(String::from_utf8_lossy(&output.stderr).contains("cache/output path alias"));
        }
        for suffix in ["-wal", "-shm", "-journal"] {
            assert!(
                !fixture.path(&format!("{cache}{suffix}")).exists(),
                "case {case}"
            );
        }
        if case != 5 {
            assert!(!fixture.path(&marker).exists(), "case {case}");
        }
    }
    assert_eq!(
        fs::read(fixture.path("existing.tcv1")).unwrap(),
        b"existing owner bytes"
    );
}

fn parallel_args(fixture: &Fixture, cache: &str, output: &str) -> Vec<String> {
    let mut args = fixture.args(cache, output);
    args.extend([
        "--member-profile".to_owned(),
        trnm_data_availability::cell::CELL_BEP52_RELEASE_PARALLEL_PROFILE_V1.to_owned(),
        "--max-peers".to_owned(),
        "2".to_owned(),
        "--request-window".to_owned(),
        "4".to_owned(),
    ]);
    args
}

#[test]
fn cli_parallel_complete_release_shares_ledger_and_rechecks_warm_bytes() {
    let f = Fixture::new();
    let first = f.peers();
    let second = f.peers();
    let endpoints: Vec<_> = first
        .iter()
        .zip(&second)
        .map(|(a, b)| vec![a.address, b.address])
        .collect();
    f.write_owner(&f.owner_document(&endpoints));
    let args = parallel_args(&f, "multi.sqlite", "cold.tcv1");
    let output = cli(&args);
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let r = report(&output);
    assert_eq!(r["schema"], "trnm.cell.bep52.release-fetch-parallel.v1");
    assert_eq!(r["usage"]["connection_attempts"], 6);
    assert_eq!(r["usage"]["completed_fetches"], 3);
    assert_eq!(r["readback"]["completed"], 1);
    assert_eq!(r["readback"]["reserved_bytes"], f.plan.payload_bytes());
    assert_eq!(r["readback"]["reserved_chunks"], f.plan.chunks());
    assert_eq!(r["max_peers"], 2);
    assert_eq!(r["request_window"], 4);
    assert_eq!(r["use_authority"], false);
    assert_eq!(r["selection_authority"], false);
    for member in r["members"].as_array().unwrap() {
        let stats = &member["parallel"];
        assert!((1..=2).contains(&stats["supplying_endpoints"].as_u64().unwrap()));
        assert!((1..=2).contains(&stats["peak_active_peers"].as_u64().unwrap()));
        assert!(stats["peak_staged_payload_bytes"].as_u64().unwrap() <= 2 * 4 * 1024 * 1024);
    }
    assert_eq!(
        fs::read(f.path("cold.tcv1")).unwrap(),
        f.plan.version().encode()
    );
    drop((first, second));
    f.write_owner(&f.owner_document(&f.empty_peers()));
    let cached = cli(&parallel_args(&f, "multi.sqlite", "warm.tcv1"));
    assert!(
        cached.status.success(),
        "{}",
        String::from_utf8_lossy(&cached.stderr)
    );
    let r = report(&cached);
    assert_eq!(r["usage"]["connection_attempts"], 0);
    assert_eq!(r["usage"]["received_bytes"], 0);
    assert_eq!(r["readback"]["completed"], 1);
    assert_eq!(r["readback"]["reserved_bytes"], f.plan.payload_bytes());
    assert_eq!(
        fs::read(f.path("warm.tcv1")).unwrap(),
        f.plan.version().encode()
    );
}

#[test]
fn cli_parallel_refuses_bad_schedule_and_late_oversubscription_before_io() {
    let f = Fixture::new();
    let peers = f.peers();
    let extra = f.peers();
    let mut endpoints: Vec<_> = peers.iter().map(|p| vec![p.address]).collect();
    endpoints[2].push(extra[2].address);
    f.write_owner(&f.owner_document(&endpoints));
    for (key, value) in [
        ("--member-profile", "other"),
        ("--max-peers", "0"),
        ("--max-peers", "9"),
        ("--max-peers", "1"),
        ("--request-window", "0"),
        ("--request-window", "65"),
    ] {
        let mut args = parallel_args(&f, "no.sqlite", "no.tcv1");
        replace(&mut args, key, value.into());
        assert!(!cli(&args).status.success(), "{key} {value}");
    }
    for key in ["--member-profile", "--max-peers", "--request-window"] {
        let mut args = parallel_args(&f, "no.sqlite", "no.tcv1");
        let i = args.iter().position(|v| v == key).unwrap();
        args.drain(i..i + 2);
        assert!(!cli(&args).status.success(), "{key}");
    }
    assert!(!f.path("no.sqlite").exists());
    assert!(!f.path("no.tcv1").exists());
    for peer in peers.into_iter().chain(extra) {
        assert_eq!(peer.finish().accepted, 0);
    }
}

#[test]
fn cli_parallel_does_not_replenish_connections_or_publish_partial_release() {
    let f = Fixture::new();
    let peers = f.peers();
    let endpoints: Vec<_> = peers.iter().map(|p| vec![p.address]).collect();
    f.write_owner(&f.owner_document(&endpoints));
    let mut args = parallel_args(&f, "short.sqlite", "partial.tcv1");
    replace(&mut args, "--max-connections", "1".into());
    let output = cli(&args);
    assert!(!output.status.success());
    let r = report(&output);
    assert_eq!(r["failed_member"], 1);
    assert_eq!(r["usage"]["connection_attempts"], 1);
    assert_eq!(r["readback"]["completed"], 0);
    assert_eq!(r["marker_linked"], false);
    assert!(!f.path("partial.tcv1").exists());
}

#[test]
fn cli_parallel_retries_an_unavailable_source_under_one_deadline() {
    let f = Fixture::new();
    let good = f.peers();
    let rejects = Peer::new(&f.path("origin.sqlite"), None);
    let mut endpoints: Vec<_> = good.iter().map(|p| vec![p.address]).collect();
    endpoints[0].insert(0, rejects.address);
    f.write_owner(&f.owner_document(&endpoints));
    let r = cli(&parallel_args(&f, "retry.sqlite", "retry.tcv1"));
    assert!(r.status.success(), "{}", String::from_utf8_lossy(&r.stderr));
    let r = report(&r);
    assert_eq!(r["usage"]["connection_attempts"], 4);
    assert_eq!(r["readback"]["completed"], 1);
    assert_eq!(r["marker_linked"], true);
    assert_eq!(
        fs::read(f.path("retry.tcv1")).unwrap(),
        f.plan.version().encode()
    );
}
