//! Explicit ordinary Worker raw-journal CAS selection.
use trnm_worker_private_submission_v6::replace_boundary;
#[path = "../../../../hia/platform/worker_ingress_consumer_v2/adapter.rs"]
pub mod adapter;
pub(crate) use adapter::save;
#[cfg(test)]
#[path = "../../../../hia/platform/worker_ingress_consumer_v2/regression_tests.rs"]
pub mod regression_tests;
