//! Typed diagnostic text for the explicitly selected Worker Selfhost profile.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InvalidTruncation {
    SizeOverflow,
    Allocation,
    NativeResponse,
}

unsafe extern "C" {
    fn trnm_worker_adapter_error_truncate_hia_v2(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Render the complete typed input with no policy byte ceiling or Rust fallback.
///
/// The frame owns one copy of the input. The result capacity follows the scalar
/// limit's UTF-8 upper bound and the largest possible decimal suffix. Allocation
/// and native-contract failures are explicit; they are not truncated messages.
pub fn truncate_for_error(raw: &str, max_chars: usize) -> Result<String, InvalidTruncation> {
    let frame_size = 16usize
        .checked_add(raw.len())
        .ok_or(InvalidTruncation::SizeOverflow)?;
    let mut request = Vec::new();
    request
        .try_reserve_exact(frame_size)
        .map_err(|_| InvalidTruncation::Allocation)?;
    let limit = (max_chars as u64).to_le_bytes();
    request.extend_from_slice(b"WET00002");
    request.extend_from_slice(&limit);
    request.extend_from_slice(raw.as_bytes());

    let maximum_rendered = raw
        .len()
        .min(max_chars.saturating_mul(4))
        .checked_add(48)
        .ok_or(InvalidTruncation::SizeOverflow)?;
    let capacity = maximum_rendered
        .checked_add(8 + 17)
        .ok_or(InvalidTruncation::SizeOverflow)?;
    let mut output = Vec::new();
    output
        .try_reserve_exact(capacity)
        .map_err(|_| InvalidTruncation::Allocation)?;
    output.resize(capacity, 0xa5);
    let mut scratch = [0x7du8; 19];
    // SAFETY: source-bound raw HIA returns u32 and borrows exactly these six
    // pointer/extent arguments. The frame and two mutable allocations have
    // disjoint live extents; the synchronous entry retains no pointer.
    let status = unsafe {
        trnm_worker_adapter_error_truncate_hia_v2(
            request.as_ptr(),
            request.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0
        || &request[..8] != b"WET00002"
        || request[8..16] != limit
        || &request[16..] != raw.as_bytes()
        || scratch != [0x7d; 19]
    {
        return Err(InvalidTruncation::NativeResponse);
    }
    let mut width = [0u8; 8];
    width.copy_from_slice(&output[..8]);
    let written = usize::try_from(u64::from_le_bytes(width))
        .map_err(|_| InvalidTruncation::NativeResponse)?;
    if written > maximum_rendered {
        return Err(InvalidTruncation::NativeResponse);
    }
    let end = 8 + written;
    if output[end..].iter().any(|byte| *byte != 0xa5) {
        return Err(InvalidTruncation::NativeResponse);
    }
    output.copy_within(8..end, 0);
    output.truncate(written);
    String::from_utf8(output).map_err(|_| InvalidTruncation::NativeResponse)
}
