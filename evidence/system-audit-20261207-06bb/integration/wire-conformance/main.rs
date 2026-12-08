//! Isolated exact-schema conformance probe, not a daemon or effect adapter.
//! Only the original WireAck derive boundary is included unchanged. Full ACK
//! digest/status validation, HTTP, owner state and native Node are out of scope.
use serde::Deserialize;
use std::process::ExitCode;

#[cfg(not(feature = "permissive-negative-control"))]
include!("wire_ack_original.rs");
#[cfg(feature = "permissive-negative-control")]
include!("wire_ack_mutant.rs");

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1);
    let path = args.next().expect("one cases.json path is required");
    assert!(args.next().is_none());
    let raw = std::fs::read(path).expect("read exact fixture bytes");
    let cases: serde_json::Value = serde_json::from_slice(&raw).expect("fixture JSON");
    let mut mismatches = 0;
    let mut count = 0;
    for case in cases["cases"].as_array().expect("fixture cases") {
        count += 1;
        let expected = case["expected_schema_decode"].as_bool().expect("expected decode");
        let wire_bytes = case["wire"].as_str().expect("raw wire string").as_bytes();
        // This is the exact generic serde operation at original source line 512.
        let parsed: Result<WireAck, _> = serde_json::from_slice(wire_bytes);
        let accepted = parsed.is_ok();
        let error = match parsed {
            Ok(ack) => {
                // Read all fields without claiming semantic ACK validation.
                let _ = (ack.effect_key, ack.payload_sha256,
                         ack.provider_operation_id_sha256, ack.status);
                None
            }
            Err(error) => Some(error.to_string()),
        };
        if accepted != expected {
            mismatches += 1;
        }
        println!("{}", serde_json::json!({
            "case": case["id"], "fixture_origin": case["origin"],
            "expected_schema_decode": expected, "actual_schema_decode": accepted,
            "error": error, "production_activation": false
        }));
    }
    println!("{}", serde_json::json!({
        "schema": "hepta-wire-schema-audit-summary-v1", "cases": count,
        "mismatches": mismatches,
        "injected_permissive_mutation": cfg!(feature = "permissive-negative-control"),
        "scope": "WireAck serde decoding only; synthetic fixtures; no Node or daemon run",
        "production_activation": false
    }));
    if mismatches == 0 { ExitCode::SUCCESS } else { ExitCode::from(1) }
}
