//! Fixed no-label dense worker, shared with the concrete local process target.
#[path = "support/hepta_cell_head_v1.rs"]
#[allow(
    dead_code,
    unused_imports,
    reason = "This example uses a subset of the shared numerical family; the full owned-target example and its tests exercise these routes."
)]
pub mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
#[allow(
    dead_code,
    unused_imports,
    reason = "This example uses a subset of the shared numerical family; the full owned-target example and its tests exercise these routes."
)]
pub mod hepta_head_grading;
fn main() -> trnm_pon_node::Result<()> {
    hepta_head_grading::process_entry::run(&std::env::args().skip(1).collect::<Vec<_>>())
}
