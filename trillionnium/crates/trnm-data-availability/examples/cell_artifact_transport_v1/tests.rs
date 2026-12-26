use super::*;
use std::{
    path::PathBuf,
    sync::{atomic::AtomicU64, mpsc, Arc},
};

struct Fixture {
    _directory: tempfile::TempDir,
    source: PathBuf,
    control: PathBuf,
    expected: Expected,
    pin: [u8; 32],
    bytes: Vec<u8>,
}

fn fixture() -> Result<Fixture> {
    let directory = tempfile::tempdir()?;
    let bytes = b"external functional bytes; no embedded Hepta artifact".to_vec();
    let input = directory.path().join("external.bin");
    fs::write(&input, &bytes)?;
    let expected = Expected {
        sha: Sha256::digest(&bytes).into(),
        bytes: bytes.len() as u64,
    };
    let source = directory.path().join("source");
    let result = transport::prepare(
        &input,
        expected,
        &source,
        Instant::now() + Duration::from_secs(10),
    )?;
    let pin = parse_digest(
        result["control_sha256"]
            .as_str()
            .ok_or_else(|| failure("control pin"))?,
    )?;
    let control = source.join("control.json");
    Ok(Fixture {
        _directory: directory,
        source,
        control,
        expected,
        pin,
        bytes,
    })
}

fn endpoint(fixture: &Fixture, path: &Path, run: &str, address: SocketAddr) -> Result<[u8; 32]> {
    let value = control::Endpoint {
        schema: "trnm-single-artifact-endpoint-v1".into(),
        run_id: run.into(),
        control_sha256: hex::encode(fixture.pin),
        artifact_sha256: hex::encode(fixture.expected.sha),
        source_operation: hex::encode(operation(run, fixture.pin, b"source")),
        source_pid: std::process::id(),
        address: address.to_string(),
    };
    let bytes = serde_json::to_vec(&value)?;
    write_new(path, &bytes)?;
    Ok(Sha256::digest(bytes).into())
}

fn fetch_args<'a>(
    fixture: &'a Fixture,
    endpoints: &'a Path,
    pin: [u8; 32],
    run: &'a str,
    output: &'a Path,
) -> transport::Fetch<'a> {
    transport::Fetch {
        control: &fixture.control,
        pin: fixture.pin,
        endpoints,
        endpoints_pin: pin,
        run,
        source: Ipv4Addr::LOCALHOST,
        expected: fixture.expected,
        output,
    }
}

#[test]
fn external_file_roundtrip_reopen_and_independent_offline_bytes() -> Result<()> {
    let fixture = fixture()?;
    let endpoints = fixture._directory.path().join("endpoint.json");
    let source = fixture.source.clone();
    let source_endpoint = endpoints.clone();
    let control_pin = fixture.pin;
    let deadline = Instant::now() + Duration::from_secs(10);
    let (tx, rx) = mpsc::sync_channel(1);
    let source_thread = thread::spawn(move || {
        transport::serve_with_ready(
            transport::Serve {
                root: &source,
                pin: control_pin,
                endpoints: &source_endpoint,
                run: "external-file-roundtrip",
                bind: Ipv4Addr::LOCALHOST,
                peer: Ipv4Addr::LOCALHOST,
            },
            deadline,
            |value| {
                tx.send(value.clone())?;
                Ok(())
            },
        )
    });
    let ready = rx.recv_timeout(deadline.saturating_duration_since(Instant::now()))?;
    let endpoint_pin = parse_digest(
        ready["endpoints_sha256"]
            .as_str()
            .ok_or_else(|| failure("endpoint pin"))?,
    )?;
    let output = fixture._directory.path().join("receiver");
    let received = transport::fetch(
        fetch_args(
            &fixture,
            &endpoints,
            endpoint_pin,
            "external-file-roundtrip",
            &output,
        ),
        deadline,
    );
    let served = source_thread
        .join()
        .map_err(|_| failure("source thread panic"))?;
    let report = received?;
    served?;
    assert_eq!(report["downloaded_chunks"], json!(1));
    assert_eq!(report["downloaded_bytes"], json!(fixture.expected.bytes));
    assert_eq!(report["cached_chunk_references"], json!(0));
    assert_eq!(report["wire"]["connections"], json!(1));
    assert_eq!(fs::read(output.join("received.bin"))?, fixture.bytes);
    let offline = fixture._directory.path().join("offline");
    let result = transport::readback(
        transport::Readback {
            control: &fixture.control,
            pin: fixture.pin,
            cache: &output.join("received.sqlite"),
            expected: fixture.expected,
            run: "independent-offline-readback",
            output: &offline,
        },
        Instant::now() + Duration::from_secs(10),
    )?;
    assert_eq!(result["network_capability_used"], json!(false));
    assert_eq!(fs::read(offline.join("offline.bin"))?, fixture.bytes);
    Ok(())
}

#[test]
fn independent_input_and_payload_pins_fail_before_output_creation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let input = directory.path().join("external.bin");
    fs::write(&input, b"external")?;
    let source = directory.path().join("refused-source");
    assert!(transport::prepare(
        &input,
        Expected {
            sha: [1; 32],
            bytes: 8
        },
        &source,
        Instant::now() + Duration::from_secs(10)
    )
    .is_err());
    assert!(!source.exists());
    let fixture = fixture()?;
    let output = fixture._directory.path().join("refused-receiver");
    let mut args = fetch_args(
        &fixture,
        Path::new("unused-endpoint-must-not-be-read"),
        [0; 32],
        "bad-independent-pin",
        &output,
    );
    args.expected.sha[0] ^= 1;
    assert!(transport::fetch(args, Instant::now() + Duration::from_secs(10)).is_err());
    assert!(!output.exists());
    Ok(())
}

#[test]
fn non_regular_input_paths_are_rejected_before_open_or_output_creation() -> Result<()> {
    use std::ffi::CString;
    use std::os::unix::{ffi::OsStrExt, fs::OpenOptionsExt, net::UnixListener};

    let fixture = fixture()?;
    let directory = fixture._directory.path();
    let fifo = directory.join("input.fifo");
    let name = CString::new(fifo.as_os_str().as_bytes())?;
    // SAFETY: the NUL-terminated path remains live through this call; mode is
    // an ordinary owner-only FIFO permission and no pointer is retained.
    if unsafe { libc::mkfifo(name.as_ptr(), 0o600) } != 0 {
        return Err(io::Error::last_os_error().into());
    }
    // Keep both ends open nonblocking so a regression in the pre-open check
    // fails this assertion without hanging the test inside a blocking open.
    let _fifo_guard = OpenOptions::new()
        .read(true)
        .write(true)
        .custom_flags(libc::O_NONBLOCK)
        .open(&fifo)?;
    let socket = directory.join("input.socket");
    let _socket_guard = UnixListener::bind(&socket)?;
    let symlink = directory.join("input.symlink");
    std::os::unix::fs::symlink(fixture.source.join("input.bin"), &symlink)?;
    for (index, input) in [
        directory,
        fifo.as_path(),
        socket.as_path(),
        symlink.as_path(),
    ]
    .into_iter()
    .enumerate()
    {
        let output = directory.join(format!("refused-non-regular-{index}"));
        let error = transport::prepare(
            input,
            fixture.expected,
            &output,
            Instant::now() + Duration::from_secs(10),
        )
        .expect_err("non-regular path");
        assert_eq!(error.to_string(), "artifact input path is a regular file");
        assert!(!output.exists());
    }
    Ok(())
}

#[test]
fn endpoint_identity_rejected_before_cache_or_connection() -> Result<()> {
    let fixture = fixture()?;
    let endpoints = fixture._directory.path().join("endpoint.json");
    let pin = endpoint(&fixture, &endpoints, "original-run", "127.0.0.1:9".parse()?)?;
    let output = fixture._directory.path().join("refused-receiver");
    assert!(transport::fetch(
        fetch_args(&fixture, &endpoints, pin, "different-run", &output),
        Instant::now() + Duration::from_secs(10)
    )
    .is_err());
    assert!(!output.exists());
    Ok(())
}

#[test]
fn closed_peer_retains_one_attempt_original_deadline_and_typed_error() -> Result<()> {
    let fixture = fixture()?;
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?;
    let address = listener.local_addr()?;
    listener.set_nonblocking(true)?;
    let accepted = Arc::new(AtomicU64::new(0));
    let count = Arc::clone(&accepted);
    let deadline = Instant::now() + Duration::from_secs(10);
    let peer = thread::spawn(move || -> Result<()> {
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((stream, _)) => {
                    count.fetch_add(1, Ordering::SeqCst);
                    drop(stream);
                    return Ok(());
                }
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(1))
                }
                Err(error) => return Err(error.into()),
            }
        }
        Err(failure("closed-peer test original deadline"))
    });
    let endpoints = fixture._directory.path().join("closed-peer.json");
    let pin = endpoint(&fixture, &endpoints, "closed-peer", address)?;
    let output = fixture._directory.path().join("failed-receiver");
    let mut observation = None;
    let result = transport::fetch_with_failure_recorder(
        fetch_args(&fixture, &endpoints, pin, "closed-peer", &output),
        deadline,
        |value| {
            observation = Some(value.clone());
            Err(failure("deliberate diagnostic sink failure"))
        },
    );
    peer.join().map_err(|_| failure("peer thread panic"))??;
    let error = result.expect_err("a closed peer cannot complete the artifact");
    assert!(error.downcast_ref::<CellErrorV1>().is_some());
    assert!(error.to_string().contains("pinned chunks unavailable"));
    assert_eq!(accepted.load(Ordering::SeqCst), 1);
    let observation = observation.ok_or_else(|| failure("failure observation missing"))?;
    assert_eq!(observation["wire"]["connections"], json!(1));
    assert_eq!(observation["wire"]["completed_fetches"], json!(0));
    assert_eq!(observation["refusals"].as_array().map(Vec::len), Some(1));
    assert_eq!(observation["original_deadline_retained"], json!(true));
    assert_eq!(
        observation["original_deadline_debug"],
        json!(format!("{deadline:?}"))
    );
    assert!(!output.join("received.bin").exists());
    Ok(())
}

#[test]
fn expired_original_deadlines_do_not_publish_endpoints_or_receiver_output() -> Result<()> {
    let fixture = fixture()?;
    let expired = Instant::now() - Duration::from_millis(1);
    let endpoints = fixture._directory.path().join("unpublished-endpoint.json");
    assert!(transport::serve(
        transport::Serve {
            root: &fixture.source,
            pin: fixture.pin,
            endpoints: &endpoints,
            run: "expired-source",
            bind: Ipv4Addr::LOCALHOST,
            peer: Ipv4Addr::LOCALHOST
        },
        expired
    )
    .is_err());
    assert!(!endpoints.exists());
    let pin = endpoint(
        &fixture,
        &endpoints,
        "expired-receiver",
        "127.0.0.1:9".parse()?,
    )?;
    let output = fixture._directory.path().join("uncreated-receiver");
    assert!(transport::fetch(
        fetch_args(&fixture, &endpoints, pin, "expired-receiver", &output),
        expired
    )
    .is_err());
    assert!(!output.exists());
    Ok(())
}

#[test]
fn incomplete_offline_cache_has_no_network_fallback_or_output() -> Result<()> {
    let fixture = fixture()?;
    let loaded = control::load(&fixture.control, fixture.pin, Some(fixture.expected))?;
    let cache = fixture._directory.path().join("incomplete.sqlite");
    let store = CellStoreV1::open(&cache, config())?;
    store.put_manifest(
        loaded.binding.manifest_id(),
        &loaded.binding.manifest().encode(),
    )?;
    assert_eq!(store.cache_usage()?.chunk_rows, 0);
    drop(store);
    let output = fixture._directory.path().join("uncreated-offline");
    assert!(transport::readback(
        transport::Readback {
            control: &fixture.control,
            pin: fixture.pin,
            cache: &cache,
            expected: fixture.expected,
            run: "incomplete-offline",
            output: &output,
        },
        Instant::now() + Duration::from_secs(10)
    )
    .is_err());
    assert!(!output.exists());
    assert!(Expected {
        sha: [1; 32],
        bytes: MAX_BYTES + 1
    }
    .validate()
    .is_err());
    assert!(address("0.0.0.0").is_err());
    Ok(())
}
