//! Complete post-commit initialization marker cleanup transport.
//!
//! HIA owns path-validation order, unlink, directory open, fsync retry and close.
//! Rust supplies complete Unix pathname bytes and decodes the native status.
//! The cached intent guard and all surrounding SQLite cuts remain with Node.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node initialization cleanup requires native Linux AArch64");

use std::{io, os::unix::ffi::OsStrExt, path::Path};

const GUARD: usize = 32;
const HEADER: usize = 24;
const SENTINEL: u8 = 0xa7;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const NUL_PATH: u64 = 0x1_0000_0002;
const MAX_ERRNO: u64 = 4095;

unsafe extern "C" {
    fn trnm_node_init_cleanup_hia_v1(frame: *const u8, frame_len: usize) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn decode_status(status: u64) -> io::Result<()> {
    match status {
        0 => Ok(()),
        NUL_PATH => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "file name contained an unexpected NUL byte",
        )),
        CONTRACT_FAILURE => Err(invalid_abi(
            "Node initialization cleanup native contract failure",
        )),
        1..=MAX_ERRNO => Err(io::Error::from_raw_os_error(status as i32)),
        _ => Err(invalid_abi(
            "invalid Node initialization cleanup native status",
        )),
    }
}

fn geometry(marker_len: usize, directory_len: usize) -> io::Result<(usize, usize)> {
    let directory_at = HEADER
        .checked_add(marker_len)
        .and_then(|n| n.checked_add(1));
    let frame_len = directory_at
        .and_then(|n| n.checked_add(directory_len))
        .and_then(|n| n.checked_add(1));
    match (directory_at, frame_len) {
        (Some(at), Some(n)) if n.checked_add(GUARD * 2).is_some() => Ok((at, n)),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Node initialization cleanup frame extent overflow",
        )),
    }
}

struct Frame {
    bytes: Vec<u8>,
    frame_len: usize,
    directory_at: usize,
}

impl Frame {
    fn new(marker: &[u8], directory: &[u8]) -> io::Result<Self> {
        let (directory_at, frame_len) = geometry(marker.len(), directory.len())?;
        let total = frame_len + GUARD * 2;
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(total)
            .map_err(|error| io::Error::new(io::ErrorKind::OutOfMemory, error))?;
        bytes.resize(total, SENTINEL);
        let f = &mut bytes[GUARD..GUARD + frame_len];
        f[..4].copy_from_slice(b"NCL1");
        f[4..8].fill(0);
        f[8..16].copy_from_slice(&(marker.len() as u64).to_le_bytes());
        f[16..24].copy_from_slice(&(directory.len() as u64).to_le_bytes());
        f[HEADER..HEADER + marker.len()].copy_from_slice(marker);
        f[directory_at - 1] = 0;
        f[directory_at..directory_at + directory.len()].copy_from_slice(directory);
        f[frame_len - 1] = 0;
        Ok(Self {
            bytes,
            frame_len,
            directory_at,
        })
    }

    fn unchanged(&self, marker: &[u8], directory: &[u8]) -> bool {
        let f = &self.bytes[GUARD..GUARD + self.frame_len];
        self.bytes[..GUARD].iter().all(|&b| b == SENTINEL)
            && self.bytes[GUARD + self.frame_len..]
                .iter()
                .all(|&b| b == SENTINEL)
            && &f[..4] == b"NCL1"
            && f[4..8] == [0; 4]
            && f[8..16] == (marker.len() as u64).to_le_bytes()
            && f[16..24] == (directory.len() as u64).to_le_bytes()
            && &f[HEADER..self.directory_at - 1] == marker
            && f[self.directory_at - 1] == 0
            && &f[self.directory_at..self.frame_len - 1] == directory
            && f[self.frame_len - 1] == 0
    }
}

/// Remove marker, open directory, sync it, then close that newly owned fd.
///
/// Errors retain ordinary partial effects: directory path/open/sync failure can
/// follow successful marker deletion. Unlink and close run once; open and fsync
/// retry EINTR. Close never replaces the primary result. No metadata precheck,
/// rollback, directory-only flag, raw length cap, or Rust fallback is added.
/// Frame allocation must succeed; allocator failure timing is not claimed
/// equivalent to std's separate per-path stack/CString allocation.
pub fn cleanup(marker: &Path, directory: &Path) -> io::Result<()> {
    let marker = marker.as_os_str().as_bytes();
    let directory = directory.as_os_str().as_bytes();
    let frame = Frame::new(marker, directory)?;
    // SAFETY: The immutable frame including both complete raw paths and final
    // terminators stays live. Native owns only the directory fd it opens itself,
    // not this allocation or any pre-existing descriptor.
    let status =
        unsafe { trnm_node_init_cleanup_hia_v1(frame.bytes.as_ptr().add(GUARD), frame.frame_len) };
    if !frame.unchanged(marker, directory) {
        return Err(invalid_abi(
            "Node initialization cleanup native changed its input",
        ));
    }
    decode_status(status)
}

#[cfg(test)]
mod framing_tests {
    use super::*;

    #[test]
    fn framing_preserves_empty_non_utf8_controls_and_embedded_nul() {
        for (m, d) in [
            (&b""[..], &b""[..]),
            (&b"a\0b"[..], &b"c\0d"[..]),
            (&b"\xff\xfe\n\r"[..], &b"\x80\t/\0"[..]),
        ] {
            let frame = Frame::new(m, d).unwrap();
            assert!(frame.unchanged(m, d));
            assert_eq!(frame.frame_len, HEADER + m.len() + d.len() + 2);
        }
    }

    #[test]
    fn integrity_rejects_every_header_payload_terminator_and_guard_mutation() {
        let m = b"one\0two";
        let d = b"\xffdir";
        let original = Frame::new(m, d).unwrap();
        for at in 0..original.bytes.len() {
            let mut frame = Frame::new(m, d).unwrap();
            frame.bytes[at] ^= 1;
            assert!(!frame.unchanged(m, d), "changed byte {at}");
        }
    }

    #[test]
    fn status_decoder_retains_errno_and_nul_without_narrowing_reserved_statuses() {
        decode_status(0).unwrap();
        for code in 1..=4095 {
            let expected = io::Error::from_raw_os_error(code);
            let actual = decode_status(code as u64).unwrap_err();
            assert_eq!(actual.kind(), expected.kind());
            assert_eq!(actual.raw_os_error(), expected.raw_os_error());
            assert_eq!(actual.to_string(), expected.to_string());
        }
        let nul = decode_status(NUL_PATH).unwrap_err();
        assert_eq!(nul.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(nul.raw_os_error(), None);
        assert_eq!(
            nul.to_string(),
            "file name contained an unexpected NUL byte"
        );
        for code in [
            4096,
            u32::MAX as u64,
            0x1_0000_0000,
            CONTRACT_FAILURE,
            NUL_PATH + 1,
            u64::MAX,
        ] {
            let e = decode_status(code).unwrap_err();
            assert_eq!(e.kind(), io::ErrorKind::InvalidData);
            assert_eq!(e.raw_os_error(), None);
        }
    }

    #[test]
    fn geometry_checks_usize_without_a_business_limit() {
        assert_eq!(geometry(0, 0).unwrap(), (25, 26));
        assert_eq!(
            geometry(17 * 1024 * 1024, 1).unwrap().1,
            17 * 1024 * 1024 + 27
        );
        for (m, d) in [(usize::MAX, 0), (0, usize::MAX), (usize::MAX - 90, 1)] {
            assert!(geometry(m, d).is_err());
        }
        // Arithmetic-only: not an allocation or I/O observation.
        assert_eq!(geometry(usize::MAX - 91, 1).unwrap().1, usize::MAX - 64);
    }
}
