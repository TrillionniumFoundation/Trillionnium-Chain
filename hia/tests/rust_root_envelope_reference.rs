//! Inert original RootEnvelopeV3 codec observations. No signature verification,
//! signing keys, authority state, apply call, or external effect is involved.
#[allow(dead_code)]
#[path = "rust_root_recovery_checkpoint_reference.rs"]
mod fixture;

use std::io::{self, Write};
use trnm_crypto_primitives::pq_root_v3::RootSignatureV3;
use trnm_release_bundle::root_recovery_v3::{
    ReleaseIntentV3, ReleaseUseV3, RootActionV3, RootEnvelopeV3, RootErrorV3,
    RootPolicyV3, RootStatementV3,
};

const DOMAIN: &[u8] = b"TRNM/RootRecovery/Envelope/v3\0";

fn status(error: RootErrorV3) -> u32 {
    match error {
        RootErrorV3::Context => 9,
        RootErrorV3::Intent => 10,
        error => fixture::status(error),
    }
}

fn publish(name: &str, mode: u8, wire: &[u8], result: Result<Vec<u8>, RootErrorV3>) {
    let (status, expected) = match result {
        Ok(bytes) => (0_u32, bytes),
        Err(error) => (status(error), Vec::new()),
    };
    let mut output = io::stdout().lock();
    output.write_all(&status.to_le_bytes()).unwrap();
    output.write_all(&((wire.len() + 1) as u32).to_le_bytes()).unwrap();
    output.write_all(&(expected.len() as u32).to_le_bytes()).unwrap();
    output.write_all(&(name.len() as u16).to_le_bytes()).unwrap();
    output.write_all(name.as_bytes()).unwrap();
    output.write_all(&[mode]).unwrap();
    output.write_all(wire).unwrap();
    output.write_all(&expected).unwrap();
}

fn decode(name: &str, wire: &[u8]) {
    let observed = RootEnvelopeV3::decode(wire).and_then(|value| {
        let mut out = value.statement.operation_id()?.to_vec();
        let canonical = value.encode()?;
        assert_eq!(canonical, wire);
        out.extend(canonical);
        Ok(out)
    });
    publish(name, 0, wire, observed);
}

fn fixture_wire(value: &RootEnvelopeV3) -> Vec<u8> {
    // A private framing adapter only. Preserve the typed row order exactly;
    // the actual original encode method decides validity and canonical order.
    let statement = value.statement.encode().unwrap();
    let mut out = DOMAIN.to_vec();
    out.extend((statement.len() as u32).to_be_bytes());
    out.extend(statement);
    for rows in [&value.approvals, &value.successor_possessions] {
        out.push(rows.len().try_into().unwrap());
        for row in rows {
            out.extend(row.signer);
            out.extend((row.signature.len() as u32).to_be_bytes());
            out.extend(&row.signature);
        }
    }
    out
}

fn encode(name: &str, value: &RootEnvelopeV3) {
    let wire = fixture_wire(value);
    let observed = value.encode().and_then(|canonical| {
        let mut out = value.statement.operation_id()?.to_vec();
        out.extend(canonical);
        Ok(out)
    });
    publish(name, 1, &wire, observed);
}

fn signatures(count: usize, bias: u8) -> Vec<RootSignatureV3> {
    (0..count).map(|i| {
        let mut signer = [0_u8; 64];
        signer[63] = bias + i as u8 + 1;
        RootSignatureV3 {
            signer,
            signature: vec![0xa5 ^ i as u8; if i % 2 == 0 { 4627 } else { 29792 }],
        }
    }).collect()
}

fn envelope(statement: RootStatementV3) -> RootEnvelopeV3 {
    let count = if statement.action.successor().is_some() { 6 } else { 0 };
    RootEnvelopeV3 { statement, approvals: signatures(4, 0),
        successor_possessions: signatures(count, 16) }
}

fn main() {
    let policy = RootPolicyV3 { roster: fixture::roster(9), expires_at_unix: 65536 };
    let base = RootStatementV3 {
        scope: [1; 64], generation: 1, sequence: 7, predecessor: [2; 64],
        nonce: [3; 32], valid_from_unix: 255, expires_at_unix: 256,
        action: RootActionV3::Rotate { next: policy.clone() },
    };
    let mut originals = Vec::new();
    for (label, kind) in [("normal-install", ReleaseUseV3::Install),
                          ("normal-launch", ReleaseUseV3::Launch),
                          ("normal-final-use", ReleaseUseV3::FinalUse)] {
        let intent = ReleaseIntentV3::from_bytes(kind, b"bundle\0\xff", b"contract", b"artifact", [4;32]).unwrap();
        originals.push((label, envelope(RootStatementV3 {
            action: RootActionV3::Normal { intent }, ..base.clone()
        })));
    }
    originals.push(("rotate", envelope(base.clone())));
    originals.push(("recover", envelope(RootStatementV3 {
        action: RootActionV3::Recover { next: policy.clone() }, ..base.clone()
    })));
    originals.push(("policy-change", envelope(RootStatementV3 {
        action: RootActionV3::PolicyChange { next: policy }, ..base.clone()
    })));
    originals.push(("revoke", envelope(RootStatementV3 {
        action: RootActionV3::Revoke { keys: vec![[0x7f;64],[0x80;64]] }, ..base.clone()
    })));
    for (name, value) in &originals {
        decode(&format!("{name}-canonical"), &value.encode().unwrap());
        let mut shuffled = value.clone();
        shuffled.approvals.reverse();
        if !shuffled.successor_possessions.is_empty() {
            shuffled.successor_possessions.rotate_left(2);
        }
        encode(&format!("{name}-sorted-encode"), &shuffled);
        decode(&format!("{name}-unsorted-decode"), &fixture_wire(&shuffled));
    }

    let normal = originals[0].1.clone();
    let rotate = originals[3].1.clone();
    let normal_wire = normal.encode().unwrap();
    let rotate_wire = rotate.encode().unwrap();
    let statement_size = rotate.statement.encode().unwrap().len();
    let approvals_at = 34 + statement_size;
    let possessions_at = approvals_at + 1 + rotate.approvals.iter().map(|v| 68 + v.signature.len()).sum::<usize>();

    // Enumerate every order of four unequal-length approval records.
    for a in 0..4 {
        for b in 0..4 {
            for c in 0..4 {
                for d in 0..4 {
                    let indices = [a,b,c,d];
                    if indices.iter().enumerate().any(|(i,x)| indices[..i].contains(x)) { continue; }
                    let mut shuffled = normal.clone();
                    shuffled.approvals = indices.map(|i| normal.approvals[i].clone()).to_vec();
                    encode(&format!("permutation-{a}{b}{c}{d}"), &shuffled);
                }
            }
        }
    }
    for shift in 0..6 {
        let mut shuffled = rotate.clone();
        shuffled.successor_possessions.rotate_left(shift);
        encode(&format!("possession-rotation-{shift}"), &shuffled);
    }

    let large_intent = ReleaseIntentV3 { kind: ReleaseUseV3::FinalUse,
        bundle: vec![0xff;8192], contract: vec![0;8192], artifact_sha512: [5;64],
        artifact_size: 64*1024*1024, attempt: [6;32] };
    let mut largest_normal = envelope(RootStatementV3 {
        action: RootActionV3::Normal { intent: large_intent }, ..base.clone()
    });
    for signature in &mut largest_normal.approvals { signature.signature.resize(29792, 0xa5); }
    decode("full-intent-and-signatures", &largest_normal.encode().unwrap());
    encode("full-intent-encode", &largest_normal);
    let mut largest_successor = rotate.clone();
    for signature in largest_successor.approvals.iter_mut().chain(&mut largest_successor.successor_possessions) {
        signature.signature.resize(29792, 0x5a);
    }
    decode("all-ten-long-signatures", &largest_successor.encode().unwrap());
    encode("all-ten-long-signatures-encode", &largest_successor);

    let mut high = normal.clone();
    for (i, signature) in high.approvals.iter_mut().enumerate() { signature.signer = [0x7e+i as u8;64]; }
    high.approvals.reverse();
    encode("unsigned-signer-order", &high);
    decode("unsigned-signer-canonical", &high.encode().unwrap());

    // All malformed-wire classifications below come from the real decoder.
    let mut bad = rotate_wire.clone(); bad[0] ^= 1; decode("domain", &bad);
    bad = rotate_wire.clone(); bad.push(0); decode("trailing", &bad);
    bad = rotate_wire.clone(); bad[30..34].copy_from_slice(&32769_u32.to_be_bytes()); decode("statement-capacity", &bad);
    bad = rotate_wire.clone(); bad[34+107..34+115].fill(0); bad[approvals_at]=0;
    decode("statement-before-signatures", &bad);
    for count in [0,3,5,255] {
        bad = rotate_wire.clone(); bad[approvals_at] = count;
        decode(&format!("approval-count-{count}"), &bad);
    }
    for count in [0,5,7] {
        bad = rotate_wire.clone(); bad[possessions_at] = count;
        decode(&format!("possession-count-{count}"), &bad);
    }
    bad = normal_wire.clone(); *bad.last_mut().unwrap() = 6; decode("no-successor-requires-zero", &bad);
    for cut in [0,1,29,30,33,34,35,34+235,approvals_at,approvals_at+1,
                approvals_at+64,approvals_at+68,approvals_at+69,
                possessions_at,possessions_at+1,rotate_wire.len()-1] {
        decode(&format!("cut-{cut}"), &rotate_wire[..cut]);
    }

    for (label, value) in [
        ("duplicate-approval", {let mut e=rotate.clone();e.approvals[1].signer=e.approvals[0].signer;e}),
        ("zero-approval", {let mut e=rotate.clone();e.approvals[0].signer=[0;64];e}),
        ("duplicate-possession", {let mut e=rotate.clone();e.successor_possessions[1].signer=e.successor_possessions[0].signer;e}),
        ("zero-possession", {let mut e=rotate.clone();e.successor_possessions[0].signer=[0;64];e}),
        ("few-approvals", {let mut e=rotate.clone();e.approvals.pop();e}),
        ("few-possessions", {let mut e=rotate.clone();e.successor_possessions.pop();e}),
    ] {
        encode(&format!("{label}-encode"), &value);
        decode(&format!("{label}-decode"), &fixture_wire(&value));
    }
    for length in [0,1,4626,4628,29791,29793] {
        let mut value = rotate.clone();
        value.approvals[0].signature.resize(length, 0x33);
        encode(&format!("signature-length-{length}-encode"), &value);
        decode(&format!("signature-length-{length}-decode"), &fixture_wire(&value));
    }

    // Decode defers typed shape checks until every vector is read, ordered and
    // exhausted. Typed encode checks the approval shapes before possessions.
    let mut deferred = rotate.clone();
    deferred.approvals[0].signer = [0;64];
    deferred.successor_possessions[0].signature.resize(29793, 0x55);
    decode("zero-approval-before-later-cap-decode", &fixture_wire(&deferred));
    encode("zero-approval-before-later-cap-encode", &deferred);
    deferred = rotate.clone();
    deferred.approvals[0].signature = vec![1];
    deferred.successor_possessions[0].signature.resize(29793, 0x55);
    decode("short-approval-before-later-cap-decode", &fixture_wire(&deferred));
    encode("short-approval-before-later-cap-encode", &deferred);
    deferred = rotate.clone();
    deferred.approvals[1].signer = deferred.approvals[0].signer;
    deferred.approvals[3].signature.resize(29793, 0x55);
    decode("parse-all-before-approval-order", &fixture_wire(&deferred));
    deferred = rotate.clone();
    deferred.approvals[1].signer = deferred.approvals[0].signer;
    deferred.successor_possessions[0].signature.resize(29793, 0x55);
    decode("approval-order-before-possessions", &fixture_wire(&deferred));

    // A codec preserves arbitrary signature bytes. It is deliberately not a
    // cryptographic verifier: a changed signature leaves the statement ID fixed.
    let mut changed = normal.clone(); changed.approvals[0].signature[0] ^= 1;
    decode("signature-byte-is-data", &changed.encode().unwrap());
    changed.statement.nonce[0] ^= 1;
    decode("statement-byte-changes-identity", &changed.encode().unwrap());
}
