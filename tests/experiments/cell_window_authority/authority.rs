//! Temporary, local-only CPV4 publisher and supervised owner view.
include!("windows.rs");

fn input() -> Option<Value> {
    let mut text = String::new();
    io::stdin().read_line(&mut text).unwrap();
    if text.is_empty() {
        None
    } else {
        Some(serde_json::from_str(&text).unwrap())
    }
}
fn emit(v: Value) {
    println!("{v}");
    io::stdout().flush().unwrap();
}
fn field(data: &Value, n: &str) -> u64 {
    data[n].as_u64().unwrap()
}
fn handle(r: &Release, seq: u64) -> String {
    if seq == 1 {
        r.files().1
    } else {
        format!("{}.{}", r.files().1, seq)
    }
}

// Issue one current message on demand. Only public roster and statement
// bytes leave this process. No file ever contains a signing key.
fn issuer(req: &Value) {
    let r = Release::from(&req["owner"]);
    let mut seed = Zeroizing::new([0u8; 32]);
    getrandom::getrandom(&mut seed[..]).unwrap();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
    let pin = CellPqKeyPinV2 {
        key_id,
        spki,
        generation: 1,
        not_before: 120,
        expires_at: 141,
        revoked_at: None,
    };
    let pins = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap();
    let roster = pins.encode();
    assert!(!Path::new(&r.files().0).exists());
    fs::write(r.files().0, &roster).unwrap();
    emit(json!([roster.len(), hex::encode(Sha256::digest(&roster))]));
    let mut sequence = 0;
    let mut last = 0;
    let mut done = false;
    while let Some(event) = input() {
        let now = field(&event, "now");
        let until = field(&event, "until");
        let withdrawn = event["withdrawn"].as_bool().unwrap();
        assert!(!done && now > last && now < until);
        pin.live_at(now).unwrap();
        sequence += 1;
        let auth = CellPqContentAuthorizationV4::sign(
            CellPqContentStatementV4 {
                network: TEST_NETWORK,
                parameters: TEST_PARAMETERS,
                content: bytes(&r.spec["tcv2"]),
                signer_key_id: key_id,
                signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&pin.spki),
                generation: 1,
                sequence,
                issued_at: now,
                expires_at: until,
                withdrawn,
            },
            &key,
        )
        .unwrap();
        let data = auth.encode().unwrap();
        let parsed = CellPqContentAuthorizationV4::decode(&data).unwrap();
        let s = parsed.statement();
        assert_eq!(s.content, bytes(&r.spec["tcv2"]));
        let name = handle(&r, sequence);
        assert!(!Path::new(&name).exists());
        fs::write(name, &data).unwrap();
        emit(json!([
            s.sequence,
            s.issued_at,
            s.expires_at,
            s.withdrawn,
            data.len(),
            hex::encode(Sha256::digest(&data))
        ]));
        last = now;
        done = withdrawn;
    }
    assert_eq!(sequence, 3);
}

fn status(e: CellErrorV1) -> &'static str {
    match e {
        CellErrorV1::Invalid("PQ content lifetime") => "lifetime",
        CellErrorV1::Invalid("PQ content observed lifetime") => "observed-expiry",
        CellErrorV1::Invalid("PQ content withdrawn") => "withdrawn",
        CellErrorV1::Invalid("PQ Cell key expired/revoked") => "key-expiry",
        CellErrorV1::Invalid("PQ content owner context") => "new-sequence",
        _ => panic!("unexpected native result: {e}"),
    }
}

fn infer_selected(
    r: &Release,
    version: &CellVersionManifestV1,
    store: &CellStoreV1,
    owner: &mut CellAdoptionOwnerV1,
    snapshot: &CellAdoptionSnapshotV1,
    end: Instant,
) -> Value {
    let limits = r.limits(end);
    let bound = CellResidencyConfigV1 {
        max_resident_bytes: limits.max_payload_bytes,
        max_resident_closures: 2,
        max_chunk_references: limits.max_chunks as usize,
    };
    let mut pool = CellResidencyV1::new(bound).unwrap();
    pool.prepare_cached(store, version.model().closure(), &r.model, end, &LIVE)
        .unwrap();
    pool.prepare_cached(store, version.environment(), &r.env, end, &LIVE)
        .unwrap();
    let ticket = pool
        .admit_local_version(
            bytes(&r.spec["anchor"]["tx"]),
            version,
            &r.expected(),
            bound,
            end,
            &LIVE,
        )
        .unwrap();
    let guard = CellAdoptionUseV1 {
        owner,
        snapshot,
        execution: &execution(&r.spec["anchor"]),
    };
    let answer = ticket
        .with_selected(ticket.task_id(), &r.expected(), guard, |view| {
            r.evaluate(view)
        })
        .unwrap();
    let u = ticket.usage();
    assert_eq!(
        (
            u.unique_payload_bytes,
            u.unique_chunks,
            u.chunk_references,
            u.resident_closures
        ),
        (10204, 5, 5, 2)
    );
    answer
}

fn access(op: &str, req: &Value) -> Value {
    let end = Instant::now() + Duration::from_secs(15);
    let floor = CellAdoptionSnapshotV1::decode(&wire(&req["floor"])).unwrap();
    let r = Release::from(&req["chosen"]);
    let parent = Release::from(&req["parent"]);
    let store = CellStoreV1::open_read_only(Path::new("receiver/cas.sqlite")).unwrap();
    let path = std::env::current_dir().unwrap().join("adoption.db");
    let mut owner = CellAdoptionOwnerV1::open(&path, &policy(&parent), &floor).unwrap();
    let current = r.content.version().commitment();
    assert_eq!(owner.snapshot().unwrap(), floor);
    if op != "decide" {
        assert_eq!(floor.selected(), Some(current));
    }
    let now = field(req, "now");
    let sequence = field(req, "sequence");
    let raw = fs::read(r.files().0).unwrap();
    assert_eq!(hex::encode(Sha256::digest(&raw)), req["roster"]);
    let pins = CellPqKeyPinsV2::decode(&raw).unwrap();
    let key = pins.pins().next().unwrap();
    let document = fs::read(handle(&r, sequence)).unwrap();
    assert_eq!(hex::encode(Sha256::digest(&document)), req["statement"]);
    let auth = CellPqContentAuthorizationV4::decode(&document).unwrap();
    let context = |at, seq| CellPqContentExpectationV4 {
        authority: CellPqReleaseExpectationV2 {
            network: TEST_NETWORK,
            parameters: TEST_PARAMETERS,
            key,
            sequence: seq,
            now: at,
        },
        loader: r.expected(),
        content: bytes(&r.spec["tcv2"]),
    };
    let expected = context(now, sequence);
    let mut budget = CellContentReadSessionV2::new(r.limits(end), 1).unwrap();
    let check = auth.verify_cached_at_with_pins(&r.content, &store, &expected, &mut budget, &pins);
    let u = budget.usage();
    let usage = json!([
        u.attempted_scans,
        u.reserved_payload_bytes,
        u.reserved_chunks
    ]);
    let proof = match check {
        Ok(p) => p,
        Err(e) => {
            assert_eq!(owner.snapshot().unwrap(), floor);
            return json!({"status":status(e),"usage":usage,"revision":floor.revision(),"cache":cache(&store),"value":null});
        }
    };
    let version = proof.content_at(&expected).unwrap().version();
    let value = match op {
        "decide" => {
            let kind = if req["rollback"] == true {
                CellAdoptionActionV1::Rollback
            } else {
                CellAdoptionActionV1::Adopt
            };
            let receipt = owner
                .decide(
                    bytes(&req["request"]),
                    &floor,
                    kind,
                    current,
                    bytes(&req["review"]),
                )
                .unwrap();
            assert_eq!(receipt.after().selected(), Some(current));
            json!([
                hex::encode(receipt.after().encode()),
                hex::encode(receipt.evidence_set_commitment())
            ])
        }
        "read" => infer_selected(&r, version, &store, &mut owner, &floor, end),
        "held" => {
            // The parent process advances its logical clock once and supplies the
            // current expected sequence. Recheck the original observation and the
            // old choice separately. Neither probe executes inference.
            emit(
                json!({"ready":now,"sequence":sequence,"usage":usage,"revision":floor.revision()}),
            );
            let update = input().unwrap();
            let next = field(&update, "now");
            let next_seq = field(&update, "sequence");
            assert_eq!(next, now + 1);
            assert!(next_seq >= sequence);
            let later = match proof.content_at(&context(next, next_seq)) {
                Ok(v) => {
                    assert_eq!(v.version().commitment(), current);
                    "current"
                }
                Err(e) => status(e),
            };
            let mut called = false;
            let guard = owner.with_selected_commitment_guard(
                &floor,
                current,
                &execution(&r.spec["anchor"]),
                || {
                    called = true;
                    Ok(())
                },
            );
            match guard {
                Ok(()) => assert!(called),
                Err(CellErrorV1::Invalid("adoption selected use snapshot")) => assert!(!called),
                Err(e) => panic!("unexpected selection: {e}"),
            }
            json!([later, called, next_seq])
        }
        _ => unreachable!(),
    };
    assert!(Instant::now() < end);
    let selected = owner.snapshot().unwrap();
    if op == "read" {
        assert_eq!(selected, floor);
    }
    json!({"status":"current","usage":usage,"revision":selected.revision(),"cache":cache(&store),"value":value})
}

fn main() {
    let req = input().unwrap();
    let op = std::env::args().nth(1).unwrap();
    match op.as_str() {
        "issuer" => issuer(&req),
        "source" => serve(&req),
        "fetch" => emit(receive(&req, &Release::from(&req["owner"]))),
        "catalog" => emit(operate("catalog", &req)),
        "decide" | "held" | "read" => emit(access(&op, &req)),
        _ => unreachable!(),
    }
}
