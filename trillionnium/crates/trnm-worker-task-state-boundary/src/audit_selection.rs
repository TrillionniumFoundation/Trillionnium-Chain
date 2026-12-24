//! Typed transport for the complete ordinary Worker audit selection predicate.
//!
//! The HIA entry sees every original status in source order and owns every
//! selection bit. This transport neither normalizes nor classifies a status.
//! The stock Selfhost borrowed entry has no one-MiB or seventeen-MiB input cap.

pub const MAX_RECORDS: usize = 100_000;
const GUARD_BYTES: usize = 17;
const FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SelectionError {
    InvalidInput,
    NativeRefusal,
    InvalidResponse,
}

unsafe extern "C" {
    fn trnm_worker_audit_select_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn unchanged_frame(input: &[u8], statuses: &[&str], count: u32) -> bool {
    if input[..4] != *b"WJS1" || input[4..8] != count.to_le_bytes() {
        return false;
    }
    let mut offset = 8;
    for status in statuses {
        let length = u32::try_from(status.len()).expect("validated WJS1 status length");
        if input[offset..offset + 4] != length.to_le_bytes() {
            return false;
        }
        offset += 4;
        if &input[offset..offset + status.len()] != status.as_bytes() {
            return false;
        }
        offset += status.len();
    }
    offset == input.len()
}

/// Preserve the complete typed status domain admitted by the ordinary journal.
///
/// Every valid UTF-8 string is framed verbatim, including empty, NUL, Unicode
/// and very long excluded statuses. Only WJS1's count and u32 field lengths
/// constrain this API; the journal owner retains its separate file-byte bound.
pub fn select_statuses(statuses: &[&str]) -> Result<Vec<bool>, SelectionError> {
    if statuses.len() > MAX_RECORDS {
        return Err(SelectionError::InvalidInput);
    }
    let count = u32::try_from(statuses.len()).map_err(|_| SelectionError::InvalidInput)?;
    let mut total = 8usize;
    for status in statuses {
        u32::try_from(status.len()).map_err(|_| SelectionError::InvalidInput)?;
        total = total
            .checked_add(4)
            .and_then(|size| size.checked_add(status.len()))
            .ok_or(SelectionError::InvalidInput)?;
    }
    let mut input = Vec::with_capacity(total);
    input.extend_from_slice(b"WJS1");
    input.extend_from_slice(&count.to_le_bytes());
    for status in statuses {
        let length = u32::try_from(status.len()).expect("validated WJS1 status length");
        input.extend_from_slice(&length.to_le_bytes());
        input.extend_from_slice(status.as_bytes());
    }
    let mut output = vec![FILL; statuses.len() + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES];
    // SAFETY: the source-bound, import-free Selfhost object has this exact
    // six-argument borrowed-buffer ABI. Three distinct live allocations remain
    // valid throughout the synchronous call, and no pointer is retained. The
    // writable output span excludes the guard. Even a zero-row call points to
    // the live guard allocation with a valid zero-byte writable extent.
    let returned = unsafe {
        trnm_worker_audit_select_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            statuses.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if !unchanged_frame(&input, statuses, count)
        || output[statuses.len()..] != [FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES]
    {
        return Err(SelectionError::InvalidResponse);
    }
    if matches!(returned, 0xffff_ffff | 0xffff_fffe) {
        return if output[..statuses.len()].iter().all(|&byte| byte == FILL) {
            Err(SelectionError::NativeRefusal)
        } else {
            Err(SelectionError::InvalidResponse)
        };
    }
    if returned != count || output[..statuses.len()].iter().any(|&byte| byte > 1) {
        return Err(SelectionError::InvalidResponse);
    }
    Ok(output[..statuses.len()]
        .iter()
        .map(|&byte| byte == 1)
        .collect())
}
