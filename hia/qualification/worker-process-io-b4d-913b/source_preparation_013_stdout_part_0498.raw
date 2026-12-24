//! Standalone fixed Duration/None timeout HIA against actual Rust std and Linux sockets.
#![deny(unsafe_op_in_unsafe_fn)]
use std::{
    fs::File,
    io::{self, Read, Write},
    net::{TcpListener, TcpStream},
    os::fd::{AsFd, AsRawFd, BorrowedFd},
    time::{Duration, Instant},
};
unsafe extern "C" {
    fn f0(i: *const u8, n: usize, o: *mut u8, m: usize, s: *mut u8, k: usize) -> u64;
    fn st_setsockopt_raw(
        fd: i32,
        syscall: u64,
        level: u64,
        name: u64,
        sec: u64,
        micro: u64,
        len: u64,
    ) -> i64;
    fn setsockopt(fd: i32, level: i32, name: i32, value: *const Timeval, len: u32) -> i32;
    fn fcntl(fd: i32, cmd: i32, ...) -> i32;
}
const MARK: u8 = 0xa7;
const INVALID: u64 = 4294967295;
const SHORT: u64 = 4294967294;
#[repr(C)]
#[derive(Clone, Copy)]
struct Timeval {
    sec: i64,
    micro: i64,
}
fn contract() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "NATIVE_SOCKET_TIMEOUT_CONTRACT")
}
fn zero_timeout() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidInput,
        "cannot set a 0 duration timeout",
    )
}
fn fields(phase: u64, kind: u64, dur: Option<Duration>, raw: i64) -> [u64; 7] {
    let (present, sec, nanos) = match dur {
        Some(d) => (1, d.as_secs(), u64::from(d.subsec_nanos())),
        None => (0, 0, 0),
    };
    [phase, kind, present, sec, nanos, raw as u64, 0]
}
fn raw_step(input: [u64; 7], in_len: usize, out_len: usize) -> (u64, [u8; 112]) {
    let mut i = [MARK; 88];
    for (c, v) in i[16..72].chunks_exact_mut(8).zip(input) {
        c.copy_from_slice(&v.to_le_bytes());
    }
    let original = i;
    let mut o = [MARK; 112];
    let mut scratch = [MARK; 40];
    assert!(in_len <= 56 && out_len <= 80);
    let rc = unsafe {
        f0(
            i.as_ptr().add(16),
            in_len,
            o.as_mut_ptr().add(16),
            out_len,
            scratch.as_mut_ptr().add(16),
            8,
        )
    };
    assert_eq!(i, original);
    assert_eq!(scratch, [MARK; 40]);
    assert_eq!(&o[..16], &[MARK; 16]);
    assert_eq!(&o[80..], &[MARK; 32]);
    if rc != 0 {
        assert_eq!(o, [MARK; 112]);
    }
    (rc, o)
}
fn step(input: [u64; 7]) -> io::Result<[u64; 8]> {
    let (rc, o) = raw_step(input, 56, 64);
    if rc != 0 {
        return Err(contract());
    }
    let mut v = [0u64; 8];
    for (x, c) in v.iter_mut().zip(o[16..80].chunks_exact(8)) {
        *x = u64::from_le_bytes(c.try_into().unwrap());
    }
    Ok(v)
}
fn complete(kind: u64, dur: Option<Duration>, raw: i64) -> io::Result<()> {
    match step(fields(1, kind, dur, raw))? {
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
fn selected_raw(fd: i32, kind: u64, dur: Option<Duration>) -> io::Result<TimeoutDisposition> {
    match step(fields(0, kind, dur, 0))? {
        [4, 0, 0, 0, 0, 0, 0, 0] if dur == Some(Duration::ZERO) => {
            Ok(TimeoutDisposition::ZeroDuration)
        }
        [1, nr, level, opt, sec, micro, len, 0]
            if nr == 54
                && level == 1
                && opt == 20 + kind
                && sec <= i64::MAX as u64
                && micro < 1_000_000
                && len == 16
                && dur != Some(Duration::ZERO) =>
        {
            let raw = unsafe { st_setsockopt_raw(fd, nr, level, opt, sec, micro, len) };
            complete(kind, dur, raw)?;
            Ok(TimeoutDisposition::Complete)
        }
        _ => Err(contract()),
    }
}
fn selected_borrowed(
    fd: BorrowedFd<'_>,
    kind: u64,
    dur: Option<Duration>,
) -> io::Result<TimeoutDisposition> {
    selected_raw(fd.as_raw_fd(), kind, dur)
}
fn set_native(s: &TcpStream, kind: u64, dur: Option<Duration>) -> io::Result<()> {
    match selected_borrowed(s.as_fd(), kind, dur)? {
        TimeoutDisposition::Complete => Ok(()),
        TimeoutDisposition::ZeroDuration => {
            // HIA owns the no-syscall decision. Stable Rust cannot construct
            // the original private static-message io::Error representation.
            // This exact typed std zero branch only materializes that error;
            // it returns before touching the fd, and is not a kernel fallback.
            match set_original(s, kind, Some(Duration::ZERO)) {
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
fn set_original(s: &TcpStream, kind: u64, dur: Option<Duration>) -> io::Result<()> {
    if kind == 0 {
        s.set_read_timeout(dur)
    } else {
        s.set_write_timeout(dur)
    }
}
fn get(s: &TcpStream, kind: u64) -> io::Result<Option<Duration>> {
    if kind == 0 {
        s.read_timeout()
    } else {
        s.write_timeout()
    }
}
fn original_timeval(dur: Option<Duration>) -> io::Result<Timeval> {
    match dur {
        Some(d) => {
            if d.as_secs() == 0 && d.subsec_nanos() == 0 {
                return Err(zero_timeout());
            }
            let sec = d.as_secs().min(i64::MAX as u64) as i64;
            let mut micro = i64::from(d.subsec_micros());
            if sec == 0 && micro == 0 {
                micro = 1;
            }
            Ok(Timeval { sec, micro })
        }
        None => Ok(Timeval { sec: 0, micro: 0 }),
    }
}
fn original_raw(fd: i32, kind: u64, dur: Option<Duration>) -> io::Result<()> {
    let value = original_timeval(dur)?;
    if unsafe { setsockopt(fd, 1, (20 + kind) as i32, &value, 16) } == -1 {
        Err(io::Error::last_os_error())
    } else {
        Ok(())
    }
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
    result.err().map(|e| ErrorShape {
        kind: e.kind(),
        raw: e.raw_os_error(),
        display: e.to_string(),
        debug: format!("{e:?}"),
        has_ref: e.get_ref().is_some(),
        has_inner: e.into_inner().is_some(),
    })
}
fn pairs(addr: &str) -> (TcpStream, TcpStream) {
    let l = TcpListener::bind(addr).unwrap();
    let a = TcpStream::connect(l.local_addr().unwrap()).unwrap();
    let (b, _) = l.accept().unwrap();
    (a, b)
}
fn flags(fd: i32, kind: i32) -> i32 {
    let n = unsafe { fcntl(fd, kind) };
    assert!(n >= 0);
    n
}

#[test]
fn exact_duration_conversion_none_zero_truncation_minimum_and_time_t_saturation() {
    let durations = [
        None,
        Some(Duration::ZERO),
        Some(Duration::from_nanos(1)),
        Some(Duration::from_nanos(999)),
        Some(Duration::from_nanos(1000)),
        Some(Duration::from_nanos(1999)),
        Some(Duration::from_nanos(999_999_999)),
        Some(Duration::new(1, 1)),
        Some(Duration::new(i64::MAX as u64, 999_999_999)),
        Some(Duration::new(i64::MAX as u64 + 1, 123_456_789)),
        Some(Duration::MAX),
    ];
    for kind in [0, 1] {
        for dur in durations {
            let actual = step(fields(0, kind, dur, 0)).unwrap();
            match original_timeval(dur) {
                Ok(v) => assert_eq!(
                    actual,
                    [1, 54, 1, 20 + kind, v.sec as u64, v.micro as u64, 16, 0]
                ),
                Err(e) => {
                    assert_eq!(dur, Some(Duration::ZERO));
                    assert_eq!(e.kind(), io::ErrorKind::InvalidInput);
                    assert_eq!(actual, [4, 0, 0, 0, 0, 0, 0, 0]);
                }
            }
        }
    }
}
#[test]
fn real_ipv4_ipv6_original_kernel_getter_and_borrowed_descriptor_parity() {
    let cases = [
        None,
        Some(Duration::ZERO),
        Some(Duration::from_nanos(1)),
        Some(Duration::from_nanos(999)),
        Some(Duration::from_nanos(1000)),
        Some(Duration::from_nanos(1999)),
        Some(Duration::from_millis(30)),
        Some(Duration::new(1, 999_999_999)),
        Some(Duration::from_secs(5)),
        Some(Duration::MAX),
        None,
    ];
    for addr in ["127.0.0.1:0", "[::1]:0"] {
        let (mut original, _original_peer) = pairs(addr);
        let (mut native, mut peer) = pairs(addr);
        let oc = original.try_clone().unwrap();
        let nc = native.try_clone().unwrap();
        let local = native.local_addr().unwrap();
        let remote = native.peer_addr().unwrap();
        native.set_nodelay(true).unwrap();
        original.set_nodelay(true).unwrap();
        let fd = flags(native.as_raw_fd(), 1);
        let status = flags(native.as_raw_fd(), 3);
        for kind in [0, 1] {
            let o_other = get(&original, 1 - kind).unwrap();
            let n_other = get(&native, 1 - kind).unwrap();
            for dur in cases {
                let a = error_shape(set_original(&original, kind, dur));
                let b = error_shape(set_native(&native, kind, dur));
                assert_eq!(a, b, "{addr} {kind} {dur:?}");
                if dur == Some(Duration::ZERO) {
                    let e = a.as_ref().unwrap();
                    assert!(!e.has_ref && !e.has_inner);
                }
                assert_eq!(
                    get(&original, kind).unwrap(),
                    get(&native, kind).unwrap(),
                    "{addr} {kind} {dur:?}"
                );
                assert_eq!(get(&oc, kind).unwrap(), get(&nc, kind).unwrap());
                assert_eq!(get(&original, 1 - kind).unwrap(), o_other);
                assert_eq!(get(&native, 1 - kind).unwrap(), n_other);
                assert_eq!(native.local_addr().unwrap(), local);
                assert_eq!(native.peer_addr().unwrap(), remote);
                assert_eq!(flags(native.as_raw_fd(), 1), fd);
                assert_eq!(flags(native.as_raw_fd(), 3), status);
                assert!(native.nodelay().unwrap() && original.nodelay().unwrap());
            }
        }
        drop(nc);
        drop(oc);
        peer.write_all(b"X").unwrap();
        let mut value = [0];
        native.read_exact(&mut value).unwrap();
        assert_eq!(&value, b"X");
        native.write_all(b"Y").unwrap();
        peer.read_exact(&mut value).unwrap();
        assert_eq!(&value, b"Y");
        original.flush().unwrap();
    }
}
#[test]
fn real_raw_faults_preserve_errno_and_zero_before_kernel_request() {
    let regular = File::open("/dev/null").unwrap();
    for fd in [-1, regular.as_raw_fd()] {
        for kind in [0, 1] {
            for dur in [
                None,
                Some(Duration::ZERO),
                Some(Duration::from_nanos(1)),
                Some(Duration::MAX),
            ] {
                let a = error_shape(original_raw(fd, kind, dur));
                let selected = selected_raw(fd, kind, dur);
                if dur == Some(Duration::ZERO) {
                    // Raw diagnostic has no typed socket owner. The exact
                    // no-call decision is all that can be observed here; the
                    // typed differential checks static error representation.
                    assert_eq!(selected.unwrap(), TimeoutDisposition::ZeroDuration);
                    let e = a.unwrap();
                    assert_eq!(e.kind, io::ErrorKind::InvalidInput);
                    assert_eq!(e.raw, None);
                } else {
                    assert_eq!(a, error_shape(selected.map(|_| ())));
                    assert_eq!(a.unwrap().raw, Some(if fd == -1 { 9 } else { 88 }));
                }
            }
        }
    }
}
#[test]
fn bounded_real_read_expiry_and_reset_keep_socket_usable() {
    for addr in ["127.0.0.1:0", "[::1]:0"] {
        for native in [false, true] {
            let (mut socket, mut peer) = pairs(addr);
            if native {
                set_native(&socket, 0, Some(Duration::from_millis(30))).unwrap();
            } else {
                set_original(&socket, 0, Some(Duration::from_millis(30))).unwrap();
            }
            let start = Instant::now();
            let mut b = [0];
            let err = socket.read(&mut b).unwrap_err();
            assert_eq!(err.kind(), io::ErrorKind::WouldBlock);
            assert_eq!(err.raw_os_error(), Some(11));
            assert!(start.elapsed() <= Duration::from_secs(5));
            if native {
                set_native(&socket, 0, None).unwrap();
            } else {
                set_original(&socket, 0, None).unwrap();
            }
            peer.write_all(b"T").unwrap();
            socket.read_exact(&mut b).unwrap();
            assert_eq!(&b, b"T");
        }
    }
}
#[test]
fn exact_one_setsockopt_and_zero_duration_no_call() {
    let (socket, _peer) = pairs("127.0.0.1:0");
    for native in [false, true] {
        let set = if native { set_native } else { set_original };
        set(&socket, 0, Some(Duration::from_nanos(1))).unwrap();
        set(&socket, 0, None).unwrap();
        assert_eq!(
            set(&socket, 0, Some(Duration::ZERO)).unwrap_err().kind(),
            io::ErrorKind::InvalidInput
        );
        set(&socket, 1, Some(Duration::from_secs(5))).unwrap();
        set(&socket, 1, None).unwrap();
        assert_eq!(
            set(&socket, 1, Some(Duration::ZERO)).unwrap_err().kind(),
            io::ErrorKind::InvalidInput
        );
    }
}
#[test]
fn full_errno_domain_and_atomic_malformed_transition_guards() {
    for kind in [0, 1] {
        for dur in [None, Some(Duration::from_nanos(1))] {
            for errno in 1..=4095 {
                assert_eq!(
                    complete(kind, dur, -i64::from(errno))
                        .unwrap_err()
                        .raw_os_error(),
                    Some(errno)
                );
            }
            for result in [0, i64::from(i32::MAX)] {
                assert!(complete(kind, dur, result).is_ok());
            }
            for raw in [-4096, i64::from(i32::MAX) + 1] {
                assert_eq!(
                    complete(kind, dur, raw).unwrap_err().kind(),
                    io::ErrorKind::InvalidData
                );
            }
        }
    }
    let valid = fields(0, 0, Some(Duration::from_nanos(1)), 0);
    assert_eq!(raw_step(valid, 55, 63).0, INVALID);
    assert_eq!(raw_step(valid, 56, 63).0, SHORT);
    let (rc, output) = raw_step(valid, 56, 72);
    assert_eq!(rc, 0);
    assert_eq!(&output[80..], &[MARK; 32]);
    for bad in [
        [2, 0, 1, 0, 1, 0, 0],
        [0, 2, 1, 0, 1, 0, 0],
        [0, 0, 2, 0, 1, 0, 0],
        [0, 0, 1, 0, 1_000_000_000, 0, 0],
        [0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 1, 0, 0],
        [0, 0, 1, 0, 1, 1, 0],
        [0, 0, 1, 0, 1, 0, 1],
        [1, 0, 1, 0, 0, 0, 0],
        [1, 0, 1, 0, 1, 1u64 << 63, 0],
    ] {
        assert_eq!(raw_step(bad, 56, 64).0, INVALID, "{bad:?}");
    }
}
