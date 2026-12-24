//! Standalone Linux x86-64 socket FIONBIO owner; no production consumer.
use std::{
    io::{self, Read, Write},
    net::{TcpListener, TcpStream},
    os::fd::AsRawFd,
    thread,
    time::{Duration, Instant},
};
unsafe extern "C" {
    fn f0(i: *const u8, il: usize, o: *mut u8, ol: usize, s: *mut u8, sl: usize) -> u64;
    fn nb_ioctl_raw(fd: i32, syscall: u64, request: u64, option: i32) -> i64;
    fn ioctl(fd: i32, request: u64, ...) -> i32;
    fn fcntl(fd: i32, cmd: i32, ...) -> i32;
}
const GUARD: usize = 16;
const MARK: u8 = 0xA7;
fn raw_step(fields: [u64; 4], ilen: usize, olen: usize) -> (u64, [u8; 64]) {
    let mut i = [MARK; 64];
    for (c, v) in i[GUARD..GUARD + 32].chunks_exact_mut(8).zip(fields) {
        c.copy_from_slice(&v.to_le_bytes());
    }
    let original = i;
    let mut o = [MARK; 64];
    let mut s = [MARK; 40];
    let rc = unsafe {
        f0(
            i[GUARD..].as_ptr(),
            ilen,
            o[GUARD..].as_mut_ptr(),
            olen,
            s[GUARD..].as_mut_ptr(),
            8,
        )
    };
    assert_eq!(i, original);
    assert_eq!(s, [MARK; 40]);
    assert_eq!(&o[..GUARD], &[MARK; GUARD]);
    assert_eq!(&o[GUARD + 32..], &[MARK; GUARD]);
    (rc, o)
}
fn decode(o: [u8; 64]) -> [u64; 4] {
    let mut v = [0u64; 4];
    for (d, c) in v.iter_mut().zip(o[GUARD..GUARD + 32].chunks_exact(8)) {
        *d = u64::from_le_bytes(c.try_into().unwrap());
    }
    v
}
fn step(fields: [u64; 4]) -> io::Result<[u64; 4]> {
    let (rc, o) = raw_step(fields, 32, 32);
    if rc != 0 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "native nonblocking contract",
        ));
    }
    Ok(decode(o))
}
fn set_raw(fd: i32, nonblocking: bool) -> io::Result<()> {
    let flag = nonblocking as u64;
    let [action, syscall, request, value] = step([0, flag, 0, 0])?;
    if action != 1 || syscall != 16 || request != 0x5421 || value != flag {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "native ioctl request contract",
        ));
    }
    // The selected HIA action supplies the syscall, request and integer value.
    // The transport only performs that exact one syscall on the borrowed fd.
    let raw = unsafe { nb_ioctl_raw(fd, syscall, request, value as i32) };
    match step([1, flag, raw as u64, 0])? {
        [2, 0, 0, 0] => Ok(()),
        [3, n, 0, 0] if (1..=4095).contains(&n) => Err(io::Error::from_raw_os_error(n as i32)),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "native ioctl completion contract",
        )),
    }
}
fn set_listener(socket: &TcpListener, value: bool) -> io::Result<()> {
    set_raw(socket.as_raw_fd(), value)
}
fn set_stream(socket: &TcpStream, value: bool) -> io::Result<()> {
    set_raw(socket.as_raw_fd(), value)
}
// Same libc ioctl/cvt behavior used by pinned std, raw-diagnostic only.
fn reference_raw(fd: i32, flag: bool) -> io::Result<()> {
    let mut v = flag as i32;
    if unsafe { ioctl(fd, 0x5421, &mut v as *mut i32) } == -1 {
        Err(io::Error::last_os_error())
    } else {
        Ok(())
    }
}
fn listener(ours: bool, s: &TcpListener, value: bool) -> io::Result<()> {
    if ours {
        set_listener(s, value)
    } else {
        s.set_nonblocking(value)
    }
}
fn stream(ours: bool, s: &TcpStream, value: bool) -> io::Result<()> {
    if ours {
        set_stream(s, value)
    } else {
        s.set_nonblocking(value)
    }
}
const O_NONBLOCK: i32 = 0x800;
fn flags(fd: i32) -> i32 {
    let n = unsafe { fcntl(fd, 3) };
    assert!(n >= 0);
    n
}
fn fdflags(fd: i32) -> i32 {
    let n = unsafe { fcntl(fd, 1) };
    assert!(n >= 0);
    n
}
fn pair(addr: &str) -> (TcpStream, TcpStream) {
    let l = TcpListener::bind(addr).unwrap();
    let a = TcpStream::connect(l.local_addr().unwrap()).unwrap();
    let (b, _) = l.accept().unwrap();
    (a, b)
}
#[test]
fn actual_ipv4_and_ipv6_listener_nonblocking_and_accept_same_semantics() {
    for addr in ["127.0.0.1:0", "[::1]:0"] {
        for ours in [false, true] {
            let l = TcpListener::bind(addr).unwrap();
            let duplicate = l.try_clone().unwrap();
            let actual = l.local_addr().unwrap();
            let before = flags(l.as_raw_fd());
            let fd_before = fdflags(l.as_raw_fd());
            listener(ours, &l, true).unwrap();
            assert_eq!(flags(l.as_raw_fd()), before | O_NONBLOCK);
            assert_eq!(flags(duplicate.as_raw_fd()), before | O_NONBLOCK);
            assert_eq!(fdflags(l.as_raw_fd()), fd_before);
            assert_eq!(l.local_addr().unwrap(), actual);
            let e = l.accept().unwrap_err();
            assert_eq!(e.kind(), io::ErrorKind::WouldBlock);
            assert_eq!(e.raw_os_error(), Some(11));
            let mut a = TcpStream::connect(actual).unwrap();
            let (mut b, remote) = l.accept().unwrap();
            assert_eq!(remote, a.local_addr().unwrap());
            assert_eq!(flags(b.as_raw_fd()) & O_NONBLOCK, 0);
            // Idempotent accepted-socket false setup does not change anything else.
            let accepted_before = flags(b.as_raw_fd());
            stream(ours, &b, false).unwrap();
            assert_eq!(flags(b.as_raw_fd()), accepted_before);
            a.write_all(b"K").unwrap();
            let mut received = [0];
            b.read_exact(&mut received).unwrap();
            assert_eq!(&received, b"K");
            listener(ours, &duplicate, false).unwrap();
            assert_eq!(flags(l.as_raw_fd()), before & !O_NONBLOCK);
            drop(duplicate);
            let c = TcpStream::connect(actual).unwrap();
            let (_d, _) = l.accept().unwrap();
            drop(c);
        }
    }
}
#[test]
fn actual_stream_nonblocking_then_blocking_preserves_timeout_addresses_options_and_clone() {
    for addr in ["127.0.0.1:0", "[::1]:0"] {
        for ours in [false, true] {
            let (mut a, mut b) = pair(addr);
            let duplicate = a.try_clone().unwrap();
            a.set_read_timeout(Some(Duration::from_millis(500)))
                .unwrap();
            a.set_write_timeout(Some(Duration::from_millis(600)))
                .unwrap();
            a.set_nodelay(true).unwrap();
            let local = a.local_addr().unwrap();
            let peer = a.peer_addr().unwrap();
            let rt = a.read_timeout().unwrap();
            let wt = a.write_timeout().unwrap();
            let before = flags(a.as_raw_fd());
            let fd_before = fdflags(a.as_raw_fd());
            stream(ours, &a, true).unwrap();
            assert_eq!(flags(duplicate.as_raw_fd()), before | O_NONBLOCK);
            let mut data = [0];
            let e = a.read(&mut data).unwrap_err();
            assert_eq!(e.raw_os_error(), Some(11));
            assert_eq!(a.read_timeout().unwrap(), rt);
            assert_eq!(a.write_timeout().unwrap(), wt);
            assert!(a.nodelay().unwrap());
            stream(ours, &duplicate, false).unwrap();
            assert_eq!(flags(a.as_raw_fd()), before & !O_NONBLOCK);
            assert_eq!(fdflags(a.as_raw_fd()), fd_before);
            assert_eq!(a.local_addr().unwrap(), local);
            assert_eq!(a.peer_addr().unwrap(), peer);
            assert_eq!(a.read_timeout().unwrap(), rt);
            assert_eq!(a.write_timeout().unwrap(), wt);
            let h = thread::spawn(move || {
                thread::sleep(Duration::from_millis(40));
                b.write_all(b"B").unwrap();
                b
            });
            let start = Instant::now();
            a.read_exact(&mut data).unwrap();
            assert_eq!(&data, b"B");
            assert!(start.elapsed() >= Duration::from_millis(20));
            let mut b = h.join().unwrap();
            drop(duplicate);
            a.write_all(b"C").unwrap();
            b.read_exact(&mut data).unwrap();
            assert_eq!(&data, b"C");
        }
    }
}
#[test]
fn exact_one_ioctl_for_each_original_and_hia_boolean_request() {
    let l = TcpListener::bind("127.0.0.1:0").unwrap();
    for ours in [false, true] {
        listener(ours, &l, true).unwrap();
        listener(ours, &l, false).unwrap();
    }
}
#[test]
fn raw_invalid_descriptor_error_matches_original_libc_diagnostic() {
    for flag in [false, true] {
        let original = reference_raw(-1, flag).unwrap_err();
        let selected = set_raw(-1, flag).unwrap_err();
        assert_eq!(original.raw_os_error(), Some(9));
        assert_eq!(selected.raw_os_error(), original.raw_os_error());
    }
}
#[test]
fn exact_hia_request_errno_no_retry_and_malformed_guards() {
    for flag in [0, 1] {
        assert_eq!(step([0, flag, 0, 0]).unwrap(), [1, 16, 0x5421, flag]);
        for raw in [0, 1, i32::MAX as i64] {
            assert_eq!(step([1, flag, raw as u64, 0]).unwrap(), [2, 0, 0, 0]);
        }
        // Includes EINTR: the std ioctl is not restarted by Rust.
        for errno in [1, 4, 9, 11, 25, 4095i64] {
            assert_eq!(
                step([1, flag, (-errno) as u64, 0]).unwrap(),
                [3, errno as u64, 0, 0]
            );
        }
    }
    for fields in [
        [0, 2, 0, 0],
        [0, 1, 1, 0],
        [0, 1, 0, 1],
        [2, 1, 0, 0],
        [1, 0, 2147483648, 0],
        [1, 0, (-4096i64) as u64, 0],
    ] {
        let (rc, o) = raw_step(fields, 32, 32);
        assert_eq!(rc as u32, u32::MAX);
        assert_eq!(o, [MARK; 64]);
    }
    let (rc, o) = raw_step([0, 1, 0, 0], 31, 32);
    assert_eq!(rc as u32, u32::MAX);
    assert_eq!(o, [MARK; 64]);
    let (rc, o) = raw_step([0, 1, 0, 0], 32, 31);
    assert_eq!(rc as u32, u32::MAX - 1);
    assert_eq!(o, [MARK; 64]);
}
