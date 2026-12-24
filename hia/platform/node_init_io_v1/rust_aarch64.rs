//! Typed transport for the explicitly selected Node initialization I/O entries.
//!
//! These functions borrow a live File and retain its shared open-file offset.
//! Path opening, namespace checks, File ownership, SQLite, and recovery cuts
//! remain with Node. The native HIA owner performs each complete read/write/sync
//! operation; this module supplies live spans and validates the returned ABI.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node initialization HIA I/O requires native Linux AArch64");

use std::{fs::File, io, os::fd::AsRawFd};

const GUARD: usize = 16;
const INPUT_BYTES: usize = 96;
const MARKER_BYTES: usize = 234;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH_SENTINEL: u8 = 0x4d;
const COUNT_GUARD: usize = 0xb732_96a1_5ec4_08df;
const WRITE_ZERO: u64 = 0x1_0000_0000;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;
const MAX_ERRNO: u64 = 4095;

unsafe extern "C" {
    fn trnm_node_init_marker_encode_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_node_init_write_sync_hia_v1(fd: i32, bytes: *const u8, len: usize) -> u64;
    fn trnm_node_init_read_prefix_hia_v1(
        fd: i32,
        bytes: *mut u8,
        limit: usize,
        actual: *mut usize,
    ) -> u64;
    fn trnm_node_init_sync_hia_v1(fd: i32) -> u64;
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn decode_status(status: u64, write_operation: bool) -> io::Result<()> {
    match status {
        0 => Ok(()),
        WRITE_ZERO if write_operation => Err(io::Error::new(
            io::ErrorKind::WriteZero,
            "failed to write whole buffer",
        )),
        CONTRACT_FAILURE => Err(invalid_abi(
            "Node initialization native I/O contract failure",
        )),
        1..=MAX_ERRNO => Err(io::Error::from_raw_os_error(status as i32)),
        _ => Err(invalid_abi("invalid Node initialization native I/O status")),
    }
}

fn guarded_bytes(length: usize) -> io::Result<Vec<u8>> {
    let total = length
        .checked_add(GUARD * 2)
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "I/O span extent overflow"))?;
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(total)
        .map_err(|error| io::Error::new(io::ErrorKind::OutOfMemory, error))?;
    bytes.resize(total, SENTINEL);
    Ok(bytes)
}

fn guards_intact(bytes: &[u8], length: usize) -> bool {
    bytes[..GUARD].iter().all(|&byte| byte == SENTINEL)
        && bytes[GUARD + length..].iter().all(|&byte| byte == SENTINEL)
}

/// Encode the existing fixed marker from three opaque 32-byte values.
///
/// HIA owns the canonical JSON layout and lowercase hexadecimal presentation.
/// No hash construction, parsing, path lookup, or filesystem operation occurs.
pub fn encode_marker(
    genesis: &[u8; 32],
    parameters: &[u8; 32],
    schema: &[u8; 32],
) -> io::Result<Vec<u8>> {
    let mut input = [SENTINEL; INPUT_BYTES + GUARD * 2];
    input[GUARD..GUARD + 32].copy_from_slice(genesis);
    input[GUARD + 32..GUARD + 64].copy_from_slice(parameters);
    input[GUARD + 64..GUARD + INPUT_BYTES].copy_from_slice(schema);
    let original_input = input;
    let mut output = [SENTINEL; MARKER_BYTES + TAIL + GUARD * 2];
    let mut scratch = [SCRATCH_SENTINEL; TAIL + GUARD * 2];
    // SAFETY: The fixed input, output, and scratch arrays are live, disjoint,
    // and extend beyond every span passed to the frozen native entry.
    let returned = unsafe {
        trnm_node_init_marker_encode_hia_v1(
            input.as_ptr().add(GUARD),
            INPUT_BYTES,
            output.as_mut_ptr().add(GUARD),
            MARKER_BYTES + TAIL,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    if input != original_input
        || scratch.iter().any(|&byte| byte != SCRATCH_SENTINEL)
        || !guards_intact(&output, MARKER_BYTES + TAIL)
        || returned != MARKER_BYTES as u32
        || output[GUARD + MARKER_BYTES..]
            .iter()
            .any(|&byte| byte != SENTINEL)
        || !output[GUARD..GUARD + MARKER_BYTES].is_ascii()
    {
        return Err(invalid_abi(
            "invalid Node initialization marker encoding ABI",
        ));
    }
    Ok(output[GUARD..GUARD + MARKER_BYTES].to_vec())
}

/// Complete the original write-all operation, then sync the same borrowed File.
///
/// Empty input still reaches native fsync. Any partial writes, shared-offset
/// advancement, or completed writes before a sync error remain observable.
pub fn write_all_sync(file: &mut File, bytes: &[u8]) -> io::Result<()> {
    let mut input = guarded_bytes(bytes.len())?;
    input[GUARD..GUARD + bytes.len()].copy_from_slice(bytes);
    // SAFETY: File remains borrowed and open for the call. Native may read only
    // this live disjoint input span, and owns neither the allocation nor fd.
    let status = unsafe {
        trnm_node_init_write_sync_hia_v1(file.as_raw_fd(), input.as_ptr().add(GUARD), bytes.len())
    };
    if !guards_intact(&input, bytes.len()) || input[GUARD..GUARD + bytes.len()] != *bytes {
        return Err(invalid_abi(
            "Node initialization native write changed its input",
        ));
    }
    decode_status(status, true)
}

/// Read at most limit bytes from the File's current shared offset.
///
/// This is the native equivalent of File.take(limit).read_to_end, provided the
/// output allocation succeeds. Zero limit still calls the native owner, which
/// performs no read syscall. A failed read can consume bytes and change its
/// private output prefix; neither those bytes nor the offset are rolled back.
pub fn read_prefix(file: &mut File, limit: usize) -> io::Result<Vec<u8>> {
    let mut output = guarded_bytes(limit)?;
    let mut actual = [COUNT_GUARD, usize::MAX, COUNT_GUARD];
    // SAFETY: File is borrowed for the complete call. The writable output span
    // and aligned single-usize count slot are live and disjoint. Native writes
    // the count only on success and never owns or closes the descriptor.
    let status = unsafe {
        trnm_node_init_read_prefix_hia_v1(
            file.as_raw_fd(),
            output.as_mut_ptr().add(GUARD),
            limit,
            actual.as_mut_ptr().add(1),
        )
    };
    if !guards_intact(&output, limit) || actual[0] != COUNT_GUARD || actual[2] != COUNT_GUARD {
        return Err(invalid_abi(
            "Node initialization native read crossed its output span",
        ));
    }
    if status != 0 {
        if actual[1] != usize::MAX {
            return Err(invalid_abi(
                "Node initialization failed read published a length",
            ));
        }
        decode_status(status, false)?;
        unreachable!("nonzero native read status cannot decode as success");
    }
    let length = actual[1];
    if length > limit
        || output[GUARD + length..GUARD + limit]
            .iter()
            .any(|&byte| byte != SENTINEL)
    {
        return Err(invalid_abi(
            "invalid Node initialization native read length",
        ));
    }
    output.copy_within(GUARD..GUARD + length, 0);
    output.truncate(length);
    Ok(output)
}

/// Sync the same borrowed descriptor using the native retry owner.
/// No pathname, File metadata, descriptor ownership, or signal policy changes.
pub fn sync(file: &File) -> io::Result<()> {
    // SAFETY: File keeps a live owned descriptor borrowed throughout this call.
    decode_status(
        unsafe { trnm_node_init_sync_hia_v1(file.as_raw_fd()) },
        false,
    )
}

#[cfg(test)]
mod status_tests {
    use super::*;
    use std::io::Write;

    #[test]
    fn write_zero_preserves_standard_kind_display_and_no_raw_errno() {
        let mut empty: &mut [u8] = &mut [];
        let original = empty.write_all(&[1]).unwrap_err();
        let selected = decode_status(WRITE_ZERO, true).unwrap_err();
        assert_eq!(selected.kind(), original.kind());
        assert_eq!(selected.raw_os_error(), original.raw_os_error());
        assert_eq!(selected.to_string(), original.to_string());
        assert_eq!(
            decode_status(WRITE_ZERO, false).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }

    #[test]
    fn status_decoder_preserves_full_errno_and_rejects_unassigned_u64_values() {
        for code in [1, 4, 9, 11, 22, 28, 4095] {
            let original = io::Error::from_raw_os_error(code);
            let selected = decode_status(code as u64, true).unwrap_err();
            assert_eq!(selected.kind(), original.kind());
            assert_eq!(selected.raw_os_error(), Some(code));
            assert_eq!(selected.to_string(), original.to_string());
        }
        for code in [4096, u32::MAX as u64, WRITE_ZERO + 1, u64::MAX] {
            assert_eq!(
                decode_status(code, true).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
    #[test]
    fn contract_failure_is_never_narrowed_to_errno_or_returned_as_success() {
        for write_operation in [false, true] {
            let error = decode_status(CONTRACT_FAILURE, write_operation).unwrap_err();
            assert_eq!(error.kind(), io::ErrorKind::InvalidData);
            assert_eq!(error.raw_os_error(), None);
            assert_eq!(
                error.to_string(),
                "Node initialization native I/O contract failure"
            );
        }
    }
}
