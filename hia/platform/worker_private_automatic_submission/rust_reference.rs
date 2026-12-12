// Observation transport only. Both complete original operations, LOCAL_OWNER,
// DTO, commitment, clock and workflow templates above are inserted unchanged.
fn automatic_status(error: &anyhow::Error) -> u64 {
    if let Some(error) = error.downcast_ref::<std::io::Error>() {
        let detail = match error.raw_os_error() {
            Some(value) => value as u32 as u64,
            None => match error.kind() {
                std::io::ErrorKind::WriteZero => 65536,
                std::io::ErrorKind::UnexpectedEof => 65537,
                std::io::ErrorKind::InvalidInput
                    if error.to_string() == "file name contained an unexpected NUL byte" => 65538,
                _ => panic!("unclassified complete original IO: {error:?}"),
            },
        };
        return (1u64 << 32) | detail;
    }
    if let Some(error) = error.downcast_ref::<rustix::io::Errno>() {
        return (2u64 << 32) | error.raw_os_error() as u32 as u64;
    }
    if error.downcast_ref::<std::str::Utf8Error>().is_some() {
        return (3u64 << 32) | 7;
    }
    let detail = match error.to_string().as_str() {
        "invalid worker identity" => 1,
        "invalid result digest" => 2,
        "invalid proposed salt" => 3,
        "private automatic submission journal required" => 4,
        "submission log capacity" => 5,
        "incomplete submission log; refuse replay" => 6,
        "empty submission log row" => 8,
        "invalid submission log row" => 9,
        "conflicting task submission identity" => 10,
        "tampered retained commitment" => 11,
        "conflicting duplicate submission records" => 12,
        "retained submission journal replaced during replay" => 13,
        "submission journal replaced during commit" => 14,
        "submission owner lock poisoned" => 15,
        _ => panic!("unclassified complete original automatic error: {error:?}"),
    };
    (3u64 << 32) | detail
}

fn automatic_arguments(raw: &[u8]) -> Option<(u64, &str, &str, &str)> {
    if raw.len() < 48 || &raw[..8] != b"WARPQ001" {
        return None;
    }
    let word = |at: usize| u64::from_le_bytes(raw[at..at + 8].try_into().unwrap());
    if word(40) != 0 {
        return None;
    }
    let worker = usize::try_from(word(16)).ok()?;
    let result = usize::try_from(word(24)).ok()?;
    let salt = usize::try_from(word(32)).ok()?;
    let result_at = 48usize.checked_add(worker)?;
    let salt_at = result_at.checked_add(result)?;
    let end = salt_at.checked_add(salt)?;
    if end != raw.len() {
        return None;
    }
    Some((word(8), std::str::from_utf8(&raw[48..result_at]).ok()?,
          std::str::from_utf8(&raw[result_at..salt_at]).ok()?,
          std::str::from_utf8(&raw[salt_at..end]).ok()?))
}

#[no_mangle]
pub unsafe extern "C" fn trnm_original_private_automatic_call_v1(
    path: *const u8, path_bytes: usize, request: *const u8, request_bytes: usize,
    response: *mut u8, response_bytes: usize,
) -> u64 {
    let path = Path::new(OsStr::from_bytes(std::slice::from_raw_parts(path, path_bytes)));
    let arguments = automatic_arguments(std::slice::from_raw_parts(request, request_bytes));
    let mut salt = [0u8; 64];
    let (mut valid_up_to, mut error_len) = (0u64, 0u64);
    let (status, message) = match arguments {
        None => ((4u64 << 32) | 2, "invalid automatic argument frame".to_owned()),
        Some((task, worker, result, proposed)) => match journal_automatic_submission(path, task, worker, result, proposed) {
            Ok(value) => {
                assert_eq!(value.len(), 64);
                salt.copy_from_slice(value.as_bytes());
                (0, String::new())
            }
            Err(error) => {
                if let Some(utf8) = error.downcast_ref::<std::str::Utf8Error>() {
                    valid_up_to = utf8.valid_up_to() as u64;
                    error_len = utf8.error_len().unwrap_or(0) as u64;
                }
                (automatic_status(&error), error.to_string())
            }
        },
    };
    assert!(response_bytes >= 88 + message.len(), "complete observation response is too small");
    let output = std::slice::from_raw_parts_mut(response, response_bytes);
    output[..8].copy_from_slice(&(message.len() as u64).to_le_bytes());
    output[8..16].copy_from_slice(&valid_up_to.to_le_bytes());
    output[16..24].copy_from_slice(&error_len.to_le_bytes());
    output[24..88].copy_from_slice(&salt);
    output[88..88 + message.len()].copy_from_slice(message.as_bytes());
    status
}
