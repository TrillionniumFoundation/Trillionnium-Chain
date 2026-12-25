//! Recursive directory creation for the ordinary initialization branch.
//!
//! HIA owns the raw ancestor extents, upward/downward order, errno decisions
//! and follow-symlink directory check. This bridge owns only ABI memory and
//! the conversion of the full-width public status to an io::Result.

#[cfg(not(all(
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node directory-create-all HIA requires native Linux GNU x86_64");

use std::{
    io,
    os::unix::ffi::OsStrExt,
    path::Path,
    sync::atomic::{AtomicU8, Ordering},
};

static AVAILABILITY: AtomicU8 = AtomicU8::new(0);
const HEADER: usize = 96;
const GUARD: usize = 16;
const STACK_PATH: usize = 384;
const SENTINEL: u8 = 0xa7;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const NUL_PATH: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_directory_create_all_hia_v1(
        input: *mut u8,
        input_len: usize,
        availability: *mut u8,
    ) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn invoke(path: &[u8], input_len: usize, storage: &mut [u8]) -> io::Result<()> {
    let observed = u64::from(AVAILABILITY.load(Ordering::Relaxed));
    let mut header = [0_u8; HEADER];
    header[..4].copy_from_slice(b"NDA1");
    header[32..40].copy_from_slice(&observed.to_le_bytes());
    header[40..48].copy_from_slice(&observed.to_le_bytes());
    storage[GUARD..GUARD + HEADER].copy_from_slice(&header);
    storage[GUARD + HEADER..GUARD + input_len - 1].copy_from_slice(path);
    storage[GUARD + input_len - 1] = 0;
    // SAFETY: The request is an exclusive live writable copy, disjoint from the
    // AtomicU8 cache and all private stack/output spans. Native may temporarily
    // replace a prefix delimiter and the state header, but restores both before
    // returning on every path. Guards are outside the advertised writable span.
    // Relaxed x86 byte loads/stores access the cache atomically; no non-atomic
    // Rust access occurs. No descriptor or borrowed Rust pathname is consumed.
    let status = unsafe {
        trnm_node_directory_create_all_hia_v1(
            storage.as_mut_ptr().add(GUARD),
            input_len,
            AVAILABILITY.as_ptr(),
        )
    };
    if storage[..GUARD].iter().any(|&value| value != SENTINEL)
        || storage[GUARD + input_len..]
            .iter()
            .any(|&value| value != SENTINEL)
        || storage[GUARD..GUARD + HEADER] != header
        || storage[GUARD + HEADER..GUARD + input_len - 1] != *path
        || storage[GUARD + input_len - 1] != 0
    {
        return Err(invalid_abi(
            "native directory-create-all did not restore its input",
        ));
    }
    if AVAILABILITY.load(Ordering::Relaxed) > 2 {
        return Err(invalid_abi(
            "native directory-create-all invalid availability",
        ));
    }
    match status {
        0 => Ok(()),
        NUL_PATH => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "file name contained an unexpected NUL byte",
        )),
        1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
        CONTRACT_FAILURE => Err(invalid_abi("native directory-create-all contract failure")),
        _ => Err(invalid_abi("invalid native directory-create-all status")),
    }
}

/// Create all missing directory ancestors with default mode 0777 and umask.
///
/// The empty path and paths without a parent succeed without a syscall.
/// Already-existing directories (including followed symlinks to directories)
/// are accepted. Errors retain the original mkdir errno; parents already
/// created are not rolled back. No std::fs fallback or Rust ancestor parsing
/// occurs here. EINTR is returned without retry, as in the fixed std reference.
pub fn create_dir_all(path: &Path) -> io::Result<()> {
    let bytes = path.as_os_str().as_bytes();
    let input_len = HEADER
        .checked_add(bytes.len())
        .and_then(|value| value.checked_add(1))
        .ok_or_else(|| invalid_abi("native directory-create-all input extent overflow"))?;
    let storage_len = input_len
        .checked_add(GUARD * 2)
        .ok_or_else(|| invalid_abi("native directory-create-all guarded extent overflow"))?;
    if bytes.len() < STACK_PATH {
        let mut storage = [SENTINEL; GUARD * 2 + HEADER + STACK_PATH];
        invoke(bytes, input_len, &mut storage)
    } else {
        let mut storage = vec![SENTINEL; storage_len];
        invoke(bytes, input_len, &mut storage)
    }
}
