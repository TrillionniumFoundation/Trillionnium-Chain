//! Typed ownership and framing for the selected M06 Selfhost scheduler.
//!
//! Scheduling, conflict detection, and adaptive decisions execute in the
//! source-bound native archive. Rust retains the existing typed version guard,
//! environment normalization, allocation, and ownership of returned transactions.
use super::{AutoAdaptiveDecision, GroupingProfile, GroupingStrategy};
use trnm_types::Tx;

const CANARY: u8 = 0xa7;
const TAIL: usize = 37;
const HEADER: usize = 256;

extern "C" {
    fn trnm_executor_schedule_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

#[cfg(test)]
thread_local! {
    static NATIVE_CALLS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

#[derive(Clone, Copy)]
struct Config {
    flags: u64,
    buckets: usize,
    min_batch: usize,
    sample: usize,
    window: usize,
    seed: u64,
    threshold: f64,
    margin: f64,
    min_hot: f64,
    min_gain: f64,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            flags: 6,
            buckets: 8,
            min_batch: 512,
            sample: 2048,
            window: 0,
            seed: 0,
            threshold: 0.22,
            margin: 0.04,
            min_hot: 0.0075,
            min_gain: 0.01,
        }
    }
}

impl Config {
    fn adaptive(count: usize) -> Self {
        // Preserve the original read order, including the small-batch return
        // before consulting TRNM_AUTO_SAMPLE_LEN.
        let threshold = super::auto_hot_streak_threshold();
        let margin = super::auto_reorder_min_margin();
        let min_hot = super::auto_reorder_min_hot_key_share();
        let min_gain = super::auto_min_expected_gain_score();
        let min_batch = super::auto_adaptive_min_batch_len();
        let sample = if count >= min_batch {
            super::auto_adaptive_sample_len(count)
        } else {
            2048
        };
        Self {
            threshold,
            margin,
            min_hot,
            min_gain,
            min_batch,
            sample,
            ..Self::default()
        }
    }
}

fn add(a: usize, b: usize) -> usize {
    a.checked_add(b).expect("M06_NATIVE_EXTENT_OVERFLOW")
}

fn multiply(a: usize, b: usize) -> usize {
    a.checked_mul(b).expect("M06_NATIVE_EXTENT_OVERFLOW")
}

fn integer(word: u64) -> usize {
    usize::try_from(word).expect("M06_NATIVE_INTEGER_RANGE")
}

fn finite(word: u64) -> f64 {
    let value = f64::from_bits(word);
    assert!(value.is_finite(), "M06_NATIVE_NONFINITE_RESULT");
    value
}

fn unit_interval(word: u64) -> f64 {
    let value = finite(word);
    assert!((0.0..=1.0).contains(&value), "M06_NATIVE_RATIO_RANGE");
    value
}

fn word(bytes: &[u8], index: usize) -> u64 {
    let start = multiply(index, 8);
    u64::from_le_bytes(
        bytes
            .get(start..add(start, 8))
            .expect("M06_NATIVE_RESULT_EXTENT")
            .try_into()
            .expect("M06_NATIVE_WORD"),
    )
}

struct Guarded {
    raw: Vec<u8>,
    offset: usize,
    length: usize,
}

impl Guarded {
    fn new(offset: usize, length: usize) -> Self {
        Self {
            raw: vec![CANARY; add(add(offset, length), TAIL)],
            offset,
            length,
        }
    }

    fn bytes(&self) -> &[u8] {
        &self.raw[self.offset..self.offset + self.length]
    }

    fn bytes_mut(&mut self) -> &mut [u8] {
        &mut self.raw[self.offset..self.offset + self.length]
    }

    fn verify(&self) {
        assert!(
            self.raw[..self.offset].iter().all(|&b| b == CANARY)
                && self.raw[self.offset + self.length..]
                    .iter()
                    .all(|&b| b == CANARY),
            "M06_NATIVE_BUFFER_BOUNDARY"
        );
    }
}

struct Reply {
    output: Guarded,
    words: [u64; 32],
}

fn invoke<'a, I>(txs: I, operation: u64, strategy: u64, config: Config) -> Reply
where
    I: ExactSizeIterator<Item = &'a Tx> + Clone,
{
    let count = txs.len();
    let mut references = 0usize;
    let mut frame_length = 128usize;
    for tx in txs.clone() {
        let accesses = add(tx.read_set.len(), tx.write_set.len());
        references = add(references, accesses);
        frame_length = add(
            frame_length,
            add(add(32, multiply(16, accesses)), tx.payload.len()),
        );
    }
    let scratch_length = add(4096, add(multiply(168, count), multiply(72, references)));
    let output_length = if operation == 0 {
        add(264, multiply(16, count))
    } else {
        HEADER
    };
    let mut frame = Vec::with_capacity(frame_length);
    frame.extend_from_slice(b"EXSCH001");
    for value in [
        operation,
        strategy,
        count as u64,
        config.flags,
        config.buckets as u64,
        config.min_batch as u64,
        config.sample as u64,
        config.window as u64,
        config.seed,
        config.threshold.to_bits(),
        config.margin.to_bits(),
        config.min_hot.to_bits(),
        config.min_gain.to_bits(),
        0,
        0,
    ] {
        frame.extend_from_slice(&value.to_le_bytes());
    }
    for tx in txs {
        for value in [
            tx.id,
            tx.read_set.len() as u64,
            tx.write_set.len() as u64,
            tx.payload.len() as u64,
        ] {
            frame.extend_from_slice(&value.to_le_bytes());
        }
        for access in tx.read_set.iter().chain(&tx.write_set) {
            frame.extend_from_slice(&access.id.to_le_bytes());
            frame.extend_from_slice(&access.version.to_le_bytes());
        }
        frame.extend_from_slice(&tx.payload);
    }
    assert_eq!(frame.len(), frame_length, "M06_NATIVE_FRAME_EXTENT");
    // Distinct owners keep the three byte ranges disjoint. Non-aligned starts
    // exercise the byte ABI without relying on allocator alignment.
    let mut input = Guarded::new(17, frame_length);
    input.bytes_mut().copy_from_slice(&frame);
    let mut scratch = Guarded::new(19, scratch_length);
    let mut output = Guarded::new(21, output_length);
    #[cfg(test)]
    NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    // SAFETY: the fixed archive accepts three disjoint byte ranges, with the
    // exact live allocation lengths passed below. The input is immutable;
    // scratch and output are exclusively borrowed until the call returns.
    let status = unsafe {
        trnm_executor_schedule_hia_v1(
            input.bytes().as_ptr(),
            frame_length,
            output.bytes_mut().as_mut_ptr(),
            output_length,
            scratch.bytes_mut().as_mut_ptr(),
            scratch_length,
        )
    };
    input.verify();
    scratch.verify();
    output.verify();
    assert_eq!(input.bytes(), frame, "M06_NATIVE_INPUT_MUTATED");
    if status != 0 {
        assert!(
            output.bytes().iter().all(|&b| b == CANARY),
            "M06_NATIVE_REFUSAL_OUTPUT"
        );
        if matches!(status, 1 | 2 | 3 | 100) {
            assert!(
                scratch.bytes().iter().all(|&b| b == CANARY),
                "M06_NATIVE_REFUSAL_SCRATCH"
            );
        }
        panic!("M06_NATIVE_REFUSED_STATUS_{status}");
    }
    let words = std::array::from_fn(|index| word(output.bytes(), index));
    assert_eq!(
        words[0],
        u64::from_le_bytes(*b"EXSCOUT1"),
        "M06_NATIVE_OUTPUT_MAGIC"
    );
    assert_eq!(words[1], operation, "M06_NATIVE_OUTPUT_OPERATION");
    assert_eq!(words[2], count as u64, "M06_NATIVE_OUTPUT_COUNT");
    assert_eq!(words[4], strategy, "M06_NATIVE_OUTPUT_STRATEGY");
    let written = if operation == 0 {
        let groups = integer(words[3]);
        assert!(groups <= count, "M06_NATIVE_GROUP_COUNT");
        add(264, multiply(8, add(count, groups)))
    } else {
        assert!(
            words[5..22].iter().all(|&value| value == 0),
            "M06_NATIVE_UNUSED_PROFILE"
        );
        if operation == 1 {
            assert!(words[3] <= 1, "M06_NATIVE_CONFLICT_BOOLEAN");
        } else {
            assert_eq!(words[3], 0, "M06_NATIVE_UNUSED_GROUP_COUNT");
        }
        HEADER
    };
    if operation != 2 {
        assert!(
            words[22..].iter().all(|&value| value == 0),
            "M06_NATIVE_UNUSED_DECISION"
        );
    }
    assert!(
        output.bytes()[written..].iter().all(|&b| b == CANARY),
        "M06_NATIVE_OUTPUT_TAIL"
    );
    Reply { output, words }
}

fn adaptive_reply(txs: &[Tx], config: Config) -> AutoAdaptiveDecision {
    let reply = invoke(txs.iter(), 2, 0, config);
    let words = &reply.words[22..];
    assert!(words[0] <= 1, "M06_NATIVE_ADAPTIVE_BOOLEAN");
    let reason = match words[1] {
        1 => "small_batch",
        2 => "insufficient_sample",
        3 => "hotspot_detected",
        4 => "low_hot_key_share",
        5 => "low_expected_gain",
        6 => "below_streak_budget",
        _ => panic!("M06_NATIVE_ADAPTIVE_REASON"),
    };
    assert_eq!(
        words[0] == 1,
        words[1] == 3,
        "M06_NATIVE_ADAPTIVE_REASON_BOOLEAN"
    );
    let sample_len = integer(words[2]);
    assert!(sample_len <= txs.len(), "M06_NATIVE_ADAPTIVE_SAMPLE");
    for (actual, expected) in [
        (words[4], config.threshold),
        (words[5], config.margin),
        (words[7], config.min_hot),
        (words[9], config.min_gain),
    ] {
        assert_eq!(actual, expected.to_bits(), "M06_NATIVE_ADAPTIVE_CONFIG");
    }
    AutoAdaptiveDecision {
        use_hot_bucket: words[0] == 1,
        reason,
        sample_len,
        streak_ratio: unit_interval(words[3]),
        streak_threshold: finite(words[4]),
        min_margin: finite(words[5]),
        hot_key_share: unit_interval(words[6]),
        min_hot_key_share: finite(words[7]),
        expected_gain_score: unit_interval(words[8]),
        min_expected_gain_score: finite(words[9]),
    }
}

pub fn detect_conflict(a: &Tx, b: &Tx) -> bool {
    super::assert_tx_access_domain_versions_are_consistent(a);
    super::assert_tx_access_domain_versions_are_consistent(b);
    invoke([a, b].into_iter(), 1, 0, Config::default()).words[3] == 1
}

pub fn auto_adaptive_decision(txs: &[Tx]) -> AutoAdaptiveDecision {
    super::assert_tx_access_domain_versions_are_consistent_batch(txs);
    adaptive_reply(txs, Config::adaptive(txs.len()))
}

pub fn build_parallel_groups_profile_with_strategy(
    txs: &[Tx],
    strategy: GroupingStrategy,
) -> (Vec<Vec<Tx>>, GroupingProfile) {
    super::assert_tx_access_domain_versions_are_consistent_batch(txs);
    let mut selected = match strategy {
        GroupingStrategy::Original => 0,
        GroupingStrategy::FootprintDesc => 1,
        GroupingStrategy::WriteFirst => 2,
        GroupingStrategy::WriteLast => 3,
        GroupingStrategy::HotBucketInterleave => 4,
        GroupingStrategy::AutoAdaptive => 5,
        GroupingStrategy::AggressiveGreedy => 6,
    };
    let mut config = Config::default();
    if !txs.is_empty() {
        if selected == 5 {
            selected = if adaptive_reply(txs, Config::adaptive(txs.len())).use_hot_bucket {
                4
            } else {
                0
            };
        }
        let has_access = txs
            .iter()
            .any(|tx| !tx.read_set.is_empty() || !tx.write_set.is_empty());
        if selected == 4 && txs.len() >= 4 && has_access {
            config.buckets = super::hot_bucket_count();
        }
        if selected == 6 && has_access && super::aggr_deep_scan_enabled() {
            config.window = super::aggr_scan_window();
            let skip = super::aggr_skip_empty_stage_checks();
            let round_robin = super::aggr_scan_round_robin_enabled();
            config.seed = super::aggr_scan_round_robin_seed() as u64;
            config.flags = 1 | (u64::from(skip) << 1) | (u64::from(round_robin) << 2);
        }
    }
    let reply = invoke(txs.iter(), 0, selected, config);
    let group_count = integer(reply.words[3]);
    let bytes = reply.output.bytes();
    let offsets: Vec<usize> = (0..=group_count)
        .map(|index| integer(word(bytes, 32 + index)))
        .collect();
    assert_eq!(offsets[0], 0, "M06_NATIVE_GROUP_START");
    assert_eq!(offsets[group_count], txs.len(), "M06_NATIVE_GROUP_END");
    assert!(
        offsets.windows(2).all(|pair| pair[0] <= pair[1]),
        "M06_NATIVE_GROUP_OFFSETS"
    );
    let mut seen = vec![false; txs.len()];
    let mut groups = Vec::with_capacity(group_count);
    for range in offsets.windows(2) {
        let mut group = Vec::with_capacity(range[1] - range[0]);
        for position in range[0]..range[1] {
            let index = integer(word(bytes, add(add(33, group_count), position)));
            assert!(
                index < txs.len() && !seen[index],
                "M06_NATIVE_TRANSACTION_INDEX"
            );
            seen[index] = true;
            group.push(txs[index].clone());
        }
        groups.push(group);
    }
    assert!(
        seen.into_iter().all(|present| present),
        "M06_NATIVE_TRANSACTION_COVERAGE"
    );
    let p = &reply.words[5..22];
    let profile = GroupingProfile {
        tx_count: integer(p[0]),
        group_count: integer(p[1]),
        grouped_count: integer(p[2]),
        max_group_size: integer(p[3]),
        min_group_size: integer(p[4]),
        avg_group_size: finite(p[5]),
        hot_object_share: unit_interval(p[6]),
        conflict_checks: integer(p[7]),
        conflict_hits: integer(p[8]),
        candidate_groups_scanned: integer(p[9]),
        retry_fallback_new_groups: integer(p[10]),
        stage_ww_checks: integer(p[11]),
        stage_ww_hits: integer(p[12]),
        stage_wr_checks: integer(p[13]),
        stage_wr_hits: integer(p[14]),
        stage_rw_checks: integer(p[15]),
        stage_rw_hits: integer(p[16]),
    };
    assert_eq!(
        (profile.tx_count, profile.group_count, profile.grouped_count),
        (txs.len(), groups.len(), txs.len()),
        "M06_NATIVE_PROFILE_COUNTS"
    );
    assert_eq!(
        profile.max_group_size,
        groups.iter().map(Vec::len).max().unwrap_or(0),
        "M06_NATIVE_PROFILE_MAX"
    );
    assert_eq!(
        profile.min_group_size,
        groups.iter().map(Vec::len).min().unwrap_or(0),
        "M06_NATIVE_PROFILE_MIN"
    );
    let average = if groups.is_empty() {
        0.0
    } else {
        txs.len() as f64 / groups.len() as f64
    };
    assert_eq!(
        profile.avg_group_size.to_bits(),
        average.to_bits(),
        "M06_NATIVE_PROFILE_AVERAGE"
    );
    (groups, profile)
}

#[cfg(test)]
mod tests {
    use super::*;
    use trnm_types::ObjectRef;

    fn tx(id: u64, reads: &[u64], writes: &[u64]) -> Tx {
        Tx {
            id,
            read_set: reads
                .iter()
                .map(|&id| ObjectRef { id, version: 1 })
                .collect(),
            write_set: writes
                .iter()
                .map(|&id| ObjectRef { id, version: 1 })
                .collect(),
            payload: vec![id as u8, 0, 255],
        }
    }

    #[test]
    fn selected_public_operations_execute_native_even_for_empty_domains() {
        let before = NATIVE_CALLS.with(std::cell::Cell::get);
        let (groups, profile) =
            super::build_parallel_groups_profile_with_strategy(&[], GroupingStrategy::AutoAdaptive);
        assert!(groups.is_empty());
        assert_eq!(profile.group_count, 0);
        assert!(!super::detect_conflict(&tx(1, &[], &[]), &tx(2, &[], &[])));
        assert_eq!(super::auto_adaptive_decision(&[]).reason, "small_batch");
        assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), before + 3);
    }

    #[test]
    fn reader_high_water_keeps_later_writer_out_of_earlier_reader_group() {
        let txs = [
            tx(0, &[], &[2]),
            tx(1, &[1, 2], &[]),
            tx(2, &[1], &[]),
            tx(3, &[], &[1]),
        ];
        let (groups, _) =
            super::build_parallel_groups_profile_with_strategy(&txs, GroupingStrategy::Original);
        let ids: Vec<Vec<u64>> = groups
            .iter()
            .map(|group| group.iter().map(|tx| tx.id).collect())
            .collect();
        assert_eq!(ids, vec![vec![0, 2], vec![1], vec![3]]);
        for group in &groups {
            for (index, a) in group.iter().enumerate() {
                for b in &group[index + 1..] {
                    assert!(!super::detect_conflict(a, b));
                }
            }
        }
    }

    #[test]
    fn transaction_indices_preserve_duplicate_ids_and_opaque_payloads() {
        let mut txs = [tx(9, &[], &[]), tx(9, &[], &[])];
        txs[0].payload = vec![0, 255, 0, 128];
        txs[1].payload = vec![255, 0, 255, 127, 0];
        let (groups, _) =
            super::build_parallel_groups_profile_with_strategy(&txs, GroupingStrategy::Original);
        assert_eq!(groups.len(), 1);
        assert_eq!(groups[0].len(), 2);
        assert_eq!(groups[0][0].payload, txs[0].payload);
        assert_eq!(groups[0][1].payload, txs[1].payload);
    }
}
