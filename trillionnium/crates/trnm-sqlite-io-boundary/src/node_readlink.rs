//! One native readlink observation into a caller-owned byte span.
//!
//! HIA validates the path frame, requests exactly one Linux readlink syscall,
//! and validates its signed result. This module does not resolve the returned
//! target, grow the output buffer, retry errors or implement canonicalize.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node readlink HIA requires native Linux x86_64");

use std::{io, os::unix::ffi::OsStrExt, path::Path};

const GUARD: usize = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: usize = usize::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const PATH_NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_readlink_hia_v1(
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

/// Copy one symlink target observation, with Linux's exact truncation semantics.
///
/// The returned byte count may equal output.len(); in that case this call does
/// not establish that the target was complete. Targets are raw Unix bytes and
/// are not NUL-terminated. Intermediate symlinks are resolved by the kernel;
/// the final symlink is read. The caller retains ownership of output.
pub fn read_link_once(path: &Path, output: &mut [u8]) -> io::Result<usize> {
    let mut input = vec![0u8; 32];
    input[..4].copy_from_slice(b"NRL1");
    input[8..16].copy_from_slice(&(output.len() as u64).to_le_bytes());
    input.extend_from_slice(path.as_os_str().as_bytes());
    input.push(0);
    let mut count = [GUARD, UNWRITTEN, GUARD];
    // SAFETY: The immutable frame, mutable output slice and one-usize count
    // span are live and disjoint for the whole call. The native transport may
    // write at most output.len() bytes. Count guards are outside its span.
    let status = unsafe {
        trnm_node_readlink_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            count.as_mut_ptr().add(1),
        )
    };
    if count[0] != GUARD || count[2] != GUARD {
        return Err(invalid_abi("native readlink crossed its count span"));
    }
    if status != 0 {
        if count[1] != UNWRITTEN {
            return Err(invalid_abi("failed native readlink published a count"));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            PATH_NUL => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "file name contained an unexpected NUL byte",
            )),
            CONTRACT_FAILURE => Err(invalid_abi("native readlink contract failure")),
            _ => Err(invalid_abi("invalid native readlink status")),
        };
    }
    if count[1] > output.len() {
        return Err(invalid_abi(
            "native readlink count exceeded its output span",
        ));
    }
    Ok(count[1])
}
