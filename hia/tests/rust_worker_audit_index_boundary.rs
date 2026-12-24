//! Standalone tests linked to the three actual pinned Selfhost index entries.
//!
//! This file supplies no fake native symbol and runs no Cargo build. Compile
//! with rustc --test, linking the separately generated WIG2, WIX measure and
//! unchanged WIX1 emitter objects. The large case exceeds both historical
//! fixture caps and exercises the entire 100,000-row canonical exporter domain.
//! Test-only BTreeMap construction and JSON formatting are independent oracles;
//! they are never available to the production typed bridge.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index.rs"]
mod audit_index;

use audit_index::{group, IndexError, IndexGroups, IndexMaps, IndexRow};
use std::collections::BTreeMap;
use std::fmt::Write;

const INVALID: u32 = 0xffff_ffff;
const INSUFFICIENT: u32 = 0xffff_fffe;
const GUARD: usize = 17;
const FILL: u8 = 0xa5;
const INPUT_FILL: u8 = 0x6b;
const SCRATCH_FILL: u8 = 0x9c;
const NAMES: [&str; 8] = [
    "by_task_id",
    "by_status",
    "by_status_phase",
    "by_provider",
    "by_model",
    "by_agent_protocol",
    "by_compliance_profile",
    "by_provenance_fingerprint",
];
const STATUSES: [&str; 4] = [
    "reveal_submitted",
    "rejected",
    "failed_submission",
    "failed_adapter",
];

type NativeEntry = unsafe extern "C" fn(*const u8, usize, *mut u8, usize, *mut u8, usize) -> u32;

#[derive(Clone, Copy)]
enum Entry {
    Group,
    Measure,
    Emit,
}

unsafe extern "C" {
    fn trnm_worker_audit_index_group_wig2_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_index_wire_measure_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_worker_audit_index_wire_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn row(task_id: u64, status: &str) -> IndexRow<'_> {
    IndexRow {
        task_id,
        status,
        provider: None,
        model: None,
        agent_protocol: None,
        compliance_profile: None,
        provenance_fingerprint: None,
    }
}

fn maps(index: &IndexMaps) -> [&IndexGroups; 8] {
    [
        &index.by_task_id,
        &index.by_status,
        &index.by_status_phase,
        &index.by_provider,
        &index.by_model,
        &index.by_agent_protocol,
        &index.by_compliance_profile,
        &index.by_provenance_fingerprint,
    ]
}

fn empty_maps(total_records: usize) -> IndexMaps {
    IndexMaps {
        total_records,
        by_task_id: BTreeMap::new(),
        by_status: BTreeMap::new(),
        by_status_phase: BTreeMap::new(),
        by_provider: BTreeMap::new(),
        by_model: BTreeMap::new(),
        by_agent_protocol: BTreeMap::new(),
        by_compliance_profile: BTreeMap::new(),
        by_provenance_fingerprint: BTreeMap::new(),
    }
}

// This follows the original generic builder only for its proven canonical
// exporter subset. The production module cannot call this test-only oracle.
fn original_canonical_index(rows: &[IndexRow<'_>]) -> IndexMaps {
    let mut index = empty_maps(rows.len());
    for (ordinal, row) in rows.iter().enumerate() {
        index
            .by_task_id
            .entry(row.task_id.to_string())
            .or_default()
            .push(ordinal);
        index
            .by_status
            .entry(row.status.to_owned())
            .or_default()
            .push(ordinal);
        let phase = if row.status == "rejected" {
            "terminal"
        } else {
            "active"
        };
        index
            .by_status_phase
            .entry(phase.to_owned())
            .or_default()
            .push(ordinal);
        for (map, value) in [
            (&mut index.by_provider, row.provider),
            (&mut index.by_model, row.model),
            (&mut index.by_agent_protocol, row.agent_protocol),
            (&mut index.by_compliance_profile, row.compliance_profile),
            (
                &mut index.by_provenance_fingerprint,
                row.provenance_fingerprint,
            ),
        ] {
            if let Some(value) = value.filter(|value| !value.is_empty()) {
                map.entry(value.to_owned()).or_default().push(ordinal);
            }
        }
    }
    index
}

fn quoted(value: &str) -> String {
    let mut out = String::from("\"");
    for ch in value.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{8}' => out.push_str("\\b"),
            '\u{c}' => out.push_str("\\f"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{0}'..='\u{1f}' => write!(out, "\\u{:04x}", ch as u32).unwrap(),
            _ => out.push(ch),
        }
    }
    out.push('"');
    out
}

fn pretty(index: &IndexMaps) -> String {
    let mut out = format!(
        "{{\n  \"version\": 1,\n  \"total_records\": {}",
        index.total_records
    );
    for (name, map) in NAMES.iter().zip(maps(index)) {
        write!(out, ",\n  \"{name}\": {{").unwrap();
        for (position, (key, hits)) in map.iter().enumerate() {
            if position != 0 {
                out.push(',');
            }
            write!(out, "\n    {}: [", quoted(key)).unwrap();
            for (hit, ordinal) in hits.iter().enumerate() {
                if hit != 0 {
                    out.push(',');
                }
                write!(out, "\n      {ordinal}").unwrap();
            }
            out.push_str("\n    ]");
        }
        if !map.is_empty() {
            out.push_str("\n  ");
        }
        out.push('}');
    }
    out.push_str("\n}");
    out
}

fn wire(index: &IndexMaps) -> Vec<u8> {
    let mut result = b"WIX1".to_vec();
    result.extend_from_slice(&(index.total_records as u32).to_le_bytes());
    for map in maps(index) {
        result.extend_from_slice(&(map.len() as u32).to_le_bytes());
        for (key, hits) in map {
            result.extend_from_slice(&(key.len() as u32).to_le_bytes());
            result.extend_from_slice(&(hits.len() as u32).to_le_bytes());
            result.extend_from_slice(key.as_bytes());
            for &ordinal in hits {
                result.extend_from_slice(&(ordinal as u32).to_le_bytes());
            }
        }
    }
    result
}

fn frame(rows: &[IndexRow<'_>]) -> Vec<u8> {
    let mut result = b"WIG2".to_vec();
    result.extend_from_slice(&(rows.len() as u32).to_le_bytes());
    for row in rows {
        let fields = [
            row.status,
            row.provider.unwrap_or(""),
            row.model.unwrap_or(""),
            row.agent_protocol.unwrap_or(""),
            row.compliance_profile.unwrap_or(""),
            row.provenance_fingerprint.unwrap_or(""),
        ];
        result.extend_from_slice(&row.task_id.to_le_bytes());
        for field in fields {
            result.push(u8::try_from(field.len()).unwrap());
        }
        for field in fields {
            result.extend_from_slice(field.as_bytes());
        }
    }
    result
}

fn scratch_size(count: usize) -> usize {
    102_400 + 2 * (464 * count + 40 * count.div_ceil(64).max(1))
}

fn raw(
    entry: Entry,
    bytes: &[u8],
    capacity: usize,
    scratch_length: usize,
    mutable_scratch: usize,
) -> (u32, Vec<u8>) {
    let mut input = bytes.to_vec();
    input.resize(bytes.len() + GUARD, INPUT_FILL);
    let input_before = input.clone();
    let mut output = vec![FILL; capacity + GUARD];
    let mut scratch = vec![SCRATCH_FILL; scratch_length + GUARD];
    let function: NativeEntry = match entry {
        Entry::Group => trnm_worker_audit_index_group_wig2_hia_v1,
        Entry::Measure => trnm_worker_audit_index_wire_measure_hia_v1,
        Entry::Emit => trnm_worker_audit_index_wire_hia_v1,
    };
    // SAFETY: the function pointer is one of the actual linked Selfhost
    // entries, never a fake. These live allocations are disjoint and include
    // sentinels outside all admitted spans. Native retains no pointer.
    let returned = unsafe {
        function(
            input.as_ptr(),
            bytes.len(),
            output.as_mut_ptr(),
            capacity,
            scratch.as_mut_ptr(),
            scratch_length,
        )
    };
    assert_eq!(input, input_before, "native input changed");
    assert!(
        scratch[mutable_scratch..]
            .iter()
            .all(|&byte| byte == SCRATCH_FILL),
        "native scratch suffix changed"
    );
    assert_eq!(
        output[capacity..],
        [FILL; GUARD],
        "native output guard changed"
    );
    if matches!(returned, INVALID | INSUFFICIENT) {
        assert!(
            output.iter().all(|&byte| byte == FILL),
            "refusal published output"
        );
    } else if !matches!(entry, Entry::Measure) {
        assert!(
            (returned as usize) <= capacity,
            "native return exceeds output"
        );
        assert!(
            output[returned as usize..].iter().all(|&byte| byte == FILL),
            "native success tail changed"
        );
    } else {
        assert!(
            output.iter().all(|&byte| byte == FILL),
            "measure wrote its output"
        );
    }
    output.truncate(capacity);
    (returned, output)
}

fn raw_group(bytes: &[u8], count: usize, capacity: usize) -> (u32, Vec<u8>) {
    let size = scratch_size(count);
    raw(Entry::Group, bytes, capacity, size + 23, size)
}

fn raw_measure(bytes: &[u8], capacity: usize, scratch: usize) -> u32 {
    raw(Entry::Measure, bytes, capacity, scratch, 0).0
}

fn compare(rows: &[IndexRow<'_>]) {
    let expected = original_canonical_index(rows);
    let native = group(rows).unwrap();
    assert!(native.maps == expected, "complete grouped maps differ");
    assert!(
        native.wire.as_bytes() == wire(&expected),
        "complete native wire differs"
    );
    assert!(
        native.wire.serialize_pretty().unwrap() == pretty(&expected),
        "complete native JSON differs"
    );
}

#[test]
fn typed_empty_has_all_eight_maps_exact_wire_and_exact_236_byte_json() {
    let native = group(&[]).unwrap();
    let expected = concat!(
        "{\n",
        "  \"version\": 1,\n",
        "  \"total_records\": 0,\n",
        "  \"by_task_id\": {},\n",
        "  \"by_status\": {},\n",
        "  \"by_status_phase\": {},\n",
        "  \"by_provider\": {},\n",
        "  \"by_model\": {},\n",
        "  \"by_agent_protocol\": {},\n",
        "  \"by_compliance_profile\": {},\n",
        "  \"by_provenance_fingerprint\": {}\n",
        "}"
    );
    assert_eq!(expected.len(), 236);
    assert_eq!(native.wire.as_bytes(), wire(&empty_maps(0)));
    assert_eq!(native.wire.serialize_pretty().unwrap(), expected);
    assert_eq!(native.maps, empty_maps(0));
}

#[test]
fn typed_global_lexical_order_and_equal_key_rebase_cover_every_leaf_boundary() {
    let model = "M".repeat(128);
    let fingerprint = "b".repeat(64);
    let rows: Vec<_> = (0..257)
        .map(|i| IndexRow {
            task_id: [2, 10, 20, u64::MAX, 0, 1][i % 6],
            status: STATUSES[i % 4],
            provider: Some(["Acme", "Acme West", "Acme!", "acme", "A\"\\B"][i % 5]),
            model: (i % 7 != 0).then_some(model.as_str()),
            agent_protocol: Some(if i % 3 == 0 { "a2a" } else { "mcp" }),
            compliance_profile: (i % 5 != 0).then_some("audit-readonly-v1"),
            provenance_fingerprint: (i % 2 == 0).then_some(fingerprint.as_str()),
        })
        .collect();
    for count in [1, 63, 64, 65, 127, 128, 129, 255, 256, 257] {
        compare(&rows[..count]);
    }
    let repeated = vec![row(u64::MAX, "rejected"); 129];
    let native = group(&repeated).unwrap();
    assert_eq!(
        native.maps.by_task_id[&u64::MAX.to_string()],
        (0..129).collect::<Vec<_>>()
    );
    assert_eq!(
        native.maps.by_status_phase["terminal"],
        (0..129).collect::<Vec<_>>()
    );
}

#[test]
fn typed_full_100000_row_domain_has_no_leaf_or_fixture_size_cap() {
    let providers: Vec<_> = (0..17)
        .map(|i| format!("P{}{:03}", "p".repeat(60), i))
        .collect();
    let models: Vec<_> = (0..19)
        .map(|i| format!("M{}{:03}", "m".repeat(124), i))
        .collect();
    let compliance: Vec<_> = (0..11)
        .map(|i| format!("c{}-{:03}", "a".repeat(59), i))
        .collect();
    let fingerprints: Vec<_> = (0..13).map(|i| format!("{i:064x}")).collect();
    assert!(providers.iter().all(|value| value.len() == 64));
    assert!(models.iter().all(|value| value.len() == 128));
    assert!(compliance.iter().all(|value| value.len() == 64));
    let rows: Vec<_> = (0..100_000)
        .map(|i| IndexRow {
            task_id: if i == 0 {
                u64::MAX
            } else {
                (99_999 - i) as u64
            },
            status: STATUSES[i % 4],
            provider: Some(&providers[i % providers.len()]),
            model: Some(&models[i % models.len()]),
            agent_protocol: Some(if i % 2 == 0 { "a2a" } else { "mcp" }),
            compliance_profile: Some(&compliance[i % compliance.len()]),
            provenance_fingerprint: Some(&fingerprints[i % fingerprints.len()]),
        })
        .collect();
    let input_length = frame(&rows).len();
    assert!(input_length > 17 << 20);
    assert!(input_length <= 35_400_008);
    assert_eq!(scratch_size(rows.len()), 93_027_440);
    compare(&rows);
}

#[test]
fn typed_shape_refusal_never_normalizes_an_out_of_projection_value() {
    for status in [
        "",
        "pending",
        "Rejected",
        "rejected ",
        "rejected\0",
        "已拒绝",
    ] {
        assert_eq!(group(&[row(0, status)]), Err(IndexError::NativeRefusal));
    }
    let over_model = "m".repeat(129);
    for (provider, model, protocol, compliance, fingerprint) in [
        (Some("P\0"), None, None, None, None),
        (Some("é"), None, None, None, None),
        (None, Some(over_model.as_str()), None, None, None),
        (None, None, Some("mcpp"), None, None),
        (None, None, None, Some("a\nb"), None),
        (None, None, None, None, Some("a\u{7f}")),
    ] {
        let mut input = row(0, "rejected");
        input.provider = provider;
        input.model = model;
        input.agent_protocol = protocol;
        input.compliance_profile = compliance;
        input.provenance_fingerprint = fingerprint;
        assert_eq!(group(&[input]), Err(IndexError::NativeRefusal));
    }
    let unrepresentable = "m".repeat(256);
    let mut input = row(0, "rejected");
    input.model = Some(&unrepresentable);
    assert_eq!(group(&[input]), Err(IndexError::InvalidInput));
    assert_eq!(
        group(&vec![row(0, "rejected"); 100_001]),
        Err(IndexError::InvalidInput)
    );
    for field in 0..5 {
        let mut empty_optional = row(0, "rejected");
        match field {
            0 => empty_optional.provider = Some(""),
            1 => empty_optional.model = Some(""),
            2 => empty_optional.agent_protocol = Some(""),
            3 => empty_optional.compliance_profile = Some(""),
            _ => empty_optional.provenance_fingerprint = Some(""),
        }
        assert_eq!(
            group(&[empty_optional]),
            Err(IndexError::InvalidInput),
            "present empty optional field {field} must not become absent"
        );
    }
    compare(&[row(0, "rejected")]);
}

#[test]
fn raw_group_header_precedence_and_late_invalid_rows_refuse_atomically() {
    let base = vec![row(2, "rejected"); 129];
    let valid = frame(&base);
    let mut late_status = base.clone();
    late_status[128].status = "pending";
    let long_model = "m".repeat(129);
    let mut late_model = base.clone();
    late_model[128].model = Some(&long_model);
    let mut late_utf8_rows = base.clone();
    late_utf8_rows[128].provider = Some("P");
    let mut late_utf8 = frame(&late_utf8_rows);
    *late_utf8.last_mut().unwrap() = 0xff;
    let mut trailing = valid.clone();
    trailing.push(0);
    for bad in [
        frame(&late_status),
        frame(&late_model),
        late_utf8,
        trailing,
        valid[..valid.len() - 1].to_vec(),
    ] {
        for capacity in [0, 512] {
            assert_eq!(raw_group(&bad, 129, capacity).0, INVALID);
        }
        let short = scratch_size(129) - 1;
        assert_eq!(raw(Entry::Group, &bad, 512, short, short,).0, INSUFFICIENT);
    }
    let mut too_many = b"WIG2".to_vec();
    too_many.extend_from_slice(&100_001_u32.to_le_bytes());
    for bad in [
        Vec::new(),
        b"WIG2".to_vec(),
        b"WIG1\0\0\0\0".to_vec(),
        too_many,
    ] {
        assert_eq!(raw(Entry::Group, &bad, 0, 0, 0,).0, INVALID);
    }
}

#[test]
fn raw_group_exact_and_short_output_scratch_preserve_every_guard_and_tail() {
    for count in [0, 1, 65, 129] {
        let rows = vec![row(2, "rejected"); count];
        let expected = wire(&original_canonical_index(&rows));
        let input = frame(&rows);
        let bound = 40 + 464 * count;
        let (written, found) = raw_group(&input, count, bound + 31);
        assert_eq!(written as usize, expected.len());
        assert_eq!(&found[..written as usize], expected);
        for capacity in [0, expected.len() - 1] {
            assert_eq!(raw_group(&input, count, capacity).0, INSUFFICIENT);
        }
        assert_eq!(
            raw_group(&input, count, expected.len()),
            (expected.len() as u32, expected)
        );
        for short in [0, scratch_size(count) - 1] {
            assert_eq!(
                raw(Entry::Group, &input, bound, short, short,).0,
                INSUFFICIENT
            );
        }
    }
}

#[test]
fn raw_wix_measure_and_emitter_preserve_full_buffers_and_original_escaping() {
    let mut index = empty_maps(4);
    index.by_task_id.insert("10".into(), vec![0, 2]);
    index.by_task_id.insert("2".into(), vec![1, 3]);
    index
        .by_provider
        .insert("\0\u{8}\u{c}\n\r\t\"\\é鏈".into(), vec![0, 3]);
    index.by_provider.insert("prefix".into(), vec![1]);
    index.by_provider.insert("prefix!".into(), vec![2]);
    let bytes = wire(&index);
    let expected = pretty(&index);
    for (capacity, scratch) in [(0, 0), (17, 23), (1024, 129)] {
        assert_eq!(
            raw_measure(&bytes, capacity, scratch),
            expected.len() as u32
        );
    }
    let (written, output) = raw(Entry::Emit, &bytes, expected.len() + 31, 71, 0);
    assert_eq!(written as usize, expected.len());
    assert_eq!(&output[..written as usize], expected.as_bytes());
    assert!(!expected.ends_with('\n'));
}

#[test]
fn raw_wix_every_short_empty_output_refuses_without_partial_publication() {
    let bytes = wire(&empty_maps(0));
    assert_eq!(raw_measure(&bytes, 0, 0), 236);
    for capacity in 0..236 {
        assert_eq!(raw(Entry::Emit, &bytes, capacity, 19, 0,).0, INSUFFICIENT);
    }
    let (written, output) = raw(Entry::Emit, &bytes, 236, 19, 0);
    assert_eq!(written, 236);
    assert_eq!(output, pretty(&empty_maps(0)).as_bytes());
}

fn malformed_final_map(key_hits: &[(&[u8], &[u32])]) -> Vec<u8> {
    let mut bytes = b"WIX1".to_vec();
    bytes.extend_from_slice(&3_u32.to_le_bytes());
    // Seven valid maps precede the malformed final one.
    for _ in 0..7 {
        bytes.extend_from_slice(&0_u32.to_le_bytes());
    }
    bytes.extend_from_slice(&(key_hits.len() as u32).to_le_bytes());
    for (key, hits) in key_hits {
        bytes.extend_from_slice(&(key.len() as u32).to_le_bytes());
        bytes.extend_from_slice(&(hits.len() as u32).to_le_bytes());
        bytes.extend_from_slice(key);
        for ordinal in *hits {
            bytes.extend_from_slice(&ordinal.to_le_bytes());
        }
    }
    bytes
}

#[test]
fn raw_wix_measure_and_original_emitter_share_complete_late_refusal_rules() {
    let good = malformed_final_map(&[(b"last", &[0, 2])]);
    let mut wrong_magic = good.clone();
    wrong_magic[..4].copy_from_slice(b"WIX2");
    let mut too_many = good.clone();
    too_many[4..8].copy_from_slice(&100_001_u32.to_le_bytes());
    let mut trailing = good.clone();
    trailing.push(0);
    let mut invalid = vec![
        Vec::new(),
        wrong_magic,
        too_many,
        trailing,
        good[..good.len() - 1].to_vec(),
    ];
    for entries in [
        vec![(b"2".as_slice(), &[0][..]), (b"10".as_slice(), &[1][..])],
        vec![(b"a".as_slice(), &[0][..]), (b"a".as_slice(), &[2][..])],
        vec![(b"".as_slice(), &[0][..])],
        vec![(b"\xc3".as_slice(), &[0][..])],
        vec![(b"key".as_slice(), &[][..])],
        vec![(b"key".as_slice(), &[3][..])],
        vec![(b"key".as_slice(), &[2, 1][..])],
        vec![(b"key".as_slice(), &[1, 1][..])],
        vec![
            (b"a".as_slice(), &[0, 1][..]),
            (b"b".as_slice(), &[1, 2][..]),
        ],
    ] {
        invalid.push(malformed_final_map(&entries));
    }
    for bytes in invalid {
        for capacity in [0, 1024] {
            assert_eq!(raw_measure(&bytes, capacity, 19), INVALID);
            assert_eq!(raw(Entry::Emit, &bytes, capacity, 19, 0,).0, INVALID);
        }
    }
}
