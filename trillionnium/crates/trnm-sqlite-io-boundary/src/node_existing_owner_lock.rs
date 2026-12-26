//! Native acquisition of an existing initialization owner.lock.
//!
//! HIA validates the pathname, retries only interrupted opens, and requests one
//! nonblocking exclusive flock. The transport retains descriptor ownership until
//! a successful lock transfers one File to Rust. This module has no Rust open or
//! lock fallback and does not reproduce libc interposition or pthread cancellation.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node owner lock HIA requires native Linux x86_64");

use std::{
    fmt,
    fs::File,
    io,
    os::{fd::FromRawFd, unix::ffi::OsStrExt},
    path::Path,
};

const MAGIC: u32 = 827_082_062;
const HEADER_BYTES: usize = 24;
const STACK_PATH_BYTES: usize = 384;
const GUARD: u64 = 0xc691_6a3b_108f_e245;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const UNEXPECTED_NUL: u64 = 0x1_0000_0002;
const WRITER_BUSY: u64 = 0x1_0000_0003;

/// Opening errors retain their original I/O category and errno. Every flock
/// failure maps to Busy, including EINTR, matching the existing-only Node call site.
#[derive(Debug)]
pub enum OwnerLockError {
    Io(io::Error),
    Busy,
}

impl fmt::Display for OwnerLockError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Io(error) => fmt::Display::fmt(error, formatter),
            Self::Busy => formatter.write_str("WRITER_BUSY"),
        }
    }
}

impl std::error::Error for OwnerLockError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            Self::Busy => None,
        }
    }
}

unsafe extern "C" {
    fn trnm_node_existing_owner_lock_hia_v1(
        request: *const u8,
        length: usize,
        descriptor: *mut u64,
    ) -> u64;
}

fn invalid_abi(message: &'static str) -> OwnerLockError {
    OwnerLockError::Io(io::Error::new(io::ErrorKind::InvalidData, message))
}

fn encode(request: &mut [u8], path: &[u8]) {
    request[..4].copy_from_slice(&MAGIC.to_le_bytes());
    request[4..HEADER_BYTES].fill(0);
    request[HEADER_BYTES..HEADER_BYTES + path.len()].copy_from_slice(path);
    request[HEADER_BYTES + path.len()] = 0;
}

fn invoke(request: &[u8]) -> Result<File, OwnerLockError> {
    let mut words = [GUARD, UNWRITTEN, GUARD];
    // SAFETY: request and its terminal NUL remain immutable and live. The
    // aligned, guarded descriptor span is disjoint. HIA owns interior-NUL
    // validation; native transport owns every descriptor before successful return.
    let status = unsafe {
        trnm_node_existing_owner_lock_hia_v1(
            request.as_ptr(),
            request.len(),
            words.as_mut_ptr().add(1),
        )
    };
    if words[0] != GUARD || words[2] != GUARD {
        return Err(invalid_abi("native owner lock crossed its output span"));
    }
    if status != 0 {
        if words[1] != UNWRITTEN {
            return Err(invalid_abi(
                "failed native owner lock published a descriptor",
            ));
        }
        return match status {
            1..=4095 => Err(OwnerLockError::Io(io::Error::from_raw_os_error(
                status as i32,
            ))),
            UNEXPECTED_NUL => Err(OwnerLockError::Io(io::Error::new(
                io::ErrorKind::InvalidInput,
                "file name contained an unexpected NUL byte",
            ))),
            WRITER_BUSY => Err(OwnerLockError::Busy),
            CONTRACT_FAILURE => Err(invalid_abi("native owner lock contract failure")),
            _ => Err(invalid_abi("invalid native owner lock status")),
        };
    }
    let fd = i32::try_from(words[1])
        .map_err(|_| invalid_abi("native owner lock descriptor exceeds i32"))?;
    // SAFETY: successful native completion transfers exactly its own newly
    // opened descriptor after its one successful flock. Full-width range and
    // guard checks precede this sole File construction. Failed or malformed
    // output never becomes a descriptor to close.
    Ok(unsafe { File::from_raw_fd(fd) })
}

/// Open an existing file without creation or truncation and acquire one
/// nonblocking exclusive flock. Missing paths retain ENOENT. Existing mode and
/// contents are preserved; the returned File holds the lock.
pub fn acquire_existing(path: &Path) -> Result<File, OwnerLockError> {
    let bytes = path.as_os_str().as_bytes();
    let length = bytes.len().checked_add(HEADER_BYTES + 1).ok_or_else(|| {
        OwnerLockError::Io(io::Error::new(
            io::ErrorKind::InvalidInput,
            "owner lock path extent overflow",
        ))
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
