//! Explicitly selected native Linux borrowed TCP frame transport; no production activation.
#![deny(unsafe_op_in_unsafe_fn)]
use std::io;
use std::net::TcpStream;
use std::os::fd::AsRawFd;
use std::time::{Duration, Instant};
#[derive(Debug)]
pub enum FrameError {
    Deadline,
    Eof,
    Limit,
    Io(io::Error),
    Contract,
}
type Result<T> = std::result::Result<T, FrameError>;
unsafe extern "C" {
    fn trnm_tcp_frame_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
    fn trnm_tcp_frame_timeout_raw_v1(fd: i32, opt: i32, sec: u64, micro: u64) -> i64;
    fn trnm_tcp_frame_recv_raw_v1(fd: i32, p: *mut u8, n: usize) -> i64;
    fn trnm_tcp_frame_send_raw_v1(fd: i32, p: *const u8, n: usize) -> i64;
}
const GUARD: usize = 16;
const SENTINEL: u8 = 0xA7;
fn raw_step(fields: [u64; 8]) -> Result<[u64; 4]> {
    let mut i = [SENTINEL; 64 + 2 * GUARD];
    let mut o = [SENTINEL; 32 + 2 * GUARD];
    let mut s = [SENTINEL; 8 + 2 * GUARD];
    for (chunk, value) in i[GUARD..GUARD + 64].chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let original = i;
    // Synchronous native entry is source-bound. All three private disjoint
    // arrays remain live, exact payload lengths and canary guards are checked.
    let rc = unsafe {
        trnm_tcp_frame_step_hia_v1(
            i[GUARD..].as_ptr(),
            64,
            o[GUARD..].as_mut_ptr(),
            32,
            s[GUARD..].as_mut_ptr(),
            8,
        )
    };
    if rc != 0
        || i != original
        || s != [SENTINEL; 8 + 2 * GUARD]
        || o[..GUARD] != [SENTINEL; GUARD]
        || o[GUARD + 32..] != [SENTINEL; GUARD]
    {
        return Err(FrameError::Contract);
    }
    let mut values = [0u64; 4];
    for (output, chunk) in values.iter_mut().zip(o[GUARD..GUARD + 32].chunks_exact(8)) {
        *output = u64::from_le_bytes(chunk.try_into().map_err(|_| FrameError::Contract)?);
    }
    Ok(values)
}
fn step(
    op: u64,
    amount: usize,
    raw: i64,
    sec: u64,
    nanos: u32,
    final_check: bool,
    mode: u64,
) -> Result<[u64; 4]> {
    let o = raw_step([
        op,
        amount as u64,
        raw as u64,
        sec,
        nanos as u64,
        final_check as u64,
        mode,
        0,
    ])?;
    if o[3] != 0 {
        return Err(FrameError::Contract);
    }
    Ok(o)
}
fn limit(n: usize) -> Result<()> {
    match step(0, n, 0, 0, 0, false, 0)? {
        [10, 0, 0, 0] => Ok(()),
        [9, 0, 0, 0] => Err(FrameError::Limit),
        _ => Err(FrameError::Contract),
    }
}
enum Borrowed<'a> {
    Read(&'a mut [u8]),
    Write(&'a [u8]),
}
fn transfer(
    stream: &TcpStream,
    mut bytes: Borrowed<'_>,
    deadline: Instant,
    final_check: bool,
) -> Result<()> {
    let fd = stream.as_raw_fd();
    let mode = match &bytes {
        Borrowed::Read(_) => 0,
        Borrowed::Write(_) => 1,
    };
    let mut pos = 0;
    let size = match &bytes {
        Borrowed::Read(b) => b.len(),
        Borrowed::Write(b) => b.len(),
    };
    let mut action = step(1, size, 0, 0, 0, final_check, mode)?;
    loop {
        let rem = size - pos;
        action = match action {
            [1, 0, 0, 0] => {
                let t = deadline
                    .checked_duration_since(Instant::now())
                    .unwrap_or(Duration::ZERO);
                step(2, rem, 0, t.as_secs(), t.subsec_nanos(), final_check, mode)?
            }
            [2, sec, micro, 0] if mode == 0 => {
                let raw = unsafe { trnm_tcp_frame_timeout_raw_v1(fd, 20, sec, micro) };
                step(3, rem, raw, 0, 0, final_check, mode)?
            }
            [12, sec, micro, 0] if mode == 1 => {
                let raw = unsafe { trnm_tcp_frame_timeout_raw_v1(fd, 21, sec, micro) };
                step(3, rem, raw, 0, 0, final_check, mode)?
            }
            [3, 0, 0, 0] | [13, 0, 0, 0] if rem > 0 => {
                let raw = match (&mut bytes, action[0]) {
                    (Borrowed::Read(b), 3) => unsafe {
                        trnm_tcp_frame_recv_raw_v1(fd, b[pos..].as_mut_ptr(), rem)
                    },
                    (Borrowed::Write(b), 13) => unsafe {
                        trnm_tcp_frame_send_raw_v1(fd, b[pos..].as_ptr(), rem)
                    },
                    _ => return Err(FrameError::Contract),
                };
                step(4, rem, raw, 0, 0, final_check, mode)?
            }
            [4, n, 0, 0] if n > 0 && n <= rem as u64 => {
                pos += n as usize;
                step(1, size - pos, 0, 0, 0, final_check, mode)?
            }
            [11, 0, 0, 0] => step(
                5,
                rem,
                (Instant::now() < deadline) as i64,
                0,
                0,
                final_check,
                mode,
            )?,
            [5, 0, 0, 0] if rem == 0 => return Ok(()),
            [6, 0, 0, 0] => return Err(FrameError::Eof),
            [7, 0, 0, 0] => return Err(FrameError::Deadline),
            [8, n, 0, 0] if n > 0 && n <= 4095 => {
                return Err(FrameError::Io(io::Error::from_raw_os_error(n as i32)));
            }
            _ => return Err(FrameError::Contract),
        }
    }
}
pub fn read_frame_deadline(stream: &mut TcpStream, deadline: Instant) -> Result<Vec<u8>> {
    let mut prefix = [0; 4];
    transfer(stream, Borrowed::Read(&mut prefix), deadline, true)?;
    let length = u32::from_be_bytes(prefix) as usize;
    limit(length)?;
    let mut data = vec![0; length];
    transfer(stream, Borrowed::Read(&mut data), deadline, true)?;
    Ok(data)
}
pub fn write_frame_deadline(stream: &mut TcpStream, data: &[u8], deadline: Instant) -> Result<()> {
    limit(data.len())?;
    let prefix = (data.len() as u32).to_be_bytes();
    transfer(stream, Borrowed::Write(&prefix), deadline, false)?;
    transfer(stream, Borrowed::Write(data), deadline, true)
}
pub fn read_exact_deadline(
    stream: &mut TcpStream,
    bytes: &mut [u8],
    deadline: Instant,
) -> Result<()> {
    transfer(stream, Borrowed::Read(bytes), deadline, true)
}

/// Absolute-deadline raw write for caller-owned public wire data.
/// Deliberately no ordinary frame limit or prefix is applied.
pub fn write_exact_deadline(stream: &mut TcpStream, bytes: &[u8], deadline: Instant) -> Result<()> {
    transfer(stream, Borrowed::Write(bytes), deadline, true)
}
