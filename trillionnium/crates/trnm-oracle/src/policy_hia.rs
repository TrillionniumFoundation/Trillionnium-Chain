//! Typed policy fields enter the native scalar ABI.
use crate::{OracleError, OraclePolicy};

unsafe extern "C" {
    fn trnm_oracle_policy_validate_v1(
        minimum: u64,
        staleness: u64,
        deviation: u64,
        rate: u64,
    ) -> u64;
}

pub(super) fn validate(policy: &OraclePolicy) -> Result<(), OracleError> {
    let status = unsafe {
        trnm_oracle_policy_validate_v1(
            u64::from(policy.min_sources),
            policy.max_staleness_ms,
            u64::from(policy.max_deviation_bps),
            u64::from(policy.max_update_rate_per_window),
        )
    };
    match status {
        0 => Ok(()),
        1 => Err(OracleError::InvalidPolicy("min_sources must be > 0")),
        2 => Err(OracleError::InvalidPolicy("max_staleness_ms must be > 0")),
        3 => Err(OracleError::InvalidPolicy(
            "max_deviation_bps must be <= 10000",
        )),
        4 => Err(OracleError::InvalidPolicy(
            "max_update_rate_per_window must be > 0",
        )),
        5 => Err(OracleError::InvalidPolicy(
            "min_sources must be <= max_update_rate_per_window",
        )),
        other => panic!("Oracle policy HIA returned invalid ABI status {other}"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn public_policy_validation_enters_native_rules() {
        let cases = [
            (0, 0, u32::MAX, 0, "min_sources must be > 0"),
            (1, 0, u32::MAX, 0, "max_staleness_ms must be > 0"),
            (1, 1, u32::MAX, 0, "max_deviation_bps must be <= 10000"),
            (2, 1, 10_000, 0, "max_update_rate_per_window must be > 0"),
            (
                2,
                1,
                10_000,
                1,
                "min_sources must be <= max_update_rate_per_window",
            ),
        ];
        for (min_sources, max_staleness_ms, max_deviation_bps, max_update_rate_per_window, error) in
            cases
        {
            assert_eq!(
                OraclePolicy {
                    min_sources,
                    max_staleness_ms,
                    max_deviation_bps,
                    max_update_rate_per_window
                }
                .validate(),
                Err(OracleError::InvalidPolicy(error))
            );
        }
    }
    #[test]
    fn every_staleness_bit_reaches_the_public_policy_method() {
        for bit in 0..64 {
            assert_eq!(
                OraclePolicy {
                    min_sources: u32::MAX,
                    max_staleness_ms: 1_u64 << bit,
                    max_deviation_bps: 10_000,
                    max_update_rate_per_window: u32::MAX
                }
                .validate(),
                Ok(())
            );
        }
    }
    #[test]
    fn foreign_scalar_words_outside_typed_fields_are_refused() {
        for word in [u64::from(u32::MAX) + 1, 1_u64 << 63, u64::MAX] {
            // SAFETY: the ABI accepts four integer words and no pointers.
            unsafe {
                assert_eq!(trnm_oracle_policy_validate_v1(word, 1, 0, 1), 100);
                assert_eq!(trnm_oracle_policy_validate_v1(1, 1, word, 1), 100);
                assert_eq!(trnm_oracle_policy_validate_v1(1, 1, 0, word), 100);
            }
        }
    }
}
