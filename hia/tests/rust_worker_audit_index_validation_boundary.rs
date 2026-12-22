#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_index_validation.rs"]
mod audit_index_validation;

use audit_index_validation::validate;
use std::collections::BTreeMap;

#[rustfmt::skip]
mod original {
use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub(crate) struct AuditExportIndex {
    pub(crate) version: u8,
    pub(crate) total_records: usize,
    pub(crate) by_task_id: BTreeMap<String, Vec<usize>>,
    pub(crate) by_status: BTreeMap<String, Vec<usize>>,
    pub(crate) by_status_phase: BTreeMap<String, Vec<usize>>,
    pub(crate) by_provider: BTreeMap<String, Vec<usize>>,
    pub(crate) by_model: BTreeMap<String, Vec<usize>>,
    pub(crate) by_agent_protocol: BTreeMap<String, Vec<usize>>,
    pub(crate) by_compliance_profile: BTreeMap<String, Vec<usize>>,
    pub(crate) by_provenance_fingerprint: BTreeMap<String, Vec<usize>>,
}

pub(crate) fn validate_audit_export_index(
    index: &AuditExportIndex,
    exports_len: usize,
) -> Result<()> {
    if index.version != 1 {
        anyhow::bail!(
            "unsupported audit index version={} (expected=1)",
            index.version
        );
    }
    if index.total_records != exports_len {
        anyhow::bail!(
            "audit index total_records mismatch: index={} exports={}",
            index.total_records,
            exports_len
        );
    }

    for (label, offsets) in [
        ("by_task_id", &index.by_task_id),
        ("by_status", &index.by_status),
        ("by_status_phase", &index.by_status_phase),
        ("by_provider", &index.by_provider),
        ("by_model", &index.by_model),
        ("by_agent_protocol", &index.by_agent_protocol),
        ("by_compliance_profile", &index.by_compliance_profile),
        (
            "by_provenance_fingerprint",
            &index.by_provenance_fingerprint,
        ),
    ] {
        for (key, rows) in offsets {
            for idx in rows {
                if *idx >= index.total_records {
                    anyhow::bail!(
                        "audit index offset out of bounds: map={} key={} idx={} total_records={}",
                        label,
                        key,
                        idx,
                        index.total_records
                    );
                }
            }
        }
    }

    Ok(())
}

}
use original::AuditExportIndex as Index;

const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;
const EDGE: usize = 17;
const INPUT: u8 = 0x6b;
const OUTPUT: u8 = 0xfe;
const SCRATCH: u8 = 0x9c;

unsafe extern "C" {
    fn trnm_worker_audit_index_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}
fn empty(total_records: usize) -> Index {
    Index {
        version: 1,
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
fn maps(index: &Index) -> [&BTreeMap<String, Vec<usize>>; 8] {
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
fn map_mut(index: &mut Index, which: usize) -> &mut BTreeMap<String, Vec<usize>> {
    match which {
        0 => &mut index.by_task_id,
        1 => &mut index.by_status,
        2 => &mut index.by_status_phase,
        3 => &mut index.by_provider,
        4 => &mut index.by_model,
        5 => &mut index.by_agent_protocol,
        6 => &mut index.by_compliance_profile,
        7 => &mut index.by_provenance_fingerprint,
        _ => panic!("fixture map out of range"),
    }
}
fn expected(index: &Index, exports: usize) -> Option<String> {
    original::validate_audit_export_index(index, exports)
        .err()
        .map(|error| error.to_string())
}
fn compare(index: &Index, exports: usize) -> Option<String> {
    let wanted = expected(index, exports);
    let observed = validate(index.version, index.total_records, exports, maps(index)).unwrap();
    assert_eq!(
        observed, wanted,
        "complete native result differs from the captured original"
    );
    observed
}
fn packet(message: &str) -> Vec<u8> {
    let mut bytes = (message.len() as u64).to_le_bytes().to_vec();
    bytes.extend_from_slice(message.as_bytes());
    bytes
}
fn encode(index: &Index, exports: usize) -> Vec<u8> {
    let mut bytes = b"WIV1".to_vec();
    bytes.push(index.version);
    bytes.extend([0; 3]);
    bytes.extend((index.total_records as u64).to_le_bytes());
    bytes.extend((exports as u64).to_le_bytes());
    for map in maps(index) {
        bytes.extend((map.len() as u64).to_le_bytes());
        for (key, rows) in map {
            bytes.extend((key.len() as u64).to_le_bytes());
            bytes.extend((rows.len() as u64).to_le_bytes());
            bytes.extend_from_slice(key.as_bytes());
            for value in rows {
                bytes.extend((*value as u64).to_le_bytes());
            }
        }
    }
    bytes
}

fn call(frame: &[u8], capacity: usize, expected_status: u32) -> Vec<u8> {
    let mut input = vec![INPUT; EDGE + frame.len() + EDGE];
    input[EDGE..EDGE + frame.len()].copy_from_slice(frame);
    let mut output = vec![OUTPUT; EDGE + capacity + EDGE];
    let mut scratch = [SCRATCH; EDGE * 3];
    let actual = unsafe {
        trnm_worker_audit_index_validate_hia_v1(
            input.as_ptr().add(EDGE),
            frame.len(),
            output.as_mut_ptr().add(EDGE),
            capacity,
            scratch.as_mut_ptr().add(EDGE),
            EDGE,
        )
    };
    assert_eq!(actual, expected_status);
    assert_eq!(
        &input[EDGE..EDGE + frame.len()],
        frame,
        "complete native input changed"
    );
    assert_eq!(&input[..EDGE], &[INPUT; EDGE]);
    assert_eq!(&input[EDGE + frame.len()..], &[INPUT; EDGE]);
    assert_eq!(&output[..EDGE], &[OUTPUT; EDGE]);
    assert_eq!(&output[EDGE + capacity..], &[OUTPUT; EDGE]);
    assert_eq!(scratch, [SCRATCH; EDGE * 3]);
    let body = &output[EDGE..EDGE + capacity];
    if actual != 1 {
        assert!(
            body.iter().all(|byte| *byte == OUTPUT),
            "native refusal/valid response wrote output"
        );
        return Vec::new();
    }
    assert!(capacity >= 8);
    let length = usize::try_from(u64::from_le_bytes(body[..8].try_into().unwrap())).unwrap();
    assert!(length > 0);
    let end = 8usize.checked_add(length).unwrap();
    assert!(end <= capacity);
    assert!(
        body[end..].iter().all(|byte| *byte == OUTPUT),
        "native successful tail changed"
    );
    std::str::from_utf8(&body[8..end]).unwrap();
    body[..end].to_vec()
}
fn raw_compare(index: &Index, exports: usize) {
    let frame = encode(index, exports);
    match expected(index, exports) {
        None => {
            assert!(call(&frame, 0, 0).is_empty());
            call(&frame, 29, 0);
        }
        Some(message) => {
            let wanted = packet(&message);
            assert_eq!(call(&frame, wanted.len(), 1), wanted);
            assert_eq!(call(&frame, wanted.len() + 31, 1), wanted);
        }
    }
}
fn raw_one_map(which: usize, entries: &[(Vec<u8>, Vec<u64>)], version: u8) -> Vec<u8> {
    let mut frame = b"WIV1".to_vec();
    frame.push(version);
    frame.extend([0; 3]);
    frame.extend(1u64.to_le_bytes());
    frame.extend(1u64.to_le_bytes());
    for map in 0..8 {
        if map == which {
            frame.extend((entries.len() as u64).to_le_bytes());
            for (key, rows) in entries {
                frame.extend((key.len() as u64).to_le_bytes());
                frame.extend((rows.len() as u64).to_le_bytes());
                frame.extend(key);
                for row in rows {
                    frame.extend(row.to_le_bytes());
                }
            }
        } else {
            frame.extend(0u64.to_le_bytes());
        }
    }
    frame
}

#[test]
fn typed_original_priority_and_full_usize_are_preserved() {
    for version in [0, 1, 2, 255] {
        for total in [0, 1, u32::MAX as usize, usize::MAX] {
            for exports in [0, 1, u32::MAX as usize, usize::MAX] {
                let mut index = empty(total);
                index.version = version;
                index.by_task_id.insert(String::new(), vec![usize::MAX, 0]);
                compare(&index, exports);
            }
        }
    }
    let mut index = empty(usize::MAX);
    index
        .by_status
        .insert("anything".into(), vec![usize::MAX - 1, 0, usize::MAX - 1]);
    assert_eq!(compare(&index, usize::MAX), None);
    index
        .by_status
        .get_mut("anything")
        .unwrap()
        .push(usize::MAX);
    assert!(compare(&index, usize::MAX)
        .unwrap()
        .contains(&usize::MAX.to_string()));
}

#[test]
fn typed_all_eight_maps_preserve_first_error_and_raw_display_keys() {
    let labels = [
        "by_task_id",
        "by_status",
        "by_status_phase",
        "by_provider",
        "by_model",
        "by_agent_protocol",
        "by_compliance_profile",
        "by_provenance_fingerprint",
    ];
    for (which, label) in labels.iter().enumerate() {
        let mut index = empty(2);
        for slot in 0..8 {
            map_mut(&mut index, slot).insert(String::new(), vec![1, 0, 1]);
        }
        let key = "{index_path}\0雪\n🧾";
        map_mut(&mut index, which).insert(key.into(), vec![1, 0, usize::MAX, 2]);
        if which + 1 < 8 {
            map_mut(&mut index, which + 1).insert(String::new(), vec![2]);
        }
        assert_eq!(
            compare(&index, 2).unwrap(),
            format!(
                "audit index offset out of bounds: map={label} key={key} idx={} total_records=2",
                usize::MAX
            )
        );
        raw_compare(&index, 2);
        map_mut(&mut index, which).insert(String::new(), vec![2]);
        assert_eq!(
            compare(&index, 2).unwrap(),
            format!("audit index offset out of bounds: map={label} key= idx=2 total_records=2")
        );
    }
}

#[test]
fn typed_empty_keys_vectors_arbitrary_maps_and_duplicate_unsorted_hits_are_valid() {
    let mut index = empty(0);
    for which in 0..8 {
        for key in ["", "0007", "not-a-number", "***", "\0\n", "雪🧾"] {
            map_mut(&mut index, which).insert(key.into(), vec![]);
        }
    }
    assert_eq!(compare(&index, 0), None);
    raw_compare(&index, 0);
    index.total_records = 3;
    for which in 0..8 {
        for rows in map_mut(&mut index, which).values_mut() {
            *rows = vec![2, 0, 2, 1, 0, 2];
        }
    }
    assert_eq!(compare(&index, 3), None);
    raw_compare(&index, 3);
}

#[test]
fn typed_unicode_boundaries_and_control_bytes_use_original_display() {
    let mut keys: Vec<String> = (0u8..=127)
        .map(|byte| char::from(byte).to_string())
        .collect();
    keys.extend(
        [
            "é",
            "雪",
            "🧾",
            "\u{80}",
            "\u{7ff}",
            "\u{800}",
            "\u{d7ff}",
            "\u{e000}",
            "\u{ffff}",
            "\u{10000}",
            "\u{10ffff}",
            "a\0\r\n\t{index_path}",
        ]
        .into_iter()
        .map(str::to_owned),
    );
    for key in keys {
        for which in 0..8 {
            let mut index = empty(1);
            map_mut(&mut index, which).insert(key.clone(), vec![1]);
            let diagnostic = compare(&index, 1).unwrap();
            assert!(diagnostic
                .as_bytes()
                .windows(key.len())
                .any(|part| part == key.as_bytes()));
            raw_compare(&index, 1);
        }
    }
}

#[test]
fn typed_100001_rows_and_excess_map_keys_have_no_old_budget() {
    let count = 100_001;
    let mut index = empty(count);
    let mut rows: Vec<_> = (0..count).rev().collect();
    rows.extend([0, count - 1, 0]);
    index.by_task_id.insert("unrelated task text".into(), rows);
    for ordinal in 0..count + 1 {
        index.by_model.insert(format!("model-{ordinal:06}"), vec![]);
    }
    assert!(index.by_model.len() > count);
    assert!(index.by_task_id["unrelated task text"].len() > count);
    assert_eq!(compare(&index, count), None);
    index
        .by_provenance_fingerprint
        .insert("last\0雪".into(), vec![count - 1, count]);
    compare(&index, count);
    raw_compare(&index, count);
}

#[test]
fn typed_diagnostic_key_above_17_mib_retains_all_original_bytes() {
    let mut key = "雪\0\n".repeat((17 << 20) / 5 + 1);
    key.push_str("{index_path}");
    assert!(key.len() > 17 << 20);
    let mut index = empty(1);
    index
        .by_provenance_fingerprint
        .insert(key.clone(), vec![usize::MAX]);
    let actual = compare(&index, 1).unwrap();
    assert_eq!(actual, format!("audit index offset out of bounds: map=by_provenance_fingerprint key={key} idx={} total_records=1", usize::MAX));
    assert_eq!(
        call(&encode(&index, 1), actual.len() + 8, 1),
        packet(&actual)
    );
}

#[test]
fn raw_every_version_and_u64_extremes_preserve_original_priority() {
    for version in 0..=255 {
        let mut index = empty(1);
        index.version = version;
        index.by_provider.insert("late".into(), vec![usize::MAX]);
        raw_compare(&index, 0);
    }
    for total in [0, 1, u32::MAX as usize, (u32::MAX as usize) + 1, usize::MAX] {
        let mut index = empty(total);
        for offset in [0, total.saturating_sub(1), total, usize::MAX] {
            index.by_task_id.insert("arbitrary".into(), vec![offset]);
            raw_compare(&index, total);
        }
    }
}

#[test]
fn raw_valid_zero_capacity_and_every_short_semantic_output_are_atomic() {
    let valid = encode(&empty(0), 0);
    call(&valid, 0, 0);
    call(&valid, 137, 0);
    let mut index = empty(0);
    index.version = 255;
    let frame = encode(&index, 0);
    let wanted = packet(&expected(&index, 0).unwrap());
    assert_eq!(wanted.len(), 56);
    for capacity in 0..wanted.len() {
        call(&frame, capacity, CAPACITY);
    }
    assert_eq!(call(&frame, wanted.len(), 1), wanted);
    let mut index = empty(1);
    index
        .by_provenance_fingerprint
        .insert("\0雪\n{index_path}".into(), vec![usize::MAX]);
    let frame = encode(&index, 1);
    let wanted = packet(&expected(&index, 1).unwrap());
    for capacity in 0..wanted.len() {
        call(&frame, capacity, CAPACITY);
    }
    assert_eq!(call(&frame, wanted.len() + 19, 1), wanted);
}

#[test]
fn raw_header_exact_extent_and_count_overflows_refuse_without_writes() {
    let valid = encode(&empty(0), 0);
    assert_eq!(valid.len(), 88);
    for length in 0..valid.len() {
        call(&valid[..length], 0, INVALID);
        call(&valid[..length], 149, INVALID);
    }
    for at in [0, 1, 2, 3, 5, 6, 7] {
        let mut changed = valid.clone();
        changed[at] ^= 1;
        call(&changed, 149, INVALID);
    }
    let mut trailing = valid.clone();
    trailing.push(0);
    call(&trailing, 149, INVALID);
    let frame = raw_one_map(7, &[(b"z".to_vec(), vec![0])], 255);
    for (at, value) in [
        (80, u64::MAX),
        (88, u64::MAX),
        (96, u64::MAX),
        (96, (u64::MAX / 8) + 1),
        (88, 4096),
        (96, 4096),
    ] {
        let mut changed = frame.clone();
        changed[at..at + 8].copy_from_slice(&value.to_le_bytes());
        call(&changed, 0, INVALID);
        call(&changed, 149, INVALID);
    }
}

#[test]
fn raw_late_utf8_and_key_order_precede_semantics_and_capacity() {
    let invalid_keys = [
        vec![0x80],
        vec![0xc0, 0xaf],
        vec![0xe0, 0x80, 0x80],
        vec![0xed, 0xa0, 0x80],
        vec![0xf4, 0x90, 0x80, 0x80],
        vec![0xe2, 0x82],
    ];
    for key in invalid_keys {
        let frame = raw_one_map(7, &[(key, vec![u64::MAX])], 255);
        call(&frame, 0, INVALID);
        call(&frame, 199, INVALID);
    }
    for entries in [
        vec![(b"b".to_vec(), vec![]), (b"a".to_vec(), vec![])],
        vec![(b"a".to_vec(), vec![]), (b"a".to_vec(), vec![])],
        vec![(vec![], vec![]), (vec![], vec![])],
        vec![(b"a".to_vec(), vec![]), (vec![], vec![])],
    ] {
        let frame = raw_one_map(7, &entries, 255);
        call(&frame, 0, INVALID);
        call(&frame, 199, INVALID);
    }
    let next_key = "\u{800}".repeat(54).into_bytes();
    assert_eq!(next_key.len(), 162);
    let split = raw_one_map(7, &[(vec![0xc2], vec![]), (next_key, vec![])], 255);
    call(&split, 199, INVALID);
    let accepted = raw_one_map(7, &[(vec![], vec![0, 0]), (b"a".to_vec(), vec![])], 1);
    call(&accepted, 0, 0);
}

#[test]
fn raw_frame_above_64_mib_keeps_the_late_offset_and_full_input_domain() {
    let count = (64 << 20) / 8 + 1;
    let mut index = empty(1);
    let mut rows = vec![0; count];
    rows[count - 1] = 1;
    index.by_status.insert("wide arbitrary map".into(), rows);
    let frame = encode(&index, 1);
    assert!(frame.len() > 64 << 20);
    let wanted = packet(&expected(&index, 1).unwrap());
    assert_eq!(call(&frame, wanted.len(), 1), wanted);
    call(&frame, wanted.len() - 1, CAPACITY);
}

#[test]
fn typed_original_serde_duplicate_map_keys_and_unknown_fields_are_preserved() {
    let raw = r#"{
        "by_provenance_fingerprint":{},
        "version":1,
        "total_records":1,
        "by_task_id":{"z":[1],"z":[0],"":[0,0],"任意":[]},
        "by_status":{},
        "by_status_phase":{},
        "by_provider":{},
        "by_model":{},
        "by_agent_protocol":{},
        "by_compliance_profile":{},
        "unknown":{"nested":[1,true,null]}
    }"#;
    let index: Index = serde_json::from_str(raw).unwrap();
    assert_eq!(index.by_task_id["z"], vec![0]);
    assert_eq!(index.by_task_id.len(), 3);
    assert_eq!(compare(&index, 1), None);
    raw_compare(&index, 1);
    let raw = raw.replace(
        "\"total_records\":1",
        "\"total_records\":18446744073709551615",
    );
    let index: Index = serde_json::from_str(&raw).unwrap();
    assert_eq!(index.total_records, usize::MAX);
    assert_eq!(compare(&index, usize::MAX), None);
    assert!(
        serde_json::from_str::<Index>(&raw.replace("\"version\":1", "\"version\":256")).is_err()
    );
}
