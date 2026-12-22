#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_query_offsets.rs"]
mod audit_query_offsets;

use std::collections::BTreeMap;

pub(crate) struct EnterpriseAuditExportRecord {
    pub(crate) ordinal: usize,
}

pub(crate) struct AuditExportIndex {
    pub(crate) by_task_id: BTreeMap<String, Vec<usize>>,
}

pub(crate) fn query_audit_export_by_task_id<'a>(
    exports: &'a [EnterpriseAuditExportRecord],
    index: &AuditExportIndex,
    task_id: u64,
) -> Vec<&'a EnterpriseAuditExportRecord> {
    index
        .by_task_id
        .get(&task_id.to_string())
        .into_iter()
        .flat_map(|rows| rows.iter().filter_map(|idx| exports.get(*idx)))
        .collect()
}

fn original_task_select(exports_len: usize, offsets: &[usize]) -> Vec<usize> {
    let exports: Vec<_> = (0..exports_len)
        .map(|ordinal| EnterpriseAuditExportRecord { ordinal })
        .collect();
    let index = AuditExportIndex {
        by_task_id: BTreeMap::from([("23".to_owned(), offsets.to_vec())]),
    };
    query_audit_export_by_task_id(&exports, &index, 23)
        .into_iter()
        .map(|row| row.ordinal)
        .collect()
}

const PAD: usize = 19;
const IN_FILL: u8 = 0x69;
const OUT_FILL: u8 = 0xa6;
const SCRATCH_FILL: u8 = 0x95;

unsafe extern "C" {
    fn trnm_worker_audit_query_offsets_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(exports_len: u64, offsets: &[u64]) -> Vec<u8> {
    let mut bytes = b"WQO1\0\0\0\0".to_vec();
    bytes.extend_from_slice(&exports_len.to_le_bytes());
    bytes.extend_from_slice(&(offsets.len() as u64).to_le_bytes());
    for offset in offsets {
        bytes.extend_from_slice(&offset.to_le_bytes());
    }
    bytes
}

fn wire(offsets: &[u64]) -> Vec<u8> {
    let mut bytes = (offsets.len() as u64).to_le_bytes().to_vec();
    for offset in offsets {
        bytes.extend_from_slice(&offset.to_le_bytes());
    }
    bytes
}

fn observe(input_bytes: &[u8], output_len: usize, scratch_len: usize) -> (u32, Vec<u8>) {
    let mut input = vec![IN_FILL; PAD + input_bytes.len() + PAD];
    input[PAD..PAD + input_bytes.len()].copy_from_slice(input_bytes);
    let before = input.clone();
    let mut output = vec![OUT_FILL; PAD + output_len + PAD];
    let mut scratch = vec![SCRATCH_FILL; PAD + scratch_len + PAD];
    let result = unsafe {
        trnm_worker_audit_query_offsets_hia_v1(
            input[PAD..].as_ptr(),
            input_bytes.len(),
            output[PAD..].as_mut_ptr(),
            output_len,
            scratch[PAD..].as_mut_ptr(),
            scratch_len,
        )
    };
    assert_eq!(input, before, "native changed its input or input guard");
    assert!(scratch.iter().all(|&value| value == SCRATCH_FILL));
    assert_eq!(&output[..PAD], &[OUT_FILL; PAD]);
    assert_eq!(&output[PAD + output_len..], &[OUT_FILL; PAD]);
    (result, output[PAD..PAD + output_len].to_vec())
}

fn rejected(input: &[u8], output_len: usize, status: u32) {
    let (returned, output) = observe(input, output_len, 31);
    assert_eq!(returned, status);
    assert!(output.iter().all(|&value| value == OUT_FILL));
}

fn accepted(input: &[u8], expected: &[u64], extra: usize, scratch: usize) {
    let prefix = wire(expected);
    let (returned, output) = observe(input, prefix.len() + extra, scratch);
    assert_eq!(returned, 0);
    assert_eq!(&output[..prefix.len()], prefix);
    assert!(output[prefix.len()..]
        .iter()
        .all(|&value| value == OUT_FILL));
}

#[test]
fn raw_offsets_rejects_all_short_headers_without_mutation() {
    let good = frame(7, &[]);
    for length in 0..24 {
        rejected(&good[..length], 0, 0xffff_ffff);
        rejected(&good[..length], 73, 0xffff_ffff);
    }
}

#[test]
fn raw_offsets_rejects_magic_reserved_count_and_trailing_bytes() {
    let good = frame(3, &[2, 0, 1]);
    for position in 0..8 {
        let mut changed = good.clone();
        changed[position] ^= 0x80;
        rejected(&changed, 128, 0xffff_ffff);
    }
    for count in [0u64, 1, 2, 4, u32::MAX as u64, u64::MAX / 8, u64::MAX] {
        let mut changed = good.clone();
        changed[16..24].copy_from_slice(&count.to_le_bytes());
        rejected(&changed, 128, 0xffff_ffff);
    }
    for suffix in [&[0][..], &[0; 8][..]] {
        let mut changed = good.clone();
        changed.extend_from_slice(suffix);
        rejected(&changed, 128, 0xffff_ffff);
    }
}

#[test]
fn raw_offsets_rejects_geometry_before_output_capacity() {
    let good = frame(2, &[0, 1]);
    for length in 24..good.len() {
        rejected(&good[..length], 0, 0xffff_ffff);
    }
    for count in [u64::MAX, u64::MAX / 8, (u64::MAX - 24) / 8 + 1] {
        let mut changed = frame(2, &[]);
        changed[16..24].copy_from_slice(&count.to_le_bytes());
        rejected(&changed, 0, 0xffff_ffff);
    }
}

#[test]
fn raw_offsets_requires_count_word_for_empty_result() {
    for input in [
        frame(0, &[]),
        frame(0, &[0, u64::MAX]),
        frame(2, &[2, 3, u64::MAX]),
    ] {
        for capacity in 0..8 {
            rejected(&input, capacity, 0xffff_fffe);
        }
        accepted(&input, &[], 0, 0);
        accepted(&input, &[], 53, 97);
    }
}

#[test]
fn raw_offsets_short_output_is_atomic_for_every_required_prefix() {
    let input = frame(3, &[2, 3, 0, u64::MAX, 2, 1]);
    let expected = [2, 0, 2, 1];
    for capacity in 0..wire(&expected).len() {
        rejected(&input, capacity, 0xffff_fffe);
    }
    accepted(&input, &expected, 0, 0);
    accepted(&input, &expected, 113, 1);
}

#[test]
fn raw_offsets_preserves_all_spans_for_zero_and_nonzero_scratch() {
    let input = frame(5, &[4, 0, 8, 4, 2, 1, 5, 3]);
    for scratch in [0, 1, 17, 1024] {
        accepted(&input, &[4, 0, 4, 2, 1, 3], 71, scratch);
    }
}

#[test]
fn raw_offsets_preserves_full_u64_unsigned_comparisons() {
    accepted(
        &frame(
            u64::MAX,
            &[u64::MAX, u64::MAX - 1, 0, 1 << 63, u64::MAX - 1],
        ),
        &[u64::MAX - 1, 0, 1 << 63, u64::MAX - 1],
        43,
        19,
    );
    accepted(
        &frame(1 << 63, &[1 << 63, (1 << 63) - 1, 0, u64::MAX]),
        &[(1 << 63) - 1, 0],
        43,
        19,
    );
}

#[test]
fn typed_offsets_matches_original_helper_on_varied_generic_maps() {
    let mut seed = 0xb4b4_a93c_913b_1023u64;
    for exports_len in 0..129 {
        let mut offsets = Vec::new();
        for index in 0..257usize {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            offsets.push(match index % 5 {
                0 => usize::MAX,
                1 => exports_len,
                _ => (seed as usize) % 173,
            });
        }
        let before = offsets.clone();
        assert_eq!(
            audit_query_offsets::select(exports_len, &offsets).unwrap(),
            original_task_select(exports_len, &offsets)
        );
        assert_eq!(offsets, before);
    }
}

#[test]
fn typed_offsets_preserves_empty_and_zero_length_exports() {
    for exports_len in [0, 1, 100_001, usize::MAX] {
        assert_eq!(audit_query_offsets::select(exports_len, &[]).unwrap(), []);
    }
    assert_eq!(
        audit_query_offsets::select(0, &[0, 1, usize::MAX]).unwrap(),
        []
    );
    assert_eq!(
        audit_query_offsets::select(1, &[0, usize::MAX, 0, 1]).unwrap(),
        [0, 0]
    );
}

#[test]
fn typed_offsets_preserves_full_usize_thresholds() {
    assert_eq!(
        audit_query_offsets::select(usize::MAX, &[usize::MAX, usize::MAX - 1, 0, usize::MAX - 1])
            .unwrap(),
        [usize::MAX - 1, 0, usize::MAX - 1]
    );
    assert_eq!(
        audit_query_offsets::select(usize::MAX / 2 + 1, &[usize::MAX / 2 + 1, usize::MAX / 2, 0])
            .unwrap(),
        [usize::MAX / 2, 0]
    );
}

#[test]
fn typed_offsets_preserves_100001_ordered_duplicate_offsets() {
    let offsets: Vec<_> = (0..100_001usize)
        .map(|index| match index % 7 {
            0 => usize::MAX,
            1 => 100_003,
            2 => 7,
            _ => 100_002 - index,
        })
        .collect();
    let expected = original_task_select(100_003, &offsets);
    assert_eq!(
        audit_query_offsets::select(100_003, &offsets).unwrap(),
        expected
    );
    let all_valid: Vec<_> = (0..100_001usize).map(|index| 100_000 - index).collect();
    assert_eq!(
        audit_query_offsets::select(100_001, &all_valid).unwrap(),
        all_valid
    );
}

#[test]
fn typed_offsets_accepts_offset_payload_above_17mib() {
    let count = (17 * 1024 * 1024) / 8 + 1;
    let mut offsets = vec![usize::MAX; count];
    let mut wanted = 0;
    for position in (0..count).step_by(500_000) {
        offsets[position] = 0;
        wanted += 1;
    }
    assert!(24 + offsets.len() * 8 > 17 * 1024 * 1024);
    assert_eq!(
        audit_query_offsets::select(1, &offsets).unwrap(),
        vec![0; wanted]
    );
}
