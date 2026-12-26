//! Authored ordinary Rust scalar and actual child diagnostics, independent of
//! any selected HIA or original/selected dual implementation.
use super::truncate_for_error;

fn expected_truncation(raw: &str, limit: usize) -> String {
    // Byte slicing uses an independently observed Unicode scalar boundary.
    match raw.char_indices().nth(limit) {
        None => raw.to_owned(),
        Some((boundary, _)) => format!(
            "{}…(truncated, {} chars total)",
            &raw[..boundary],
            raw.chars().count()
        ),
    }
}

#[test]
fn ordinary_diagnostic_scalar_boundaries_and_large_inputs() {
    let cases = [
        String::new(),
        "a".to_string(),
        "\0".to_string(),
        "Aé中😀e\u{301}\u{200d}\0\r\n".to_string(),
        "a".repeat(511),
        "é".repeat(512),
        "中".repeat(513),
        "😀".repeat(65_537),
        "a".repeat(100_000),
        "a".repeat(1_048_833),
        "Aé中😀\0".repeat(180_000),
    ];
    for raw in cases {
        let total = raw.chars().count();
        let limits = [
            0,
            1,
            2,
            511,
            512,
            513,
            total.saturating_sub(1),
            total,
            total.saturating_add(1),
            usize::MAX / 4,
            usize::MAX / 4 + 1,
            usize::MAX,
        ];
        for limit in limits {
            let expected = expected_truncation(&raw, limit);
            let actual = truncate_for_error(&raw, limit);
            assert_eq!(
                actual.as_bytes(),
                expected.as_bytes(),
                "bytes={} limit={limit}",
                raw.len()
            );
        }
    }
}

#[cfg(unix)]
fn run_diagnostic_adapter(payload: &[u8], failure: bool) -> super::AdapterError {
    use super::{proof_adapter::StandardProofAdapter, run_llm_adapter_once};
    use std::{fs, time::Duration};

    let directory = tempfile::tempdir().expect("private diagnostic adapter fixture");
    let data = directory.path().join("payload.bin");
    let script = directory.path().join("diagnostic_adapter.py");
    fs::write(&data, payload).expect("write diagnostic input");
    fs::write(
        &script,
        "from pathlib import Path\nimport sys\npayload = Path(__file__).with_name('payload.bin').read_bytes()\nfailed = sys.argv[1] == 'failure'\nstream = sys.stderr.buffer if failed else sys.stdout.buffer\nstream.write(payload)\nstream.flush()\nraise SystemExit(23 if failed else 0)\n",
    )
    .expect("write private adapter program");
    let quoted_script = shlex::try_quote(script.to_str().expect("UTF-8 fixture path"))
        .expect("quote private fixture path");
    let command = format!(
        "python3 {quoted_script} {}",
        if failure { "failure" } else { "success" }
    );
    let error = run_llm_adapter_once(
        &command,
        "diagnostic test prompt",
        Duration::from_secs(10),
        &StandardProofAdapter,
    )
    .expect_err("the fixture deliberately returns an adapter error");
    assert_eq!(fs::read(data).expect("reread diagnostic input"), payload);
    error
}

#[cfg(unix)]
fn diagnostic_payloads() -> Vec<Vec<u8>> {
    let mut invalid_utf8 = b" \n\t".to_vec();
    invalid_utf8.extend_from_slice(&[0xf0, 0x28, 0x8c, 0x28, 0xff, 0]);
    invalid_utf8.extend_from_slice("e\u{301}中😀".repeat(70_001).as_bytes());
    invalid_utf8.extend_from_slice(b"\n\t ");
    vec![
        Vec::new(),
        b" \nshort diagnostic\t ".to_vec(),
        format!(" \n{}\t ", "Aé中😀\0".repeat(103)).into_bytes(),
        invalid_utf8,
        format!("\t{}\r\n", "diagnostic ".repeat(100_001)).into_bytes(),
    ]
}

#[cfg(unix)]
#[test]
fn ordinary_failed_adapter_stderr_preserves_scalar_bounded_diagnostic() {
    for payload in diagnostic_payloads() {
        let expected_text = String::from_utf8_lossy(&payload).trim().to_string();
        let error = run_diagnostic_adapter(&payload, true);
        assert_eq!(error.kind, super::AdapterErrorKind::Retriable);
        assert_eq!(
            error.context,
            format!(
                "llm adapter failed rc=Some(23) stderr={}",
                expected_truncation(&expected_text, 512)
            )
        );
    }
}

#[cfg(unix)]
#[test]
fn ordinary_invalid_adapter_stdout_preserves_scalar_bounded_diagnostic() {
    use super::proof_adapter::{ProofAdapter, StandardProofAdapter};

    for payload in diagnostic_payloads() {
        let expected_text = String::from_utf8_lossy(&payload).trim().to_string();
        let parser_error = StandardProofAdapter
            .parse_response(&expected_text)
            .expect_err("the diagnostic fixture contains no response object");
        let error = run_diagnostic_adapter(&payload, false);
        assert_eq!(error.kind, super::AdapterErrorKind::NonRetriable);
        assert_eq!(
            error.context,
            format!(
                "llm adapter invalid payload: {} raw={}",
                parser_error,
                expected_truncation(&expected_text, 512)
            )
        );
    }
}

// Each environment input's independently specified numerical interpretation.
// CLI precedence and minimum filtering are checked against explicit values
// rather than another copy of the selected parser.
fn numeric_cases() -> [(Option<&'static str>, Option<u64>); 21] {
    [
        (None, None),
        (Some(""), None),
        (Some("0"), Some(0)),
        (Some("+0"), Some(0)),
        (Some("-0"), None),
        (Some("1"), Some(1)),
        (Some("33"), Some(33)),
        (Some("4294967295"), Some(u64::from(u32::MAX))),
        (Some("4294967296"), Some(u64::from(u32::MAX) + 1)),
        (Some("18446744073709551615"), Some(u64::MAX)),
        (Some("18446744073709551616"), None),
        (Some(" ‘＋１２３’ "), Some(123)),
        (
            Some("＋１８４４６７４４０７３７０９５５１６１５"),
            Some(u64::MAX),
        ),
        (Some("−1"), None),
        (Some("－１"), None),
        (Some("1\0\u{200b}2\u{feff}3"), Some(123)),
        (Some("1 2"), None),
        (Some("1‘2"), None),
        (Some("+\t\u{200b}1"), Some(1)),
        (Some("not a number"), None),
        (Some("\u{0085}\u{3000}42\u{2060}\u{202f}"), Some(42)),
    ]
}

#[test]
fn ordinary_numeric_resolver_full_width_input_and_precedence_contract() {
    for cli in [None, Some(0), Some(1), Some(33), Some(u32::MAX)] {
        for default in [0, 7, u32::MAX] {
            for minimum in [0, 1, 33, u32::MAX] {
                for (raw, parsed) in numeric_cases() {
                    let expected = if let Some(v) = cli.filter(|v| *v >= minimum) {
                        v
                    } else {
                        parsed
                            .and_then(|v| u32::try_from(v).ok())
                            .filter(|v| *v >= minimum)
                            .unwrap_or(default)
                    };
                    assert_eq!(
                        super::resolve_u32(cli, raw, default, minimum),
                        expected,
                        "u32 cli={cli:?}, env={raw:?}, default={default}, min={minimum}"
                    );
                }
            }
        }
    }
    for cli in [None, Some(0), Some(1), Some(33), Some(u64::MAX)] {
        for default in [0, 7, u64::MAX] {
            for minimum in [0, 1, 33, u64::MAX] {
                for (raw, parsed) in numeric_cases() {
                    let expected = if let Some(v) = cli.filter(|v| *v >= minimum) {
                        v
                    } else {
                        parsed.filter(|v| *v >= minimum).unwrap_or(default)
                    };
                    assert_eq!(
                        super::resolve_u64(cli, raw, default, minimum),
                        expected,
                        "u64 cli={cli:?}, env={raw:?}, default={default}, min={minimum}"
                    );
                }
            }
        }
    }
}

#[test]
fn ordinary_numeric_config_large_utf8_read_only_and_cli_precedence() {
    let pad = "\u{200b}".repeat(262_145);
    let large = format!("{pad}‘＋１８４４６７４４０７３７０９５５１６１５’{pad}");
    let invalid = format!("{}\0{}", "🦀".repeat(262_145), pad);
    for (raw, expected) in [(&large, u64::MAX), (&invalid, 7)] {
        assert!(raw.len() > 1_048_576);
        let before = raw.clone();
        assert_eq!(super::resolve_u64(None, Some(raw), 7, 0), expected);
        assert_eq!(
            super::resolve_u64(Some(u64::MAX), Some(raw), 0, u64::MAX),
            u64::MAX
        );
        assert_eq!(
            super::resolve_u64(Some(0), Some(raw), 3, 1),
            if expected == u64::MAX { u64::MAX } else { 3 }
        );
        assert_eq!(raw, &before);
    }
}

#[test]
fn ordinary_numeric_configuration_caller_preserves_per_field_precedence() {
    for retries in [None, Some(0), Some(u32::MAX)] {
        for backoff in [None, Some(0), Some(u64::MAX)] {
            for (raw_retries, parsed_retries) in numeric_cases() {
                for (raw_backoff, parsed_backoff) in numeric_cases() {
                    let actual = super::resolve_tx_retry_policy_from_sources(
                        retries,
                        backoff,
                        raw_retries,
                        raw_backoff,
                    );
                    assert_eq!(
                        actual.max_retries,
                        retries
                            .or(parsed_retries.and_then(|v| u32::try_from(v).ok()))
                            .unwrap_or(super::DEFAULT_TX_ADAPTER_MAX_RETRIES)
                    );
                    assert_eq!(
                        actual.backoff_ms,
                        backoff
                            .or(parsed_backoff)
                            .unwrap_or(super::DEFAULT_TX_ADAPTER_BACKOFF_MS)
                    );
                }
            }
        }
    }
}

// Recover the ordinary original controls from the retired disposable worker
// overlay without importing its alternate execution, capture or replay paths.
#[cfg(unix)]
#[test]
fn ordinary_injected_adapter_attempt_preserves_receipt_backoff_and_collector_error() {
    use std::os::unix::process::ExitStatusExt;
    use std::process::{ExitStatus, Output};

    let mut calls = 0;
    let mut sleeps = Vec::new();
    let result = super::run_adapter_with_retry_inner(
        3,
        7,
        || {
            calls += 1;
            let (rc, stdout): (_, &[u8]) = match calls {
                1 => (1, b"tx_hash=0xABCD1234"),
                2 => (1, b""),
                3 => (0, b""),
                _ => panic!("unexpected original retry"),
            };
            Ok(Output {
                status: ExitStatus::from_raw(rc << 8),
                stdout: stdout.to_vec(),
                stderr: Vec::new(),
            })
        },
        |delay| sleeps.push(delay.as_millis()),
    )
    .unwrap();
    assert_eq!((calls, sleeps), (3, vec![7, 14]));
    assert!(result.ok && result.terminal);
    assert_eq!(result.rc, super::RC_OK);
    assert_eq!(result.tx_hash.as_deref(), Some("abcd1234"));

    let mut errors = 0;
    let result = super::run_adapter_with_retry_inner(
        3,
        7,
        || {
            errors += 1;
            Err(anyhow::anyhow!("original injected collector error"))
        },
        |_| panic!("no sleep after collector error"),
    )
    .unwrap_err();
    assert_eq!(errors, 1);
    assert_eq!(result.to_string(), "original injected collector error");
}

#[cfg(unix)]
#[test]
fn ordinary_adapter_lossy_utf8_boundary_preserves_stdout_precedence_and_fallback() {
    use std::os::unix::process::ExitStatusExt;
    use std::process::{ExitStatus, Output};

    // One invalid raw byte becomes the three UTF-8 bytes of U+FFFD.
    // The receipt remains in the ordinary Rust parser domain on either
    // side of the former experimental transport boundary.
    for (extent, has_receipt) in [(8192, true), (8193, true), (8193, false)] {
        let mut stdout = vec![b'x'; extent - 2];
        stdout[0] = 0xff;
        if has_receipt {
            let tail = b" tx_hash=0xABCD1234";
            let start = stdout.len() - tail.len();
            stdout[start..].copy_from_slice(tail);
        }
        assert_eq!(String::from_utf8_lossy(&stdout).len(), extent);
        let mut output = Some(Output {
            status: ExitStatus::from_raw(0),
            stdout,
            stderr: b"tx_hash=0xBEEF5678".to_vec(),
        });
        let result = super::run_adapter_with_retry_inner(
            0,
            0,
            || Ok(output.take().unwrap()),
            |_| panic!("unexpected retry"),
        )
        .unwrap();
        assert!(output.is_none() && result.ok && result.terminal);
        assert_eq!(result.rc, super::RC_OK);
        assert_eq!(
            result.tx_hash.as_deref(),
            Some(if has_receipt { "abcd1234" } else { "beef5678" })
        );
    }
}
