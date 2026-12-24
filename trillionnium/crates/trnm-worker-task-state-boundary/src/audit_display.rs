//! Typed transport for the existing complete Worker audit display projection.
//!
//! Every original optional UTF-8 value reaches HIA unchanged. The native entry
//! owns schema aliases, Unicode boundary whitespace, and label admission.
//! Rust validates the returned representation without reclassifying the input.

const HEADER_BYTES: usize = 6;
const OUTPUT_BYTES: usize = 129;
const GUARD_BYTES: usize = 17;
const INPUT_GUARD: u8 = 0x6b;
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH_FILL: u8 = 0x9c;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum DisplayField {
    SchemaVersion = 0,
    Provider = 1,
    Model = 2,
    Adapter = 3,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProjectionError {
    InvalidInput,
    NativeRefusal,
    InvalidResponse,
}

unsafe extern "C" {
    fn trnm_worker_audit_display_labels_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

/// Project one complete optional source value through the source-bound HIA entry.
///
/// This interface has no whole-value length cap beyond addressable memory.
/// The original journal owner retains its separate file-byte limit. In
/// particular, long Unicode whitespace or filtered schema punctuation must
/// reach HIA because it can precede or follow a valid short canonical value.
pub fn project(
    field: DisplayField,
    value: Option<&str>,
) -> Result<Option<String>, ProjectionError> {
    let payload = value.unwrap_or("").as_bytes();
    let frame_bytes = HEADER_BYTES
        .checked_add(payload.len())
        .ok_or(ProjectionError::InvalidInput)?;
    let allocation = frame_bytes
        .checked_add(GUARD_BYTES)
        .ok_or(ProjectionError::InvalidInput)?;
    let kind = field as u8;
    let present = u8::from(value.is_some());
    let mut input = Vec::with_capacity(allocation);
    input.extend_from_slice(b"WJP1");
    input.extend_from_slice(&[kind, present]);
    input.extend_from_slice(payload);
    input.resize(allocation, INPUT_GUARD);
    let mut output = [OUTPUT_FILL; OUTPUT_BYTES + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; GUARD_BYTES];
    // SAFETY: the exact pinned, import-free Selfhost object has this six-argument
    // borrowed-buffer ABI and retains no pointer. All three allocations are
    // live and disjoint for the call. Input and output guards are outside their
    // admitted spans. The immutable source string is distinct from the copied
    // native input, so the full input can be checked afterwards without a
    // second large copy. The stock Selfhost entry has no fixture-size limit.
    let returned = unsafe {
        trnm_worker_audit_display_labels_hia_v1(
            input.as_ptr(),
            frame_bytes,
            output.as_mut_ptr(),
            OUTPUT_BYTES,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if input[..4] != *b"WJP1"
        || input[4] != kind
        || input[5] != present
        || &input[HEADER_BYTES..frame_bytes] != payload
        || input[frame_bytes..] != [INPUT_GUARD; GUARD_BYTES]
        || output[OUTPUT_BYTES..] != [OUTPUT_FILL; GUARD_BYTES]
        || scratch != [SCRATCH_FILL; GUARD_BYTES]
    {
        return Err(ProjectionError::InvalidResponse);
    }
    if matches!(returned, 0xffff_ffff | 0xffff_fffe) {
        return if output[..OUTPUT_BYTES]
            .iter()
            .all(|&byte| byte == OUTPUT_FILL)
        {
            Err(ProjectionError::NativeRefusal)
        } else {
            Err(ProjectionError::InvalidResponse)
        };
    }
    let written = returned as usize;
    if written == 0
        || written > OUTPUT_BYTES
        || output[written..].iter().any(|&byte| byte != OUTPUT_FILL)
    {
        return Err(ProjectionError::InvalidResponse);
    }
    if written == 1 && output[0] == 0 {
        return Ok(None);
    }
    if written < 2 || output[0] != 1 || value.is_none() {
        return Err(ProjectionError::InvalidResponse);
    }
    let canonical = &output[1..written];
    let maximum = match field {
        DisplayField::SchemaVersion => 6,
        DisplayField::Provider | DisplayField::Adapter => 64,
        DisplayField::Model => 128,
    };
    if canonical.len() > maximum
        || !canonical.iter().all(|byte| (0x20..=0x7e).contains(byte))
        || canonical.first() == Some(&b' ')
        || canonical.last() == Some(&b' ')
        || (field == DisplayField::SchemaVersion
            && canonical != b"llm.v1"
            && canonical != b"llm.v2")
    {
        return Err(ProjectionError::InvalidResponse);
    }
    let text = std::str::from_utf8(canonical).map_err(|_| ProjectionError::InvalidResponse)?;
    Ok(Some(text.to_owned()))
}
