//! HIA decision for the pinned glibc canonicalize suffix directory check.
#![cfg(all(target_os = "linux", target_arch = "x86_64"))]

use std::ffi::CStr;
use std::io;

unsafe extern "C" {
    fn trnm_node_canonicalize_suffix_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Select the directory accessibility check after a failed readlink.
///
/// The suffix is normally empty or begins with '/'. Other leading bytes
/// yield false, as in the pinned glibc helper. No path is accessed here.
pub fn requires_directory(suffix: &CStr) -> io::Result<bool> {
    let bytes = suffix.to_bytes_with_nul();
    let mut output = [0xa7u8; 33];
    let mut scratch = [0x4du8; 32];
    // SAFETY: The CStr is a live immutable byte span including its terminator.
    // The output contains one writable byte; the scratch span has length zero.
    // The live spans do not alias. This is the Selfhost Core-u32 six-span ABI.
    let status = unsafe {
        trnm_node_canonicalize_suffix_hia_v1(
            bytes.as_ptr(),
            bytes.len(),
            output.as_mut_ptr().add(16),
            1,
            scratch.as_mut_ptr().add(16),
            0,
        )
    };
    if output[..16].iter().any(|&b| b != 0xa7)
        || output[17..].iter().any(|&b| b != 0xa7)
        || scratch.iter().any(|&b| b != 0x4d)
    {
        return Err(io::Error::other("HIA suffix buffer boundary changed"));
    }
    if status != 0 {
        return Err(io::Error::other("HIA suffix input rejected"));
    }
    match output[16] {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(io::Error::other("HIA suffix decision is invalid")),
    }
}
