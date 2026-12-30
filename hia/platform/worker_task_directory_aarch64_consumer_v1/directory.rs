//! HIA-owned directory name enumeration for the ordinary Worker task scan.
//!
//! HIA validates paths, selects syscalls, parses bounded linux_dirent64 records,
//! skips the two dot entries, and advances the cursor. Rust owns the buffers,
//! descriptor lifetime, OsString construction, and io::Error representation.
//! Names are byte strings; no encoding, inode, or file-type filter is applied.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Worker task-directory HIA requires native Linux AArch64");

use std::{
    ffi::OsString,
    io,
    iter::FusedIterator,
    os::unix::ffi::{OsStrExt, OsStringExt},
    path::Path,
};

const HEADER: usize = 64;
const GUARD: usize = 16;
const SENTINEL: u8 = 0xa7;
const WORD_GUARD: u64 = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const PATH_NUL: u64 = 0x1_0000_0002;
const END_OF_STREAM: u64 = 0x1_0000_0003;

unsafe extern "C" {
    fn trnm_worker_task_directory_aarch64_hia_v1(
        frame: *mut u8,
        frame_len: usize,
        fields: *mut u64,
    ) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn allocation_error(error: std::collections::TryReserveError) -> io::Error {
    io::Error::new(io::ErrorKind::OutOfMemory, error)
}

fn storage(size: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    bytes.try_reserve_exact(size).map_err(allocation_error)?;
    bytes.resize(size, SENTINEL);
    Ok(bytes)
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(bytes[offset..offset + 8].try_into().unwrap())
}

fn set_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn header(phase: u32, fd: u64, capacity: usize) -> [u8; HEADER] {
    let mut bytes = [0_u8; HEADER];
    bytes[..4].copy_from_slice(b"NDN1");
    bytes[4..8].copy_from_slice(&phase.to_le_bytes());
    set_word(&mut bytes, 8, fd);
    set_word(&mut bytes, 16, capacity as u64);
    bytes
}

fn guards_intact(bytes: &[u8], frame_len: usize) -> bool {
    bytes[..GUARD].iter().all(|&v| v == SENTINEL)
        && bytes[GUARD + frame_len..].iter().all(|&v| v == SENTINEL)
}

fn result_words() -> [u64; 8] {
    let mut result = [UNWRITTEN; 8];
    result[0] = WORD_GUARD;
    result[7] = WORD_GUARD;
    result
}

fn checked_status(status: u64) -> io::Error {
    match status {
        1..=4095 => io::Error::from_raw_os_error(status as i32),
        PATH_NUL => io::Error::new(
            io::ErrorKind::InvalidInput,
            "file name contained an unexpected NUL byte",
        ),
        CONTRACT_FAILURE => invalid_abi("native directory enumeration contract failure"),
        _ => invalid_abi("invalid native directory enumeration status"),
    }
}

/// Consume an already admitted descriptor exactly once. Linux may have released
/// the descriptor even when close reports an error, so neither layer retries.
fn close(fd: u64) {
    let mut bytes = [SENTINEL; GUARD * 2 + HEADER];
    bytes[GUARD..GUARD + HEADER].copy_from_slice(&header(5, fd, 0));
    let mut result = result_words();
    // SAFETY: the fixed frame and output are valid, non-overlapping allocations.
    // This invocation has sole ownership of the admitted descriptor.
    let _ = unsafe {
        trnm_worker_task_directory_aarch64_hia_v1(
            bytes.as_mut_ptr().add(GUARD),
            HEADER,
            result.as_mut_ptr().add(1),
        )
    };
}

/// An iterator that retains its opened directory until it is dropped.
/// Each read error is returned once; subsequent calls are fused.
#[derive(Debug)]
pub struct DirectoryNames {
    fd: Option<u64>,
    capacity: usize,
    bytes: Vec<u8>,
    done: bool,
}

/// Open a directory and return its names, preserving arbitrary Unix name bytes.
/// HIA rejects interior NUL bytes and opens with close-on-exec and directory
/// flags. The final pathname symlink is followed, matching std::fs::read_dir.
pub fn open(path: &Path) -> io::Result<DirectoryNames> {
    let path_bytes = path.as_os_str().as_bytes();
    let frame_len = HEADER
        .checked_add(path_bytes.len())
        .and_then(|v| v.checked_add(1))
        .ok_or_else(|| invalid_abi("native directory input extent overflow"))?;
    let storage_len = frame_len
        .checked_add(GUARD * 2)
        .ok_or_else(|| invalid_abi("native directory guarded extent overflow"))?;
    let mut bytes = storage(storage_len)?;
    let initial = header(0, UNWRITTEN, 0);
    bytes[GUARD..GUARD + HEADER].copy_from_slice(&initial);
    bytes[GUARD + HEADER..GUARD + frame_len - 1].copy_from_slice(path_bytes);
    bytes[GUARD + frame_len - 1] = 0;
    let mut result = result_words();
    // SAFETY: both guarded allocations are live, initialized and disjoint.
    let status = unsafe {
        trnm_worker_task_directory_aarch64_hia_v1(
            bytes.as_mut_ptr().add(GUARD),
            frame_len,
            result.as_mut_ptr().add(1),
        )
    };
    if !guards_intact(&bytes, frame_len)
        || bytes[GUARD..GUARD + HEADER] != initial
        || &bytes[GUARD + HEADER..GUARD + frame_len - 1] != path_bytes
        || bytes[GUARD + frame_len - 1] != 0
    {
        return Err(invalid_abi("native directory open changed its input span"));
    }
    if result[0] != WORD_GUARD || result[7] != WORD_GUARD {
        return Err(invalid_abi("native directory open crossed its output span"));
    }
    if status != 0 {
        if result[1..7].iter().any(|&v| v != UNWRITTEN) {
            return Err(invalid_abi("failed native directory open published fields"));
        }
        return Err(checked_status(status));
    }
    if result[1] > i32::MAX as u64
        || !(32768..=1048576).contains(&result[2])
        || result[3..7].iter().any(|&v| v != 0)
    {
        return Err(invalid_abi("native directory open returned invalid fields"));
    }
    let fd = result[1];
    let capacity = result[2] as usize;
    let mut enumeration = match storage(GUARD * 2 + HEADER + capacity) {
        Ok(bytes) => bytes,
        Err(error) => {
            close(fd);
            return Err(error);
        }
    };
    enumeration[GUARD..GUARD + HEADER].copy_from_slice(&header(3, fd, capacity));
    enumeration[GUARD + HEADER..GUARD + HEADER + capacity].fill(0);
    Ok(DirectoryNames {
        fd: Some(fd),
        capacity,
        bytes: enumeration,
        done: false,
    })
}

impl Iterator for DirectoryNames {
    type Item = io::Result<OsString>;

    fn next(&mut self) -> Option<Self::Item> {
        if self.done {
            return None;
        }
        let fd = self
            .fd
            .expect("live directory iterator owns its descriptor");
        let frame_len = HEADER + self.capacity;
        let mut result = result_words();
        // SAFETY: the iterator uniquely owns its frame and descriptor. The
        // output is disjoint; HIA owns every directory-record decision.
        let status = unsafe {
            trnm_worker_task_directory_aarch64_hia_v1(
                self.bytes.as_mut_ptr().add(GUARD),
                frame_len,
                result.as_mut_ptr().add(1),
            )
        };
        let frame = &self.bytes[GUARD..GUARD + frame_len];
        let fixed_header_intact = &frame[..4] == b"NDN1"
            && word(frame, 8) == fd
            && word(frame, 16) == self.capacity as u64
            && word(frame, 48) == 0
            && word(frame, 56) == 0;
        if !guards_intact(&self.bytes, frame_len)
            || !fixed_header_intact
            || result[0] != WORD_GUARD
            || result[7] != WORD_GUARD
        {
            self.done = true;
            return Some(Err(invalid_abi(
                "native directory iteration crossed its ABI span",
            )));
        }
        if status != 0 {
            self.done = true;
            if result[1..7].iter().any(|&v| v != UNWRITTEN) {
                return Some(Err(invalid_abi(
                    "failed native directory iteration published fields",
                )));
            }
            return if status == END_OF_STREAM {
                None
            } else {
                Some(Err(checked_status(status)))
            };
        }
        let cursor = result[3];
        let valid = result[4];
        let offset = result[5];
        let length = result[6];
        let end = offset.checked_add(length);
        if result[1] != fd
            || result[2] != self.capacity as u64
            || valid > self.capacity as u64
            || cursor > valid
            || offset < 19
            || end.is_none_or(|end| end >= cursor)
            || &frame[4..8] != 3_u32.to_le_bytes().as_slice()
            || word(frame, 24) != cursor
            || word(frame, 32) != valid
            || word(frame, 40) != 0
        {
            self.done = true;
            return Some(Err(invalid_abi(
                "native directory iteration returned invalid fields",
            )));
        }
        let start = HEADER + offset as usize;
        let end = HEADER + end.unwrap() as usize;
        if frame[end] != 0 {
            self.done = true;
            return Some(Err(invalid_abi(
                "native directory name lacks its bounded terminator",
            )));
        }
        let mut name = Vec::new();
        if let Err(error) = name.try_reserve_exact(length as usize) {
            self.done = true;
            return Some(Err(allocation_error(error)));
        }
        name.extend_from_slice(&frame[start..end]);
        Some(Ok(OsString::from_vec(name)))
    }
}

impl FusedIterator for DirectoryNames {}

impl Drop for DirectoryNames {
    fn drop(&mut self) {
        if let Some(fd) = self.fd.take() {
            close(fd);
        }
    }
}
