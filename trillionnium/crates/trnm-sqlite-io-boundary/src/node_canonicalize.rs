//! HIA-owned canonical path resolution for Linux x86_64 GNU.
//! Rust owns storage and dispatch only. HIA owns scanning, expansion, errors,
//! suffix checks, capacity decisions and the target glibc link threshold.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu",
    target_pointer_width = "64"
)))]
compile_error!("Node canonicalize HIA requires native Linux x86_64 GNU");

use std::{
    ffi::{OsStr, OsString},
    io,
    os::unix::ffi::{OsStrExt, OsStringExt},
    path::{Path, PathBuf},
};

unsafe extern "C" {
    fn trnm_node_canonicalize_step_hia_v1(
        input: *const u8,
        input_len: usize,
        state: *mut u8,
        state_len: usize,
        action: *mut u8,
        action_len: usize,
    ) -> u32;
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}
fn zeroed(length: usize) -> io::Result<Vec<u8>> {
    let mut result = Vec::new();
    result
        .try_reserve_exact(length)
        .map_err(|_| io::Error::from_raw_os_error(12))?;
    result.resize(length, 0);
    Ok(result)
}
fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(bytes[index * 8..index * 8 + 8].try_into().unwrap())
}
fn bounds(start: u64, count: u64, length: usize) -> io::Result<(usize, usize)> {
    let start =
        usize::try_from(start).map_err(|_| invalid("native offset is not representable"))?;
    let count =
        usize::try_from(count).map_err(|_| invalid("native length is not representable"))?;
    let end = start
        .checked_add(count)
        .filter(|&end| end <= length)
        .ok_or_else(|| invalid("native action exceeds its byte storage"))?;
    Ok((start, end))
}
fn response(frame: &mut [u8], event: u32, result: io::Result<usize>) -> io::Result<()> {
    let (status, value) = match result {
        Ok(count) => (0, count as u64),
        Err(error) => match error.raw_os_error() {
            Some(errno @ 1..=4095) => (errno as u64, 0),
            _ => return Err(error),
        },
    };
    frame[4..8].copy_from_slice(&event.to_le_bytes());
    frame[16..24].copy_from_slice(&status.to_le_bytes());
    frame[24..32].copy_from_slice(&value.to_le_bytes());
    Ok(())
}

/// Resolve with a separately supplied HIA generic cwd backend.
///
/// HIA calls the backend only for its explicit fallback action. The backend
/// must implement glibc's fixed-buffer parent traversal: the count includes
/// NUL, insufficient capacity is ERANGE, and failures retain their errno.
/// This seam joins independent native modules without libc realpath/getcwd
/// or Rust filesystem traversal serving as an implementation fallback.
pub fn canonicalize_with_fallback<F>(path: &Path, mut generic_cwd: F) -> io::Result<PathBuf>
where
    F: FnMut(&mut [u8]) -> io::Result<usize>,
{
    let raw = path.as_os_str().as_bytes();
    let length = 32usize
        .checked_add(raw.len())
        .and_then(|n| n.checked_add(1))
        .ok_or_else(|| io::Error::from_raw_os_error(12))?;
    let mut frame = zeroed(length)?;
    frame[..4].copy_from_slice(b"NCR1");
    frame[8..16].copy_from_slice(&(raw.len() as u64).to_le_bytes());
    frame[32..32 + raw.len()].copy_from_slice(raw);
    let mut state = zeroed(128 + 3 * 1024)?;
    let mut action = [0u8; 64];
    loop {
        action.fill(0xa5);
        // SAFETY: All three spans are disjoint, live and bounded. The step
        // returns before Rust moves or grows any storage.
        let code = unsafe {
            trnm_node_canonicalize_step_hia_v1(
                frame.as_ptr(),
                frame.len(),
                state.as_mut_ptr(),
                state.len(),
                action.as_mut_ptr(),
                action.len(),
            )
        };
        if code != 0 || word(&action, 7) != 0 || word(&action, 6) != word(&state, 1) {
            return Err(invalid("native canonicalize state contract failure"));
        }
        let kind = word(&action, 0);
        let status = word(&action, 1);
        if kind != 5 && status != 0 {
            return Err(invalid("native canonicalize request carries an error"));
        }
        match kind {
            0 => {
                if word(&action, 6) != 7 || word(&action, 4) != 0 || word(&action, 5) != 0 {
                    return Err(invalid("invalid native canonicalize completion"));
                }
                let (start, end) = bounds(word(&action, 2), word(&action, 3), state.len())?;
                if end == state.len()
                    || state[end] != 0
                    || start == end
                    || state[start] != b'/'
                    || state[start..end].contains(&0)
                {
                    return Err(invalid("native canonicalize result has invalid framing"));
                }
                let mut result = Vec::new();
                result
                    .try_reserve_exact(end - start)
                    .map_err(|_| io::Error::from_raw_os_error(12))?;
                result.extend_from_slice(&state[start..end]);
                return Ok(PathBuf::from(OsString::from_vec(result)));
            }
            1 | 6 => {
                let phase = if kind == 1 { 1 } else { 9 };
                if word(&action, 6) != phase || word(&action, 2) != 0 || word(&action, 3) != 0 {
                    return Err(invalid("invalid native cwd action"));
                }
                let (start, end) = bounds(word(&action, 4), word(&action, 5), state.len())?;
                let result = if kind == 1 {
                    super::node_getcwd::getcwd_once(&mut state[start..end])
                } else {
                    generic_cwd(&mut state[start..end])
                };
                response(&mut frame, if kind == 1 { 1 } else { 5 }, result)?;
            }
            2 => {
                if word(&action, 6) != 3 {
                    return Err(invalid("invalid native readlink action phase"));
                }
                let (path_start, path_end) =
                    bounds(word(&action, 2), word(&action, 3), state.len())?;
                let (out_start, out_end) = bounds(word(&action, 4), word(&action, 5), state.len())?;
                if path_end >= out_start || state[path_end] != 0 {
                    return Err(invalid("native readlink spans overlap or lack NUL"));
                }
                let (prefix, output) = state.split_at_mut(out_start);
                let path = Path::new(OsStr::from_bytes(&prefix[path_start..path_end]));
                let result =
                    super::node_readlink::read_link_once(path, &mut output[..out_end - out_start]);
                response(&mut frame, 2, result)?;
            }
            3 => {
                if word(&action, 6) != 4 || word(&action, 4) != 0 || word(&action, 5) != 0 {
                    return Err(invalid("invalid native effective-access action"));
                }
                let (start, end) = bounds(word(&action, 2), word(&action, 3), state.len())?;
                if end == state.len() || state[end] != 0 {
                    return Err(invalid("native access path lacks NUL"));
                }
                let path = Path::new(OsStr::from_bytes(&state[start..end]));
                response(
                    &mut frame,
                    3,
                    super::node_effective_access::check(path).map(|()| 0),
                )?;
            }
            4 => {
                if word(&action, 6) != 6 || word(&action, 4) != 0 {
                    return Err(invalid("invalid native growth action"));
                }
                let new_length = usize::try_from(word(&action, 5))
                    .map_err(|_| invalid("native growth size is not representable"))?;
                let additional = new_length
                    .checked_sub(state.len())
                    .filter(|&n| n > 0)
                    .ok_or_else(|| invalid("native growth does not enlarge storage"))?;
                let result = match state.try_reserve_exact(additional) {
                    Ok(()) => {
                        state.resize(new_length, 0);
                        Ok(0)
                    }
                    Err(_) => Err(io::Error::from_raw_os_error(12)),
                };
                response(&mut frame, 4, result)?;
            }
            5 => {
                if word(&action, 6) != 8 || (2..=5).any(|i| word(&action, i) != 0) {
                    return Err(invalid("invalid native canonicalize error"));
                }
                return Err(match status {
                    1..=4095 => io::Error::from_raw_os_error(status as i32),
                    0x1_0000_0002 => io::Error::new(
                        io::ErrorKind::InvalidInput,
                        "file name contained an unexpected NUL byte",
                    ),
                    _ => invalid("invalid native canonicalize error status"),
                });
            }
            _ => return Err(invalid("unknown native canonicalize action")),
        }
    }
}
