//! Borrowed Linux TCP frame transport driven by the pinned HIA state machine.
//! Socket ownership and the absolute Rust Instant remain with the caller.
use std::io;
use std::net::TcpStream;
use std::os::fd::AsRawFd;
use std::time::{Duration, Instant};

pub const MAX_FRAME: usize = 2 * 1024 * 1024;

#[derive(Debug)]
pub enum FrameError {
    Deadline,
    Eof,
    Limit,
    Io(io::Error),
}
pub type Result<T> = std::result::Result<T, FrameError>;

unsafe extern "C" {
    fn trnm_tcp_frame_io_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
    fn trnm_tcp_frame_timeout_once_v1(fd: i32, option: i32, seconds: u64, micros: u64) -> i64;
    fn trnm_tcp_frame_recv_once_v1(fd: i32, data: *mut u8, length: usize) -> i64;
    fn trnm_tcp_frame_send_once_v1(fd: i32, data: *const u8, length: usize) -> i64;
}
fn contract() -> FrameError {
    FrameError::Io(io::Error::new(
        io::ErrorKind::InvalidData,
        "native TCP frame contract violation",
    ))
}
fn step(
    operation: u64,
    amount: usize,
    raw: i64,
    seconds: u64,
    nanos: u32,
    final_check: bool,
    mode: u64,
) -> Result<[u64; 4]> {
    let fields = [
        operation,
        amount as u64,
        raw as u64,
        seconds,
        nanos as u64,
        final_check as u64,
        mode,
        0,
    ];
    let mut input = [0xD3u8; 96];
    for (chunk, value) in input[16..80].chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let input_before = input;
    let mut output = [0xA5u8; 64];
    let mut scratch = [0xC7u8; 40];
    // The exact qualified HIA entry receives disjoint private spans. It reads
    // 64 input bytes, writes 32 output bytes, and does not use scratch.
    let code = unsafe {
        trnm_tcp_frame_io_step_hia_v1(
            input[16..80].as_ptr(),
            64,
            output[16..48].as_mut_ptr(),
            32,
            scratch[16..24].as_mut_ptr(),
            8,
        )
    };
    if code != 0
        || input != input_before
        || scratch != [0xC7; 40]
        || output[..16] != [0xA5; 16]
        || output[48..] != [0xA5; 16]
    {
        return Err(contract());
    }
    let mut values = [0u64; 4];
    for (value, chunk) in values.iter_mut().zip(output[16..48].chunks_exact(8)) {
        *value = u64::from_le_bytes(chunk.try_into().expect("fixed HIA output field"));
    }
    if values[3] != 0 {
        return Err(contract());
    }
    Ok(values)
}
fn limit(length: usize) -> Result<()> {
    match step(0, length, 0, 0, 0, false, 0)? {
        [10, 0, 0, 0] => Ok(()),
        [9, 0, 0, 0] => Err(FrameError::Limit),
        _ => Err(contract()),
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
    let size = match &bytes {
        Borrowed::Read(b) => b.len(),
        Borrowed::Write(b) => b.len(),
    };
    let mut position = 0;
    let mut action = step(1, size, 0, 0, 0, final_check, mode)?;
    loop {
        let remaining = size - position;
        action = match action {
            [1, 0, 0, 0] => {
                let duration = deadline
                    .checked_duration_since(Instant::now())
                    .unwrap_or(Duration::ZERO);
                step(
                    2,
                    remaining,
                    0,
                    duration.as_secs(),
                    duration.subsec_nanos(),
                    final_check,
                    mode,
                )?
            }
            [2, seconds, micros, 0] if mode == 0 => {
                // One raw setsockopt on the borrowed socket. The HIA decision
                // supplies the exact timeval saturation and microsecond rule.
                let raw = unsafe { trnm_tcp_frame_timeout_once_v1(fd, 20, seconds, micros) };
                step(3, remaining, raw, 0, 0, final_check, mode)?
            }
            [12, seconds, micros, 0] if mode == 1 => {
                let raw = unsafe { trnm_tcp_frame_timeout_once_v1(fd, 21, seconds, micros) };
                step(3, remaining, raw, 0, 0, final_check, mode)?
            }
            [3, 0, 0, 0] | [13, 0, 0, 0] if remaining > 0 => {
                // The safe slice owns its complete extent for this one call.
                // Transport neither retains its pointer nor owns/closes the fd.
                let raw = match (&mut bytes, action[0]) {
                    (Borrowed::Read(data), 3) => unsafe {
                        trnm_tcp_frame_recv_once_v1(fd, data[position..].as_mut_ptr(), remaining)
                    },
                    (Borrowed::Write(data), 13) => unsafe {
                        trnm_tcp_frame_send_once_v1(fd, data[position..].as_ptr(), remaining)
                    },
                    _ => return Err(contract()),
                };
                step(4, remaining, raw, 0, 0, final_check, mode)?
            }
            [4, count, 0, 0] if count > 0 && count <= remaining as u64 => {
                position += count as usize;
                step(1, size - position, 0, 0, 0, final_check, mode)?
            }
            [11, 0, 0, 0] => step(
                5,
                remaining,
                (Instant::now() < deadline) as i64,
                0,
                0,
                final_check,
                mode,
            )?,
            [5, 0, 0, 0] if remaining == 0 => return Ok(()),
            [6, 0, 0, 0] => return Err(FrameError::Eof),
            [7, 0, 0, 0] => return Err(FrameError::Deadline),
            [8, errno, 0, 0] if errno > 0 && errno <= 4095 => {
                return Err(FrameError::Io(io::Error::from_raw_os_error(errno as i32)));
            }
            _ => return Err(contract()),
        };
    }
}
pub fn read_exact_deadline(stream: &TcpStream, bytes: &mut [u8], deadline: Instant) -> Result<()> {
    transfer(stream, Borrowed::Read(bytes), deadline, true)
}
pub fn read_frame_deadline(stream: &TcpStream, deadline: Instant) -> Result<Vec<u8>> {
    let mut prefix = [0; 4];
    read_exact_deadline(stream, &mut prefix, deadline)?;
    let length = u32::from_be_bytes(prefix) as usize;
    limit(length)?;
    let mut bytes = vec![0; length];
    read_exact_deadline(stream, &mut bytes, deadline)?;
    Ok(bytes)
}
pub fn write_frame_deadline(stream: &TcpStream, bytes: &[u8], deadline: Instant) -> Result<()> {
    limit(bytes.len())?;
    let prefix = (bytes.len() as u32).to_be_bytes();
    transfer(stream, Borrowed::Write(&prefix), deadline, false)?;
    transfer(stream, Borrowed::Write(bytes), deadline, true)
}
