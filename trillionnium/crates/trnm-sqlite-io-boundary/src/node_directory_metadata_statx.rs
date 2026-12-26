//! Native no-follow directory snapshot for ordinary initialization.
//!
//! HIA owns path-NUL validation, statx availability and fallback, errno,
//! full-width device/inode/link extraction and directory/symlink classification.
//! Rust owns ABI memory and error wrapping. This cache is independent of std's
//! private cache and of other native metadata leaves.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node directory metadata HIA requires native Linux x86_64");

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
    fn trnm_node_directory_metadata_statx_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        fields: *mut u64,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum DirectoryKind {
    Other,
    Directory,
    Symlink,
}

/// The complete snapshot facts used by ordinary directory initialization.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DirectoryMetadata {
    mode: u32,
    links: u64,
    device: u64,
    inode: u64,
    kind: DirectoryKind,
}

impl DirectoryMetadata {
    pub fn mode(self) -> u32 {
        self.mode
    }

    pub fn nlink(self) -> u64 {
        self.links
    }

    pub fn dev(self) -> u64 {
        self.device
    }

    pub fn ino(self) -> u64 {
        self.inode
    }

    pub fn is_dir(self) -> bool {
        self.kind == DirectoryKind::Directory
    }

    pub fn is_symlink(self) -> bool {
        self.kind == DirectoryKind::Symlink
    }
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn invoke(path: &[u8], input_len: usize, storage: &mut [u8]) -> io::Result<DirectoryMetadata> {
    let availability = u32::from(AVAILABILITY.load(Ordering::Relaxed));
    let mut header = [0_u8; HEADER];
    header[..4].copy_from_slice(b"NDM1");
    header[8..12].copy_from_slice(&availability.to_le_bytes());
    header[12..16].copy_from_slice(&availability.to_le_bytes());
    storage[GUARD..GUARD + HEADER].copy_from_slice(&header);
    storage[GUARD + HEADER..GUARD + input_len - 1].copy_from_slice(path);
    storage[GUARD + input_len - 1] = 0;
    let mut words = [
        WORD_GUARD, UNWRITTEN, UNWRITTEN, UNWRITTEN, UNWRITTEN, UNWRITTEN, WORD_GUARD,
    ];
    // SAFETY: The immutable input, five-u64 output and atomic cache are live,
    // aligned as required and mutually disjoint for the entire native call.
    // Writable output excludes its guards. The input originates in owned
    // mutable storage, so ABI checks may inspect even a violating mock write.
    // Native owns no descriptor. x86-64 atomic byte accesses implement relaxed
    // loads/stores; no non-atomic Rust access to AVAILABILITY exists.
    let status = unsafe {
        trnm_node_directory_metadata_statx_hia_v1(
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
            "native directory metadata changed its input span",
        ));
    }
    if AVAILABILITY.load(Ordering::Relaxed) > 2 {
        return Err(invalid_abi(
            "native directory metadata invalid availability state",
        ));
    }
    if words[0] != WORD_GUARD || words[6] != WORD_GUARD {
        return Err(invalid_abi(
            "native directory metadata crossed its output span",
        ));
    }
    if status != 0 {
        if words[1..6].iter().any(|&value| value != UNWRITTEN) {
            return Err(invalid_abi(
                "failed native directory metadata published fields",
            ));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            PATH_NUL => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "file name contained an unexpected NUL byte",
            )),
            CONTRACT_FAILURE => Err(invalid_abi("native directory metadata contract failure")),
            _ => Err(invalid_abi("invalid native directory metadata status")),
        };
    }
    let mode = u32::try_from(words[1])
        .map_err(|_| invalid_abi("native directory metadata mode exceeds u32"))?;
    let kind = match words[5] {
        0 => DirectoryKind::Other,
        1 => DirectoryKind::Directory,
        2 => DirectoryKind::Symlink,
        _ => return Err(invalid_abi("native directory metadata invalid file type")),
    };
    Ok(DirectoryMetadata {
        mode,
        links: words[2],
        device: words[3],
        inode: words[4],
        kind,
    })
}

/// Observe a pathname without following its final symbolic link.
///
/// Empty paths reach the kernel. HIA maps an interior NUL to InvalidInput.
/// Device and inode values retain all 64 bits; no std metadata fallback runs.
pub fn observe(path: &Path) -> io::Result<DirectoryMetadata> {
    let bytes = path.as_os_str().as_bytes();
    let input_len = HEADER
        .checked_add(bytes.len())
        .and_then(|value| value.checked_add(1))
        .ok_or_else(|| invalid_abi("native directory metadata input extent overflow"))?;
    let storage_len = input_len
        .checked_add(GUARD * 2)
        .ok_or_else(|| invalid_abi("native directory metadata guarded extent overflow"))?;
    if bytes.len() < STACK_PATH {
        let mut storage = [SENTINEL; GUARD * 2 + HEADER + STACK_PATH];
        invoke(bytes, input_len, &mut storage)
    } else {
        let mut storage = vec![SENTINEL; storage_len];
        invoke(bytes, input_len, &mut storage)
    }
}
