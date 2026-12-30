//! Ordinary GroupingProfile methods backed by the qualified native profile ABI.
//! Rust supplies ownership, field encoding, result typing, and the original
//! overflow boundary. All fifty derived metric algorithms execute in HIA.
use super::GroupingProfile;

#[path = "../../../../hia/platform/executor_profile_aarch64_v1/bridge.rs"]
mod bridge;

#[cfg(test)]
thread_local! {
    static NATIVE_CALLS: std::cell::Cell<u64> = const { std::cell::Cell::new(0) };
}

fn invoke(
    metric: u64,
    policy: bridge::OverflowPolicy,
    words: &[u64; 17],
) -> Result<u64, bridge::Error> {
    #[cfg(test)]
    NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    bridge::value(metric, policy, words)
}

fn preserve_original_overflow(profile: &GroupingProfile, metric: u64) {
    // These original additions inherit this crate's actual overflow-check
    // setting. Debug assertions are an independent compiler option.
    match metric {
        14 => {
            let _ = profile.tx_count.saturating_sub(profile.group_count)
                + profile.retry_fallback_new_groups;
        }
        34 | 37 | 38..=47 | 49 => {
            let _ = profile.stage_ww_hits + profile.stage_wr_hits + profile.stage_rw_hits;
        }
        _ => panic!("PROFILE_NATIVE_UNEXPECTED_OVERFLOW_METRIC"),
    }
}

fn native_bits(profile: &GroupingProfile, metric: u64) -> u64 {
    let words = [
        profile.tx_count as u64,
        profile.group_count as u64,
        profile.grouped_count as u64,
        profile.max_group_size as u64,
        profile.min_group_size as u64,
        profile.avg_group_size.to_bits(),
        profile.hot_object_share.to_bits(),
        profile.conflict_checks as u64,
        profile.conflict_hits as u64,
        profile.candidate_groups_scanned as u64,
        profile.retry_fallback_new_groups as u64,
        profile.stage_ww_checks as u64,
        profile.stage_ww_hits as u64,
        profile.stage_wr_checks as u64,
        profile.stage_wr_hits as u64,
        profile.stage_rw_checks as u64,
        profile.stage_rw_hits as u64,
    ];
    match invoke(metric, bridge::OverflowPolicy::Checked, &words) {
        Ok(value) => value,
        Err(bridge::Error::Native(bridge::OVERFLOW)) => {
            preserve_original_overflow(profile, metric);
            invoke(metric, bridge::OverflowPolicy::Wrapping, &words)
                .expect("PROFILE_NATIVE_WRAPPING_REPLY")
        }
        Err(error) => panic!("PROFILE_NATIVE_REPLY: {error:?}"),
    }
}

impl GroupingProfile {
    #[inline]
    pub fn conflict_checks_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 0))
    }

    #[inline]
    pub fn conflict_hits_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 1))
    }

    #[inline]
    pub fn candidate_groups_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 2))
    }

    #[inline]
    pub fn retry_fallback_new_group_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 3))
    }

    #[inline]
    pub fn retry_fallback_share_of_new_groups(&self) -> f64 {
        f64::from_bits(native_bits(self, 4))
    }

    #[inline]
    pub fn retry_fallback_share_of_retry_hits(&self) -> f64 {
        f64::from_bits(native_bits(self, 5))
    }

    #[inline]
    pub fn retry_fallback_scan_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 6))
    }

    #[inline]
    pub fn retry_pressure(&self) -> f64 {
        f64::from_bits(native_bits(self, 7))
    }

    #[inline]
    pub fn reused_group_placements(&self) -> usize {
        usize::try_from(native_bits(self, 8)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn reused_group_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 9))
    }

    #[inline]
    pub fn new_group_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 10))
    }

    #[inline]
    pub fn candidate_groups_per_retry_hit(&self) -> f64 {
        f64::from_bits(native_bits(self, 11))
    }

    #[inline]
    pub fn candidate_groups_per_reused_placement(&self) -> f64 {
        f64::from_bits(native_bits(self, 12))
    }

    #[inline]
    pub fn retry_scan_reuse_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 13))
    }

    #[inline]
    pub fn retry_reuse_salvage_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 14))
    }

    #[inline]
    pub fn retry_scan_hit_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 15))
    }

    #[inline]
    pub fn retry_scan_misses(&self) -> usize {
        usize::try_from(native_bits(self, 16)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn retry_scan_miss_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 17))
    }

    #[inline]
    pub fn retry_scan_misses_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 18))
    }

    #[inline]
    pub fn retry_scan_misses_per_group(&self) -> f64 {
        f64::from_bits(native_bits(self, 19))
    }

    #[inline]
    pub fn retry_scan_overhang_per_hit(&self) -> f64 {
        f64::from_bits(native_bits(self, 20))
    }

    #[inline]
    pub fn retry_scan_overhang_per_reused_placement(&self) -> f64 {
        f64::from_bits(native_bits(self, 21))
    }

    #[inline]
    pub fn retry_fallback_share_of_retry_misses(&self) -> f64 {
        f64::from_bits(native_bits(self, 22))
    }

    #[inline]
    pub fn ww_retry_hit_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 23))
    }

    #[inline]
    pub fn wr_retry_hit_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 24))
    }

    #[inline]
    pub fn rw_retry_hit_rate(&self) -> f64 {
        f64::from_bits(native_bits(self, 25))
    }

    #[inline]
    pub fn ww_retry_hits_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 26))
    }

    #[inline]
    pub fn wr_retry_hits_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 27))
    }

    #[inline]
    pub fn rw_retry_hits_per_tx(&self) -> f64 {
        f64::from_bits(native_bits(self, 28))
    }

    #[inline]
    pub fn ww_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 29))
    }

    #[inline]
    pub fn wr_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 30))
    }

    #[inline]
    pub fn rw_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 31))
    }

    #[inline]
    pub fn dominant_retry_stage(&self) -> &'static str {
        match native_bits(self, 32) {
            0 => "none",
            1 => "ww",
            2 => "wr",
            3 => "rw",
            4 => "mixed",
            _ => panic!("PROFILE_NATIVE_STAGE"),
        }
    }

    #[inline]
    pub fn dominant_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 33))
    }

    #[inline]
    pub fn dominant_attributed_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 34))
    }

    #[inline]
    pub fn dominant_retry_lead_hits(&self) -> usize {
        usize::try_from(native_bits(self, 35)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn dominant_retry_lead_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 36))
    }

    #[inline]
    pub fn dominant_attributed_retry_lead_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 37))
    }

    #[inline]
    pub fn attributed_retry_hits(&self) -> usize {
        usize::try_from(native_bits(self, 38)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn unattributed_retry_hits(&self) -> usize {
        usize::try_from(native_bits(self, 39)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn unattributed_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 40))
    }

    #[inline]
    pub fn retry_attribution_coverage(&self) -> f64 {
        f64::from_bits(native_bits(self, 41))
    }

    #[inline]
    pub fn retry_stage_overlap_hits(&self) -> usize {
        usize::try_from(native_bits(self, 42)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn retry_stage_overlap_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 43))
    }

    #[inline]
    pub fn retry_stage_overlap_share_of_attributed(&self) -> f64 {
        f64::from_bits(native_bits(self, 44))
    }

    #[inline]
    pub fn singly_attributed_retry_hits(&self) -> usize {
        usize::try_from(native_bits(self, 45)).expect("PROFILE_NATIVE_USIZE")
    }

    #[inline]
    pub fn singly_attributed_retry_share(&self) -> f64 {
        f64::from_bits(native_bits(self, 46))
    }

    #[inline]
    pub fn singly_attributed_retry_share_of_attributed(&self) -> f64 {
        f64::from_bits(native_bits(self, 47))
    }

    #[inline]
    pub fn retry_stage_concentration(&self) -> f64 {
        f64::from_bits(native_bits(self, 48))
    }

    #[inline]
    pub fn retry_stage_mix_entropy(&self) -> f64 {
        f64::from_bits(native_bits(self, 49))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn empty() -> GroupingProfile {
        GroupingProfile {
            tx_count: 0,
            group_count: 0,
            grouped_count: 0,
            max_group_size: 0,
            min_group_size: 0,
            avg_group_size: 0.0,
            hot_object_share: 0.0,
            conflict_checks: 0,
            conflict_hits: 0,
            candidate_groups_scanned: 0,
            retry_fallback_new_groups: 0,
            stage_ww_checks: 0,
            stage_ww_hits: 0,
            stage_wr_checks: 0,
            stage_wr_hits: 0,
            stage_rw_checks: 0,
            stage_rw_hits: 0,
        }
    }

    #[test]
    fn every_public_profile_method_enters_native_code() {
        let profile = empty();
        let before = NATIVE_CALLS.with(std::cell::Cell::get);
        assert_eq!(profile.conflict_checks_per_tx().to_bits(), 0);
        assert_eq!(profile.conflict_hits_per_tx().to_bits(), 0);
        assert_eq!(profile.candidate_groups_per_tx().to_bits(), 0);
        assert_eq!(profile.retry_fallback_new_group_share().to_bits(), 0);
        assert_eq!(profile.retry_fallback_share_of_new_groups().to_bits(), 0);
        assert_eq!(profile.retry_fallback_share_of_retry_hits().to_bits(), 0);
        assert_eq!(profile.retry_fallback_scan_share().to_bits(), 0);
        assert_eq!(profile.retry_pressure().to_bits(), 0);
        assert_eq!(profile.reused_group_placements(), 0);
        assert_eq!(profile.reused_group_share().to_bits(), 0);
        assert_eq!(profile.new_group_share().to_bits(), 0);
        assert_eq!(profile.candidate_groups_per_retry_hit().to_bits(), 0);
        assert_eq!(profile.candidate_groups_per_reused_placement().to_bits(), 0);
        assert_eq!(profile.retry_scan_reuse_rate().to_bits(), 0);
        assert_eq!(profile.retry_reuse_salvage_rate().to_bits(), 0);
        assert_eq!(profile.retry_scan_hit_rate().to_bits(), 0);
        assert_eq!(profile.retry_scan_misses(), 0);
        assert_eq!(profile.retry_scan_miss_rate().to_bits(), 0);
        assert_eq!(profile.retry_scan_misses_per_tx().to_bits(), 0);
        assert_eq!(profile.retry_scan_misses_per_group().to_bits(), 0);
        assert_eq!(profile.retry_scan_overhang_per_hit().to_bits(), 0);
        assert_eq!(
            profile.retry_scan_overhang_per_reused_placement().to_bits(),
            0
        );
        assert_eq!(profile.retry_fallback_share_of_retry_misses().to_bits(), 0);
        assert_eq!(profile.ww_retry_hit_rate().to_bits(), 0);
        assert_eq!(profile.wr_retry_hit_rate().to_bits(), 0);
        assert_eq!(profile.rw_retry_hit_rate().to_bits(), 0);
        assert_eq!(profile.ww_retry_hits_per_tx().to_bits(), 0);
        assert_eq!(profile.wr_retry_hits_per_tx().to_bits(), 0);
        assert_eq!(profile.rw_retry_hits_per_tx().to_bits(), 0);
        assert_eq!(profile.ww_retry_share().to_bits(), 0);
        assert_eq!(profile.wr_retry_share().to_bits(), 0);
        assert_eq!(profile.rw_retry_share().to_bits(), 0);
        assert_eq!(profile.dominant_retry_stage(), "none");
        assert_eq!(profile.dominant_retry_share().to_bits(), 0);
        assert_eq!(profile.dominant_attributed_retry_share().to_bits(), 0);
        assert_eq!(profile.dominant_retry_lead_hits(), 0);
        assert_eq!(profile.dominant_retry_lead_share().to_bits(), 0);
        assert_eq!(profile.dominant_attributed_retry_lead_share().to_bits(), 0);
        assert_eq!(profile.attributed_retry_hits(), 0);
        assert_eq!(profile.unattributed_retry_hits(), 0);
        assert_eq!(profile.unattributed_retry_share().to_bits(), 0);
        assert_eq!(profile.retry_attribution_coverage().to_bits(), 0);
        assert_eq!(profile.retry_stage_overlap_hits(), 0);
        assert_eq!(profile.retry_stage_overlap_share().to_bits(), 0);
        assert_eq!(
            profile.retry_stage_overlap_share_of_attributed().to_bits(),
            0
        );
        assert_eq!(profile.singly_attributed_retry_hits(), 0);
        assert_eq!(profile.singly_attributed_retry_share().to_bits(), 0);
        assert_eq!(
            profile
                .singly_attributed_retry_share_of_attributed()
                .to_bits(),
            0
        );
        assert_eq!(profile.retry_stage_concentration().to_bits(), 0);
        assert_eq!(profile.retry_stage_mix_entropy().to_bits(), 0);
        assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get) - before, 50);
    }

    #[test]
    fn unrelated_overflow_does_not_enter_the_panic_boundary() {
        let mut profile = empty();
        profile.stage_ww_hits = usize::MAX;
        profile.stage_wr_hits = 1;
        let before = NATIVE_CALLS.with(std::cell::Cell::get);
        assert_eq!(profile.conflict_checks_per_tx().to_bits(), 0);
        assert_eq!(profile.dominant_retry_stage(), "ww");
        assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get) - before, 2);
    }

    fn panic_message(payload: &(dyn std::any::Any + Send)) -> &str {
        if let Some(value) = payload.downcast_ref::<&str>() {
            value
        } else {
            payload
                .downcast_ref::<String>()
                .expect("original string panic")
                .as_str()
        }
    }

    #[test]
    fn overflow_uses_the_actual_crate_compiler_setting() {
        let original =
            std::panic::catch_unwind(|| std::hint::black_box(usize::MAX) + std::hint::black_box(1));
        let mut profile = empty();
        profile.stage_ww_hits = usize::MAX;
        profile.stage_wr_hits = 1;
        let before = NATIVE_CALLS.with(std::cell::Cell::get);
        let observed = std::panic::catch_unwind(|| profile.attributed_retry_hits());
        let calls = NATIVE_CALLS.with(std::cell::Cell::get) - before;
        match (original, observed) {
            (Ok(expected), Ok(actual)) => {
                assert_eq!(actual, expected);
                assert_eq!(calls, 2);
            }
            (Err(expected), Err(actual)) => {
                assert_eq!(
                    panic_message(expected.as_ref()),
                    "attempt to add with overflow"
                );
                assert_eq!(
                    panic_message(actual.as_ref()),
                    panic_message(expected.as_ref())
                );
                assert_eq!(calls, 1);
            }
            _ => panic!("native profile changed the original overflow behavior"),
        }
    }
}
