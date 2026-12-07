//! Fixed no-label dense worker, shared with the concrete local process target.
#[path = "support/hepta_cell_head_v1.rs"]
pub mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
pub mod hepta_head_grading;
fn main() -> trnm_pon_node::Result<()> {
    hepta_head_grading::process_entry::run(&std::env::args().skip(1).collect::<Vec<_>>())
}
