//! Borrowed text cleanup for the explicitly selected ordinary Worker profile.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InvalidTerminalText {
    SizeOverflow,
    Allocation,
    NativeResponse,
}

unsafe extern "C" {
    fn trnm_worker_adapter_terminal_strip_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Strip exactly the original terminal/control sequences without a size policy.
///
/// Input is borrowed as complete UTF-8. Cleanup cannot grow the text; the output
/// allocation includes the byte-length header and a checked untouched suffix.
pub fn strip_terminal_control_sequences(raw: &str) -> Result<String, InvalidTerminalText> {
    let capacity = raw
        .len()
        .checked_add(8 + 17)
        .ok_or(InvalidTerminalText::SizeOverflow)?;
    let mut output = Vec::new();
    output
        .try_reserve_exact(capacity)
        .map_err(|_| InvalidTerminalText::Allocation)?;
    output.resize(capacity, 0xa5);
    let mut scratch = [0x7du8; 19];
    // SAFETY: the source-bound raw entry uses u32 and these exact six pointer/
    // usize arguments. The borrowed input and two mutable allocations are live
    // and disjoint. The entry retains no pointer and has a read-only input.
    let status = unsafe {
        trnm_worker_adapter_terminal_strip_hia_v1(
            raw.as_ptr(),
            raw.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if status != 0 || scratch != [0x7d; 19] {
        return Err(InvalidTerminalText::NativeResponse);
    }
    let mut width_bytes = [0u8; 8];
    width_bytes.copy_from_slice(&output[..8]);
    let width = usize::try_from(u64::from_le_bytes(width_bytes))
        .map_err(|_| InvalidTerminalText::NativeResponse)?;
    if width > raw.len() {
        return Err(InvalidTerminalText::NativeResponse);
    }
    let end = 8 + width;
    if output[end..].iter().any(|byte| *byte != 0xa5) {
        return Err(InvalidTerminalText::NativeResponse);
    }
    output.copy_within(8..end, 0);
    output.truncate(width);
    String::from_utf8(output).map_err(|_| InvalidTerminalText::NativeResponse)
}
