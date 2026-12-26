//! One raw Linux getcwd observation into a caller-owned byte span.
//!
//! HIA requests exactly one syscall and validates its signed result. The
//! returned count includes the final NUL. This primitive does not allocate
//! or grow output, retry, traverse parents, or implement libc getcwd/realpath.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node getcwd HIA requires native Linux x86_64");

use std::io;

const GUARD: usize = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: usize = usize::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;

unsafe extern "C" {
    fn trnm_node_getcwd_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_capacity: usize,
        written: *mut usize,
    ) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

/// Observe raw cwd bytes once; the successful count includes the final NUL.
///
/// The kernel fills the entire path or returns an error; it does not truncate.
/// In particular, this preserves raw ERANGE/ENAMETOOLONG/ENOENT and does not
/// implement glibc's allocation or long-path traversal fallback. Raw bytes
/// are neither UTF-8 decoded nor required to start with '/' here.
pub fn getcwd_once(output: &mut [u8]) -> io::Result<usize> {
    let mut input = [0u8; 32];
    input[..4].copy_from_slice(b"NGC1");
    input[8..16].copy_from_slice(&(output.len() as u64).to_le_bytes());
    let mut count = [GUARD, UNWRITTEN, GUARD];
    // SAFETY: The fixed immutable frame, caller-owned mutable output slice
    // and aligned one-usize count are live and disjoint throughout the call.
    // A Rust slice's length is representable by the native unsigned-long ABI.
    // The count guards lie outside the declared writable count span.
    let status = unsafe {
        trnm_node_getcwd_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            count.as_mut_ptr().add(1),
        )
    };
    if count[0] != GUARD || count[2] != GUARD {
        return Err(invalid_abi("native getcwd crossed its count span"));
    }
    if status != 0 {
        if count[1] != UNWRITTEN {
            return Err(invalid_abi("failed native getcwd published a count"));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            CONTRACT_FAILURE => Err(invalid_abi("native getcwd contract failure")),
            _ => Err(invalid_abi("invalid native getcwd status")),
        };
    }
    if count[1] < 2 || count[1] > output.len() {
        return Err(invalid_abi("native getcwd count outside its output span"));
    }
    if output[count[1] - 1] != 0 || output[..count[1] - 1].contains(&0) {
        return Err(invalid_abi("native getcwd returned invalid NUL framing"));
    }
    Ok(count[1])
}
