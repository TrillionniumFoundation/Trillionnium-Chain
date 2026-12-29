//! The qualified HIA File reader used by the ordinary Worker.
#[path = "../../../../hia/platform/worker_bounded_read_exact_v1/adapter.rs"]
mod native;
pub(super) use native::read_bounded;
