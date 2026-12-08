pub mod shared { pub(crate) fn only_owner() {} pub fn entry() {} pub struct Count; } fn main() { shared::entry(); }
