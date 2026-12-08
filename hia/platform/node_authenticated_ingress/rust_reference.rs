//! Append-only qualification access to the actual private Node ingress methods.
//! The same source is compiled against the complete retained pre-bridge tree and
//! the candidate feature tree. No authentication or replay algorithm is copied.
use super::*;
use sha2::{Digest, Sha256};

fn emit(name: &str, value: Value) {
    println!("HIA_NODE_INGRESS:{}", json!({"name":name,"value":value}));
}

fn owners(generation: u64, count: u8) -> (AuthenticatedServer, AuthenticatedClient) {
    let identity = |seed| DevelopmentIdentity::from_secret_hex(&hex::encode([seed; 32])).unwrap();
    let server = identity(71);
    let caller = identity(72);
    let mut peers = vec![caller.public_key().into()];
    for seed in 0..count - 1 {
        peers.push(identity(seed).public_key().into());
    }
    (
        AuthenticatedServer::new(server.clone(), peers, generation).unwrap(),
        AuthenticatedClient::new(caller, server.public_key().into(), generation).unwrap(),
    )
}

fn observe(name: &str, wire: &[u8], settings: &Settings, server: &AuthenticatedServer) {
    let observation = match authenticate_request(wire, settings, server) {
        Err(error) => {
            json!({"accepted":false,"error":error.to_string(),"kind":format!("{:?}",error.kind())})
        }
        Ok(value) => {
            assert_eq!(value.wire, wire);
            assert_eq!(value.payload, serde_json::to_vec(&value.request).unwrap());
            let session = value.frame.session();
            json!({"accepted":true,"wire_sha256":hex::encode(Sha256::digest(&value.wire)),
                "payload_sha256":hex::encode(Sha256::digest(&value.payload)),"payload_bytes":value.payload.len(),
                "payload_digest":hex::encode(value.frame.payload_digest().bytes()),
                "request_digest":hex::encode(value.request_digest),"session":value.session,
                "frame":{"chain":hex::encode(session.chain_id().bytes()),
                "protocol":hex::encode(session.protocol_digest().bytes()),"peer":hex::encode(session.peer_id().bytes()),
                "session":hex::encode(session.session_id().bytes()),"profile":hex::encode(session.profile_digest().bytes()),
                "generation":session.generation(),"nonce":value.frame.replay_nonce(),"bytes":value.frame.payload_bytes()}})
        }
    };
    emit(name, observation);
}

fn changed(
    name: &str,
    wire: &[u8],
    settings: &Settings,
    server: &AuthenticatedServer,
    change: impl FnOnce(&mut AuthenticatedRequest),
) {
    let mut value: AuthenticatedRequest = serde_json::from_slice(wire).unwrap();
    change(&mut value);
    observe(name, &serde_json::to_vec(&value).unwrap(), settings, server);
}

fn authentication() {
    let settings = Settings::development(Some(1)).unwrap();
    let (server, client) = owners(7, 1);
    let request_set = [
        Request::Head,
        Request::Submit { packet: "".into() },
        Request::Submit {
            packet: "quote\"slash\\/\n\r\t\0é雪😀".into(),
        },
        Request::History {
            tip: hex::encode(settings.genesis()),
            after: hex::encode(settings.genesis()),
        },
        Request::History {
            tip: "UPPERCASE".into(),
            after: "雪\0".into(),
        },
        Request::Confirm {
            transaction: "x".into(),
            block: String::new(),
        },
        Request::ConfirmMany { queries: vec![] },
        Request::ConfirmMany {
            queries: vec![
                ConfirmationQuery {
                    transaction: "é".into(),
                    block: "\\\"".into()
                };
                257
            ],
        },
    ];
    for (index, request) in request_set.iter().enumerate() {
        for nonce in [1, 2, i64::MAX as u64] {
            let bytes =
                authenticated_request_bytes(&settings, &client, nonce, request.clone()).unwrap();
            observe(
                &format!("valid-{index}-{nonce}"),
                &bytes,
                &settings,
                &server,
            );
        }
    }
    let wire = authenticated_request_bytes(&settings, &client, 1, Request::Head).unwrap();
    for (name, raw) in [
        ("empty", Vec::new()),
        ("null", b"null".to_vec()),
        ("empty-map", b"{}".to_vec()),
        ("invalid-utf8", vec![0xff]),
        ("truncated", wire[..wire.len() - 1].to_vec()),
        ("whitespace", [wire.as_slice(), b" "].concat()),
        ("concatenated", [wire.as_slice(), wire.as_slice()].concat()),
        (
            "escaped-head",
            String::from_utf8(wire.clone())
                .unwrap()
                .replace("\"head\"", "\"h\\u0065ad\"")
                .into_bytes(),
        ),
        (
            "duplicate-schema",
            [b"{\"schema\":\"x\",".as_slice(), &wire[1..]].concat(),
        ),
        (
            "unknown-envelope",
            [b"{\"unknown\":null,".as_slice(), &wire[1..]].concat(),
        ),
        (
            "head-unknown",
            String::from_utf8(wire.clone())
                .unwrap()
                .replace("{\"op\":\"head\"}", "{\"op\":\"head\",\"unknown\":1}")
                .into_bytes(),
        ),
    ] {
        observe(name, &raw, &settings, &server);
    }
    changed("schema", &wire, &settings, &server, |v| {
        v.schema = "wrong".into();
        v.signature = "invalid".into();
    });
    changed("peer-before-session", &wire, &settings, &server, |v| {
        v.session.peer = "unknown".into();
        v.session.network = "wrong".into();
    });
    for field in [
        "network",
        "parameters",
        "genesis",
        "profile",
        "peer",
        "server",
        "session",
    ] {
        let mut object: Value = serde_json::from_slice(&wire).unwrap();
        object["session"][field] = json!(hex::encode([19; 32]));
        let value: AuthenticatedRequest = serde_json::from_value(object).unwrap();
        observe(
            &format!("session-{field}"),
            &serde_json::to_vec(&value).unwrap(),
            &settings,
            &server,
        );
    }
    for generation in [0, 6, 8, i64::MAX as u64, u64::MAX] {
        changed(
            &format!("generation-{generation}"),
            &wire,
            &settings,
            &server,
            |v| v.session.generation = generation,
        );
    }
    for nonce in [0, i64::MAX as u64 + 1, u64::MAX] {
        changed(&format!("nonce-{nonce}"), &wire, &settings, &server, |v| {
            v.replay_nonce = nonce;
            v.signature = "bad".into();
        });
    }
    let parsed: AuthenticatedRequest = serde_json::from_slice(&wire).unwrap();
    for (name, signature) in [
        ("empty", "".into()),
        ("odd", "0".into()),
        ("nonhex", "z".repeat(128)),
        ("short", "00".repeat(63)),
        ("long", "00".repeat(65)),
        ("uppercase-short", "AA".repeat(63)),
        ("uppercase", parsed.signature.to_uppercase()),
        ("zero", "00".repeat(64)),
        (
            "noncanonical-r",
            format!("ed{}7f{}", "ff".repeat(30), &parsed.signature[64..]),
        ),
        (
            "weak-r",
            format!("01{}{}", "00".repeat(31), &parsed.signature[64..]),
        ),
        (
            "scalar-overflow",
            format!("{}{}", &parsed.signature[..64], "ff".repeat(32)),
        ),
        ("unicode", "雪".repeat(128)),
    ] {
        changed(
            &format!("signature-{name}"),
            &wire,
            &settings,
            &server,
            |v| v.signature = signature,
        );
    }
    changed("changed-payload", &wire, &settings, &server, |v| {
        v.request = Request::Submit {
            packet: "changed".into(),
        }
    });
    for (field, wrong) in [
        ("production_activation", json!(true)),
        ("not_mainnet", json!(false)),
        ("coin_atomic_unit", json!("wrong")),
        ("native_pq_profile", json!(null)),
    ] {
        let mut damaged = settings.clone();
        damaged.app.params[field] = wrong;
        observe(&format!("scope-{field}"), &wire, &damaged, &server);
        changed(
            &format!("scope-{field}-schema-first"),
            &wire,
            &damaged,
            &server,
            |v| v.schema = "wrong".into(),
        );
        changed(
            &format!("scope-{field}-peer-first"),
            &wire,
            &damaged,
            &server,
            |v| v.session.peer = "wrong".into(),
        );
        changed(
            &format!("scope-{field}-before-signature"),
            &wire,
            &damaged,
            &server,
            |v| v.signature = "bad".into(),
        );
    }
    for count in [2, 8, 64] {
        let (server, client) = owners(i64::MAX as u64, count);
        let wire = authenticated_request_bytes(&settings, &client, 19, Request::Head).unwrap();
        observe(
            &format!("owned-allowlist-{count}"),
            &wire,
            &settings,
            &server,
        );
    }
    let empty = authenticated_request_bytes(
        &settings,
        &client,
        1,
        Request::Submit {
            packet: String::new(),
        },
    )
    .unwrap();
    let exact = authenticated_request_bytes(
        &settings,
        &client,
        1,
        Request::Submit {
            packet: "a".repeat(MAX_FRAME - empty.len()),
        },
    )
    .unwrap();
    assert_eq!(exact.len(), MAX_FRAME);
    observe("exact-real-socket-body-limit", &exact, &settings, &server);
}

fn exchange(address: SocketAddr, bytes: &[u8]) -> Vec<u8> {
    let mut stream = TcpStream::connect(address).unwrap();
    write_frame(&mut stream, bytes).unwrap();
    read_frame(&mut stream).unwrap()
}

fn sockets() {
    let directory = tempfile::tempdir().unwrap();
    let settings = Settings::development(Some(1)).unwrap();
    let (server, client) = owners(7, 1);
    let node = Node::open(directory.path(), settings.clone(), 1).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let stop = Arc::new(AtomicBool::new(false));
    let child_stop = stop.clone();
    let worker = thread::spawn(move || {
        serve_authenticated(listener, node, Duration::from_secs(30), child_stop, server)
    });
    let head = authenticated_request_bytes(&settings, &client, 1, Request::Head).unwrap();
    let first = exchange(address, &head);
    let replay = exchange(address, &head);
    assert_eq!(first, replay);
    emit("socket-head", serde_json::from_slice(&first).unwrap());
    emit("socket-replay-exact", json!(first == replay));
    let conflicting = authenticated_request_bytes(
        &settings,
        &client,
        1,
        Request::History {
            tip: hex::encode(settings.genesis()),
            after: hex::encode(settings.genesis()),
        },
    )
    .unwrap();
    emit(
        "socket-conflict",
        serde_json::from_slice(&exchange(address, &conflicting)).unwrap(),
    );
    let requests = [
        Request::History {
            tip: hex::encode(settings.genesis()),
            after: hex::encode(settings.genesis()),
        },
        Request::Confirm {
            transaction: "bad".into(),
            block: "bad".into(),
        },
        Request::ConfirmMany { queries: vec![] },
        Request::Submit {
            packet: "zz".into(),
        },
        Request::Head,
    ];
    for (index, request) in requests.into_iter().enumerate() {
        let nonce = index as u64 + 2;
        let bytes = authenticated_request_bytes(&settings, &client, nonce, request).unwrap();
        if index == 0 {
            let mut damaged: AuthenticatedRequest = serde_json::from_slice(&bytes).unwrap();
            damaged.signature = "00".repeat(64);
            emit(
                "socket-invalid-before-next-nonce",
                serde_json::from_slice(&exchange(address, &serde_json::to_vec(&damaged).unwrap()))
                    .unwrap(),
            );
        }
        let response = exchange(address, &bytes);
        let envelope: AuthenticatedRequest = serde_json::from_slice(&bytes).unwrap();
        let authority =
            request_authority_digest(&envelope.session, nonce, &envelope.request).unwrap();
        let (terminal, _, _) =
            verify_authenticated_response(&response, &envelope.session, nonce, authority).unwrap();
        assert!(terminal);
        emit(
            &format!("socket-dispatch-{nonce}"),
            serde_json::from_slice(&response).unwrap(),
        );
    }
    stop.store(true, Ordering::Release);
    let metrics = worker.join().unwrap().unwrap();
    emit(
        "socket-counters",
        json!({"connections":metrics.socket_connections,"completed":metrics.completed_requests,
        "rejected":metrics.rejected_requests,"malformed":metrics.malformed_requests,
        "authenticated":metrics.authenticated_requests,"replayed":metrics.replayed_responses}),
    );
    let node = Node::open(directory.path(), settings, 1).unwrap();
    emit("socket-reopened-owner", node.stats().unwrap());
}

fn recovery() {
    let directory = tempfile::tempdir().unwrap();
    let settings = Settings::development(Some(1)).unwrap();
    let (server, client) = owners(7, 1);
    let wire = authenticated_request_bytes(&settings, &client, 1, Request::Head).unwrap();
    let request = authenticate_request(&wire, &settings, &server).unwrap();
    let mut node = Node::open(directory.path(), settings.clone(), 1).unwrap();
    assert!(matches!(
        node.begin_authenticated_request(request.frame, &request.payload)
            .unwrap(),
        AuthenticatedReplayDecision::Execute
    ));
    emit("pending-before-restart", node.stats().unwrap());
    drop(node);
    let mut node = Node::open(directory.path(), settings.clone(), 1).unwrap();
    let request = authenticate_request(&wire, &settings, &server).unwrap();
    assert!(matches!(
        node.begin_authenticated_request(request.frame, &request.payload)
            .unwrap(),
        AuthenticatedReplayDecision::Execute
    ));
    let outcome = dispatch(&mut node, request.request.clone(), &mut |_| Ok(()));
    let reply = signed_response(&server, &request, true, outcome).unwrap();
    node.finish_authenticated_request(request.frame, &reply)
        .unwrap();
    drop(node);
    let mut node = Node::open(directory.path(), settings, 1).unwrap();
    match node
        .begin_authenticated_request(request.frame, &request.payload)
        .unwrap()
    {
        AuthenticatedReplayDecision::Cached(bytes) => assert_eq!(bytes, reply),
        AuthenticatedReplayDecision::Execute => panic!("durable terminal request executed twice"),
    }
    verify_authenticated_response(&reply, &request.session, 1, request.request_digest).unwrap();
    emit(
        "recovery-exact-signed-reply",
        serde_json::from_slice(&reply).unwrap(),
    );
    emit("recovery-final-owner", node.stats().unwrap());
}

#[test]
fn evaluate() {
    match std::env::var("TRNM_HIA_NODE_INGRESS_MODE")
        .unwrap()
        .as_str()
    {
        "authentication" => authentication(),
        "sockets" => sockets(),
        "recovery" => recovery(),
        other => panic!("unknown qualification mode {other}"),
    }
}
