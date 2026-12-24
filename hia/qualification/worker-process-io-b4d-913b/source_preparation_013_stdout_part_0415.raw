//! Explicit borrowed Linux x86-64 fixed Duration/None timeout adapter.
#![deny(unsafe_op_in_unsafe_fn)]
use std::{
    io,
    net::TcpStream,
    os::fd::{AsFd, AsRawFd, BorrowedFd},
    time::Duration,
};

const GUARD: usize = 16;
const MARK: u8 = 0xa7;

unsafe extern "C" {
    fn trnm_socket_timeout_step_hia_v1(
        i: *const u8,
        n: usize,
        o: *mut u8,
        m: usize,
        s: *mut u8,
        k: usize,
    ) -> u64;
    fn trnm_socket_timeout_setsockopt_raw_v1(
        fd: i32,
        syscall: u64,
        level: u64,
        name: u64,
        sec: u64,
        micro: u64,
        len: u64,
    ) -> i64;
}

fn contract() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "SOCKET_TIMEOUT_NATIVE_CONTRACT")
}
fn fields(phase: u64, kind: u64, duration: Option<Duration>, raw: i64) -> [u64; 7] {
    let (present, sec, nanos) = match duration {
        Some(value) => (1, value.as_secs(), u64::from(value.subsec_nanos())),
        None => (0, 0, 0),
    };
    [phase, kind, present, sec, nanos, raw as u64, 0]
}
fn native_step(fields: [u64; 7]) -> io::Result<[u64; 8]> {
    let mut i = [MARK; 56 + 2 * GUARD];
    for (chunk, value) in i[GUARD..GUARD + 56].chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let original = i;
    let mut o = [MARK; 64 + 2 * GUARD];
    let mut s = [MARK; 8 + 2 * GUARD];
    // Exact synchronous borrowed native entry, disjoint guarded live buffers.
    let rc = unsafe {
        trnm_socket_timeout_step_hia_v1(
            i[GUARD..].as_ptr(),
            56,
            o[GUARD..].as_mut_ptr(),
            64,
            s[GUARD..].as_mut_ptr(),
            8,
        )
    };
    if rc != 0
        || i != original
        || s != [MARK; 8 + 2 * GUARD]
        || o[..GUARD] != [MARK; GUARD]
        || o[GUARD + 64..] != [MARK; GUARD]
    {
        return Err(contract());
    }
    let mut values = [0u64; 8];
    for (value, chunk) in values.iter_mut().zip(o[GUARD..GUARD + 64].chunks_exact(8)) {
        *value = u64::from_le_bytes(chunk.try_into().map_err(|_| contract())?);
    }
    Ok(values)
}
fn complete(kind: u64, duration: Option<Duration>, raw: i64) -> io::Result<()> {
    match native_step(fields(1, kind, duration, raw))? {
        [2, 0, 0, 0, 0, 0, 0, 0] => Ok(()),
        [3, n, 0, 0, 0, 0, 0, 0] if (1..=4095).contains(&n) => {
            Err(io::Error::from_raw_os_error(n as i32))
        }
        _ => Err(contract()),
    }
}
#[derive(Debug, PartialEq, Eq)]
enum TimeoutDisposition {
    Complete,
    ZeroDuration,
}
fn perform_raw(fd: i32, kind: u64, duration: Option<Duration>) -> io::Result<TimeoutDisposition> {
    match native_step(fields(0, kind, duration, 0))? {
        [4, 0, 0, 0, 0, 0, 0, 0] if duration == Some(Duration::ZERO) => {
            Ok(TimeoutDisposition::ZeroDuration)
        }
        [1, nr, level, opt, sec, micro, len, 0]
            if kind <= 1
                && nr == 54
                && level == 1
                && opt == 20 + kind
                && sec <= i64::MAX as u64
                && micro < 1_000_000
                && len == 16
                && duration != Some(Duration::ZERO) =>
        {
            // Exactly one Linux setsockopt with live LP64 timeval. No retry,
            // open, close, duplicate, ownership transfer or kernel fallback.
            let raw = unsafe {
                trnm_socket_timeout_setsockopt_raw_v1(fd, nr, level, opt, sec, micro, len)
            };
            complete(kind, duration, raw)?;
            Ok(TimeoutDisposition::Complete)
        }
        _ => Err(contract()),
    }
}
fn borrow(
    fd: BorrowedFd<'_>,
    kind: u64,
    duration: Option<Duration>,
) -> io::Result<TimeoutDisposition> {
    perform_raw(fd.as_raw_fd(), kind, duration)
}
fn apply(socket: &TcpStream, kind: u64, duration: Option<Duration>) -> io::Result<()> {
    match borrow(socket.as_fd(), kind, duration)? {
        TimeoutDisposition::Complete => Ok(()),
        TimeoutDisposition::ZeroDuration => {
            // The native HIA classification already refused the syscall.
            // Stable Rust has no public constructor for std's private
            // static-message ZERO_TIMEOUT io::Error. The exact typed original
            // zero branch only materializes that representation before
            // touching the descriptor. No valid/native kernel call uses it.
            let original = match kind {
                0 => socket.set_read_timeout(Some(Duration::ZERO)),
                1 => socket.set_write_timeout(Some(Duration::ZERO)),
                _ => return Err(contract()),
            };
            match original {
                Err(error)
                    if error.kind() == io::ErrorKind::InvalidInput
                        && error.raw_os_error().is_none() =>
                {
                    Err(error)
                }
                _ => Err(contract()),
            }
        }
    }
}
pub fn set_stream_read_timeout(socket: &TcpStream, duration: Option<Duration>) -> io::Result<()> {
    apply(socket, 0, duration)
}
pub fn set_stream_write_timeout(socket: &TcpStream, duration: Option<Duration>) -> io::Result<()> {
    apply(socket, 1, duration)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs::File,
        io::{Read, Write},
        net::TcpListener,
        time::Instant,
    };
    unsafe extern "C" {
        fn fcntl(fd: i32, cmd: i32, ...) -> i32;
    }
    fn flags(fd: i32, cmd: i32) -> i32 {
        let value = unsafe { fcntl(fd, cmd) };
        assert!(value >= 0);
        value
    }
    #[derive(Debug, PartialEq, Eq)]
    struct ErrorShape {
        kind: io::ErrorKind,
        raw: Option<i32>,
        display: String,
        debug: String,
        has_ref: bool,
        has_inner: bool,
    }
    fn error_shape(result: io::Result<()>) -> Option<ErrorShape> {
        result.err().map(|error| ErrorShape {
            kind: error.kind(),
            raw: error.raw_os_error(),
            display: error.to_string(),
            debug: format!("{error:?}"),
            has_ref: error.get_ref().is_some(),
            has_inner: error.into_inner().is_some(),
        })
    }
    fn pair(addr: &str) -> (TcpStream, TcpStream) {
        let listener = TcpListener::bind(addr).unwrap();
        let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        let (server, _) = listener.accept().unwrap();
        (client, server)
    }
    #[test]
    fn fixed_timeout_actual_ipv4_ipv6_original_parity_options_and_zero_error() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            let (original, _original_peer) = pair(addr);
            let (mut selected, mut peer) = pair(addr);
            let clone = selected.try_clone().unwrap();
            let local = selected.local_addr().unwrap();
            let remote = selected.peer_addr().unwrap();
            let fd_flags = flags(selected.as_raw_fd(), 1);
            let status_flags = flags(selected.as_raw_fd(), 3);
            selected.set_nodelay(true).unwrap();
            for kind in [0, 1] {
                for duration in [
                    None,
                    Some(Duration::ZERO),
                    Some(Duration::from_nanos(1)),
                    Some(Duration::from_nanos(1999)),
                    Some(Duration::from_millis(30)),
                    Some(Duration::from_secs(5)),
                    Some(Duration::MAX),
                    None,
                ] {
                    let (a, b) = if kind == 0 {
                        (
                            original.set_read_timeout(duration),
                            set_stream_read_timeout(&selected, duration),
                        )
                    } else {
                        (
                            original.set_write_timeout(duration),
                            set_stream_write_timeout(&selected, duration),
                        )
                    };
                    let a = error_shape(a);
                    let b = error_shape(b);
                    assert_eq!(a, b);
                    if duration == Some(Duration::ZERO) {
                        let error = a.as_ref().unwrap();
                        assert!(!error.has_ref && !error.has_inner);
                    }
                    assert_eq!(
                        selected.read_timeout().unwrap(),
                        original.read_timeout().unwrap()
                    );
                    assert_eq!(
                        selected.write_timeout().unwrap(),
                        original.write_timeout().unwrap()
                    );
                    assert_eq!(
                        selected.read_timeout().unwrap(),
                        clone.read_timeout().unwrap()
                    );
                    assert_eq!(
                        selected.write_timeout().unwrap(),
                        clone.write_timeout().unwrap()
                    );
                    assert_eq!(selected.local_addr().unwrap(), local);
                    assert_eq!(selected.peer_addr().unwrap(), remote);
                    assert_eq!(flags(selected.as_raw_fd(), 1), fd_flags);
                    assert_eq!(flags(selected.as_raw_fd(), 3), status_flags);
                    assert!(selected.nodelay().unwrap());
                }
            }
            drop(clone);
            peer.write_all(b"T").unwrap();
            let mut data = [0];
            selected.read_exact(&mut data).unwrap();
            assert_eq!(&data, b"T");
            selected.write_all(b"R").unwrap();
            peer.read_exact(&mut data).unwrap();
            assert_eq!(&data, b"R");
        }
    }
    #[test]
    fn actual_native_zero_precedes_fd_error_and_kernel_errno_no_retry() {
        let regular = File::open("/dev/null").unwrap();
        for (fd, expected) in [(-1, 9), (regular.as_raw_fd(), 88)] {
            for kind in [0, 1] {
                assert_eq!(
                    perform_raw(fd, kind, Some(Duration::ZERO)).unwrap(),
                    TimeoutDisposition::ZeroDuration
                );
                for duration in [None, Some(Duration::from_nanos(1)), Some(Duration::MAX)] {
                    assert_eq!(
                        perform_raw(fd, kind, duration).unwrap_err().raw_os_error(),
                        Some(expected)
                    );
                }
            }
        }
        for kind in [0, 1] {
            for errno in [4, 9, 11, 88, 92, 4095] {
                assert_eq!(
                    complete(kind, None, -i64::from(errno))
                        .unwrap_err()
                        .raw_os_error(),
                    Some(errno)
                );
            }
        }
    }
    #[test]
    fn exact_native_duration_request_and_terminal_geometry() {
        for kind in [0, 1] {
            assert_eq!(
                native_step(fields(0, kind, None, 0)).unwrap(),
                [1, 54, 1, 20 + kind, 0, 0, 16, 0]
            );
            assert_eq!(
                native_step(fields(0, kind, Some(Duration::ZERO), 0)).unwrap(),
                [4, 0, 0, 0, 0, 0, 0, 0]
            );
            assert_eq!(
                native_step(fields(0, kind, Some(Duration::from_nanos(1)), 0)).unwrap(),
                [1, 54, 1, 20 + kind, 0, 1, 16, 0]
            );
            assert_eq!(
                native_step(fields(0, kind, Some(Duration::from_nanos(1999)), 0)).unwrap(),
                [1, 54, 1, 20 + kind, 0, 1, 16, 0]
            );
            assert_eq!(
                native_step(fields(0, kind, Some(Duration::MAX), 0)).unwrap(),
                [1, 54, 1, 20 + kind, i64::MAX as u64, 999999, 16, 0]
            );
            assert!(complete(kind, None, 0).is_ok());
            assert_eq!(
                complete(kind, None, -4096).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
            assert_eq!(
                complete(kind, Some(Duration::ZERO), 0).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
    #[test]
    fn real_read_expiry_reset_keeps_native_borrowed_socket_usable() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            let (mut socket, mut peer) = pair(addr);
            set_stream_read_timeout(&socket, Some(Duration::from_millis(30))).unwrap();
            let start = Instant::now();
            let mut data = [0];
            let error = socket.read(&mut data).unwrap_err();
            assert_eq!(error.kind(), io::ErrorKind::WouldBlock);
            assert_eq!(error.raw_os_error(), Some(11));
            assert!(start.elapsed() <= Duration::from_secs(5));
            set_stream_read_timeout(&socket, None).unwrap();
            peer.write_all(b"B").unwrap();
            socket.read_exact(&mut data).unwrap();
            assert_eq!(&data, b"B");
        }
    }
}
