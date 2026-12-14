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
