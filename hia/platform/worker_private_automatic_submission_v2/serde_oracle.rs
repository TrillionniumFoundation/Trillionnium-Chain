// Qualification transport only. The unchanged original prefix, declarations,
// and fn code(&anyhow::Error) are inserted ahead of this driver by the gate.
// The factory receives classified values and the same native decoded string;
// no original row or journal bytes are passed to that factory.
use std::io::{self, BufRead, Write};
#[path = "serde_error.rs"]
mod serde_error;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct DiagnosticRequest {
    name: String,
    request_hex: String,
    status: u64,
    result_hex: String,
}

struct ReplayArguments<'a> {
    task: u64,
    worker: &'a str,
    result: &'a str,
    proposed: &'a str,
    history: &'a [u8],
}

fn diagnostic_word(raw: &[u8], offset: usize) -> u64 {
    let end = offset.checked_add(8).expect("word extent overflow");
    u64::from_le_bytes(
        raw.get(offset..end)
            .expect("truncated qualification word")
            .try_into()
            .unwrap(),
    )
}

fn diagnostic_usize(raw: &[u8], offset: usize) -> usize {
    usize::try_from(diagnostic_word(raw, offset)).expect("qualification extent exceeds host size")
}

fn replay_arguments(raw: &[u8]) -> ReplayArguments<'_> {
    assert!(
        raw.len() >= 48,
        "truncated WARPQ001 qualification transport"
    );
    assert_eq!(&raw[..8], b"WARPQ001");
    let worker_end = 48usize.checked_add(diagnostic_usize(raw, 16)).unwrap();
    let result_end = worker_end.checked_add(diagnostic_usize(raw, 24)).unwrap();
    let proposed_end = result_end.checked_add(diagnostic_usize(raw, 32)).unwrap();
    let end = proposed_end.checked_add(diagnostic_usize(raw, 40)).unwrap();
    assert_eq!(end, raw.len(), "WARPQ001 qualification extent differs");
    ReplayArguments {
        task: diagnostic_word(raw, 8),
        worker: std::str::from_utf8(&raw[48..worker_end]).unwrap(),
        result: std::str::from_utf8(&raw[worker_end..result_end]).unwrap(),
        proposed: std::str::from_utf8(&raw[result_end..proposed_end]).unwrap(),
        history: &raw[proposed_end..end],
    }
}

fn serde_observation(error: &serde_json::Error) -> serde_json::Value {
    serde_json::json!({
        "display": error.to_string(),
        "debug": format!("{error:?}"),
        "category": format!("{:?}", error.classify()),
        "line": error.line(), "column": error.column(),
        "io_error_kind": error.io_error_kind().map(|kind| format!("{kind:?}")),
        "source": std::error::Error::source(error).map(ToString::to_string),
        "is_data": error.is_data(), "is_syntax": error.is_syntax(),
        "is_eof": error.is_eof(), "is_io": error.is_io(),
    })
}

fn anyhow_observation(error: &anyhow::Error) -> serde_json::Value {
    serde_json::json!({
        "status": code(error), "display": error.to_string(),
        "alternate_display": format!("{error:#}"),
        // Preserve actual Anyhow Debug including any enabled backtrace.
        "debug": format!("{error:?}"),
        "chain": error.chain().map(ToString::to_string).collect::<Vec<_>>(),
        "root_cause": error.root_cause().to_string(),
        "serde_downcast": error.downcast_ref::<serde_json::Error>().map(serde_observation),
        "root_serde_downcast": error.root_cause().downcast_ref::<serde_json::Error>().map(serde_observation),
    })
}

fn success_observation(prior: Option<&str>) -> serde_json::Value {
    if let Some(salt) = prior {
        assert_eq!(salt.len(), 64);
        assert!(salt.bytes().all(|byte| byte.is_ascii_hexdigit()));
    }
    serde_json::json!({"status": 0, "decision": u64::from(prior.is_some()), "retained_salt": prior})
}

fn native_success(raw: &[u8]) -> serde_json::Value {
    assert_eq!(raw.len(), 80, "success published extent differs");
    assert_eq!(&raw[..8], b"WARPD002");
    match diagnostic_word(raw, 8) {
        0 => {
            assert!(raw[16..].iter().all(|byte| *byte == 0));
            success_observation(None)
        }
        1 => success_observation(Some(std::str::from_utf8(&raw[16..]).unwrap())),
        _ => panic!("invalid native replay decision"),
    }
}

fn native_serde_error(raw: &[u8], history: &[u8]) -> (serde_json::Error, serde_json::Value) {
    assert!(raw.len() >= 320, "truncated WARDS002");
    assert_eq!(&raw[..8], b"WARDS002");
    assert_eq!(diagnostic_usize(raw, 8), raw.len());
    let row_number = diagnostic_usize(raw, 16);
    let row_offset = diagnostic_usize(raw, 24);
    let row_bytes = diagnostic_usize(raw, 32);
    let history_bytes = diagnostic_usize(raw, 40);
    let payload_len = diagnostic_usize(raw, 48);
    let active_field = diagnostic_word(raw, 56);
    assert_eq!(history_bytes, history.len());
    assert!(history_bytes <= usize::try_from(MAX_LOG_BYTES).unwrap());
    assert!(!history.is_empty() && history.last() == Some(&b'\n'));
    assert!(std::str::from_utf8(history).is_ok());
    assert!(row_number >= 1 && row_bytes > 0);
    let row_end = row_offset.checked_add(row_bytes).unwrap();
    assert!(
        row_end < history_bytes,
        "diagnostic row extends past complete history"
    );
    assert!(row_offset == 0 || history[row_offset - 1] == b'\n');
    assert!(!history[row_offset..row_end].contains(&b'\n'));
    assert_eq!(
        row_number,
        1 + history[..row_offset]
            .iter()
            .filter(|byte| **byte == b'\n')
            .count(),
        "diagnostic row number differs from its actual byte extent"
    );
    match history[row_end] {
        b'\n' => {}
        b'\r' => assert_eq!(history.get(row_end + 1), Some(&b'\n')),
        _ => panic!("diagnostic row lost its LF or one stripped CR"),
    }
    assert_eq!(320usize.checked_add(payload_len).unwrap(), raw.len());
    let header = &raw[64..320];
    assert_eq!(&header[..8], b"WJSUBD01");
    assert_eq!(diagnostic_word(header, 8), 256);
    assert!(header[96..].iter().all(|byte| *byte == 0));
    let code = diagnostic_word(header, 40);
    let category = match code {
        1..=4 => 3,
        5..=19 => 1,
        40..=46 => 2,
        _ => panic!("unknown native SubmissionRecord error"),
    };
    assert_eq!(diagnostic_word(header, 32), category);
    assert_eq!(diagnostic_word(header, 16), 1);
    let column = diagnostic_usize(header, 24);
    assert!(column > 0 && column <= row_bytes);
    let kind = diagnostic_word(header, 48);
    let bits = diagnostic_word(header, 56);
    let begin = diagnostic_usize(header, 64);
    let end = diagnostic_usize(header, 72);
    assert!(begin <= end && end <= row_bytes);
    let field = diagnostic_word(header, 80);
    let sequence_len = diagnostic_usize(header, 88);
    match code {
        40 | 41 => assert_eq!(active_field, field),
        44 | 45 => assert!(matches!(active_field, 1 | 3)),
        46 => assert!(matches!(active_field, 2 | 4..=8)),
        _ => assert_eq!(active_field, u64::MAX),
    }
    if code < 43 {
        assert_eq!((begin, end, kind, bits), (0, 0, 0, 0));
    }
    let unexpected_str = if kind == 6 {
        assert!(matches!(code, 43 | 44));
        assert_eq!(usize::try_from(bits).unwrap(), payload_len);
        assert!(end - begin >= 2 && payload_len <= end - begin - 2);
        // Empty decoded strings remain Some(""). No source JSON token is
        // parsed or decoded by this bridge.
        Some(std::str::from_utf8(&raw[320..]).unwrap())
    } else {
        assert_eq!(
            payload_len, 0,
            "non-string diagnostic leaked a scratch payload"
        );
        None
    };
    let diagnostic = serde_error::SubmissionDiagnostic {
        line: diagnostic_usize(header, 16),
        column,
        code,
        kind,
        bits,
        field,
        sequence_len,
        unexpected_str,
    };
    let error = serde_error::original_submission_error(&diagnostic)
        .expect("native classified error must belong to the original row domain");
    let transport = serde_json::json!({
        "row_number": row_number, "row_history_offset": row_offset,
        "row_bytes": row_bytes, "history_bytes": history_bytes,
        "payload_len": payload_len, "active_field": active_field,
        "code": code, "category": category, "kind": kind, "bits": bits,
        "token_begin": begin, "token_end": end, "field": field,
        "sequence_len": sequence_len, "decoded_utf8": unexpected_str,
    });
    (error, transport)
}

fn main() -> io::Result<()> {
    let input = io::stdin();
    let mut output = io::BufWriter::new(io::stdout().lock());
    for line in input.lock().lines() {
        let line = line?;
        let request: DiagnosticRequest =
            serde_json::from_str(&line).expect("invalid qualification JSON transport");
        assert!(
            !request.name.is_empty(),
            "qualification case has no identity"
        );
        let raw = hex::decode(&request.request_hex).expect("invalid request hex transport");
        let response = hex::decode(&request.result_hex).expect("invalid result hex transport");
        let arguments = replay_arguments(&raw);
        // This is the one unchanged original-prefix invocation. Native
        // classified values never control or replace its branch selection.
        let original_result = observe_prefix(
            arguments.task,
            arguments.worker,
            arguments.result,
            arguments.proposed,
            arguments.history.to_vec(),
        );
        let (original, original_error) = match original_result {
            Ok(prior) => (success_observation(prior.as_deref()), None),
            Err(error) => {
                let status = code(&error);
                let observation = anyhow_observation(&error);
                let compared = if status == 8 {
                    assert!(error.downcast_ref::<serde_json::Error>().is_some());
                    observation.clone()
                } else {
                    // The retained prefix ABI exposes status for these
                    // unrelated errors. Do not manufacture candidate Rust
                    // error objects or copy the original message into them.
                    serde_json::json!({"status": status})
                };
                (compared, Some(observation))
            }
        };
        let (candidate, native_transport) = match request.status {
            0 => (native_success(&response), None),
            8 => {
                let (error, transport) = native_serde_error(&response, arguments.history);
                let error = anyhow::Error::new(error).context("invalid submission log row");
                assert_eq!(code(&error), 8);
                (anyhow_observation(&error), Some(transport))
            }
            status => {
                assert!(response.is_empty(),
                    "non-diagnostic failure published output; complete canaries belong to native observer");
                (serde_json::json!({"status": status}), None)
            }
        };
        let equal = original == candidate;
        let observation = serde_json::json!({
            "name": request.name,
            "original": original,
            "candidate": candidate,
            "original_error_observation": original_error,
            "native_diagnostic_transport": native_transport,
            "equal": equal,
            "full_serde_public_observations_compared": request.status == 8,
            "no_original_history_passed_to_factory": true,
        });
        // Retain both sides even when the equality assertion fails. No
        // traceback, category, position, or context difference is normalized.
        writeln!(output, "{observation}")?;
        output.flush()?;
        assert!(
            equal,
            "original/native replay observation differs for {}",
            request.name
        );
    }
    output.flush()
}
