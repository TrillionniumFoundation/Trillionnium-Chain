//! Explicit experimental native value projection; no authority or fallback.
use crate::{MarketReputationInput, ReputationTier};

unsafe extern "C" {
    fn trnm_market_reputation_score_hia_v1(
        success: u16,
        timeout: u16,
        dispute: u16,
        events: u16,
    ) -> u16;
    fn trnm_market_reputation_tier_hia_v1(score: u16) -> u8;
}

pub fn compute_reputation_score_bps(input: MarketReputationInput) -> u16 {
    // SAFETY: the pinned native archive exposes this exact pure scalar ABI.
    let value = unsafe {
        trnm_market_reputation_score_hia_v1(
            input.success_rate_bps,
            input.timeout_rate_bps,
            input.dispute_rate_bps,
            input.penalty_events,
        )
    };
    assert!(value <= 10_000, "native reputation score out of contract");
    value
}
pub fn classify_reputation_tier(score_bps: u16) -> ReputationTier {
    // SAFETY: the pinned native archive exposes this exact pure scalar ABI.
    match unsafe { trnm_market_reputation_tier_hia_v1(score_bps) } {
        0 => ReputationTier::Trusted,
        1 => ReputationTier::Watch,
        2 => ReputationTier::Restricted,
        _ => panic!("native reputation tier out of contract"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::market_reputation as original;

    #[test]
    fn exact_full_u16_tier_and_reputation_value_parity() {
        for score in 0..=u16::MAX {
            assert_eq!(
                classify_reputation_tier(score),
                original::classify_reputation_tier(score)
            );
        }
        let rates = [0, 1, 4999, 5000, 7999, 8000, 9999, 10000, 10001, u16::MAX];
        let penalties = [0, 1, 49, 50, 51, 32768, u16::MAX];
        for success in rates {
            for timeout in rates {
                for dispute in rates {
                    for events in penalties {
                        let input = MarketReputationInput {
                            success_rate_bps: success,
                            timeout_rate_bps: timeout,
                            dispute_rate_bps: dispute,
                            penalty_events: events,
                        };
                        assert_eq!(
                            compute_reputation_score_bps(input),
                            original::compute_reputation_score_bps(input)
                        );
                    }
                }
            }
        }
        let mut state = 0x4d32_5250_u64;
        for _ in 0..8192 {
            let mut sample = || {
                state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
                (state >> 32) as u16
            };
            let input = MarketReputationInput {
                success_rate_bps: sample(),
                timeout_rate_bps: sample(),
                dispute_rate_bps: sample(),
                penalty_events: sample(),
            };
            assert_eq!(
                compute_reputation_score_bps(input),
                original::compute_reputation_score_bps(input)
            );
        }
    }
}
