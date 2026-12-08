pub mod shared { #[allow(dead_code, reason="Used only by a different retained-owner example")] pub(crate) fn only_owner() {} pub fn entry() {} pub struct Count; } fn main() { shared::entry(); }
