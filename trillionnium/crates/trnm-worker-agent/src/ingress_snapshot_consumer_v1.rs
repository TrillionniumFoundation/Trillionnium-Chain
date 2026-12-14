//! Explicit ordinary Worker ingress selection.
use trnm_worker_private_submission_v6::{rust_boundary, serde_error, utf8_error};
#[path = "../../../../hia/platform/worker_ingress_consumer_v1/adapter.rs"]
pub mod adapter;
pub(crate) use adapter::load;
#[cfg(test)]
#[path = "../../../../hia/platform/worker_ingress_consumer_v1/regression_tests.rs"]
pub mod regression_tests;
