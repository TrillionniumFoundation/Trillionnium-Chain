use super::{truncate_for_error, truncate_for_error_original};

#[test]
fn selected_diagnostic_text_matches_original_scalars_and_large_inputs() {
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
            let expected = truncate_for_error_original(&raw, limit);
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
fn selected_failed_adapter_stderr_matches_original_diagnostic() {
    for payload in diagnostic_payloads() {
        let expected_text = String::from_utf8_lossy(&payload).trim().to_string();
        let error = run_diagnostic_adapter(&payload, true);
        assert_eq!(error.kind, super::AdapterErrorKind::Retriable);
        assert_eq!(
            error.context,
            format!(
                "llm adapter failed rc=Some(23) stderr={}",
                truncate_for_error_original(&expected_text, 512)
            )
        );
    }
}

#[cfg(unix)]
#[test]
fn selected_invalid_adapter_stdout_matches_original_diagnostic() {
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
                truncate_for_error_original(&expected_text, 512)
            )
        );
    }
}
