//! Standalone ABI tests for the two actual pinned native audit JSON entries.
//!
//! The independent test-only oracle uses Rust character escaping and integer
//! Display. No symbol is mocked, and no host serializer is linked into the
//! production borrowed-field bridge. Link both real native objects explicitly.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_jsonl.rs"]
mod audit_jsonl;

use audit_jsonl::{encode_line, AuditJsonlRow};
use std::fmt::{Display, Write};

const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const GUARD: usize = 23;
const INPUT_FILL: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xfe;
const SCRATCH_FILL: u8 = 0x9c;

type Entry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

unsafe extern "C" {
    fn trnm_worker_audit_jsonl_line_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_jsonl_line_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn row<'a>(request_id: &'a str, status: &'a str) -> AuditJsonlRow<'a> {
    AuditJsonlRow {
        request_id,
        task_id: 0,
        status,
        provider_request_id: None,
        provenance_schema_version: None,
        provenance_fingerprint: None,
        provider: None,
        model: None,
        adapter: None,
        agent_protocol: None,
        compliance_profile: None,
        reputation_label: None,
        reputation_delta: None,
        reputation_tier: None,
        reputation_weight_bps: None,
        reputation_score_bps: None,
        reputation_rank_ordinal: None,
        reputation_gap_bps_from_best: None,
    }
}

fn full_row<'a>() -> AuditJsonlRow<'a> {
    AuditJsonlRow {
        request_id: "request|鏈\r\n\0🧾",
        task_id: u64::MAX,
        status: "reveal_submitted",
        provider_request_id: Some(" provider-request "),
        provenance_schema_version: Some("llm.v2"),
        provenance_fingerprint: Some("abcdef0123456789"),
        provider: Some("Provider \"quoted\" \\ path"),
        model: Some("モデル🧾"),
        adapter: Some(" adapter "),
        agent_protocol: Some("mcp"),
        compliance_profile: Some("cn-pii-restricted"),
        reputation_label: Some("verifier_rejected"),
        reputation_delta: Some(-2),
        reputation_tier: Some(1),
        reputation_weight_bps: Some(3333),
        reputation_score_bps: Some(-6666),
        reputation_rank_ordinal: Some(2),
        reputation_gap_bps_from_best: Some(16666),
    }
}

fn quote(text: &str) -> String {
    let mut out = String::from("\"");
    for ch in text.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{8}' => out.push_str("\\b"),
            '\u{9}' => out.push_str("\\t"),
            '\u{a}' => out.push_str("\\n"),
            '\u{c}' => out.push_str("\\f"),
            '\u{d}' => out.push_str("\\r"),
            '\u{0}'..='\u{1f}' => write!(out, "\\u{:04x}", ch as u32).unwrap(),
            _ => out.push(ch),
        }
    }
    out.push('"');
    out
}

fn optional_number<T: Display>(value: Option<T>) -> String {
    value.map_or_else(|| "null".to_owned(), |number| number.to_string())
}

fn original_compact_json(row: &AuditJsonlRow<'_>) -> String {
    let mut out = format!(
        "{{\"request_id\":{},\"task_id\":{},\"status\":{}",
        quote(row.request_id),
        row.task_id,
        quote(row.status)
    );
    for (name, value) in [
        ("provider_request_id", row.provider_request_id),
        ("provenance_schema_version", row.provenance_schema_version),
        ("provenance_fingerprint", row.provenance_fingerprint),
        ("provider", row.provider),
        ("model", row.model),
        ("adapter", row.adapter),
        ("agent_protocol", row.agent_protocol),
        ("compliance_profile", row.compliance_profile),
        ("reputation_label", row.reputation_label),
    ] {
        write!(
            out,
            ",\"{name}\":{}",
            value.map_or_else(|| "null".to_owned(), quote)
        )
        .unwrap();
    }
    for (name, value) in [
        ("reputation_delta", optional_number(row.reputation_delta)),
        ("reputation_tier", optional_number(row.reputation_tier)),
        (
            "reputation_weight_bps",
            optional_number(row.reputation_weight_bps),
        ),
        (
            "reputation_score_bps",
            optional_number(row.reputation_score_bps),
        ),
        (
            "reputation_rank_ordinal",
            optional_number(row.reputation_rank_ordinal),
        ),
        (
            "reputation_gap_bps_from_best",
            optional_number(row.reputation_gap_bps_from_best),
        ),
    ] {
        write!(out, ",\"{name}\":{value}").unwrap();
    }
    out.push('}');
    out
}

fn frame(row: &AuditJsonlRow<'_>) -> Vec<u8> {
    let text = [
        Some(row.request_id),
        Some(row.status),
        row.provider_request_id,
        row.provenance_schema_version,
        row.provenance_fingerprint,
        row.provider,
        row.model,
        row.adapter,
        row.agent_protocol,
        row.compliance_profile,
        row.reputation_label,
    ];
    let flags = [
        row.provider_request_id.is_some(),
        row.provenance_schema_version.is_some(),
        row.provenance_fingerprint.is_some(),
        row.provider.is_some(),
        row.model.is_some(),
        row.adapter.is_some(),
        row.agent_protocol.is_some(),
        row.compliance_profile.is_some(),
        row.reputation_label.is_some(),
        row.reputation_delta.is_some(),
        row.reputation_tier.is_some(),
        row.reputation_weight_bps.is_some(),
        row.reputation_score_bps.is_some(),
        row.reputation_rank_ordinal.is_some(),
        row.reputation_gap_bps_from_best.is_some(),
    ];
    let mut mask = 0u32;
    for (bit, present) in flags.into_iter().enumerate() {
        mask |= u32::from(present) << bit;
    }
    let mut bytes = b"WJL1".to_vec();
    bytes.extend_from_slice(&mask.to_le_bytes());
    for value in [
        row.task_id,
        row.reputation_delta
            .map_or(0, |value| u64::from(value as u32)),
        row.reputation_tier.map_or(0, u64::from),
        row.reputation_weight_bps.map_or(0, u64::from),
        row.reputation_score_bps
            .map_or(0, |value| u64::from(value as u32)),
        row.reputation_rank_ordinal.map_or(0, u64::from),
        row.reputation_gap_bps_from_best
            .map_or(0, |value| u64::from(value as u32)),
    ] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    for value in text {
        bytes.extend_from_slice(
            &u32::try_from(value.unwrap_or("").len())
                .unwrap()
                .to_le_bytes(),
        );
    }
    assert_eq!(bytes.len(), 108);
    for value in text {
        bytes.extend_from_slice(value.unwrap_or("").as_bytes());
    }
    bytes
}

fn raw(
    entry: Entry,
    input: &[u8],
    output_len: usize,
    scratch_len: usize,
    measure: bool,
) -> (u32, Vec<u8>) {
    let mut source = vec![INPUT_FILL; GUARD + input.len() + GUARD];
    source[GUARD..GUARD + input.len()].copy_from_slice(input);
    let before = source.clone();
    let mut output = vec![OUTPUT_FILL; GUARD + output_len + GUARD];
    let mut scratch = vec![SCRATCH_FILL; GUARD + scratch_len + GUARD];
    // SAFETY: these are the two actual frozen native entries. Each admitted
    // span lies within a distinct live allocation, with guards on both sides;
    // the raw inputs below are data mutations, never executable replacements.
    let result = unsafe {
        entry(
            source.as_ptr().add(GUARD),
            input.len(),
            output.as_mut_ptr().add(GUARD),
            output_len,
            scratch.as_mut_ptr().add(GUARD),
            scratch_len,
        )
    };
    assert!(source == before, "native entry changed input or its guards");
    assert!(
        scratch.iter().all(|&byte| byte == SCRATCH_FILL),
        "unused scratch or guards changed"
    );
    assert!(output[..GUARD].iter().all(|&byte| byte == OUTPUT_FILL));
    assert!(output[GUARD + output_len..]
        .iter()
        .all(|&byte| byte == OUTPUT_FILL));
    if measure || matches!(result, INVALID | CAPACITY) {
        assert!(
            output.iter().all(|&byte| byte == OUTPUT_FILL),
            "measure/refusal changed output"
        );
    } else {
        assert!((result as usize) <= output_len);
        assert!(
            output[GUARD + result as usize..]
                .iter()
                .all(|&byte| byte == OUTPUT_FILL),
            "native success changed an unused output suffix"
        );
    }
    (result, output[GUARD..GUARD + output_len].to_vec())
}

fn refuse(input: &[u8], expected: u32) {
    for output_len in [0, 7, 1024] {
        for (entry, measure) in [
            (trnm_worker_audit_jsonl_line_measure_hia_v1 as Entry, true),
            (trnm_worker_audit_jsonl_line_hia_v1 as Entry, false),
        ] {
            assert_eq!(raw(entry, input, output_len, 29, measure).0, expected);
        }
    }
}

fn compare(row: &AuditJsonlRow<'_>) {
    let expected = original_compact_json(row);
    let actual = encode_line(row).expect("actual native audit JSON line");
    assert!(
        actual == expected,
        "all eighteen original compact JSON fields differ"
    );
    assert!(!actual.as_bytes().iter().any(|&byte| byte < 0x20));
    assert!(actual.starts_with("{\"request_id\":") && actual.ends_with('}'));
}

fn set_text<'a>(row: &mut AuditJsonlRow<'a>, index: usize, value: &'a str) {
    match index {
        0 => row.request_id = value,
        1 => row.status = value,
        2 => row.provider_request_id = Some(value),
        3 => row.provenance_schema_version = Some(value),
        4 => row.provenance_fingerprint = Some(value),
        5 => row.provider = Some(value),
        6 => row.model = Some(value),
        7 => row.adapter = Some(value),
        8 => row.agent_protocol = Some(value),
        9 => row.compliance_profile = Some(value),
        10 => row.reputation_label = Some(value),
        _ => panic!("invalid text slot"),
    }
}

#[test]
fn typed_all_eighteen_fields_keep_original_order_and_exact_compact_bytes() {
    let complete = full_row();
    let raw = frame(&complete);
    assert_eq!(&raw[..8], b"WJL1\xff\x7f\0\0");
    assert_eq!(&raw[8..16], &u64::MAX.to_le_bytes());
    assert_eq!(&raw[16..24], &(u64::from((-2i32) as u32)).to_le_bytes());
    compare(&complete);
    compare(&row("", ""));
    compare(&row(" status is not filtered ", "\0arbitrary|状态\n"));
}

#[test]
fn typed_all_32768_optional_presence_masks_preserve_null_empty_and_zero() {
    for mask in 0..(1u32 << 15) {
        let mut current = row("", "");
        current.provider_request_id = (mask & 1 != 0).then_some("");
        current.provenance_schema_version = (mask & 2 != 0).then_some("");
        current.provenance_fingerprint = (mask & 4 != 0).then_some("");
        current.provider = (mask & 8 != 0).then_some("");
        current.model = (mask & 16 != 0).then_some("");
        current.adapter = (mask & 32 != 0).then_some("");
        current.agent_protocol = (mask & 64 != 0).then_some("");
        current.compliance_profile = (mask & 128 != 0).then_some("");
        current.reputation_label = (mask & 256 != 0).then_some("");
        current.reputation_delta = (mask & 512 != 0).then_some(0);
        current.reputation_tier = (mask & 1024 != 0).then_some(0);
        current.reputation_weight_bps = (mask & 2048 != 0).then_some(0);
        current.reputation_score_bps = (mask & 4096 != 0).then_some(0);
        current.reputation_rank_ordinal = (mask & 8192 != 0).then_some(0);
        current.reputation_gap_bps_from_best = (mask & 16384 != 0).then_some(0);
        compare(&current);
    }
}

#[test]
fn typed_full_u64_i32_u8_u16_domains_keep_boundaries_and_noncanonical_values() {
    for task in [
        0,
        1,
        u64::from(u32::MAX),
        u64::from(u32::MAX) + 1,
        u64::MAX - 1,
        u64::MAX,
    ] {
        for signed in [i32::MIN, i32::MIN + 1, -1, 0, 1, i32::MAX - 1, i32::MAX] {
            let mut current = full_row();
            current.task_id = task;
            current.reputation_delta = Some(signed);
            current.reputation_score_bps = Some(signed);
            current.reputation_gap_bps_from_best = Some(signed);
            current.reputation_tier = Some(u8::MAX);
            current.reputation_rank_ordinal = Some(u8::MAX);
            current.reputation_weight_bps = Some(u16::MAX);
            compare(&current);
        }
    }
    for index in 0u32..1024 {
        let mut current = full_row();
        current.task_id = u64::from(index).wrapping_mul(0xfedc_ba98_7654_3211);
        current.reputation_delta = Some(index.wrapping_mul(0x9e37_79b9) as i32);
        current.reputation_score_bps = Some(!index.wrapping_mul(0x85eb_ca6b) as i32);
        current.reputation_gap_bps_from_best = Some(index.wrapping_mul(0xc2b2_ae35) as i32);
        current.reputation_tier = Some(index as u8);
        current.reputation_rank_ordinal = Some(!(index as u8));
        current.reputation_weight_bps = Some((index as u16).wrapping_mul(65_521));
        compare(&current);
    }
}

#[test]
fn typed_all_json_control_escapes_and_complete_unicode_are_preserved() {
    let mut value: String = (0u8..=0x7f).map(char::from).collect();
    value.push_str("é鏈🧾\u{85}\u{a0}\u{1680}\u{2000}\u{200b}\u{2028}\u{2029}\u{202f}\u{205f}\u{3000}\u{feff}\u{10ffff}");
    for field in 0..11 {
        let mut current = full_row();
        set_text(&mut current, field, &value);
        compare(&current);
    }
    let full = quote(&value);
    assert!(full.contains("\\u0000") && full.contains("\\b") && full.contains("\\f"));
    assert!(full.contains("\\n") && full.contains("\\r") && full.contains("\\t"));
    assert!(full.contains("\\\"") && full.contains("\\\\") && full.contains('/'));
}

#[test]
fn typed_every_text_field_exceeds_one_mib_without_a_field_fixture_cap() {
    let value = "x".repeat((1 << 20) + 1);
    for field in 0..11 {
        let mut current = full_row();
        set_text(&mut current, field, &value);
        compare(&current);
    }
}

#[test]
fn typed_wide_escaped_output_and_over_64_mib_frame_have_no_production_cap() {
    {
        let value = "\0".repeat((17 << 20) + 1);
        let current = row(&value, "arbitrary");
        let actual = encode_line(&current).unwrap();
        assert!(actual.len() > 64 << 20);
        assert!(actual == original_compact_json(&current));
        assert!(!actual.ends_with('\n'));
    }
    {
        // This is a typed-ABI extension beyond the actual journal domain, not
        // a claim that an over-limit source journal was accepted by the CLI.
        let value = "x".repeat((64 << 20) + 1);
        let current = row("", &value);
        let actual = encode_line(&current).unwrap();
        assert!(actual.len() > 64 << 20);
        assert!(actual == original_compact_json(&current));
        assert!(!actual.ends_with('\n'));
    }
}

#[test]
fn raw_measure_keeps_all_unused_output_scratch_and_input_bytes_unchanged() {
    let current = full_row();
    let input = frame(&current);
    let wanted = original_compact_json(&current);
    for output_len in [0, 1, 7, wanted.len() + 19] {
        for scratch_len in [0, 1, 31, 257] {
            assert_eq!(
                raw(
                    trnm_worker_audit_jsonl_line_measure_hia_v1,
                    &input,
                    output_len,
                    scratch_len,
                    true
                )
                .0 as usize,
                wanted.len()
            );
        }
    }
}

#[test]
fn raw_header_presence_absent_slots_and_numeric_widths_refuse_atomically() {
    let base = frame(&row("", ""));
    for end in 0..108 {
        refuse(&base[..end], INVALID);
    }
    let mut wrong_magic = base.clone();
    wrong_magic[3] = b'2';
    refuse(&wrong_magic, INVALID);
    for mask in [1u32 << 15, 1 << 31, u32::MAX] {
        let mut changed = base.clone();
        changed[4..8].copy_from_slice(&mask.to_le_bytes());
        refuse(&changed, INVALID);
    }
    for slot in 1..7 {
        let mut changed = base.clone();
        changed[8 + slot * 8..16 + slot * 8].copy_from_slice(&1u64.to_le_bytes());
        refuse(&changed, INVALID);
    }
    for field in 2..11 {
        let mut changed = base.clone();
        changed[64 + 4 * field..68 + 4 * field].copy_from_slice(&1u32.to_le_bytes());
        changed.push(b'a');
        refuse(&changed, INVALID);
    }
    let complete = frame(&full_row());
    for (slot, value) in [
        (1, 1u64 << 32),
        (4, 1 << 32),
        (6, 1 << 32),
        (2, 256),
        (5, 256),
        (3, 65_536),
    ] {
        let mut changed = complete.clone();
        changed[8 + slot * 8..16 + slot * 8].copy_from_slice(&value.to_le_bytes());
        refuse(&changed, INVALID);
    }
}

#[test]
fn raw_invalid_utf8_split_codepoints_lengths_and_extra_bytes_refuse_before_capacity() {
    let base = frame(&row("", ""));
    for invalid in [
        vec![0x80],
        vec![0xc0, 0xaf],
        vec![0xe0, 0x80, 0xaf],
        vec![0xed, 0xa0, 0x80],
        vec![0xf4, 0x90, 0x80, 0x80],
        vec![0xe2, 0x82],
        vec![0xff],
    ] {
        let mut changed = base.clone();
        changed[64..68].copy_from_slice(&(invalid.len() as u32).to_le_bytes());
        changed.extend_from_slice(&invalid);
        refuse(&changed, INVALID);
    }
    let mut across_fields = frame(&row("é", ""));
    across_fields[64..68].copy_from_slice(&1u32.to_le_bytes());
    across_fields[68..72].copy_from_slice(&1u32.to_le_bytes());
    assert!(std::str::from_utf8(&across_fields[108..]).is_ok());
    refuse(&across_fields, INVALID);
    let complete = frame(&full_row());
    let mut huge_length = complete.clone();
    huge_length[64..68].copy_from_slice(&u32::MAX.to_le_bytes());
    let mut tail = complete.clone();
    tail.push(0);
    let mut newline = complete.clone();
    newline.push(b'\n');
    for bad in [
        huge_length,
        tail,
        newline,
        complete[..complete.len() - 1].to_vec(),
    ] {
        refuse(&bad, INVALID);
    }
}

#[test]
fn raw_emit_every_short_capacity_is_atomic_and_exact_success_keeps_unused_tail() {
    for current in [row("", ""), full_row()] {
        let input = frame(&current);
        let expected = original_compact_json(&current);
        for capacity in 0..expected.len() {
            assert_eq!(
                raw(
                    trnm_worker_audit_jsonl_line_hia_v1,
                    &input,
                    capacity,
                    31,
                    false
                )
                .0,
                CAPACITY
            );
        }
        for capacity in [expected.len(), expected.len() + 29] {
            let (written, actual) = raw(
                trnm_worker_audit_jsonl_line_hia_v1,
                &input,
                capacity,
                31,
                false,
            );
            assert_eq!(written as usize, expected.len());
            assert_eq!(&actual[..written as usize], expected.as_bytes());
        }
    }
}

#[test]
fn raw_late_invalid_utf8_after_wide_valid_prefix_precedes_output_capacity() {
    let prefix = "x".repeat((1 << 20) + 1);
    let mut current = row(&prefix, "status");
    current.reputation_label = Some("tail");
    let mut input = frame(&current);
    *input.last_mut().unwrap() = 0xff;
    assert!(input.len() > 1 << 20);
    refuse(&input, INVALID);
}
