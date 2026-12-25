//! Native existence check with glibc 2.39 F_OK/AT_EACCESS fallback semantics.
//!
//! The resolver appends the directory-check slash. This leaf does not append
//! or normalize paths, classify types, retry errors or implement realpath.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_pointer_width = "64"
)))]
compile_error!("Node effective access HIA requires native Linux x86_64 GNU");

use std::{io, os::unix::ffi::OsStrExt, path::Path};

const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const PATH_NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_effective_access_hia_v1(input: *const u8, input_len: usize) -> u64;
    fn getauxval(kind: usize) -> usize;
}

/// Check this raw path with F_OK and AT_EACCESS, following symbolic links.
///
/// Only ENOSYS from faccessat2 triggers a fallback. The immutable startup
/// AT_SECURE value selects legacy faccessat or following newfstatat exactly
/// as glibc 2.39 does for this fixed mode. No permission-bit policy is added.
pub fn check(path: &Path) -> io::Result<()> {
    // SAFETY: getauxval(AT_SECURE) reads the process startup auxiliary vector.
    // glibc initializes __libc_enable_secure from this same value as an int.
    // No filesystem observation is delegated to libc.
    let startup_secure = unsafe { getauxval(23) } as u32 != 0;
    let mut input = vec![0u8; 32];
    input[..4].copy_from_slice(b"NEA1");
    input[8..16].copy_from_slice(&u64::from(startup_secure).to_le_bytes());
    input.extend_from_slice(path.as_os_str().as_bytes());
    input.push(0);
    // SAFETY: The immutable, bounded frame is live for the call. The native
    // transport uses its own stack for actions and any fallback stat record.
    let status = unsafe { trnm_node_effective_access_hia_v1(input.as_ptr(), input.len()) };
    match status {
        0 => Ok(()),
        1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
        PATH_NUL => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "file name contained an unexpected NUL byte",
        )),
        CONTRACT_FAILURE => Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "native effective access contract failure",
        )),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid native effective access status",
        )),
    }
}
