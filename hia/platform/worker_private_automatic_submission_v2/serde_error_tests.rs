//! Actual original-derived SubmissionRecord comparisons.
//!
//! The qualification driver supplies crate::SubmissionRecord by extracting its
//! complete unchanged declaration, including the Serialize/Deserialize derive,
//! from the retained original main.rs. No replacement business parser is used.

use super::*;
use crate::SubmissionRecord;

const VALUES: [&str; 9] = [
    "0",
    "7",
    "\"worker\"",
    "null",
    "\"c\"",
    "\"r\"",
    "\"s\"",
    "\"commit\"",
    "\"reveal\"",
];

fn diagnostic(code: u64) -> SubmissionDiagnostic<'static> {
    SubmissionDiagnostic {
        line: 1,
        column: 1,
        code,
        kind: 0,
        bits: 0,
        field: NO_FIELD,
        sequence_len: 0,
        unexpected_str: None,
    }
}

fn record_except(omit: Option<usize>) -> String {
    let fields: Vec<_> = FIELDS
        .iter()
        .enumerate()
        .filter(|(index, _)| omit != Some(*index))
        .map(|(index, name)| format!("\"{name}\":{}", VALUES[index]))
        .collect();
    format!("{{{}}}", fields.join(","))
}

fn same_error(original: serde_json::Error, actual: serde_json::Error) {
    assert_eq!(actual.to_string(), original.to_string());
    assert_eq!(format!("{actual:?}"), format!("{original:?}"));
    assert_eq!(actual.classify(), original.classify());
    assert_eq!(
        (actual.line(), actual.column()),
        (original.line(), original.column())
    );
    assert_eq!(actual.io_error_kind(), original.io_error_kind());
    assert_eq!(actual.is_data(), original.is_data());
    assert_eq!(actual.is_syntax(), original.is_syntax());
    assert_eq!(actual.is_eof(), original.is_eof());
    assert_eq!(actual.is_io(), original.is_io());
    assert_eq!(
        std::error::Error::source(&actual).map(ToString::to_string),
        std::error::Error::source(&original).map(ToString::to_string)
    );
    let original = anyhow::Error::new(original).context("invalid submission log row");
    let actual = anyhow::Error::new(actual).context("invalid submission log row");
    assert_eq!(format!("{actual:#}"), format!("{original:#}"));
    assert_eq!(
        actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
        original
            .chain()
            .map(ToString::to_string)
            .collect::<Vec<_>>()
    );
    let actual = actual.downcast_ref::<serde_json::Error>().unwrap();
    let original = original.downcast_ref::<serde_json::Error>().unwrap();
    assert_eq!(actual.to_string(), original.to_string());
    assert_eq!(format!("{actual:?}"), format!("{original:?}"));
    assert_eq!(actual.classify(), original.classify());
    assert_eq!(
        (actual.line(), actual.column()),
        (original.line(), original.column())
    );
}

fn compare(input: &str, mut data: SubmissionDiagnostic<'_>) {
    let original = serde_json::from_str::<SubmissionRecord>(input)
        .expect_err("the actual original fixture must reject");
    data.line = original.line();
    data.column = original.column();
    let expected_category = match data.code {
        1..=4 => serde_json::error::Category::Eof,
        5..=19 => serde_json::error::Category::Syntax,
        40..=46 => serde_json::error::Category::Data,
        _ => panic!("bad test diagnostic"),
    };
    assert_eq!(original.classify(), expected_category, "{input:?}");
    let actual = original_submission_error(&data)
        .unwrap_or_else(|reason| panic!("code {} original {original:?}: {reason}", data.code));
    same_error(original, actual);
}

#[test]
fn all_reachable_syntax_and_eof_codes_match_original_derive() {
    let complete = format!("[{}]", VALUES.join(","));
    let trailing = format!("{complete}x");
    let samples = [
        (1, "["),
        (2, "{"),
        (3, "\""),
        (4, " "),
        (5, "{\"\"0"),
        (6, "[0x"),
        (7, "{\"\":0x"),
        (8, "nx"),
        (9, "x"),
        (10, "\"\\x"),
        (11, "01"),
        (12, "[-"),
        (14, "\"\u{1}"),
        (15, "{1"),
        (16, "\"\\udc00"),
        (17, "[0,]"),
        (18, trailing.as_str()),
        (19, "\"\\ud800x"),
    ];
    for (code, input) in samples {
        compare(input, diagnostic(code));
        compare(&format!(" \t \r{input}"), diagnostic(code));
    }
    // u128 negative-sign failures can precede a five-byte float-overflow
    // fragment; retain every original NumberOutOfRange spelling and position.
    for input in [
        "[-",
        "{\"ts_unix_ms\":-",
        "{\"ts_unix_ms\":340282366920938463463374607431768211456}",
        "1e999",
    ] {
        compare(input, diagnostic(12));
    }
}

#[test]
fn missing_duplicate_and_sequence_errors_match_original_derive() {
    // Omitted nonce really succeeds; it must never be manufactured as missing.
    let omitted_nonce = record_except(Some(3));
    let admitted = serde_json::from_str::<SubmissionRecord>(&omitted_nonce).unwrap();
    assert!(admitted.nonce.is_none());
    assert!(!serde_json::to_vec(&admitted).unwrap().is_empty());
    for index in [0, 1, 2, 4, 5, 6, 7, 8] {
        let mut data = diagnostic(40);
        data.field = index as u64;
        compare(&record_except(Some(index)), data);
    }
    for (index, name) in FIELDS.iter().enumerate() {
        for suffix in [":null}", "}", " ", ":\u{1}", ":\"\\q\"}"] {
            let input = format!("{{\"{name}\":{},\"{name}\"{suffix}", VALUES[index]);
            let mut data = diagnostic(41);
            data.field = index as u64;
            compare(&input, data);
        }
    }
    for length in 0..VALUES.len() {
        let input = format!("[{}]", VALUES[..length].join(","));
        let mut data = diagnostic(42);
        data.sequence_len = length;
        compare(&input, data);
    }
}

fn token_payload(token: &str) -> (u64, u64, Option<String>) {
    match serde_json::from_str::<serde_json::Value>(token).unwrap() {
        serde_json::Value::Null => (1, 0, None),
        serde_json::Value::Bool(value) => (2, u64::from(value), None),
        serde_json::Value::Number(value) if value.is_u64() => (3, value.as_u64().unwrap(), None),
        serde_json::Value::Number(value) if value.is_i64() => {
            (4, value.as_i64().unwrap() as u64, None)
        }
        serde_json::Value::Number(value) => (5, value.as_f64().unwrap().to_bits(), None),
        serde_json::Value::String(value) => (6, value.len() as u64, Some(value)),
        serde_json::Value::Array(_) => (7, 0, None),
        serde_json::Value::Object(_) => (8, 0, None),
    }
}

#[test]
fn typed_numbers_null_boolean_and_container_diagnostics_match_original() {
    let tokens = [
        "null",
        "true",
        "false",
        "0",
        "18446744073709551615",
        "-1",
        "-9223372036854775808",
        "-0",
        "0.0",
        "-0.0",
        "1e20",
        "1e-20",
        "1.7976931348623157e308",
        "4.9406564584124654e-324",
        "-4.9406564584124654e-324",
        "18446744073709551616",
        "-9223372036854775809",
        "1e-999",
        "[]",
        "{}",
    ];
    for token in tokens {
        let (kind, bits, decoded) = token_payload(token);
        let base = SubmissionDiagnostic {
            kind,
            bits,
            unexpected_str: decoded.as_deref(),
            ..diagnostic(43)
        };
        if !matches!(kind, 7 | 8) {
            compare(token, base);
        }
        if kind != 3 {
            let code = if kind == 4 { 45 } else { 44 };
            compare(
                &format!("{{\"task_id\":{token}}}"),
                SubmissionDiagnostic { code, ..base },
            );
            if kind != 1 {
                compare(
                    &format!("{{\"nonce\":{token}}}"),
                    SubmissionDiagnostic { code, ..base },
                );
            }
        }
        compare(
            &format!("{{\"worker\":{token}}}"),
            SubmissionDiagnostic { code: 46, ..base },
        );
    }
}

#[test]
fn unexpected_strings_keep_unicode_controls_and_original_debug_escaping() {
    let mut all_controls: String = (0..=0x9f).filter_map(char::from_u32).collect();
    all_controls.push_str("汉🙂\u{2028}\u{2029}\u{feff}\u{10ffff}");
    let values = [
        String::new(),
        "plain".to_owned(),
        "\"\\\n\r\t\u{0}\u{1f}".to_owned(),
        "message at line 77 column 88".to_owned(),
        "invalid type: string \"x\", expected u64 at line 3 column 9".to_owned(),
        all_controls,
        "汉🙂\\\" at line 2 column 3".repeat(37),
    ];
    for value in values {
        let encoded = serde_json::to_string(&value).unwrap();
        let base = SubmissionDiagnostic {
            kind: 6,
            bits: value.len() as u64,
            unexpected_str: Some(&value),
            ..diagnostic(43)
        };
        compare(&encoded, base);
        compare(
            &format!("{{\"task_id\":{encoded}}}"),
            SubmissionDiagnostic { code: 44, ..base },
        );
        compare(
            &format!("{{\"nonce\":{encoded}}}"),
            SubmissionDiagnostic { code: 44, ..base },
        );
    }
}

#[test]
fn synthetic_position_preserves_original_byte_columns_without_original_input() {
    for spaces in [0, 1, 17, 255, 4096] {
        let input = format!("{}null", " ".repeat(spaces));
        compare(
            &input,
            SubmissionDiagnostic {
                kind: 1,
                ..diagnostic(43)
            },
        );
        let input = format!(
            "{}{{\"ts_unix_ms\":0,\"task_id\":\"汉🙂\\u0000\"}}",
            " ".repeat(spaces)
        );
        let value = "汉🙂\u{0}";
        compare(
            &input,
            SubmissionDiagnostic {
                kind: 6,
                bits: value.len() as u64,
                unexpected_str: Some(value),
                ..diagnostic(44)
            },
        );
    }
}

#[test]
fn malformed_or_unreachable_native_diagnostics_are_rejected() {
    let base = SubmissionDiagnostic {
        column: 4,
        kind: 1,
        ..diagnostic(43)
    };
    let mut invalid = vec![
        SubmissionDiagnostic { line: 0, ..base },
        SubmissionDiagnostic { line: 2, ..base },
        SubmissionDiagnostic { column: 0, ..base },
        SubmissionDiagnostic {
            column: MAX_LOG_BYTES,
            ..base
        },
        SubmissionDiagnostic { code: 0, ..base },
        SubmissionDiagnostic { code: 20, ..base },
        SubmissionDiagnostic { code: 39, ..base },
        SubmissionDiagnostic { code: 47, ..base },
        SubmissionDiagnostic { code: 101, ..base },
        SubmissionDiagnostic { kind: 9, ..base },
        SubmissionDiagnostic { bits: 1, ..base },
        SubmissionDiagnostic { field: 0, ..base },
        SubmissionDiagnostic {
            sequence_len: 1,
            ..base
        },
        SubmissionDiagnostic {
            unexpected_str: Some(""),
            ..base
        },
        SubmissionDiagnostic {
            code: 43,
            kind: 7,
            ..base
        },
        SubmissionDiagnostic {
            code: 44,
            kind: 3,
            ..base
        },
        SubmissionDiagnostic {
            code: 44,
            kind: 4,
            bits: u64::MAX,
            ..base
        },
        SubmissionDiagnostic {
            code: 45,
            kind: 2,
            ..base
        },
        SubmissionDiagnostic {
            code: 45,
            kind: 4,
            bits: 7,
            ..base
        },
        SubmissionDiagnostic {
            code: 46,
            kind: 6,
            bits: 0,
            unexpected_str: Some(""),
            ..base
        },
        SubmissionDiagnostic {
            kind: 2,
            bits: 2,
            ..base
        },
        SubmissionDiagnostic {
            kind: 5,
            bits: f64::NAN.to_bits(),
            ..base
        },
        SubmissionDiagnostic {
            kind: 5,
            bits: f64::INFINITY.to_bits(),
            ..base
        },
        SubmissionDiagnostic {
            kind: 5,
            bits: f64::NEG_INFINITY.to_bits(),
            ..base
        },
        SubmissionDiagnostic {
            kind: 6,
            bits: 0,
            unexpected_str: None,
            ..base
        },
        SubmissionDiagnostic {
            kind: 6,
            bits: 0,
            unexpected_str: Some("x"),
            ..base
        },
        SubmissionDiagnostic {
            kind: 6,
            bits: 4,
            unexpected_str: Some("long"),
            ..base
        },
    ];
    invalid.extend([
        SubmissionDiagnostic {
            code: 13,
            ..diagnostic(13)
        },
        SubmissionDiagnostic {
            column: 3,
            ..diagnostic(5)
        },
        SubmissionDiagnostic {
            kind: 1,
            ..diagnostic(9)
        },
        SubmissionDiagnostic {
            field: 3,
            column: 20,
            ..diagnostic(40)
        },
        SubmissionDiagnostic {
            field: 9,
            column: 20,
            ..diagnostic(41)
        },
        SubmissionDiagnostic {
            sequence_len: 9,
            column: 40,
            ..diagnostic(42)
        },
        SubmissionDiagnostic {
            field: 0,
            column: 40,
            ..diagnostic(42)
        },
    ]);
    for data in invalid {
        assert!(original_submission_error(&data).is_err(), "{data:?}");
    }
    let invalid_utf8 = std::hint::black_box([b'"', 0xff, b'"']);
    assert!(std::str::from_utf8(&invalid_utf8).is_err());
    let raw_parser_error = serde_json::from_slice::<serde_json::Value>(&invalid_utf8).unwrap_err();
    assert!(raw_parser_error
        .to_string()
        .starts_with("invalid unicode code point"));
    let code13 = SubmissionDiagnostic {
        line: raw_parser_error.line(),
        column: raw_parser_error.column(),
        ..diagnostic(13)
    };
    assert!(original_submission_error(&code13).is_err());
}
