//! Native exclusive creation of an ordinary initialization marker pathname.
//!
//! HIA validates the pathname, owns the open request and retries only EINTR.
//! The transport owns a returned descriptor until it publishes one successful
//! transfer. Rust then constructs the sole File owner. There is no Rust open
//! fallback. This boundary does not reproduce libc interposition or pthread
//! cancellation machinery.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node marker create HIA requires native Linux x86_64");

use std::{
    fs::File,
    io,
    os::{fd::FromRawFd, unix::ffi::OsStrExt},
    path::Path,
};

const MAGIC: u32 = 826_494_286;
const HEADER_BYTES: usize = 16;
const STACK_PATH_BYTES: usize = 384;
const GUARD: u64 = 0xc691_6a3b_108f_e245;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const UNEXPECTED_NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_marker_create_hia_v1(
        request: *const u8,
        length: usize,
        descriptor: *mut u64,
    ) -> u64;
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

fn invoke(request: &[u8]) -> io::Result<File> {
    let mut words = [GUARD, UNWRITTEN, GUARD];
    // SAFETY: request remains immutable and live throughout the call. Its
    // encoded pathname has a terminal NUL. The aligned one-word output span is
    // disjoint and guarded. Native alone decides whether an interior NUL exists.
    let status = unsafe {
        trnm_node_marker_create_hia_v1(request.as_ptr(), request.len(), words.as_mut_ptr().add(1))
    };
    if words[0] != GUARD || words[2] != GUARD {
        return Err(invalid_abi("native marker create crossed its output span"));
    }
    if status != 0 {
        if words[1] != UNWRITTEN {
            return Err(invalid_abi(
                "failed native marker create published a descriptor",
            ));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            UNEXPECTED_NUL => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "file name contained an unexpected NUL byte",
            )),
            CONTRACT_FAILURE => Err(invalid_abi("native marker create contract failure")),
            _ => Err(invalid_abi("invalid native marker create status")),
        };
    }
    let fd = i32::try_from(words[1])
        .map_err(|_| invalid_abi("native marker create descriptor exceeds i32"))?;
    // SAFETY: successful native completion transfers exactly its own newly
    // opened, still-live descriptor once. The full-width value was checked
    // above; no descriptor is constructed from a failed or malformed result.
    Ok(unsafe { File::from_raw_fd(fd) })
}

/// Create a new write-only marker with mode 0600, no-follow and close-on-exec.
pub fn create(path: &Path) -> io::Result<File> {
    let bytes = path.as_os_str().as_bytes();
    let length = bytes.len().checked_add(HEADER_BYTES + 1).ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "marker path extent overflow")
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
