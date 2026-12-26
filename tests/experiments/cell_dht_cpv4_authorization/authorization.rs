//! Synthetic CPV4 statements with independently supplied owner expectations.
//! Separate issuer and read-only observer. No application or production key inputs.
use serde_json::{json, Value};
use std::{
    fs,
    io::{self, Write},
    path::Path,
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_data_availability::cell::{pq::*, *};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;

const NETWORK: [u8; 32] = [8; 32];
const PARAMETERS: [u8; 32] = [9; 32];

fn bytes<const N: usize>(v: &Value) -> [u8; N] {
    hex::decode(v.as_str().unwrap())
        .unwrap()
        .try_into()
        .unwrap()
}

fn save(name: &str, data: &[u8]) {
    fs::File::create_new(name).unwrap().write_all(data).unwrap();
}

fn issue(input: &Value) -> Value {
    // Ephemeral per trial. Nothing reads an existing signing key or saves the seed.
    let mut seed = Zeroizing::new([0u8; 32]);
    getrandom::getrandom(&mut seed[..]).unwrap();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    let signing_key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
    let pin = CellPqKeyPinV2 {
        key_id,
        spki,
        generation: 2,
        not_before: 100,
        expires_at: 250,
        revoked_at: None,
    };
    let roster = CellPqKeyPinsV2::new(vec![pin.clone()]).unwrap();
    save("roster.bin", &roster.encode());
    let mut entries = vec![];
    for (name, sequence, issued_at, expires_at, withdrawn) in [
        ("a", 1, 110, 130, false),
        ("b", 2, 150, 200, false),
        ("b", 3, 180, 200, true),
    ] {
        let statement = CellPqContentStatementV4 {
            network: NETWORK,
            parameters: PARAMETERS,
            content: bytes(&input[name]),
            signer_key_id: pin.key_id,
            signer_spki_sha512: CellPqContentStatementV4::signer_commitment(&pin.spki),
            generation: pin.generation,
            sequence,
            issued_at,
            expires_at,
            withdrawn,
        };
        let auth = CellPqContentAuthorizationV4::sign(statement.clone(), &signing_key).unwrap();
        let wire = auth.encode().unwrap();
        assert_eq!(
            CellPqContentAuthorizationV4::decode(&wire)
                .unwrap()
                .statement(),
            &statement
        );
        save(&format!("statement-{sequence}.bin"), &wire);
        entries.push(
            json!({"name":name,"sequence":sequence,"issued_at":issued_at,
            "expires_at":expires_at,"withdrawn":withdrawn,"bytes":wire.len(),
            "tcv2":hex::encode(statement.content)}),
        );
    }
    json!(entries)
}

fn loader(
    key: CellDigestV1,
    generation: u64,
    model: bool,
    runtime: CellDigestV1,
) -> CellLoaderContextV1 {
    CellLoaderContextV1 {
        closure_id: key,
        context: CellContextV1 {
            family: "local-cell-retrieval".into(),
            base: [1; 32],
            parent: [2; 32],
            tokenizer: [3; 32],
            layout: [4; 32],
            runtime,
        },
        selected_generation: generation,
        loader_profile: [if model { 7 } else { 6 }; 32],
        required_roles: vec![if model {
            CellFileRoleV1::Base
        } else {
            CellFileRoleV1::Configuration
        }],
        max_payload_bytes: 32769,
        max_chunks: 3,
    }
}

fn reason(err: CellErrorV1) -> &'static str {
    match err {
        CellErrorV1::Invalid(s) => s,
        _ => panic!("unexpected non-policy failure"),
    }
}

fn check(input: &Value) -> Value {
    let deadline = Instant::now() + Duration::from_secs(10);
    let owner = &input["owner"];
    let content =
        CellVersionContentV2::decode(&hex::decode(owner["content"].as_str().unwrap()).unwrap())
            .unwrap();
    let pins = CellPqKeyPinsV2::decode(&fs::read("roster.bin").unwrap()).unwrap();
    assert_eq!(pins.pins().count(), 1);
    let key = pins.pins().next().unwrap();
    let model = loader(
        bytes(&owner["model"]),
        owner["generation"].as_u64().unwrap(),
        true,
        bytes(&owner["environment"]),
    );
    let env = loader(bytes(&owner["environment"]), 1, false, [5; 32]);
    let sequence = input["sequence"].as_u64().unwrap();
    let now = input["now"].as_u64().unwrap();
    let mut expected = CellPqContentExpectationV4 {
        authority: CellPqReleaseExpectationV2 {
            network: NETWORK,
            parameters: PARAMETERS,
            key,
            sequence,
            now,
        },
        loader: CellVersionLoaderContextV1 {
            commitment: bytes(&owner["tcv1"]),
            model: &model,
            environment: &env,
        },
        content: bytes(&owner["tcv2"]),
    };
    let auth = CellPqContentAuthorizationV4::decode(
        &fs::read(format!("statement-{sequence}.bin")).unwrap(),
    )
    .unwrap();
    assert_eq!(auth.statement().content, content.commitment());
    assert_eq!(auth.statement().sequence, sequence);
    let store = CellStoreV1::open_read_only(Path::new("../client/cas.sqlite")).unwrap();
    let snapshot = || {
        let u = store.cache_usage().unwrap();
        json!({"files":u.manifest_rows,"chunks":u.chunk_rows,"logical":u.logical_bytes})
    };
    let before = snapshot();
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline,
            max_payload_bytes: 49170,
            max_chunks: 5,
        },
        1,
    )
    .unwrap();
    let mut current = None;
    let mut advanced = Value::Null;
    let state = match auth.verify_cached_at_with_pins(&content, &store, &expected, &mut scan, &pins)
    {
        Ok(verified) => {
            assert_eq!(verified.content_at(&expected).unwrap(), &content);
            assert_eq!(verified.usage(), scan.usage());
            current = Some(true);
            // Observe the same proof at the next normal policy boundary, without a second scan.
            if let Some(next) = input["advance"].as_array() {
                expected.authority.now = next[0].as_u64().unwrap();
                expected.authority.sequence = next[1].as_u64().unwrap();
                assert!(expected.authority.now > now && expected.authority.sequence >= sequence);
                let result = match verified.content_at(&expected) {
                    Ok(value) => {
                        assert_eq!(value, &content);
                        "current"
                    }
                    Err(err) => reason(err),
                };
                advanced = json!([expected.authority.now, expected.authority.sequence, result]);
            }
            "current"
        }
        Err(err) => reason(err),
    };
    let u = scan.usage();
    assert_eq!(before, snapshot());
    assert!(Instant::now() < deadline);
    json!({"sequence":sequence,"now":now,"status":state,"content_at":current,
        "advanced":advanced,"scan":[u.attempted_scans,u.reserved_payload_bytes,u.reserved_chunks],
        "cas":before})
}

fn main() {
    let input: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let result = match std::env::args().nth(1).as_deref() {
        Some("issue") => issue(&input),
        Some("check") => check(&input),
        _ => panic!("expected issue or check"),
    };
    println!("{}", result);
}
