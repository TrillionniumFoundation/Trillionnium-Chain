#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query.rs"]
mod audit_query;

use audit_query::{encode_output, AuditQueryRow};

#[rustfmt::skip]
mod original {
use serde::{Deserialize, Serialize};
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub(crate) struct EnterpriseAuditExportRecord {
    pub(crate) request_id: String,
    pub(crate) task_id: u64,
    pub(crate) status: String,
    pub(crate) provider_request_id: Option<String>,
    pub(crate) provenance_schema_version: Option<String>,
    pub(crate) provenance_fingerprint: Option<String>,
    pub(crate) provider: Option<String>,
    pub(crate) model: Option<String>,
    pub(crate) adapter: Option<String>,
    pub(crate) agent_protocol: Option<String>,
    pub(crate) compliance_profile: Option<String>,
    #[serde(default)]
    pub(crate) reputation_label: Option<String>,
    #[serde(default)]
    pub(crate) reputation_delta: Option<i32>,
    #[serde(default)]
    pub(crate) reputation_tier: Option<u8>,
    #[serde(default)]
    pub(crate) reputation_weight_bps: Option<u16>,
    #[serde(default)]
    pub(crate) reputation_score_bps: Option<i32>,
    #[serde(default)]
    pub(crate) reputation_rank_ordinal: Option<u8>,
    #[serde(default)]
    pub(crate) reputation_gap_bps_from_best: Option<i32>,
}

#[derive(Debug, Serialize)]
pub(crate) struct QueryAuditRecord {
    #[serde(flatten)]
    pub(crate) record: EnterpriseAuditExportRecord,
    pub(crate) proof_type: Option<String>,
    pub(crate) settlement_status: String,
    pub(crate) timestamp_unix_ms: Option<u128>,
}

impl From<EnterpriseAuditExportRecord> for QueryAuditRecord {
    fn from(record: EnterpriseAuditExportRecord) -> Self {
        let settlement_status = record.status.clone();
        Self {
            record,
            proof_type: None,
            settlement_status,
            timestamp_unix_ms: None,
        }
    }
}

#[derive(Debug, Serialize)]
pub(crate) struct QueryAuditOutput {
    pub(crate) hit_indexes: Vec<usize>,
    pub(crate) records: Vec<QueryAuditRecord>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) provenance_fingerprint: Option<String>,
}


}

use original::{EnterpriseAuditExportRecord as Owned, QueryAuditOutput, QueryAuditRecord};

const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const EDGE: usize = 17;
const INPUT: u8 = 0x6b;
const OUTPUT: u8 = 0xfe;
const SCRATCH: u8 = 0x9c;
type Entry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

unsafe extern "C" {
    fn trnm_worker_audit_query_row_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_row_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_layout_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_query_layout_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn empty() -> Owned {
    Owned {
        request_id: String::new(),
        task_id: 0,
        status: String::new(),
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

fn complete() -> Owned {
    Owned {
        request_id: "opaque|request\"\\\0鏈😀".into(),
        task_id: u64::MAX,
        status: "unknown|status\r\n\t\u{1f}".into(),
        provider_request_id: Some(String::new()),
        provenance_schema_version: Some("custom.schema".into()),
        provenance_fingerprint: Some("Opaque, not hex\0".into()),
        provider: Some("  mixed provider  ".into()),
        model: Some("漢字😀".into()),
        adapter: Some("A|B\nC".into()),
        agent_protocol: Some("unknown protocol".into()),
        compliance_profile: Some("UPPER / PROFILE".into()),
        reputation_label: Some("custom label".into()),
        reputation_delta: Some(i32::MIN),
        reputation_tier: Some(u8::MAX),
        reputation_weight_bps: Some(u16::MAX),
        reputation_score_bps: Some(i32::MAX),
        reputation_rank_ordinal: Some(u8::MAX),
        reputation_gap_bps_from_best: Some(-1),
    }
}

fn borrow(row: &Owned) -> AuditQueryRow<'_> {
    AuditQueryRow {
        request_id: &row.request_id,
        task_id: row.task_id,
        status: &row.status,
        provider_request_id: row.provider_request_id.as_deref(),
        provenance_schema_version: row.provenance_schema_version.as_deref(),
        provenance_fingerprint: row.provenance_fingerprint.as_deref(),
        provider: row.provider.as_deref(),
        model: row.model.as_deref(),
        adapter: row.adapter.as_deref(),
        agent_protocol: row.agent_protocol.as_deref(),
        compliance_profile: row.compliance_profile.as_deref(),
        reputation_label: row.reputation_label.as_deref(),
        reputation_delta: row.reputation_delta,
        reputation_tier: row.reputation_tier,
        reputation_weight_bps: row.reputation_weight_bps,
        reputation_score_bps: row.reputation_score_bps,
        reputation_rank_ordinal: row.reputation_rank_ordinal,
        reputation_gap_bps_from_best: row.reputation_gap_bps_from_best,
    }
}

fn reference_output(hits: &[u64], rows: &[Owned], fingerprint: Option<&str>) -> String {
    let original = QueryAuditOutput {
        hit_indexes: hits
            .iter()
            .map(|&hit| usize::try_from(hit).unwrap())
            .collect(),
        records: rows.iter().cloned().map(QueryAuditRecord::from).collect(),
        provenance_fingerprint: fingerprint.map(str::to_owned),
    };
    serde_json::to_string_pretty(&original).unwrap()
}

fn reference_row(row: &Owned) -> Vec<u8> {
    let original = serde_json::to_string_pretty(&QueryAuditRecord::from(row.clone())).unwrap();
    original
        .lines()
        .map(|line| format!("    {line}"))
        .collect::<Vec<_>>()
        .join("\n")
        .into_bytes()
}

fn compare_output(hits: &[u64], rows: &[Owned], fingerprint: Option<&str>) -> String {
    let expected = reference_output(hits, rows, fingerprint);
    let borrowed: Vec<_> = rows.iter().map(borrow).collect();
    let actual = encode_output(hits, &borrowed, fingerprint).unwrap();
    assert_eq!(actual.as_bytes(), expected.as_bytes());
    assert!(!actual.ends_with('\n'));
    actual
}

fn row_frame(row: &Owned) -> Vec<u8> {
    let texts = [
        Some(row.request_id.as_str()),
        Some(row.status.as_str()),
        row.provider_request_id.as_deref(),
        row.provenance_schema_version.as_deref(),
        row.provenance_fingerprint.as_deref(),
        row.provider.as_deref(),
        row.model.as_deref(),
        row.adapter.as_deref(),
        row.agent_protocol.as_deref(),
        row.compliance_profile.as_deref(),
        row.reputation_label.as_deref(),
    ];
    let values = [
        row.reputation_delta.map(|v| u64::from(v as u32)),
        row.reputation_tier.map(u64::from),
        row.reputation_weight_bps.map(u64::from),
        row.reputation_score_bps.map(|v| u64::from(v as u32)),
        row.reputation_rank_ordinal.map(u64::from),
        row.reputation_gap_bps_from_best
            .map(|v| u64::from(v as u32)),
    ];
    let mut frame = vec![0; 108];
    frame[..4].copy_from_slice(b"WJL1");
    frame[8..16].copy_from_slice(&row.task_id.to_le_bytes());
    let mut mask = 0u32;
    for (index, value) in values.iter().enumerate() {
        if value.is_some() {
            mask |= 1 << (9 + index);
        }
        let start = 16 + index * 8;
        frame[start..start + 8].copy_from_slice(&value.unwrap_or(0).to_le_bytes());
    }
    for (index, text) in texts.iter().enumerate() {
        if index >= 2 && text.is_some() {
            mask |= 1 << (index - 2);
        }
        let bytes = text.unwrap_or("").as_bytes();
        let start = 64 + index * 4;
        frame[start..start + 4].copy_from_slice(&u32::try_from(bytes.len()).unwrap().to_le_bytes());
        frame.extend_from_slice(bytes);
    }
    frame[4..8].copy_from_slice(&mask.to_le_bytes());
    frame
}

fn layout(kind: u8, arg0: u64, arg1: u64, fingerprint: Option<&[u8]>) -> Vec<u8> {
    let mut frame = b"WQF1".to_vec();
    frame.push(kind);
    frame.push(u8::from(fingerprint.is_some()));
    frame.extend_from_slice(&arg0.to_le_bytes());
    frame.extend_from_slice(&arg1.to_le_bytes());
    frame.extend_from_slice(fingerprint.unwrap_or_default());
    frame
}

fn call(entry: Entry, frame: &[u8], capacity: usize, scratch_len: usize) -> (u32, Vec<u8>) {
    let mut input = vec![INPUT; EDGE + frame.len() + EDGE];
    input[EDGE..EDGE + frame.len()].copy_from_slice(frame);
    let expected_input = input.clone();
    let mut output = vec![OUTPUT; EDGE + capacity + EDGE];
    let mut scratch = vec![SCRATCH; EDGE + scratch_len + EDGE];
    // SAFETY: the linked source-bound entry takes six borrowed arguments.
    // Distinct guarded allocations remain live, including when admitted spans
    // are empty. This harness never aliases native input, output or scratch.
    let returned = unsafe {
        entry(
            input.as_ptr().add(EDGE),
            frame.len(),
            output.as_mut_ptr().add(EDGE),
            capacity,
            scratch.as_mut_ptr().add(EDGE),
            scratch_len,
        )
    };
    assert_eq!(input, expected_input, "input or adjacent guard changed");
    assert!(
        scratch.iter().all(|&byte| byte == SCRATCH),
        "scratch changed"
    );
    assert!(
        output[..EDGE].iter().all(|&byte| byte == OUTPUT),
        "output prefix guard changed"
    );
    assert!(
        output[EDGE + capacity..].iter().all(|&byte| byte == OUTPUT),
        "output suffix guard changed"
    );
    (returned, output[EDGE..EDGE + capacity].to_vec())
}

fn success(measure: Entry, emit: Entry, frame: &[u8], expected: &[u8]) {
    for capacity in [0, 1, expected.len() + 23] {
        let (returned, measured) = call(measure, frame, capacity, 17);
        assert_eq!(returned as usize, expected.len());
        assert!(measured.iter().all(|&byte| byte == OUTPUT));
    }
    for capacity in [expected.len(), expected.len() + 19] {
        let (returned, actual) = call(emit, frame, capacity, 0);
        assert_eq!(returned as usize, expected.len());
        assert_eq!(&actual[..expected.len()], expected);
        assert!(actual[expected.len()..].iter().all(|&byte| byte == OUTPUT));
    }
}

fn invalid(measure: Entry, emit: Entry, frame: &[u8]) {
    for entry in [measure, emit] {
        for capacity in [0, 1, 4096] {
            let (returned, actual) = call(entry, frame, capacity, 31);
            assert_eq!(
                returned, INVALID,
                "malformed frame must precede output capacity"
            );
            assert!(actual.iter().all(|&byte| byte == OUTPUT));
        }
    }
}

fn row_success(row: &Owned) {
    success(
        trnm_worker_audit_query_row_measure_hia_v1,
        trnm_worker_audit_query_row_hia_v1,
        &row_frame(row),
        &reference_row(row),
    );
}

#[test]
fn layout_all_five_tokens_preserve_full_u64_and_opaque_fingerprint() {
    let measure = trnm_worker_audit_query_layout_measure_hia_v1;
    let emit = trnm_worker_audit_query_layout_hia_v1;
    success(
        measure,
        emit,
        &layout(0, 0, 0, None),
        b"{\n  \"hit_indexes\": [",
    );
    for position in [0, 1, u32::MAX as u64 + 1, u64::MAX] {
        for value in [0, 9, 10, u32::MAX as u64 + 1, u64::MAX] {
            let prefix = if position == 0 { "\n    " } else { ",\n    " };
            success(
                measure,
                emit,
                &layout(1, position, value, None),
                format!("{prefix}{value}").as_bytes(),
            );
        }
    }
    for count in [0, 1, u32::MAX as u64 + 1, u64::MAX] {
        let prefix = if count == 0 { "" } else { "\n  " };
        success(
            measure,
            emit,
            &layout(2, count, 0, None),
            format!("{prefix}],\n  \"records\": [").as_bytes(),
        );
        let separator = if count == 0 {
            b"\n".as_slice()
        } else {
            b",\n".as_slice()
        };
        success(measure, emit, &layout(3, count, 0, None), separator);
        for fingerprint in [None, Some(""), Some("opaque|\"\\\0\r\n鏈😀\u{2028}")] {
            let mut expected = format!("{prefix}]");
            if let Some(value) = fingerprint {
                expected.push_str(",\n  \"provenance_fingerprint\": ");
                expected.push_str(&serde_json::to_string(value).unwrap());
            }
            expected.push_str("\n}");
            success(
                measure,
                emit,
                &layout(4, count, 0, fingerprint.map(str::as_bytes)),
                expected.as_bytes(),
            );
        }
    }
}

#[test]
fn layout_invalid_framing_and_utf8_precede_short_capacity() {
    let measure = trnm_worker_audit_query_layout_measure_hia_v1;
    let emit = trnm_worker_audit_query_layout_hia_v1;
    let good = layout(0, 0, 0, None);
    for length in 0..22 {
        invalid(measure, emit, &good[..length]);
    }
    for byte in 0u8..=255 {
        if byte > 4 {
            let mut frame = good.clone();
            frame[4] = byte;
            invalid(measure, emit, &frame);
        }
        if byte > 1 {
            let mut frame = good.clone();
            frame[5] = byte;
            invalid(measure, emit, &frame);
        }
    }
    let mut magic = good.clone();
    magic[3] = b'2';
    invalid(measure, emit, &magic);
    for kind in 0..=4 {
        invalid(
            measure,
            emit,
            &layout(kind, 0, 0, None)
                .into_iter()
                .chain([b'x'])
                .collect::<Vec<_>>(),
        );
        if kind != 4 {
            invalid(measure, emit, &layout(kind, 0, 0, Some(b"")));
            invalid(measure, emit, &layout(kind, 0, 0, Some(b"x")));
        }
        if kind != 1 {
            invalid(measure, emit, &layout(kind, 0, 1, None));
        }
    }
    invalid(measure, emit, &layout(0, 1, 0, None));
    for malformed in [
        &b"\xff"[..],
        &b"\xc0\x80"[..],
        &b"\xed\xa0\x80"[..],
        &b"\xf4\x90\x80\x80"[..],
        &b"\xe2\x82"[..],
    ] {
        let mut payload = b"valid prefix".to_vec();
        payload.extend_from_slice(malformed);
        invalid(measure, emit, &layout(4, u64::MAX, 0, Some(&payload)));
    }
}

#[test]
fn layout_measure_ignores_capacity_and_emit_refuses_every_short_span_atomically() {
    for frame in [
        layout(0, 0, 0, None),
        layout(1, u64::MAX, u64::MAX, None),
        layout(2, u64::MAX, 0, None),
        layout(3, 0, 0, None),
        layout(4, 0, 0, Some(b"")),
        layout(4, u64::MAX, 0, Some(b"a\0\"\\\n")),
    ] {
        let (needed, unchanged) = call(trnm_worker_audit_query_layout_measure_hia_v1, &frame, 0, 0);
        assert!(unchanged.is_empty());
        assert!((1..CAPACITY).contains(&needed));
        for capacity in 0..needed as usize {
            let (returned, output) =
                call(trnm_worker_audit_query_layout_hia_v1, &frame, capacity, 17);
            assert_eq!(returned, CAPACITY);
            assert!(output.iter().all(|&byte| byte == OUTPUT));
        }
    }
}

#[test]
fn row_complete_text_and_numeric_presence_masks_match_original_serde() {
    for mask in 0u32..512 {
        let mut row = complete();
        let fields = [
            &mut row.provider_request_id,
            &mut row.provenance_schema_version,
            &mut row.provenance_fingerprint,
            &mut row.provider,
            &mut row.model,
            &mut row.adapter,
            &mut row.agent_protocol,
            &mut row.compliance_profile,
            &mut row.reputation_label,
        ];
        for (position, field) in fields.into_iter().enumerate() {
            if mask & (1 << position) == 0 {
                *field = None;
            }
        }
        row_success(&row);
    }
    for mask in 0u8..64 {
        let mut row = complete();
        if mask & 1 == 0 {
            row.reputation_delta = None;
        }
        if mask & 2 == 0 {
            row.reputation_tier = None;
        }
        if mask & 4 == 0 {
            row.reputation_weight_bps = None;
        }
        if mask & 8 == 0 {
            row.reputation_score_bps = None;
        }
        if mask & 16 == 0 {
            row.reputation_rank_ordinal = None;
        }
        if mask & 32 == 0 {
            row.reputation_gap_bps_from_best = None;
        }
        row_success(&row);
    }
}

#[test]
fn row_original_integer_domains_and_signed_spelling_are_exact() {
    for task in [0, 9, 10, u32::MAX as u64, u32::MAX as u64 + 1, u64::MAX] {
        for signed in [i32::MIN, -1_000_001, -1, 0, 1, i32::MAX] {
            let mut row = complete();
            row.task_id = task;
            row.reputation_delta = Some(signed);
            row.reputation_score_bps = Some(signed);
            row.reputation_gap_bps_from_best = Some(signed);
            row_success(&row);
        }
    }
    for value in [0, 1, u8::MAX] {
        let mut row = complete();
        row.reputation_tier = Some(value);
        row.reputation_rank_ordinal = Some(value);
        for weight in [0, 1, u16::MAX] {
            row.reputation_weight_bps = Some(weight);
            row_success(&row);
        }
    }
}

#[test]
fn row_some_empty_all_controls_unicode_and_generic_optional_strings_are_preserved() {
    row_success(&empty());
    let mut row = complete();
    for field in [
        &mut row.provider_request_id,
        &mut row.provenance_schema_version,
        &mut row.provenance_fingerprint,
        &mut row.provider,
        &mut row.model,
        &mut row.adapter,
        &mut row.agent_protocol,
        &mut row.compliance_profile,
        &mut row.reputation_label,
    ] {
        *field = Some(String::new());
    }
    row.request_id.clear();
    row.status.clear();
    row_success(&row);
    let text: String = (0u32..=0x9f)
        .filter_map(char::from_u32)
        .chain([
            '\u{7ff}',
            '\u{800}',
            '\u{d7ff}',
            '\u{e000}',
            '\u{ffff}',
            '\u{10000}',
            '\u{10ffff}',
            '\u{2028}',
            '\u{2029}',
            '鏈',
            '😀',
        ])
        .collect();
    row.request_id = text.clone();
    row.status = text.clone();
    for field in [
        &mut row.provider_request_id,
        &mut row.provenance_schema_version,
        &mut row.provenance_fingerprint,
        &mut row.provider,
        &mut row.model,
        &mut row.adapter,
        &mut row.agent_protocol,
        &mut row.compliance_profile,
        &mut row.reputation_label,
    ] {
        *field = Some(text.clone());
    }
    row_success(&row);
}

#[test]
fn row_invalid_header_presence_numeric_domains_and_extent_are_atomic() {
    let measure = trnm_worker_audit_query_row_measure_hia_v1;
    let emit = trnm_worker_audit_query_row_hia_v1;
    let mut row = complete();
    row.provider_request_id = Some("not-empty".into());
    let good = row_frame(&row);
    for length in 0..108 {
        invalid(measure, emit, &good[..length]);
    }
    let extended = [good.as_slice(), b"x"].concat();
    for frame in [&good[..good.len() - 1], extended.as_slice()] {
        invalid(measure, emit, frame);
    }
    let mut bad = good.clone();
    bad[0] = b'X';
    invalid(measure, emit, &bad);
    let mask = u32::from_le_bytes(good[4..8].try_into().unwrap());
    for bit in 0..9 {
        let mut bad = good.clone();
        bad[4..8].copy_from_slice(&(mask & !(1 << bit)).to_le_bytes());
        invalid(measure, emit, &bad);
    }
    for bit in 15..32 {
        let mut bad = good.clone();
        bad[4..8].copy_from_slice(&(mask | (1 << bit)).to_le_bytes());
        invalid(measure, emit, &bad);
    }
    for (offset, value) in [
        (16, 1u64 << 32),
        (40, 1u64 << 32),
        (56, 1u64 << 32),
        (24, 256),
        (48, 256),
        (32, 65536),
    ] {
        let mut bad = good.clone();
        bad[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        invalid(measure, emit, &bad);
    }
    for index in 0..6 {
        let mut bad = good.clone();
        bad[4..8].copy_from_slice(&(mask & !(1 << (9 + index))).to_le_bytes());
        invalid(measure, emit, &bad);
    }
    for index in 0..11 {
        let mut bad = good.clone();
        let offset = 64 + index * 4;
        bad[offset..offset + 4].copy_from_slice(&u32::MAX.to_le_bytes());
        invalid(measure, emit, &bad);
    }
}

#[test]
fn row_rejects_late_invalid_utf8_and_cross_field_split_codepoints() {
    let measure = trnm_worker_audit_query_row_measure_hia_v1;
    let emit = trnm_worker_audit_query_row_hia_v1;
    let base = row_frame(&empty());
    for malformed in [
        &b"\xff"[..],
        &b"\x80"[..],
        &b"\xc0\x80"[..],
        &b"\xc1\xbf"[..],
        &b"\xe0\x80\x80"[..],
        &b"\xed\xa0\x80"[..],
        &b"\xf0\x80\x80\x80"[..],
        &b"\xf4\x90\x80\x80"[..],
        &b"\xf5\x80\x80\x80"[..],
        &b"\xe2\x82"[..],
    ] {
        let mut payload = b"valid prefix".to_vec();
        payload.extend_from_slice(malformed);
        let mut frame = base.clone();
        frame[64..68].copy_from_slice(&u32::try_from(payload.len()).unwrap().to_le_bytes());
        frame.extend_from_slice(&payload);
        invalid(measure, emit, &frame);
    }
    let mut frame = base;
    frame[64..68].copy_from_slice(&1u32.to_le_bytes());
    frame[68..72].copy_from_slice(&1u32.to_le_bytes());
    frame.extend_from_slice(b"\xc3\xa9");
    invalid(measure, emit, &frame);
}

#[test]
fn row_measure_ignores_capacity_and_emit_refuses_every_short_span_atomically() {
    for row in [empty(), complete()] {
        let frame = row_frame(&row);
        let expected = reference_row(&row);
        let (needed, unchanged) = call(trnm_worker_audit_query_row_measure_hia_v1, &frame, 0, 0);
        assert_eq!(needed as usize, expected.len());
        assert!(unchanged.is_empty());
        for capacity in 0..expected.len() {
            let (returned, bytes) = call(trnm_worker_audit_query_row_hia_v1, &frame, capacity, 17);
            assert_eq!(returned, CAPACITY);
            assert!(bytes.iter().all(|&byte| byte == OUTPUT));
        }
        success(
            trnm_worker_audit_query_row_measure_hia_v1,
            trnm_worker_audit_query_row_hia_v1,
            &frame,
            &expected,
        );
    }
}

#[cfg(target_pointer_width = "64")]
#[test]
fn typed_complete_empty_options_and_full_u64_duplicate_unsorted_hits_match_original() {
    for fingerprint in [None, Some(""), Some("opaque|\"\\\0鏈😀\u{2028}")] {
        let empty = compare_output(&[], &[], fingerprint);
        if fingerprint.is_none() {
            assert_eq!(empty, "{\n  \"hit_indexes\": [],\n  \"records\": []\n}");
        }
        compare_output(
            &[u64::MAX, 0, 17, u64::MAX, 1],
            &[complete(), complete(), complete(), complete(), complete()],
            fingerprint,
        );
        compare_output(&[u64::MAX, 0, u64::MAX], &[], fingerprint);
        compare_output(&[], &[complete(), complete()], fingerprint);
    }
    let mut custom = QueryAuditRecord::from(complete());
    custom.proof_type = Some("custom proof remains generic".into());
    custom.settlement_status = "custom settlement remains generic".into();
    custom.timestamp_unix_ms = Some(u128::MAX);
    let original = serde_json::to_string_pretty(&custom).unwrap();
    assert!(original.contains("custom proof remains generic"));
    assert!(original.contains("340282366920938463463374607431768211455"));
}

#[test]
fn typed_query_accepts_100001_rows_within_original_artifact_domain() {
    let count = 100_001usize;
    let row = empty();
    let line_bytes = serde_json::to_string(&row).unwrap().len() + 1;
    assert!(line_bytes * count < 64 << 20);
    let rows = vec![row; count];
    let mut hits: Vec<u64> = (0..count)
        .rev()
        .map(|value| u64::try_from(value).unwrap())
        .collect();
    hits.push(0);
    let text = compare_output(&hits, &rows, None);
    assert!(text.len() > 1 << 20);
    assert_eq!(hits.len(), count + 1);
    assert_eq!(rows.len(), count);
}

#[test]
fn typed_generic_optional_field_above_17_mib_has_no_exporter_length_limit() {
    let mut row = complete();
    row.model = Some("🧾|".repeat((17 << 20) / 5 + 1));
    row.status = "s".repeat((1 << 20) + 1);
    let model = row.model.as_ref().unwrap().clone();
    assert!(model.len() > 17 << 20);
    let text = compare_output(&[0], std::slice::from_ref(&row), Some("opaque"));
    assert!(text.len() > 19 << 20);
    assert_eq!(row.model.as_deref(), Some(model.as_str()));
    assert_eq!(row.status.len(), (1 << 20) + 1);
}

#[test]
fn typed_duplicate_rows_expand_beyond_64_mib_without_an_aggregate_fragment_cap() {
    let mut row = empty();
    row.request_id = "x".repeat((1 << 20) - 4096);
    assert!(serde_json::to_string(&row).unwrap().len() <= 1 << 20);
    let rows = vec![row; 65];
    let text = compare_output(&[0; 65], &rows, None);
    assert!(text.len() > 64 << 20);
}

#[test]
fn typed_opaque_top_fingerprint_above_17_mib_is_escaped_without_normalization() {
    let fingerprint = "Opaque\0".repeat((17 << 20) / 7 + 1);
    assert!(fingerprint.len() > 17 << 20);
    let text = compare_output(&[], &[], Some(&fingerprint));
    assert!(text.contains("Opaque\\u0000"));
    assert!(!text.contains("opaque"));
    let parsed: serde_json::Value = serde_json::from_str(&text).unwrap();
    assert_eq!(parsed["provenance_fingerprint"], fingerprint);
}
