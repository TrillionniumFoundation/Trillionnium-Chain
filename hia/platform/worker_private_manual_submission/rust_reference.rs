
// Observation-only typed argument transport. The complete append_submission,
// raw manual and automatic operations, clock, templates and shared mutex above
// are copied unchanged from their pinned active Rust sources.
fn typed_manual_arguments(raw: &[u8]) -> Option<(u64, &str, &str, &str, &str)> {
    if raw.len() < 48 || &raw[..8] != b"WPMREQ01" {
        return None;
    }
    let word = |at: usize| u64::from_le_bytes(raw[at..at + 8].try_into().unwrap());
    let mut ends = [48usize; 5];
    for index in 0..4 {
        let length = usize::try_from(word(16 + index * 8)).ok()?;
        ends[index + 1] = ends[index].checked_add(length)?;
        if ends[index + 1] > raw.len() {
            return None;
        }
    }
    if ends[4] != raw.len() {
        return None;
    }
    Some((word(8), std::str::from_utf8(&raw[ends[0]..ends[1]]).ok()?,
          std::str::from_utf8(&raw[ends[1]..ends[2]]).ok()?,
          std::str::from_utf8(&raw[ends[2]..ends[3]]).ok()?,
          std::str::from_utf8(&raw[ends[3]..ends[4]]).ok()?))
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_private_manual_submission_call_v1(
    path: *const u8, path_bytes: usize, request: *const u8, request_bytes: usize,
    message: *mut u8, message_capacity: usize,
) -> u64 {
    let path = Path::new(OsStr::from_bytes(std::slice::from_raw_parts(path, path_bytes)));
    let arguments = typed_manual_arguments(std::slice::from_raw_parts(request, request_bytes));
    let (status, text) = match arguments {
        None => ((4u64 << 32) | 2, "invalid typed manual argument frame".to_owned()),
        Some((task, worker, commitment, result, salt)) =>
            match append_submission(path, task, worker, commitment, result, salt) {
                Ok(()) => (0, String::new()),
                Err(error) => (classify(&error), error.to_string()),
            },
    };
    assert!(message_capacity >= 8 + text.len(), "complete typed observation output is too small");
    let output = std::slice::from_raw_parts_mut(message, message_capacity);
    output[..8].copy_from_slice(&(text.len() as u64).to_le_bytes());
    output[8..8 + text.len()].copy_from_slice(text.as_bytes());
    status
}
