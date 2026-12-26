use super::*;
use std::path::PathBuf;

const RUN: &str = "native-loopback-fixed-fixture-v1";

fn prepared() -> (tempfile::TempDir, PathBuf, [u8; 32]) {
    let directory = tempfile::tempdir().unwrap();
    let source = directory.path().join("source");
    let report = fixture::prepare(&source).unwrap();
    let pin = control::array(report["control_sha256"].as_str().unwrap()).unwrap();
    (directory, source, pin)
}

fn endpoints_file(path: &Path, pin: [u8; 32], run: &str) -> [u8; 32] {
    let value = control::Endpoints {
        schema: "trnm-twohost-dense-endpoints-v1".into(),
        run_id: run.into(),
        control_sha256: hex::encode(pin),
        members: (19000..19004)
            .map(|port| format!("127.0.0.1:{port}"))
            .collect(),
    };
    let bytes = serde_json::to_vec(&value).unwrap();
    write_new(path, &bytes).unwrap();
    Sha256::digest(bytes).into()
}

fn await_endpoints(path: &Path, deadline: Instant) -> [u8; 32] {
    loop {
        assert!(
            Instant::now() < deadline,
            "source did not publish endpoints"
        );
        if let Ok(bytes) = fs::read(path) {
            if serde_json::from_slice::<control::Endpoints>(&bytes).is_ok() {
                return Sha256::digest(bytes).into();
            }
        }
        thread::sleep(Duration::from_millis(5));
    }
}

#[test]
fn real_tcp_four_members_reopen_materialize_seal_and_all_f32_values() {
    let (directory, source, pin) = prepared();
    let endpoints = directory.path().join("endpoints.json");
    let output = directory.path().join("receiver");
    let source_control = source.join("control.json");
    let control_copy = directory.path().join("receiver-control.json");
    fs::copy(source_control, &control_copy).unwrap();
    let loaded = control::load(&control_copy, pin).unwrap();
    let expected_payload = loaded.plan.payload_bytes();
    let expected_chunks = loaded.plan.chunks();
    assert!(
        expected_chunks > 4,
        "base payload crosses storage-chunk boundaries"
    );
    let source_path = source.clone();
    let source_endpoints = endpoints.clone();
    let deadline = Instant::now() + Duration::from_secs(20);
    let worker = thread::spawn(move || {
        serve(
            Serve {
                root: &source_path,
                pin,
                endpoints: &source_endpoints,
                run: RUN,
                bind: Ipv4Addr::LOCALHOST,
                peer: Ipv4Addr::LOCALHOST,
            },
            deadline,
        )
    });
    let endpoint_pin = await_endpoints(&endpoints, deadline);
    let receiver = fetch(
        Fetch {
            control: &control_copy,
            pin,
            endpoints: &endpoints,
            endpoints_pin: endpoint_pin,
            run: RUN,
            source: Ipv4Addr::LOCALHOST,
            output: &output,
        },
        deadline,
    );
    let source_report = worker.join().unwrap();
    let receiver = receiver.unwrap();
    let source_report = source_report.unwrap();
    assert_eq!(source_report["members"], 4);
    assert_eq!(receiver["initial_chunk_rows"], 0);
    assert_eq!(receiver["downloaded_bytes"], expected_payload);
    assert_eq!(receiver["downloaded_chunks"], expected_chunks);
    assert_eq!(receiver["wire"]["connections"], 4);
    assert_eq!(receiver["reopened_verified_members"], 4);
    assert_eq!(receiver["readback_attempts"], 2);
    assert_eq!(receiver["readback_reserved_bytes"], 2 * expected_payload);
    assert_eq!(
        receiver["local_readback"]["materialized"]
            .as_array()
            .unwrap()
            .len(),
        4
    );
    assert_eq!(
        receiver["local_readback"]["sealed"]
            .as_array()
            .unwrap()
            .len(),
        4
    );
    assert_eq!(
        receiver["local_readback"]["typed"]["elements_checked"],
        fixture::ELEMENTS
    );
    assert_eq!(
        receiver["local_readback"]["typed"]["model_semantics_executed"],
        false
    );
    assert_eq!(receiver["full_model_or_hepta_adoption"], false);
    let offline = local_readback(
        &control_copy,
        pin,
        &output.join("received.sqlite"),
        "native-offline-separate-v1",
        &directory.path().join("offline"),
        Instant::now() + Duration::from_secs(10),
    )
    .unwrap();
    assert_eq!(offline["network_capability_used"], false);
    assert_eq!(
        offline["local_readback"]["materialized"],
        receiver["local_readback"]["materialized"]
    );
}

#[test]
fn independent_controller_and_endpoint_pins_refuse_before_receiver_creation() {
    let (directory, source, pin) = prepared();
    let endpoints = directory.path().join("stale-endpoints.json");
    let endpoints_pin = endpoints_file(&endpoints, pin, "other-run");
    let output = directory.path().join("must-remain-absent");
    for control_pin in [[99; 32], pin] {
        let error = fetch(
            Fetch {
                control: &source.join("control.json"),
                pin: control_pin,
                endpoints: &endpoints,
                endpoints_pin,
                run: RUN,
                source: Ipv4Addr::LOCALHOST,
                output: &output,
            },
            Instant::now() + Duration::from_secs(10),
        )
        .unwrap_err();
        assert!(error.to_string().contains(if control_pin == pin {
            "exact endpoint controller context"
        } else {
            "controller bytes pin"
        }));
        assert!(!output.exists());
    }
}

#[test]
fn original_deadline_refuses_receiver_and_source_before_outputs_or_listeners() {
    let (directory, source, pin) = prepared();
    let endpoints = directory.path().join("pinned-endpoints.json");
    let endpoints_pin = endpoints_file(&endpoints, pin, RUN);
    let output = directory.path().join("no-receiver");
    let deadline = Instant::now() - Duration::from_millis(1);
    assert!(fetch(
        Fetch {
            control: &source.join("control.json"),
            pin,
            endpoints: &endpoints,
            endpoints_pin,
            run: RUN,
            source: Ipv4Addr::LOCALHOST,
            output: &output
        },
        deadline
    )
    .unwrap_err()
    .to_string()
    .contains("original deadline"));
    assert!(!output.exists());
    let source_endpoints = directory.path().join("no-source-endpoints.json");
    assert!(serve(
        Serve {
            root: &source,
            pin,
            endpoints: &source_endpoints,
            run: RUN,
            bind: Ipv4Addr::LOCALHOST,
            peer: Ipv4Addr::LOCALHOST
        },
        deadline
    )
    .unwrap_err()
    .to_string()
    .contains("original deadline"));
    assert!(!source_endpoints.exists());
}

#[test]
fn missing_persisted_bytes_refuse_offline_readback_without_output_or_fallback() {
    let (directory, source, pin) = prepared();
    let missing = directory.path().join("missing.sqlite");
    drop(CellStoreV1::open(&missing, config()).unwrap());
    let output = directory.path().join("not-materialized");
    let error = local_readback(
        &source.join("control.json"),
        pin,
        &missing,
        RUN,
        &output,
        Instant::now() + Duration::from_secs(10),
    )
    .unwrap_err();
    assert!(error.downcast_ref::<CellErrorV1>().is_some());
    assert!(!output.exists());
    assert_eq!(
        CellStoreV1::open_read_only(&missing)
            .unwrap()
            .cache_usage()
            .unwrap()
            .chunk_rows,
        0
    );
}

#[test]
fn accept_is_bounded_and_rejects_an_unexpected_connected_peer() {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    listener.set_nonblocking(true).unwrap();
    let cancelled = AtomicBool::new(false);
    let deadline = Instant::now() + Duration::from_millis(20);
    assert!(accept(&listener, Ipv4Addr::LOCALHOST, deadline, &cancelled)
        .unwrap_err()
        .to_string()
        .contains("original operation deadline"));
    let _client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    assert!(accept(
        &listener,
        Ipv4Addr::new(127, 0, 0, 2),
        Instant::now() + Duration::from_secs(1),
        &cancelled
    )
    .unwrap_err()
    .to_string()
    .contains("expected receiver address"));
    cancelled.store(true, Ordering::Release);
    assert!(accept(
        &listener,
        Ipv4Addr::LOCALHOST,
        Instant::now() + Duration::from_secs(1),
        &cancelled
    )
    .unwrap_err()
    .to_string()
    .contains("cancelled"));
}

#[test]
fn invalid_command_and_public_or_wildcard_interface_are_refused() {
    assert!(dispatch(&["fetch".into()]).is_err());
    assert!(address("0.0.0.0").is_err());
    assert!(address("8.8.8.8").is_err());
    assert!(run_id("").is_err());
    assert!(run_id("not/a/run").is_err());
    assert!(control::array::<32>(&"AA".repeat(32)).is_err());
}

#[test]
fn failed_real_peer_preserves_same_owner_refusal_and_original_error() {
    let (directory, source, pin) = prepared();
    let endpoints = directory.path().join("finite-failed-peer-endpoints.json");
    let listeners: Vec<_> = (0..4)
        .map(|_| {
            let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
            listener.set_nonblocking(true).unwrap();
            listener
        })
        .collect();
    let addresses: Vec<_> = listeners
        .iter()
        .map(|value| value.local_addr().unwrap())
        .collect();
    let value = control::Endpoints {
        schema: "trnm-twohost-dense-endpoints-v1".into(),
        run_id: RUN.into(),
        control_sha256: hex::encode(pin),
        members: addresses.iter().map(ToString::to_string).collect(),
    };
    let bytes = serde_json::to_vec(&value).unwrap();
    write_new(&endpoints, &bytes).unwrap();
    let endpoint_pin = Sha256::digest(bytes).into();
    let deadline = Instant::now() + Duration::from_secs(3);
    let peer = thread::spawn(move || {
        let stream = accept(
            &listeners[0],
            Ipv4Addr::LOCALHOST,
            deadline,
            &AtomicBool::new(false),
        )
        .unwrap();
        // This finite local fixture closes a real TCP connection before any
        // BEP52 reply. It does not pretend to be a successful source.
        stream.shutdown(std::net::Shutdown::Both).unwrap();
    });
    let mut diagnostics = Vec::new();
    let error = fetch_with_failure_recorder(
        Fetch {
            control: &source.join("control.json"),
            pin,
            endpoints: &endpoints,
            endpoints_pin: endpoint_pin,
            run: RUN,
            source: Ipv4Addr::LOCALHOST,
            output: &directory.path().join("failed-receiver"),
        },
        deadline,
        |value| {
            diagnostics.push(value.clone());
            // Even when the diagnostic sink also fails, return the original
            // transport error. This is a reporting test, not a new retry owner.
            Err(failure("deliberate diagnostic sink failure"))
        },
    )
    .unwrap_err();
    peer.join().unwrap();
    assert!(error.downcast_ref::<CellErrorV1>().is_some());
    assert!(error.to_string().contains("pinned chunks unavailable"));
    assert_eq!(diagnostics.len(), 1);
    let event = &diagnostics[0];
    assert_eq!(event["event"], "receiver_member_failed");
    assert_eq!(
        event["operation"],
        hex::encode(operation(RUN, pin, b"receiver"))
    );
    assert_eq!(event["original_deadline_debug"], format!("{deadline:?}"));
    assert_eq!(event["owner_deadline_debug"], format!("{deadline:?}"));
    assert_eq!(event["original_deadline_retained"], true);
    assert_eq!(event["wire"]["connections"], 1);
    assert_eq!(event["wire"]["refused_connections"], 1);
    assert_eq!(event["wire"]["completed_fetches"], 0);
    assert_eq!(event["wire"]["dht_query_attempts"], 0);
    assert_eq!(event["wire"]["refused_dht_queries"], 0);
    assert_eq!(event["refusals"].as_array().unwrap().len(), 1);
    assert_eq!(event["refusals"][0]["peer"], addresses[0].to_string());
    assert!(!event["refusals"][0]["error"].as_str().unwrap().is_empty());
    assert_eq!(event["initial_chunk_rows"], 0);
    assert_eq!(event["completed_members"], 0);
    assert_eq!(event["downloaded_bytes_so_far"], 0);
}
