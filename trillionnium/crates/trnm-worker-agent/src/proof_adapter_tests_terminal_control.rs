//! Comparisons against exact retained declarations from the actual proof adapter.
use super::{
    has_non_empty_auditable_value, is_invisible_receipt_filler, last_balanced_json_object,
    peel_outer_quote_wrappers, strip_terminal_control_sequences,
    strip_terminal_control_sequences_original, LlmAdapterResponse, ProofAdapter,
    StandardProofAdapter,
};
use serde_json::json;

fn parse_response_with_standard_rules_original(stdout: &str) -> Result<LlmAdapterResponse, String> {
    let sanitized = strip_terminal_control_sequences_original(stdout);
    let normalized = sanitized
        .trim_start()
        .trim_start_matches(is_invisible_receipt_filler);
    let starts_with_json_object = normalized.starts_with('{');

    if let Ok(parsed) = serde_json::from_str(normalized) {
        return Ok(parsed);
    }

    for line in normalized.lines().rev().map(str::trim) {
        if line.starts_with('{') && line.ends_with('}') {
            if let Ok(parsed) = serde_json::from_str(line) {
                return Ok(parsed);
            }
        }

        if let (Some(start), Some(end)) = (line.find('{'), line.rfind('}')) {
            if start < end {
                let candidate = &line[start..=end];
                if let Ok(parsed) = serde_json::from_str(candidate) {
                    return Ok(parsed);
                }
            }
        }
    }

    if let Some(candidate) = last_balanced_json_object(normalized) {
        if let Ok(parsed) = serde_json::from_str::<LlmAdapterResponse>(&candidate) {
            return Ok(parsed);
        }
    }

    if starts_with_json_object {
        return Err("invalid-json".to_string());
    }

    Err("no-json-line".to_string())
}

fn has_non_empty_auditable_value_original(value: Option<&str>) -> bool {
    value
        .map(strip_terminal_control_sequences_original)
        .map(|v| {
            v.chars()
                .filter(|c| !is_invisible_receipt_filler(*c))
                .collect::<String>()
        })
        .map(|v| peel_outer_quote_wrappers(v.as_str()).to_string())
        .map(|v| {
            v.chars()
                .filter(|c| !is_invisible_receipt_filler(*c))
                .collect::<String>()
        })
        .map(|v| v.chars().any(|c| !c.is_whitespace() && !c.is_control()))
        .unwrap_or(false)
}

fn terminal_samples() -> Vec<String> {
    let mut cases = vec![
        String::new(),
        "plain text\n\r\t".to_string(),
        "\0\u{7}\u{1f}\u{7f}\u{80}\u{9f}".to_string(),
        "中é😀e\u{301}\u{200d}\u{feff}".to_string(),
        "\u{1b}".to_string(),
        "\u{1b}[".to_string(),
        "\u{1b}]unterminated".to_string(),
        "\u{1b}Punterminated\u{7}".to_string(),
    ];
    let prefixes = [
        "",
        "\u{1b}",
        "\u{1b}[",
        "\u{1b}]title",
        "\u{1b}]title\u{1b}",
        "\u{1b}Ptitle",
        "\u{1b}Ptitle\u{1b}",
        "\u{1b}^title",
        "\u{1b}_title",
    ];
    for prefix in prefixes {
        for codepoint in (0..=255).chain([0x61c, 0x200b, 0x4e2d, 0x1f600, 0x10ffff]) {
            let scalar = char::from_u32(codepoint).expect("valid test scalar");
            cases.push(format!("head{prefix}{scalar}tail"));
        }
    }
    let mut all_scalars = String::new();
    let mut count = 0usize;
    for scalar in (0..=0x10ffff).filter_map(char::from_u32) {
        all_scalars.push(scalar);
        count += 1;
        if count.is_multiple_of(32768) {
            cases.push(std::mem::take(&mut all_scalars));
        }
    }
    assert_eq!(count, 0x110000 - 0x800);
    if !all_scalars.is_empty() {
        cases.push(all_scalars);
    }
    cases.push("ordinary ".repeat(130_000));
    cases.push("before\u{1b}[31m链😀\u{1b}[0mafter\r\n".repeat(70_000));
    cases.push(format!("\u{1b}]{}\u{7}tail", "title".repeat(220_000)));
    cases
}

#[test]
fn selected_terminal_cleanup_matches_original_unicode_and_states() {
    for (index, input) in terminal_samples().iter().enumerate() {
        let expected = strip_terminal_control_sequences_original(input);
        let actual = strip_terminal_control_sequences(input);
        assert_eq!(actual.len(), expected.len(), "case {index} output width");
        assert!(
            actual.as_bytes() == expected.as_bytes(),
            "case {index} complete original output differs"
        );
    }
}

fn response_fields(value: Result<LlmAdapterResponse, String>) -> serde_json::Value {
    match value {
        Ok(response) => json!({
            "output_text": response.output_text,
            "provider_request_id": response.provider_request_id,
            "provider": response.provider,
            "model": response.model,
            "adapter": response.adapter,
            "agent_protocol": response.agent_protocol,
            "compliance_profile": response.compliance_profile,
        }),
        Err(error) => json!({"error": error}),
    }
}

#[test]
fn selected_standard_response_parser_preserves_original_fields_and_errors() {
    let payload = r#"{"output_text":"链😀","provider_request_id":"r-7","provider":"p","model":"m","adapter":"standard","agent_protocol":"mcp","compliance_profile":"p0"}"#;
    let prefixes = [
        "",
        "trace\n",
        "\u{1b}[31m",
        "\u{1b}]title\u{7}",
        "\u{1b}Pmetadata\u{1b}\\",
        "\u{1b}中",
        "\u{80}\u{9f}\u{200b}",
    ];
    let suffixes = ["", "\u{1b}[0m", "\ntrace", "\u{1b}]tail", "\u{1b}"];
    let mut cases = Vec::new();
    for prefix in prefixes {
        for suffix in suffixes {
            cases.push(format!("{prefix}{payload}{suffix}"));
        }
    }
    cases.extend([
        String::new(),
        "plain diagnostic".to_string(),
        "{bad json}".to_string(),
        "\u{1b}[31m{bad json}\u{1b}[0m".to_string(),
        "\u{1b}]unterminated response".to_string(),
        "{\"output_text\":\"a\0b\"}".to_string(),
        format!("{}\n{payload}", "trace ".repeat(180_000)),
    ]);
    for (index, input) in cases.iter().enumerate() {
        let expected = response_fields(parse_response_with_standard_rules_original(input));
        let actual = response_fields(StandardProofAdapter.parse_response(input));
        assert_eq!(actual, expected, "actual response parser case {index}");
    }
}

#[test]
fn selected_auditable_values_preserve_original_none_empty_and_controls() {
    assert_eq!(
        has_non_empty_auditable_value(None),
        has_non_empty_auditable_value_original(None)
    );
    let mut cases = terminal_samples();
    cases.extend([
        "\u{1b}[31m\u{200b}\u{1b}[0m".to_string(),
        "\u{1b}]title\u{7}".to_string(),
        "\u{1b}]title\u{1b}\\\"\u{200b}\"".to_string(),
        "\u{1b}Pmetadata\u{1b}\\‘request-id’".to_string(),
    ]);
    for (index, input) in cases.iter().enumerate() {
        let expected = has_non_empty_auditable_value_original(Some(input));
        let actual = has_non_empty_auditable_value(Some(input));
        assert_eq!(actual, expected, "actual auditable-value case {index}");
    }
}
