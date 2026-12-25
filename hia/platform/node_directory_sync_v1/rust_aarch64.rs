//! Path-owned directory synchronization for the selected native Node profile.
//! The complete raw pathname is framed; HIA owns NUL validation, open, sync,
//! EINTR handling and descriptor close. Rust does not perform filesystem I/O.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node directory synchronization requires native Linux AArch64");

use std::{io, os::unix::ffi::OsStrExt, path::Path};

const GUARD: usize = 32;
const PATH_OFFSET: usize = 25;
const OVERHEAD: usize = 26;
const SENTINEL: u8 = 0xa7;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const NUL_PATH: u64 = 0x1_0000_0002;
const MAX_ERRNO: u64 = 4095;

unsafe extern "C" {
    fn trnm_node_directory_sync_hia_v1(frame: *const u8, frame_len: usize) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn decode_status(status: u64) -> io::Result<()> {
    match status {
        0 => Ok(()),
        // Reconstruct std's exact diagnostic object from a fixed invalid path.
        // The real pathname is never replayed, and this NUL fails before any
        // system call. HIA already made the actual pathname decision.
        NUL_PATH => Err(std::fs::File::open(Path::new("\0"))
            .expect_err("the fixed NUL diagnostic path must be refused")),
        CONTRACT_FAILURE => Err(invalid_abi("Node directory sync native contract failure")),
        1..=MAX_ERRNO => Err(io::Error::from_raw_os_error(status as i32)),
        _ => Err(invalid_abi("invalid Node directory sync native status")),
    }
}

fn geometry(path_len: usize) -> io::Result<usize> {
    path_len
        .checked_add(OVERHEAD)
        .filter(|n| n.checked_add(GUARD * 2).is_some())
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "Node directory sync frame extent overflow",
            )
        })
}

struct Frame {
    bytes: Vec<u8>,
    frame_len: usize,
}

impl Frame {
    fn new(path: &[u8]) -> io::Result<Self> {
        let frame_len = geometry(path.len())?;
        let total = frame_len + GUARD * 2;
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(total)
            .map_err(|error| io::Error::new(io::ErrorKind::OutOfMemory, error))?;
        bytes.resize(total, SENTINEL);
        let frame = &mut bytes[GUARD..GUARD + frame_len];
        frame[..4].copy_from_slice(b"NDS1");
        frame[4..16].fill(0);
        frame[16..24].copy_from_slice(&(path.len() as u64).to_le_bytes());
        frame[24] = 0;
        frame[PATH_OFFSET..frame_len - 1].copy_from_slice(path);
        frame[frame_len - 1] = 0;
        Ok(Self { bytes, frame_len })
    }

    fn unchanged(&self, path: &[u8]) -> bool {
        let frame = &self.bytes[GUARD..GUARD + self.frame_len];
        self.bytes[..GUARD].iter().all(|&byte| byte == SENTINEL)
            && self.bytes[GUARD + self.frame_len..]
                .iter()
                .all(|&byte| byte == SENTINEL)
            && &frame[..4] == b"NDS1"
            && frame[4..16] == [0; 12]
            && frame[16..24] == (path.len() as u64).to_le_bytes()
            && frame[24] == 0
            && &frame[PATH_OFFSET..self.frame_len - 1] == path
            && frame[self.frame_len - 1] == 0
    }
}

/// Open the complete path read-only, sync it, and close the newly owned fd.
///
/// This preserves File::open(path)?.sync_all(): no directory-only or no-follow
/// flag is added. Open and fsync retry EINTR; close is attempted once and cannot
/// replace the primary result. Frame allocation must succeed; allocator failure
/// timing is not asserted equal to std's per-path stack/CString allocation.
pub fn sync(path: &Path) -> io::Result<()> {
    let path = path.as_os_str().as_bytes();
    let frame = Frame::new(path)?;
    // SAFETY: The complete immutable frame and both guards remain live and
    // disjoint from the callee's stack. Native owns only the fd it opens and
    // does not retain a pointer or close any pre-existing descriptor.
    let status = unsafe {
        trnm_node_directory_sync_hia_v1(frame.bytes.as_ptr().add(GUARD), frame.frame_len)
    };
    if !frame.unchanged(path) {
        return Err(invalid_abi("Node directory sync native changed its input"));
    }
    decode_status(status)
}

#[cfg(test)]
mod framing_tests {
    use super::*;

    #[test]
    fn frame_retains_empty_non_utf8_and_interior_nul_paths() {
        for path in [&b""[..], &b"\xff\x80\n/a"[..], &b"a\0tail"[..]] {
            let frame = Frame::new(path).unwrap();
            assert!(frame.unchanged(path));
            assert_eq!(frame.frame_len, OVERHEAD + path.len());
        }
    }

    #[test]
    fn all_frame_and_guard_mutations_are_detected() {
        let path = b"\xffa\0tail";
        let original = Frame::new(path).unwrap();
        for at in 0..original.bytes.len() {
            let mut changed = Frame::new(path).unwrap();
            changed.bytes[at] ^= 1;
            assert!(!changed.unchanged(path), "changed byte {at}");
        }
    }

    #[test]
    fn full_width_status_preserves_errno_and_rejects_reserved_values() {
        decode_status(0).unwrap();
        for errno in 1..=4095 {
            let original = io::Error::from_raw_os_error(errno);
            let selected = decode_status(errno as u64).unwrap_err();
            assert_eq!(selected.kind(), original.kind());
            assert_eq!(selected.raw_os_error(), original.raw_os_error());
            assert_eq!(selected.to_string(), original.to_string());
        }
        let nul = decode_status(NUL_PATH).unwrap_err();
        assert_eq!(nul.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(nul.raw_os_error(), None);
        assert_eq!(
            nul.to_string(),
            "file name contained an unexpected NUL byte"
        );
        for status in [
            4096,
            u32::MAX as u64,
            0x1_0000_0000,
            CONTRACT_FAILURE,
            NUL_PATH + 1,
            u64::MAX,
        ] {
            let error = decode_status(status).unwrap_err();
            assert_eq!(error.kind(), io::ErrorKind::InvalidData);
            assert_eq!(error.raw_os_error(), None);
        }
    }

    #[test]
    fn checked_geometry_preserves_full_usize_without_a_path_cap() {
        assert_eq!(geometry(0).unwrap(), OVERHEAD);
        assert_eq!(
            geometry(17 * 1024 * 1024).unwrap(),
            17 * 1024 * 1024 + OVERHEAD
        );
        let maximum = usize::MAX - OVERHEAD - GUARD * 2;
        assert_eq!(geometry(maximum).unwrap(), usize::MAX - GUARD * 2);
        assert!(geometry(maximum + 1).is_err());
        assert!(geometry(usize::MAX).is_err());
    }
}
