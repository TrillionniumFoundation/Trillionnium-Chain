//! Native no-follow pathname metadata for ordinary initialization checks.
//!
//! HIA owns embedded-NUL detection, statx availability, the no-follow fallback,
//! errno selection, field extraction and file-type classification. This module
//! keeps the path bytes alive and decodes the two-word public result. Its cache
//! is independent of std's private cache and of the descriptor metadata cache.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node pathname metadata HIA requires native Linux x86_64");

use std::{
    io,
    os::unix::ffi::OsStrExt,
    path::Path,
    sync::atomic::{AtomicU8, Ordering},
};

static AVAILABILITY: AtomicU8 = AtomicU8::new(0);

const HEADER: usize = 32;
const GUARD: usize = 16;
const STACK_PATH: usize = 384;
const SENTINEL: u8 = 0xa7;
const WORD_GUARD: u64 = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const PATH_NUL: u64 = 0x1_0000_0002;

unsafe extern "C" {
    fn trnm_node_path_metadata_statx_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        fields: *mut u64,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum PathKind {
    Other,
    Regular,
    Symlink,
}

/// The exact pathname facts consumed by initialization namespace validation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PathMetadata {
    kind: PathKind,
    links: u64,
}

impl PathMetadata {
    pub fn is_file(self) -> bool {
        self.kind == PathKind::Regular
    }

    pub fn is_symlink(self) -> bool {
        self.kind == PathKind::Symlink
    }

    pub fn nlink(self) -> u64 {
        self.links
    }
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn invoke(path: &[u8], input_len: usize, storage: &mut [u8]) -> io::Result<PathMetadata> {
    let availability = u32::from(AVAILABILITY.load(Ordering::Relaxed));
    let mut header = [0_u8; HEADER];
    header[..4].copy_from_slice(b"NPM1");
    header[8..12].copy_from_slice(&availability.to_le_bytes());
    header[12..16].copy_from_slice(&availability.to_le_bytes());
    storage[GUARD..GUARD + HEADER].copy_from_slice(&header);
    storage[GUARD + HEADER..GUARD + input_len - 1].copy_from_slice(path);
    storage[GUARD + input_len - 1] = 0;
    let mut words = [WORD_GUARD, UNWRITTEN, UNWRITTEN, WORD_GUARD];
    // SAFETY: The immutable input span, two-u64 output span and atomic cache
    // are live and disjoint throughout the call. Adjacent guards and every
    // unused byte remain outside writable spans. Native owns no descriptor.
    // x86-64 atomic byte loads/stores access AVAILABILITY with relaxed order;
    // no non-atomic Rust access exists. Only the owned path copy is passed.
    let status = unsafe {
        trnm_node_path_metadata_statx_hia_v1(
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
        return Err(invalid_abi(
            "native pathname metadata changed its input span",
        ));
    }
    if AVAILABILITY.load(Ordering::Relaxed) > 2 {
        return Err(invalid_abi(
            "native pathname metadata invalid availability state",
        ));
    }
    if words[0] != WORD_GUARD || words[3] != WORD_GUARD {
        return Err(invalid_abi(
            "native pathname metadata crossed its output span",
        ));
    }
    if status != 0 {
        if words[1] != UNWRITTEN || words[2] != UNWRITTEN {
            return Err(invalid_abi(
                "failed native pathname metadata published fields",
            ));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            PATH_NUL => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "file name contained an unexpected NUL byte",
            )),
            CONTRACT_FAILURE => Err(invalid_abi("native pathname metadata contract failure")),
            _ => Err(invalid_abi("invalid native pathname metadata status")),
        };
    }
    let kind = match words[2] {
        0 => PathKind::Other,
        1 => PathKind::Regular,
        2 => PathKind::Symlink,
        _ => return Err(invalid_abi("native pathname metadata invalid file type")),
    };
    Ok(PathMetadata {
        kind,
        links: words[1],
    })
}

/// Observe one pathname without following its final symbolic link.
///
/// An empty pathname reaches the kernel. Embedded NUL is decided by HIA and
/// becomes the original InvalidInput error. There is no std metadata fallback.
pub fn observe(path: &Path) -> io::Result<PathMetadata> {
    let bytes = path.as_os_str().as_bytes();
    let input_len = HEADER
        .checked_add(bytes.len())
        .and_then(|value| value.checked_add(1))
        .ok_or_else(|| invalid_abi("native pathname metadata input extent overflow"))?;
    let storage_len = input_len
        .checked_add(GUARD * 2)
        .ok_or_else(|| invalid_abi("native pathname metadata guarded extent overflow"))?;
    if bytes.len() < STACK_PATH {
        let mut storage = [SENTINEL; GUARD * 2 + HEADER + STACK_PATH];
        invoke(bytes, input_len, &mut storage)
    } else {
        let mut storage = vec![SENTINEL; storage_len];
        invoke(bytes, input_len, &mut storage)
    }
}
