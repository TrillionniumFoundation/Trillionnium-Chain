//! Genuine original I/O error types from complete shared-owner outcomes.
//!
//! This adapter has no caller path, descriptor, byte stream, or mutable native
//! record. Existing owner cleanup has already happened. Allocation, backtrace
//! capture location, panic/poisoning, and Worker selection remain separate.

use std::fmt;
use std::io::{Read, Write};
use trnm_worker_task_state_boundary::private_owner::{
    AutomaticOutcome, Category, ManualOutcome, NativeStatus, TypedOutcome,
};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RefusedIo(&'static str);

impl fmt::Display for RefusedIo {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedIo {}

fn standard_error(detail: u32) -> Result<std::io::Error, RefusedIo> {
    match detail {
        1..=4095 => Ok(std::io::Error::from_raw_os_error(detail as i32)),
        // Use public standard-library operations to obtain their real static
        // error representations; Error::new(ErrorKind, text) is not equivalent.
        65536 => {
            let mut empty: &mut [u8] = &mut [];
            empty
                .write_all(&[1])
                .err()
                .ok_or(RefusedIo("empty writer unexpectedly accepted a byte"))
        }
        65537 => std::io::empty()
            .read_exact(&mut [0])
            .err()
            .ok_or(RefusedIo("empty reader unexpectedly supplied a byte")),
        // The fixed impossible NUL path is rejected by std's own path
        // conversion before the filesystem closure can run. No caller path
        // is supplied, and no original journal is opened or reconstructed.
        65538 => std::fs::metadata("\0").err().ok_or(RefusedIo(
            "NUL path unexpectedly passed standard validation",
        )),
        _ => Err(RefusedIo("unadmitted standard I/O status detail")),
    }
}

fn original_io_error(status: NativeStatus) -> Result<anyhow::Error, RefusedIo> {
    match status.category {
        Category::StandardIo => Ok(anyhow::Error::new(standard_error(status.detail)?)),
        Category::RustixIo if (1..=4095).contains(&status.detail) => Ok(anyhow::Error::new(
            rustix::io::Errno::from_raw_os_error(status.detail as i32),
        )),
        Category::RustixIo => Err(RefusedIo("unadmitted rustix I/O status detail")),
        _ => Err(RefusedIo("the complete outcome is not an I/O error")),
    }
}

/// Preserve the raw manual operation's genuine I/O error, with no new context.
pub fn from_raw(outcome: &ManualOutcome) -> Result<anyhow::Error, RefusedIo> {
    original_io_error(outcome.status())
}

/// Preserve the typed manual operation's genuine I/O error, with no new context.
pub fn from_typed(outcome: &TypedOutcome) -> Result<anyhow::Error, RefusedIo> {
    original_io_error(outcome.status())
}

/// Preserve the automatic operation's genuine I/O error, with no new context.
pub fn from_automatic(outcome: &AutomaticOutcome) -> Result<anyhow::Error, RefusedIo> {
    original_io_error(outcome.status())
}

#[cfg(test)]
#[path = "adapter_tests.rs"]
mod tests;
