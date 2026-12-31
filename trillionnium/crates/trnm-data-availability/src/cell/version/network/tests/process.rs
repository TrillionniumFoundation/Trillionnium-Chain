//! Process-boundary controls for the existing complete-version resolver.
//! The fixture is opaque test data, not an executable or trained model. A TCP
//! endpoint and child PID do not authenticate an operator or failure domain.

use super::*;
use crate::cell::{CellModelReleaseRootV1, CellReleaseClosureV1};
use serde_json::{json, Value};
use std::{
    fs,
    os::unix::fs::MetadataExt,
    process::{Child, Command, Stdio},
};

const CHILD_TEST: &str = "cell::version::network::tests::process::provider_process_entry";

struct ProviderProcess {
    child: Option<Child>,
    address: SocketAddr,
    pid: u32,
    source_identity: (u64, u64),
    stdout: PathBuf,
    stderr: PathBuf,
    report: PathBuf,
}

impl ProviderProcess {
    fn start(source: &Path) -> Self {
        let source = source.canonicalize().unwrap();
        let ready = source.with_extension("ready.json");
        let report = source.with_extension("served.json");
        let stdout = source.with_extension("child.stdout");
        let stderr = source.with_extension("child.stderr");
        assert!(!ready.exists() && !report.exists());
        let metadata = fs::metadata(&source).unwrap();
        let child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                CHILD_TEST,
                "--ignored",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("TRNM_TCV_PROVIDER_STORE", &source)
            .env("TRNM_TCV_PROVIDER_READY", &ready)
            .env("TRNM_TCV_PROVIDER_REPORT", &report)
            .stdin(Stdio::piped())
            .stdout(fs::File::create(&stdout).unwrap())
            .stderr(fs::File::create(&stderr).unwrap())
            .spawn()
            .unwrap();
        let pid = child.id();
        let mut owner = Self {
            child: Some(child),
            address: "127.0.0.1:0".parse().unwrap(),
            pid,
            source_identity: (metadata.dev(), metadata.ino()),
            stdout,
            stderr,
            report,
        };
        let deadline = Instant::now() + Duration::from_secs(10);
        loop {
            if ready.exists() {
                let value: Value = serde_json::from_slice(&fs::read(&ready).unwrap()).unwrap();
                assert_eq!(value["pid"], pid);
                assert_eq!(value["source"], source.display().to_string());
                assert_eq!(value["source_device"], owner.source_identity.0);
                assert_eq!(value["source_inode"], owner.source_identity.1);
                owner.address = value["address"].as_str().unwrap().parse().unwrap();
                assert_ne!(owner.address.port(), 0);
                return owner;
            }
            assert!(
                owner.child.as_mut().unwrap().try_wait().unwrap().is_none(),
                "provider exited before ready: {}",
                fs::read_to_string(&owner.stderr).unwrap()
            );
            assert!(Instant::now() < deadline, "provider readiness deadline");
            thread::sleep(Duration::from_millis(2));
        }
    }

    fn finish(mut self) -> Value {
        let mut input = self.child.as_mut().unwrap().stdin.take().unwrap();
        input.write_all(b"S").unwrap();
        drop(input);
        let deadline = Instant::now() + Duration::from_secs(10);
        let status = loop {
            if let Some(status) = self.child.as_mut().unwrap().try_wait().unwrap() {
                break status;
            }
            assert!(Instant::now() < deadline, "provider shutdown deadline");
            thread::sleep(Duration::from_millis(2));
        };
        assert!(
            status.success(),
            "provider failed: stdout={} stderr={}",
            fs::read_to_string(&self.stdout).unwrap(),
            fs::read_to_string(&self.stderr).unwrap()
        );
        self.child.take();
        let value: Value = serde_json::from_slice(&fs::read(&self.report).unwrap()).unwrap();
        assert_eq!(value["pid"], self.pid);
        assert_eq!(value["address"], self.address.to_string());
        assert!(value["sent_response_bytes"].as_u64().unwrap() > 0);
        value
    }
}

impl Drop for ProviderProcess {
    fn drop(&mut self) {
        if let Some(child) = &mut self.child {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

/// Only the parent test invokes this exact test in a fresh process. Production
/// serving performs cache admission and every actual request; this harness only
/// owns its listener, stop pipe, readiness record and bounded process lifetime.
#[test]
#[ignore = "owned child-process entry, invoked by the process-boundary tests"]
fn provider_process_entry() {
    let source = PathBuf::from(std::env::var_os("TRNM_TCV_PROVIDER_STORE").unwrap());
    let ready = PathBuf::from(std::env::var_os("TRNM_TCV_PROVIDER_READY").unwrap());
    let report_path = PathBuf::from(std::env::var_os("TRNM_TCV_PROVIDER_REPORT").unwrap());
    let source_metadata = fs::metadata(&source).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let stopping = Arc::clone(&stop);
    let _stopper = thread::spawn(move || {
        let _ = io::stdin().read_exact(&mut [0_u8]);
        stopping.store(true, Ordering::Release);
    });
    let limits = CellPersistentServeLimitsV2 {
        serving: CellServeLimitsV1 {
            request_timeout: Duration::from_secs(3),
            overall_timeout: Duration::from_secs(30),
            max_workers: 2,
            max_connections: 512,
            max_response_bytes: 4_000_000,
        },
        max_requests: 512,
        max_requests_per_connection: 512,
    };
    let report = serve_cells_persistent_with_ready(&listener, &source, &stop, limits, &|| {
        let temporary = ready.with_extension("pending");
        fs::write(
            &temporary,
            serde_json::to_vec(&json!({
                "pid": std::process::id(), "address": address.to_string(),
                "source": source.display().to_string(),
                "source_device": source_metadata.dev(), "source_inode": source_metadata.ino(),
            }))
            .unwrap(),
        )?;
        fs::rename(temporary, &ready)?;
        Ok(())
    })
    .unwrap();
    fs::write(
        report_path,
        serde_json::to_vec(&json!({
            "pid": std::process::id(), "address": address.to_string(),
            "source": source.display().to_string(),
            "source_device": source_metadata.dev(), "source_inode": source_metadata.ino(),
            "connections": report.serving.accepted_connections,
            "requests": report.request_attempts,
            "completed": report.serving.completed_requests,
            "sent_response_bytes": report.serving.sent_response_bytes,
        }))
        .unwrap(),
    )
    .unwrap();
}

fn process_peers(providers: &[ProviderProcess; 2]) -> [SocketAddr; 2] {
    assert_ne!(providers[0].pid, std::process::id());
    assert_ne!(providers[1].pid, std::process::id());
    assert_ne!(providers[0].pid, providers[1].pid);
    assert_ne!(providers[0].source_identity, providers[1].source_identity);
    assert_ne!(providers[0].address, providers[1].address);
    [providers[0].address, providers[1].address]
}

#[test]
fn independent_processes_recover_complete_version_then_disk_reopen_reads_all_content() {
    let fixture = Fixture::new();
    let names = ["process-model.sqlite", "process-environment.sqlite"];
    for (partition, name) in names.iter().enumerate() {
        let store = fixture.cache(name);
        for member in fixture.version.manifests() {
            let is_model = fixture
                .version
                .model()
                .closure()
                .release()
                .cells()
                .binary_search(&member.id())
                .is_ok();
            if is_model == (partition == 0) {
                fixture.copy_member(&store, member, true);
            }
        }
        assert!(fixture
            .version
            .verify_cached(
                &store,
                &fixture.expected(),
                options(persistent(256)).limits.release
            )
            .is_err());
    }
    let providers = names.map(|name| ProviderProcess::start(&fixture.path(name)));
    let peers = process_peers(&providers);
    let receiver = fixture.cache("process-receiver.sqlite");
    assert_eq!(receiver.cache_usage().unwrap().manifest_rows, 0);
    assert_eq!(receiver.cache_usage().unwrap().chunk_rows, 0);
    let report = fixture
        .fetch(&receiver, &peers, options(persistent(256)), None)
        .unwrap();
    assert_eq!(report.cached_chunks(), 0);
    assert_eq!(report.downloaded_chunks(), 12);
    assert_eq!(report.downloaded_bytes(), 4 * 32769);
    assert_eq!(
        report.supplying_peers(),
        &peers.into_iter().collect::<BTreeSet<_>>()
    );
    assert_eq!(report.readback().commitment, fixture.version.commitment());
    assert_eq!(report.readback().model_root, fixture.version.model().id());
    assert_eq!(
        report.readback().environment_closure,
        fixture.version.environment().id()
    );
    assert_eq!(report.readback().manifests, 4);
    assert_eq!(report.readback().chunks, 12);
    assert!(!report.cache_only());
    drop(receiver);
    let served: Vec<_> = providers.into_iter().map(ProviderProcess::finish).collect();
    let sent: u64 = served
        .iter()
        .map(|v| v["sent_response_bytes"].as_u64().unwrap())
        .sum();
    assert_eq!(report.transport().received_response_bytes, Some(sent));
    let reopened = CellStoreV1::open_read_only(&fixture.path("process-receiver.sqlite")).unwrap();
    let readback = fixture
        .version
        .verify_cached(
            &reopened,
            &fixture.expected(),
            options(persistent(256)).limits.release,
        )
        .unwrap();
    assert_eq!(&readback, report.readback());
    eprintln!(
        "TCV_PROCESS_EVIDENCE {}",
        json!({"case":"complete-a-cold-and-disk-reopen",
        "providers":served, "downloaded_chunks":report.downloaded_chunks(),
        "downloaded_bytes":report.downloaded_bytes(), "same_complete_readback":true})
    );
}

/// A second valid inventory uses the same declared environment and real data
/// bytes, a different model parent/generation, and a different base payload.
/// No malformed manifest, changed expected A pin or fabricated transport reply
/// is needed for the mixed-inventory control.
fn alternate_version(fixture: &Fixture) -> (CellVersionManifestV1, CellLoaderContextV1) {
    let original = fixture.version.model().closure();
    let mut context = original.release().context().clone();
    context.parent[0] ^= 0x40;
    let mut files = original.files().to_vec();
    let mut manifests: Vec<_> = fixture
        .version
        .manifests()
        .iter()
        .filter(|manifest| {
            fixture
                .version
                .environment()
                .release()
                .cells()
                .binary_search(&manifest.id())
                .is_ok()
        })
        .cloned()
        .collect();
    for file in &mut files {
        let old = fixture
            .version
            .manifests()
            .iter()
            .find(|m| m.id() == file.manifest)
            .unwrap();
        let mut bytes: Vec<u8> = old
            .chunks()
            .iter()
            .flat_map(|chunk| fixture.source.chunk(chunk.sha256).unwrap().unwrap())
            .collect();
        if file.role == CellFileRoleV1::Base {
            for byte in &mut bytes {
                *byte ^= 0x80;
            }
        }
        let path = fixture.path(&format!("alternate-{}", file.path));
        fs::write(&path, &bytes).unwrap();
        let manifest = fixture
            .source
            .pack_file(&path, context.clone(), old.chunk_bytes())
            .unwrap();
        if file.role == CellFileRoleV1::Base {
            assert!(manifest.chunks().iter().all(|chunk| {
                fixture.version.manifests().iter().all(|member| {
                    member
                        .chunks()
                        .iter()
                        .all(|original| original.sha256 != chunk.sha256)
                })
            }));
        }
        file.manifest = manifest.id();
        file.payload_sha256 = manifest.payload_sha256();
        file.payload_bytes = manifest.size();
        manifests.push(manifest);
    }
    let closure = CellReleaseClosureV1::new(
        context,
        original.selected_generation() + 1,
        original.loader_profile(),
        original.roots().to_vec(),
        files,
    )
    .unwrap();
    let mut model = super::super::super::tests::owner(&closure, CellFileRoleV1::Base);
    model.required_roles.push(CellFileRoleV1::Tokenizer);
    manifests.sort_by_key(CellManifestV1::id);
    let version = CellVersionManifestV1::new(
        CellModelReleaseRootV1::new(closure, vec![]).unwrap(),
        fixture.version.environment().clone(),
        manifests,
    )
    .unwrap();
    (version, model)
}

#[test]
fn valid_version_b_cannot_replace_missing_a_member_from_separate_processes() {
    let fixture = Fixture::new();
    let (version_b, model_b) = alternate_version(&fixture);
    let expected_b = CellVersionLoaderContextV1 {
        commitment: version_b.commitment(),
        model: &model_b,
        environment: &fixture.environment,
    };
    fixture
        .version
        .verify_cached(
            &fixture.source,
            &fixture.expected(),
            options(persistent(256)).limits.release,
        )
        .unwrap();
    version_b
        .verify_cached(
            &fixture.source,
            &expected_b,
            options(persistent(256)).limits.release,
        )
        .unwrap();
    assert_ne!(version_b.commitment(), fixture.version.commitment());
    let a_base = fixture
        .version
        .model()
        .closure()
        .files()
        .iter()
        .find(|file| file.role == CellFileRoleV1::Base)
        .unwrap()
        .manifest;
    let b_base = version_b
        .model()
        .closure()
        .files()
        .iter()
        .find(|file| file.role == CellFileRoleV1::Base)
        .unwrap()
        .manifest;
    assert_ne!(a_base, b_base);
    let first = fixture.cache("mixed-nonbase.sqlite");
    let second = fixture.cache("mixed-b-base.sqlite");
    for member in fixture.version.manifests() {
        fixture.copy_member(&first, member, member.id() != a_base);
    }
    for member in version_b.manifests() {
        fixture.copy_member(
            if member.id() == b_base {
                &second
            } else {
                &first
            },
            member,
            true,
        );
    }
    for store in [&first, &second] {
        assert!(fixture
            .version
            .verify_cached(
                store,
                &fixture.expected(),
                options(persistent(256)).limits.release
            )
            .is_err());
        assert!(version_b
            .verify_cached(store, &expected_b, options(persistent(256)).limits.release)
            .is_err());
    }
    drop((first, second));
    let providers = ["mixed-nonbase.sqlite", "mixed-b-base.sqlite"]
        .map(|name| ProviderProcess::start(&fixture.path(name)));
    let peers = process_peers(&providers);

    // B is actually complete across these providers. Its successful resolver
    // run has a separate empty receiver and its own original reservation.
    let receiver_b = fixture.cache("mixed-valid-b-receiver.sqlite");
    assert_eq!(receiver_b.cache_usage().unwrap().chunk_rows, 0);
    let complete_b = fetch_complete_version(
        &receiver_b,
        &version_b,
        &expected_b,
        &peers,
        options(persistent(256)),
        None,
    )
    .unwrap();
    assert_eq!(complete_b.cached_chunks(), 0);
    assert_eq!(complete_b.downloaded_chunks(), 12);
    assert_eq!(complete_b.readback().commitment, version_b.commitment());
    assert_eq!(
        complete_b.supplying_peers(),
        &peers.into_iter().collect::<BTreeSet<_>>()
    );
    drop(receiver_b);

    // Independently pinned A cannot admit the perfectly valid descriptor B.
    let receiver_a = fixture.cache("mixed-pinned-a-receiver.sqlite");
    assert_eq!(receiver_a.cache_usage().unwrap().manifest_rows, 0);
    assert_eq!(receiver_a.cache_usage().unwrap().chunk_rows, 0);
    let wrong_pin = fetch_complete_version(
        &receiver_a,
        &version_b,
        &fixture.expected(),
        &peers,
        options(persistent(256)),
        None,
    )
    .unwrap_err();
    assert_eq!(wrong_pin.transport().connection_attempts, 0);
    assert_eq!(wrong_pin.transport().request_attempts, 0);
    assert_eq!(wrong_pin.transport().received_response_bytes, Some(0));
    assert_eq!(receiver_a.cache_usage().unwrap().manifest_rows, 0);
    assert_eq!(receiver_a.cache_usage().unwrap().chunk_rows, 0);

    // With the correct A descriptor and A pins the network is entered, but
    // B's valid base bytes cannot fill A's missing exact dependency.
    let failure = fixture
        .fetch(&receiver_a, &peers, options(persistent(256)), None)
        .unwrap_err();
    assert!(matches!(failure.error(), CellErrorV1::Unavailable));
    assert!(failure.transport().connection_attempts > 0);
    assert!(failure.transport().request_attempts > 0);
    assert!(failure.transport().received_response_bytes.unwrap() > 0);
    assert!(fixture
        .version
        .verify_cached(
            &receiver_a,
            &fixture.expected(),
            options(persistent(256)).limits.release
        )
        .is_err());
    assert!(version_b
        .verify_cached(
            &receiver_a,
            &expected_b,
            options(persistent(256)).limits.release
        )
        .is_err());
    let missing = fixture
        .version
        .manifests()
        .iter()
        .find(|m| m.id() == a_base)
        .unwrap();
    assert!(missing
        .chunks()
        .iter()
        .all(|c| receiver_a.chunk(c.sha256).unwrap().is_none()));
    let served: Vec<_> = providers.into_iter().map(ProviderProcess::finish).collect();
    eprintln!(
        "TCV_PROCESS_EVIDENCE {}",
        json!({"case":"valid-b-and-refused-mixed-a",
        "providers":served, "complete_b_downloaded_chunks":complete_b.downloaded_chunks(),
        "wrong_a_pin_connections":wrong_pin.transport().connection_attempts,
        "correct_a_pin_mixed_connections":failure.transport().connection_attempts,
        "correct_a_pin_mixed_requests":failure.transport().request_attempts,
        "correct_a_pin_mixed_response_bytes":failure.transport().received_response_bytes,
        "a_complete":false, "selected_b_as_fallback":false})
    );
}
