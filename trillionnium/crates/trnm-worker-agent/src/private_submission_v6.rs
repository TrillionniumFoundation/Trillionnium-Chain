//! Explicit complete private-submission v6 library for the ordinary Worker.
#![cfg(all(worker_private_submission_v6_hia, not(test)))]
#![deny(unsafe_op_in_unsafe_fn)]
extern crate self as trnm_worker_task_state_boundary;
#[path = "../../../../hia/platform/worker_private_automatic_poison_error_bridge/adapter.rs"]
pub mod automatic_poison_error_bridge;
#[path = "private_native_v6/custody.rs"]
pub mod custody_boundary;
#[path = "../../../../hia/platform/worker_private_manual_pending_error_bridge/adapter.rs"]
pub mod manual_pending_error_bridge;
#[path = "../../../../hia/platform/worker_private_pending_error_bridge/adapter.rs"]
pub mod pending_error_bridge;
#[path = "../../trnm-worker-task-state-boundary/src/private_owner.rs"]
pub mod private_owner;
#[path = "../../../../hia/platform/worker_private_submission_facade_v6/entry.rs"]
pub mod private_submission_facade;
pub use custody_boundary::automatic_v5 as private_automatic_continuation;
pub use custody_boundary::manual as private_manual_continuation;

#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs"]
pub mod rust_boundary;
#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs"]
pub mod serde_error;
#[path = "../../../../hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs"]
pub mod utf8_error;

#[path = "../../../../hia/platform/worker_journal_replace_v2/rust_boundary.rs"]
pub mod replace_boundary;

#[path = "../../trnm-worker-task-state-boundary/src/ingress_flush_update.rs"]
pub mod flush_boundary;

#[path = "../../trnm-worker-task-state-boundary/src/task_lock.rs"]
pub mod task_lock_boundary;

#[path = "../../../../hia/platform/worker_journal_ack_append_v2/rust_boundary.rs"]
pub mod ack_append_boundary;
