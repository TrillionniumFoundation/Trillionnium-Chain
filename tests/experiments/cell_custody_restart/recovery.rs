// Extra external probe entry points. The sibling typed example and every native library stay intact.
use sha2::{Digest, Sha512};
use std::io::{Read, Write};
use std::os::{fd::AsFd, unix::net::UnixStream};

fn signature_id(data: &[u8]) -> String {
    hex::encode(Sha512::digest(data))
}

fn channel() -> UnixStream {
    let stream = UnixStream::from(io::stdin().as_fd().try_clone_to_owned().unwrap());
    stream
        .set_read_timeout(Some(Duration::from_secs(60)))
        .unwrap();
    stream
        .set_write_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    stream
}

fn push(out: &mut Vec<u8>, bytes: &[u8]) {
    out.extend(u32::try_from(bytes.len()).unwrap().to_be_bytes());
    out.extend(bytes);
}

fn write_packet(io: &mut UnixStream, body: &[u8]) -> usize {
    let mut frame = Vec::new();
    push(&mut frame, body);
    io.write_all(&frame).unwrap();
    frame.len()
}

fn take<const N: usize>(mut input: impl Read) -> [u8; N] {
    let mut out = [0u8; N];
    input.read_exact(&mut out).unwrap();
    out
}

fn frame(mut input: impl Read) -> Vec<u8> {
    let n = u32::from_be_bytes(take(&mut input)) as usize;
    assert!(n <= 16_384);
    let mut out = vec![0; n];
    input.read_exact(&mut out).unwrap();
    out
}

fn request(all: bool, now: u64, content: [u8; 64], snapshot: [u8; 64]) -> Vec<u8> {
    let mut packet = b"GET1".to_vec();
    packet.push(u8::from(all));
    packet.extend(now.to_be_bytes());
    packet.extend(content);
    packet.extend(snapshot);
    packet
}

// The issuer holds only public metadata and an ephemeral in-process key. It never gets any payload.
fn issuer() -> Value {
    let spec: Value = serde_json::from_slice(&fs::read("publication.json").unwrap()).unwrap();
    let r = Release::from(&spec);
    assert!(!Path::new("retained").exists() && !Path::new("receiver").exists());
    let mut seed = Zeroizing::new([0u8; 32]);
    getrandom::getrandom(&mut seed[..]).unwrap();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let signer = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
    let pin = CellPqKeyPinV2 {
        key_id,
        spki,
        generation: 2,
        not_before: 100,
        expires_at: 250,
        revoked_at: None,
    };
    let roster = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap().encode();
    let sign = |sequence, issued_at, expires_at| {
        CellPqContentAuthorizationV4::sign(
            CellPqContentStatementV4 {
                network: [8; 32],
                parameters: [9; 32],
                content: r.content_pin,
                signer_key_id: key_id,
                signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&pin.spki),
                generation: pin.generation,
                sequence,
                issued_at,
                expires_at,
                withdrawn: false,
            },
            &signer,
        )
        .unwrap()
        .encode()
        .unwrap()
    };
    let initial = sign(1, 110, 180);
    let mut io = channel();
    let mut begin = Vec::new();
    push(&mut begin, &roster);
    push(&mut begin, &initial);
    let setup = write_packet(&mut io, &begin);
    let mut ledger = vec![];
    for (sequence, now) in [(2, 180u64), (3, 181u64)] {
        let query = frame(&mut io);
        let all = query[4] == 1;
        assert_eq!(query, request(all, now, r.content_pin, r.snapshot_pin));
        let renewed = sign(sequence, now, 230);
        let mut packet = b"NOW1".to_vec();
        packet.extend(sequence.to_be_bytes());
        packet.extend(now.to_be_bytes());
        push(&mut packet, &roster);
        push(&mut packet, &renewed);
        if all {
            push(&mut packet, &r.content.encode());
            push(&mut packet, &r.snapshot.encode());
        } else {
            push(&mut packet, &[]);
            push(&mut packet, &[]);
        }
        let tx = write_packet(&mut io, &packet);
        ledger.push(json!([
            sequence,
            now,
            all,
            query.len() + 4,
            tx,
            signature_id(&renewed)
        ]));
    }
    json!({"setup":setup,"roster":signature_id(&roster),"first":signature_id(&initial),"ledger":ledger})
}

fn config_one() -> CellVersionRetentionConfigV3 {
    CellVersionRetentionConfigV3 {
        retention: CellRetentionConfigV1 {
            store_id: [77; 32],
            capacity_bytes: 9 * 4096,
            maximum_obligations: 5,
        },
        maximum_versions: 1,
        maximum_metadata_bytes: 1 << 20,
    }
}

fn infer_once(r: &Release, store: &CellStoreV1, end: Instant) -> Value {
    let mut pool = CellResidencyV1::new(TASK_LIMIT).unwrap();
    assert!(pool.local_selection().is_none());
    load(&mut pool, r, store, end).unwrap();
    let ticket = select(&mut pool, r, end);
    let handle = admitted(&pool, r, [84; 32], end);
    let result = evaluate(&handle, r);
    json!({"revision":ticket.revision(),"snapshot":hex::encode(ticket.snapshot()),"usage":usage(&pool),
           "generation":r.n,"result":result.json()})
}

fn archive() -> Value {
    let spec: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let r = Release::from(&spec);
    let end = Instant::now() + Duration::from_secs(20);
    let store = CellStoreV1::open_read_only(Path::new("cold/cas.sqlite")).unwrap();
    let original = r.authorize(&store, 123, end);
    let inference = infer_once(&r, &store, end);
    let duty = contract(&r, 200);
    let mut owner = CellVersionRetentionStoreV3::create(
        &std::env::current_dir().unwrap().join("retained"),
        config_one(),
    )
    .unwrap();
    let anchor = owner.anchor(end).unwrap();
    owner.reserve_version(duty.clone(), anchor, end).unwrap();
    let read = owner
        .acknowledge_version(duty.operation, &store, end)
        .unwrap();
    assert!(read.acknowledged && !read.retired && read.version == r.version_pin);
    let floor = owner.anchor(end).unwrap();
    assert_eq!(floor, read.anchor);
    fs::write("owner/floor", floor.encode()).unwrap();
    json!({"authorization":original,"inference":inference,"operation":hex::encode(duty.operation),
        "state":inventory(&owner,20,end),"contract_bytes":duty.encode(&config_one()).unwrap().len(),
        "floor":hex::encode(floor.encode())})
}

// These independent fixture expectations remain outside the copied arena and its catalog.
fn policy(spec: &Value, model: bool) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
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
        selected_generation: spec["generation"].as_u64().unwrap(),
        loader_profile: [if model { 7 } else { 6 }; 32],
        required_roles: if model {
            vec![CellFileRoleV1::Base, CellFileRoleV1::Configuration]
        } else {
            vec![CellFileRoleV1::Configuration]
        },
        max_payload_bytes: if model { 16687 } else { 45 },
        max_chunks: if model { 5 } else { 1 },
    }
}

fn scan_usage(session: &CellContentReadSessionV2) -> Value {
    let u = session.usage();
    json!([
        u.attempted_scans,
        u.reserved_payload_bytes,
        u.reserved_chunks
    ])
}

fn restore(action: &str, now: u64) -> Value {
    let end = Instant::now() + Duration::from_secs(20);
    assert!(!Path::new("cas").exists() && !Path::new("publication.json").exists());
    let mut spec: Value =
        serde_json::from_slice(&fs::read("trust/expectations.json").unwrap()).unwrap();
    assert!(
        spec.get("content").is_none()
            && spec.get("snapshot").is_none()
            && spec.get("magnets").is_none()
    );
    let floor = CellVersionCatalogAnchorV3::decode(&fs::read("trust/floor").unwrap()).unwrap();
    let cpk = fs::read("trust/roster").unwrap();
    let pins = CellPqKeyPinsV2::decode(&cpk).unwrap();
    assert_eq!(pins.pins().count(), 1);
    let key = pins.pins().next().unwrap();
    let mut physical = CellVersionRetentionStoreV3::open(
        &std::env::current_dir().unwrap().join("retained"),
        config_one(),
        floor,
    )
    .unwrap();
    assert_eq!(physical.anchor(end).unwrap(), floor);
    let operation = bytes(&spec["operation"]);
    let duty = physical.contract(operation, end).unwrap();
    let model = policy(&spec, true);
    let environment = policy(&spec, false);
    let loader = CellVersionLoaderContextV1 {
        commitment: bytes(&spec["tcv1"]),
        model: &model,
        environment: &environment,
    };
    assert_eq!(duty.model, CellVersionLoaderPinV3::from_context(&model));
    assert_eq!(
        duty.environment,
        CellVersionLoaderPinV3::from_context(&environment)
    );
    assert_eq!(duty.version.model().id(), bytes(&spec["root"]));
    assert_eq!(duty.version.commitment(), loader.commitment);
    duty.version.verify_for_loader(&loader).unwrap();
    fs::create_dir("cas").unwrap();
    let store = db("cas");
    let empty = cache(&store);
    assert_eq!(empty, json!([0, 0, 0]));
    let receipt = physical.populate_cache(operation, &store, end).unwrap();
    assert!(receipt.acknowledged && !receipt.retired && receipt.version == loader.commitment);
    assert_eq!(receipt.anchor, floor);
    let after = cache(&store);
    let state = inventory(&physical, 20, end);
    let full = action == "full";
    let online = full || action == "grant";
    let mut ledger = Value::Null;
    let mut content = Vec::new();
    let mut snapshot = Vec::new();
    let mut approval = Vec::new();
    let mut sequence = 1u64;
    if online {
        assert!(!Path::new("trust/previous").exists());
        let mut io = channel();
        let query = request(full, now, bytes(&spec["tcv2"]), bytes(&spec["cts1"]));
        let tx = write_packet(&mut io, &query);
        let response = frame(&mut io);
        let mut packet = response.as_slice();
        assert_eq!(&take::<4>(&mut packet), b"NOW1");
        sequence = u64::from_be_bytes(take(&mut packet));
        assert_eq!(
            (sequence, now),
            if now == 180 { (2, 180) } else { (3, 181) }
        );
        assert_eq!(u64::from_be_bytes(take(&mut packet)), now);
        assert_eq!(frame(&mut packet), cpk);
        approval = frame(&mut packet);
        content = frame(&mut packet);
        snapshot = frame(&mut packet);
        assert!(packet.is_empty());
        assert_eq!((!content.is_empty(), !snapshot.is_empty()), (full, full));
        ledger = json!([
            sequence,
            now,
            full,
            tx,
            response.len() + 4,
            signature_id(&approval)
        ]);
    } else {
        assert_eq!(now, 182);
        if action == "expired" {
            approval = fs::read("trust/previous").unwrap();
        } else {
            assert_eq!(action, "missing");
            assert!(!Path::new("trust/previous").exists());
        }
    }
    // One bounded session for all release scans, including a local metadata rebuild if requested.
    let scans = if full { 1 } else { 2 };
    let mut budget = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline: end,
            max_chunks: 6 * u64::from(scans),
            max_payload_bytes: RELEASE_BYTES * u64::from(scans),
        },
        scans,
    )
    .unwrap();
    if !full {
        content = CellVersionContentV2::capture_cached(&duty.version, &store, &loader, &mut budget)
            .unwrap()
            .encode();
        snapshot = CellReleaseSnapshotV1::new(
            duty.version.clone(),
            duty.tensor_model.clone().unwrap(),
            3,
            [8; 32],
        )
        .unwrap()
        .encode();
    }
    let rebuilt = scan_usage(&budget);
    spec["content"] = json!(hex::encode(&content));
    spec["snapshot"] = json!(hex::encode(&snapshot));
    let r = Release::from(&spec);
    assert_eq!(r.content.encode(), content);
    assert_eq!(r.snapshot.encode(), snapshot);
    assert_eq!(contract(&r, 200), duty);
    let mut inference = Value::Null;
    let mut credential = Value::Null;
    let status = if action == "missing" {
        assert!(approval.is_empty());
        "no current owner statement"
    } else {
        let auth = CellPqContentAuthorizationV4::decode(&approval).unwrap();
        let expected = CellPqContentExpectationV4 {
            authority: CellPqReleaseExpectationV2 {
                network: [8; 32],
                parameters: [9; 32],
                key,
                sequence,
                now,
            },
            content: r.content_pin,
            loader: r.expected().version,
        };
        credential = json!([
            sequence,
            auth.statement().issued_at,
            auth.statement().expires_at,
            signature_id(&approval)
        ]);
        match auth.verify_cached_at_with_pins(&r.content, &store, &expected, &mut budget, &pins) {
            Ok(proof) => {
                assert!(online);
                assert_eq!(proof.content_at(&expected).unwrap(), &r.content);
                inference = infer_once(&r, &store, end);
                "current"
            }
            Err(CellErrorV1::Invalid(reason)) => {
                assert_eq!(action, "expired");
                assert_eq!(reason, "PQ content lifetime");
                reason
            }
            Err(other) => panic!("unexpected native refusal: {other:?}"),
        }
    };
    assert_eq!(after, cache(&store));
    assert_eq!(physical.anchor(end).unwrap(), floor);
    assert!(Instant::now() < end);
    json!({"action":action,"now":now,"empty":empty,"after":after,"state":state,
        "anchor":hex::encode(floor.encode()),"receipt_objects":receipt.objects.len(),
        "contract_bytes":duty.encode(&config_one()).unwrap().len(),
        "content":[content.len(),signature_id(&content)],"snapshot":[snapshot.len(),signature_id(&snapshot)],
        "ledger":ledger,"roster":signature_id(&cpk),"credential":credential,"status":status,
        "rebuild":rebuilt,"total_scans":scan_usage(&budget),"inference":inference})
}

pub fn dispatch() {
    let action = std::env::args().nth(1).unwrap();
    let value = match action.as_str() {
        "transfer" => return main(),
        "issuer" => issuer(),
        "archive" => archive(),
        "missing" | "expired" | "full" | "grant" => {
            restore(&action, std::env::args().nth(2).unwrap().parse().unwrap())
        }
        _ => panic!("unknown mode"),
    };
    println!("{value}");
}
