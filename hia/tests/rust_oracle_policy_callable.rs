#[derive(Debug, PartialEq, Eq)]
pub enum OracleError { InvalidPolicy(&'static str) }
const MAX_DEVIATION_BPS_CAP: u32 = 10_000;

unsafe extern "C" {
    fn trnm_oracle_policy_validate_v1(minimum: u64, staleness: u64, deviation: u64, rate: u64) -> u64;
}
mod reference {
use super::*;
pub struct OraclePolicy {
    pub min_sources: u32,
    pub max_staleness_ms: u64,
    pub max_deviation_bps: u32,
    pub max_update_rate_per_window: u32,
}
impl OraclePolicy {
    pub fn validate(&self) -> Result<(), OracleError> {
        if self.min_sources == 0 {
            return Err(OracleError::InvalidPolicy("min_sources must be > 0"));
        }
        if self.max_staleness_ms == 0 {
            return Err(OracleError::InvalidPolicy("max_staleness_ms must be > 0"));
        }
        if self.max_deviation_bps > MAX_DEVIATION_BPS_CAP {
            return Err(OracleError::InvalidPolicy(
                "max_deviation_bps must be <= 10000",
            ));
        }
        if self.max_update_rate_per_window == 0 {
            return Err(OracleError::InvalidPolicy(
                "max_update_rate_per_window must be > 0",
            ));
        }
        if self.min_sources > self.max_update_rate_per_window {
            return Err(OracleError::InvalidPolicy(
                "min_sources must be <= max_update_rate_per_window",
            ));
        }
        Ok(())
    }
}
#[cfg(test)]
mod tests {
use super::*;
    #[test]
    fn rejects_policy_when_min_sources_exceeds_update_rate_cap() {
        let err = OraclePolicy {
            min_sources: 61,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when quorum floor exceeds update rate cap");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("min_sources must be <= max_update_rate_per_window")
        );
    }

    #[test]
    fn accepts_policy_when_min_sources_matches_update_rate_cap() {
        OraclePolicy {
            min_sources: 60,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect("policy boundary should accept a quorum floor exactly at the update-rate cap");
    }

    #[test]
    fn rejects_policy_when_min_sources_is_zero() {
        let err = OraclePolicy {
            min_sources: 0,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when quorum floor is zero");

        assert_eq!(err, OracleError::InvalidPolicy("min_sources must be > 0"));
    }

    #[test]
    fn rejects_policy_when_max_staleness_is_zero() {
        let err = OraclePolicy {
            min_sources: 1,
            max_staleness_ms: 0,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when staleness window is zero");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("max_staleness_ms must be > 0")
        );
    }

    #[test]
    fn rejects_policy_when_max_update_rate_is_zero() {
        let err = OraclePolicy {
            min_sources: 1,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 0,
        }
        .validate()
        .expect_err("policy should fail closed when update-rate cap is zero");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("max_update_rate_per_window must be > 0")
        );
    }

    #[test]
    fn accepts_policy_when_max_deviation_bps_hits_guardrail_cap() {
        OraclePolicy {
            min_sources: 2,
            max_staleness_ms: 5_000,
            max_deviation_bps: MAX_DEVIATION_BPS_CAP,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect("policy should accept the documented deviation cap boundary");
    }
}
}
mod selected {
use super::*;
pub struct OraclePolicy {
    pub min_sources: u32,
    pub max_staleness_ms: u64,
    pub max_deviation_bps: u32,
    pub max_update_rate_per_window: u32,
}
impl OraclePolicy {
    pub fn validate(&self) -> Result<(), OracleError> {
        let status = unsafe {
            trnm_oracle_policy_validate_v1(
                u64::from(self.min_sources),
                self.max_staleness_ms,
                u64::from(self.max_deviation_bps),
                u64::from(self.max_update_rate_per_window),
            )
        };
        match status {
            0 => Ok(()),
            1 => Err(OracleError::InvalidPolicy("min_sources must be > 0")),
            2 => Err(OracleError::InvalidPolicy("max_staleness_ms must be > 0")),
            3 => Err(OracleError::InvalidPolicy("max_deviation_bps must be <= 10000")),
            4 => Err(OracleError::InvalidPolicy("max_update_rate_per_window must be > 0")),
            5 => Err(OracleError::InvalidPolicy("min_sources must be <= max_update_rate_per_window")),
            other => panic!("Oracle policy HIA returned invalid ABI status {other}"),
        }
    }
}
#[cfg(test)]
mod tests {
use super::*;
    #[test]
    fn rejects_policy_when_min_sources_exceeds_update_rate_cap() {
        let err = OraclePolicy {
            min_sources: 61,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when quorum floor exceeds update rate cap");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("min_sources must be <= max_update_rate_per_window")
        );
    }

    #[test]
    fn accepts_policy_when_min_sources_matches_update_rate_cap() {
        OraclePolicy {
            min_sources: 60,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect("policy boundary should accept a quorum floor exactly at the update-rate cap");
    }

    #[test]
    fn rejects_policy_when_min_sources_is_zero() {
        let err = OraclePolicy {
            min_sources: 0,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when quorum floor is zero");

        assert_eq!(err, OracleError::InvalidPolicy("min_sources must be > 0"));
    }

    #[test]
    fn rejects_policy_when_max_staleness_is_zero() {
        let err = OraclePolicy {
            min_sources: 1,
            max_staleness_ms: 0,
            max_deviation_bps: 500,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect_err("policy should fail closed when staleness window is zero");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("max_staleness_ms must be > 0")
        );
    }

    #[test]
    fn rejects_policy_when_max_update_rate_is_zero() {
        let err = OraclePolicy {
            min_sources: 1,
            max_staleness_ms: 5_000,
            max_deviation_bps: 500,
            max_update_rate_per_window: 0,
        }
        .validate()
        .expect_err("policy should fail closed when update-rate cap is zero");

        assert_eq!(
            err,
            OracleError::InvalidPolicy("max_update_rate_per_window must be > 0")
        );
    }

    #[test]
    fn accepts_policy_when_max_deviation_bps_hits_guardrail_cap() {
        OraclePolicy {
            min_sources: 2,
            max_staleness_ms: 5_000,
            max_deviation_bps: MAX_DEVIATION_BPS_CAP,
            max_update_rate_per_window: 60,
        }
        .validate()
        .expect("policy should accept the documented deviation cap boundary");
    }
}
}
#[cfg(test)]
mod differential {
    use super::*;

    fn check(min_sources: u32, max_staleness_ms: u64, max_deviation_bps: u32, max_update_rate_per_window: u32) {
        let expected = reference::OraclePolicy { min_sources, max_staleness_ms, max_deviation_bps, max_update_rate_per_window }.validate();
        let actual = selected::OraclePolicy { min_sources, max_staleness_ms, max_deviation_bps, max_update_rate_per_window }.validate();
        assert_eq!(actual, expected, "inputs: {min_sources}, {max_staleness_ms}, {max_deviation_bps}, {max_update_rate_per_window}");
    }

    #[test]
    fn full_width_boundary_cartesian_product() {
        let words = [0, 1, 2, 59, 60, 61, 10_000, 1 << 31, u32::MAX - 1, u32::MAX];
        let deviations = [0, 1, 499, 500, 9_999, 10_000, 10_001, 1 << 31, u32::MAX];
        let staleness = [0, 1, 5_000, u32::MAX as u64, (1_u64 << 63) - 1, 1_u64 << 63, u64::MAX - 1, u64::MAX];
        let mut count = 0_u64;
        for minimum in words {
            for rate in words {
                for deviation in deviations {
                    for stale in staleness {
                        check(minimum, stale, deviation, rate);
                        count += 1;
                    }
                }
            }
        }
        assert_eq!(count, 7200);
        println!("policy_cases category=boundary count={count}");
    }

    #[test]
    fn ordered_simultaneous_failures_preserve_original_error_payloads() {
        let cases = [
            (0, 0, u32::MAX, 0),
            (1, 0, u32::MAX, 0),
            (1, 1, u32::MAX, 0),
            (2, 1, 10_000, 0),
            (2, 1, 10_000, 1),
            (u32::MAX, u64::MAX, 10_000, u32::MAX),
        ];
        for (minimum, stale, deviation, rate) in cases {
            check(minimum, stale, deviation, rate);
        }
        println!("policy_cases category=precedence count={}", cases.len());
    }

    #[test]
    fn every_staleness_bit_remains_a_valid_nonzero_u64() {
        check(1, 0, 0, u32::MAX);
        for bit in 0..64 {
            check(1, 1_u64 << bit, 0, u32::MAX);
        }
        println!("policy_cases category=staleness_bits count=65");
    }

    #[test]
    fn deterministic_full_width_differential_corpus() {
        let mut state = 0x719b_042d_36e1_5a8f_u64;
        fn next(state: &mut u64) -> u64 {
            *state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            *state
        }
        for index in 0..100_000_u32 {
            let mut minimum = next(&mut state) as u32;
            let mut stale = next(&mut state);
            let mut deviation = if index & 1 == 0 { (next(&mut state) % 20_001) as u32 } else { next(&mut state) as u32 };
            let mut rate = next(&mut state) as u32;
            if index % 7 == 0 { minimum = 0; }
            if index % 11 == 0 { stale = 0; }
            if index % 13 == 0 { rate = 0; }
            if index % 17 == 0 { deviation = 10_001; }
            check(minimum, stale, deviation, rate);
        }
        println!("policy_cases category=deterministic count=100000");
    }

    #[test]
    fn out_of_domain_foreign_scalar_words_are_refused() {
        let invalid = [u64::from(u32::MAX) + 1, 1_u64 << 63, u64::MAX];
        for word in invalid {
            assert_eq!(unsafe { trnm_oracle_policy_validate_v1(word, 1, 0, 1) }, 100);
            assert_eq!(unsafe { trnm_oracle_policy_validate_v1(1, 1, word, 1) }, 100);
            assert_eq!(unsafe { trnm_oracle_policy_validate_v1(1, 1, 0, word) }, 100);
        }
        println!("policy_cases category=foreign_scalar_refusal count=9");
    }
}
