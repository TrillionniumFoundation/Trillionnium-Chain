//! Transfer the original native Snapshot DTO and preserve the original error types.
use trnm_worker_task_state_boundary::ingress_snapshot as rust_boundary;

#[path = "../../../../hia/platform/worker_ingress_consumer_v1/adapter.rs"]
mod adapter;
#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs"]
mod serde_error;
#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs"]
mod utf8_error;

pub(crate) use adapter::load as load_ingress_snapshot;

#[cfg(test)]
#[path = "../../../../hia/platform/worker_ingress_consumer_v1/regression_tests.rs"]
mod regression_tests;
