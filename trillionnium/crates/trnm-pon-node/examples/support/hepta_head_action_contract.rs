//! Exact namespaces for the two different action contracts.
//! A named projection cannot be changed by labels or by a returned child frame.
use super::{
    ensure, Result, GRADER_PROFILE, RULE, UNIQUE_GRADER_PROFILE, UNIQUE_RULE,
    UNIQUE_WORKER_PROFILE, WORKER_PROFILE,
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum ActionContract {
    LowestMaximum,
    UniqueMaximum,
}
impl ActionContract {
    pub(super) fn for_worker(profile: &str) -> Result<Self> {
        match profile {
            WORKER_PROFILE => Ok(Self::LowestMaximum),
            UNIQUE_WORKER_PROFILE => Ok(Self::UniqueMaximum),
            _ => Err("DENSE_EVAL_WORKER_PROFILE".into()),
        }
    }
    pub(super) fn for_identity(profile: &str, rule: &str) -> Result<Self> {
        for contract in [Self::LowestMaximum, Self::UniqueMaximum] {
            if profile == contract.identity_profile() && rule == contract.rule() {
                return Ok(contract);
            }
        }
        Err("DENSE_EVAL_ACTION_CONTRACT".into())
    }
    pub(super) fn for_prediction(profile: &str, rule: &str) -> Result<Self> {
        for contract in [Self::LowestMaximum, Self::UniqueMaximum] {
            if profile == contract.prediction_profile() && rule == contract.rule() {
                return Ok(contract);
            }
        }
        Err("DENSE_EVAL_ACTION_CONTRACT".into())
    }
    pub(super) fn check_pair(self, unique_maximum: bool) -> Result<()> {
        ensure(
            (self == Self::UniqueMaximum) == unique_maximum,
            "DENSE_EVAL_ACTION_CONTRACT",
        )
    }
    pub(super) fn rule(self) -> &'static str {
        match self {
            Self::LowestMaximum => RULE,
            Self::UniqueMaximum => UNIQUE_RULE,
        }
    }
    pub(super) fn identity_profile(self) -> &'static str {
        match self {
            Self::LowestMaximum => "trnm-hepta-head-panel-identity-v1",
            Self::UniqueMaximum => "trnm-hepta-head-unique-maximum-panel-identity-v1",
        }
    }
    pub(super) fn prediction_profile(self) -> &'static str {
        match self {
            Self::LowestMaximum => "trnm-hepta-head-panel-prediction-v1",
            Self::UniqueMaximum => "trnm-hepta-head-unique-maximum-panel-prediction-v1",
        }
    }
    pub(super) fn grader_profile(self) -> &'static str {
        match self {
            Self::LowestMaximum => GRADER_PROFILE,
            Self::UniqueMaximum => UNIQUE_GRADER_PROFILE,
        }
    }
    pub(super) fn grade_profile(self) -> &'static str {
        match self {
            Self::LowestMaximum => "trnm-hepta-head-declared-panel-grade-v1",
            Self::UniqueMaximum => "trnm-hepta-head-unique-maximum-declared-panel-grade-v1",
        }
    }
}
