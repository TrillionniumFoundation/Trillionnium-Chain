//! Follow-symlink pathname existence for ordinary initialization.
//!
//! HIA owns NUL rejection, availability/fallback decisions and the boolean:
//! every metadata I/O error produces false. Err is reserved for a violated
//! private native ABI; it is not a pathname or operating-system error.

#[cfg(not(all(
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node path-exists HIA requires native Linux GNU x86_64");

use std::{
    io,
    os::unix::ffi::OsStrExt,
    path::Path,
    sync::atomic::{AtomicU8, Ordering},
};

// Independent of std's private cache and of the no-follow/descriptor leaves.
static AVAILABILITY: AtomicU8 = AtomicU8::new(0);

const HEADER: usize = 32;
const GUARD: usize = 16;
const STACK_PATH: usize = 384;
const SENTINEL: u8 = 0xa7;
const WORD_GUARD: u64 = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;

unsafe extern "C" {
    fn trnm_node_path_exists_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        exists: *mut u64,
    ) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn invoke(path: &[u8], input_len: usize, storage: &mut [u8]) -> io::Result<bool> {
    let availability = u32::from(AVAILABILITY.load(Ordering::Relaxed));
    let mut header = [0_u8; HEADER];
    header[..4].copy_from_slice(b"NPE1");
    header[8..12].copy_from_slice(&availability.to_le_bytes());
    header[12..16].copy_from_slice(&availability.to_le_bytes());
    storage[GUARD..GUARD + HEADER].copy_from_slice(&header);
    storage[GUARD + HEADER..GUARD + input_len - 1].copy_from_slice(path);
    storage[GUARD + input_len - 1] = 0;
    let mut words = [WORD_GUARD, UNWRITTEN, WORD_GUARD];
    // SAFETY: The immutable input, one-u64 output and atomic cache are live
    // and disjoint for the call. Every guard and unused byte lies outside
    // writable spans. Native owns no descriptor. x86-64 byte loads/stores
    // access AVAILABILITY atomically with relaxed order; there is no
    // non-atomic Rust access. Only the owned pathname copy is passed.
    let status = unsafe {
        trnm_node_path_exists_hia_v1(
            storage.as_mut_ptr().add(GUARD).cast_const(),
            input_len,
            AVAILABILITY.as_ptr(),
            words.as_mut_ptr().add(1),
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
        return Err(invalid_abi("native path-exists changed its input span"));
    }
    if AVAILABILITY.load(Ordering::Relaxed) > 2 {
        return Err(invalid_abi("native path-exists invalid availability state"));
    }
    if words[0] != WORD_GUARD || words[2] != WORD_GUARD {
        return Err(invalid_abi("native path-exists crossed its output span"));
    }
    if status != 0 {
        if words[1] != UNWRITTEN {
            return Err(invalid_abi("failed native path-exists published a boolean"));
        }
        return Err(invalid_abi(if status == CONTRACT_FAILURE {
            "native path-exists contract failure"
        } else {
            "invalid native path-exists status"
        }));
    }
    match words[1] {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(invalid_abi(
            "native path-exists invalid or unwritten boolean",
        )),
    }
}

/// Observe whether metadata succeeds while following symbolic links.
///
/// Files, directories and other existing kinds return Ok(true). Missing paths,
/// dangling links, link loops, permissions errors, EINTR and all other metadata
/// errors return Ok(false). HIA maps embedded NUL to Ok(false) without a syscall.
/// Empty and non-UTF-8 paths reach the native pathname boundary unchanged.
///
/// Err is exclusively a private ABI/extent defect; callers must propagate it,
/// not replace arbitrary native failures with false. No std metadata fallback
/// or retry occurs in this bridge.
pub fn exists(path: &Path) -> io::Result<bool> {
    let bytes = path.as_os_str().as_bytes();
    let input_len = HEADER
        .checked_add(bytes.len())
        .and_then(|value| value.checked_add(1))
        .ok_or_else(|| invalid_abi("native path-exists input extent overflow"))?;
    let storage_len = input_len
        .checked_add(GUARD * 2)
        .ok_or_else(|| invalid_abi("native path-exists guarded extent overflow"))?;
    if bytes.len() < STACK_PATH {
        let mut storage = [SENTINEL; GUARD * 2 + HEADER + STACK_PATH];
        invoke(bytes, input_len, &mut storage)
    } else {
        let mut storage = vec![SENTINEL; storage_len];
        invoke(bytes, input_len, &mut storage)
    }
}
