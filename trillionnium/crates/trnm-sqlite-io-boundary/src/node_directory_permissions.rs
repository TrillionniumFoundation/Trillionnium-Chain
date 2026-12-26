//! Set pathname permissions to exactly 0700 through the native HIA boundary.
//!
//! The Unix target is followed, including a final symlink, just as the retained
//! Rust 1.95 set_permissions call. HIA owns pathname validation, the chmod
//! request and the decision to retry EINTR. Rust performs no chmod fallback.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node directory permissions HIA requires native Linux x86_64");

use std::{io, os::unix::ffi::OsStrExt, path::Path};

const MAGIC: u32 = 827_343_950;
const HEADER_BYTES: usize = 16;
const STACK_PATH_BYTES: usize = 384;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const UNEXPECTED_NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_directory_permissions_hia_v1(request: *const u8, length: usize) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn encode(request: &mut [u8], path: &[u8]) {
    request[..4].copy_from_slice(&MAGIC.to_le_bytes());
    request[4..HEADER_BYTES].fill(0);
    request[HEADER_BYTES..HEADER_BYTES + path.len()].copy_from_slice(path);
    request[HEADER_BYTES + path.len()] = 0;
}

fn invoke(request: &[u8]) -> io::Result<()> {
    // SAFETY: the immutable, live request includes its terminal NUL and remains
    // valid until return. The public ABI has no writable caller-owned span.
    // HIA, not this bridge, decides whether an interior NUL is present.
    let status = unsafe { trnm_node_directory_permissions_hia_v1(request.as_ptr(), request.len()) };
    match status {
        0 => Ok(()),
        1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
        UNEXPECTED_NUL => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "file name contained an unexpected NUL byte",
        )),
        CONTRACT_FAILURE => Err(invalid_abi("native directory permissions contract failure")),
        _ => Err(invalid_abi("invalid native directory permissions status")),
    }
}

/// Set 0700 on the target of this pathname, retaining Unix symlink following.
///
/// The operation does not create the path, require a directory, sync it or
/// restore an earlier mode after a post-syscall private-contract failure.
pub fn set_mode_0700(path: &Path) -> io::Result<()> {
    let bytes = path.as_os_str().as_bytes();
    let length = bytes.len().checked_add(HEADER_BYTES + 1).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "permission path extent overflow",
        )
    })?;
    if bytes.len() < STACK_PATH_BYTES {
        let mut request = [0_u8; HEADER_BYTES + STACK_PATH_BYTES];
        encode(&mut request[..length], bytes);
        invoke(&request[..length])
    } else {
        let mut request = vec![0_u8; length];
        encode(&mut request, bytes);
        invoke(&request)
    }
}
