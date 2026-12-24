#![allow(dead_code)]
use std::io::{self, Read, Write};
use std::net::TcpStream;
use std::os::fd::AsRawFd;
use std::time::{Duration, Instant};
#[derive(Debug, PartialEq, Eq)]
enum Error {
    Deadline,
    Eof,
    Limit,
    Os(i32),
    Contract,
}
impl From<io::Error> for Error {
    fn from(e: io::Error) -> Self {
        match e.raw_os_error() {
            Some(c) => Self::Os(c),
            None => Self::Contract,
        }
    }
}
type Result<T> = std::result::Result<T, Error>;
const MAX_FRAME: usize = 2 * 1024 * 1024;
unsafe extern "C" {
    fn f0(i: *const u8, il: usize, o: *mut u8, ol: usize, s: *mut u8, sl: usize) -> u64;
    fn tf_timeout_raw(fd: i32, opt: i32, sec: u64, micro: u64) -> i64;
    fn tf_recv_raw(fd: i32, p: *mut u8, n: usize) -> i64;
    fn tf_send_raw(fd: i32, p: *const u8, n: usize) -> i64;
}
fn raw_step(fields: [u64; 8], len: usize, output_len: usize) -> (u64, [u64; 4]) {
    let mut i = [0u8; 64];
    for (chunk, value) in i.chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let mut o = [0xA5u8; 32];
    let mut s = [0u8; 8];
    let rc = unsafe {
        f0(
            i.as_ptr(),
            len,
            o.as_mut_ptr(),
            output_len,
            s.as_mut_ptr(),
            s.len(),
        )
    };
    let mut values = [0; 4];
    for (out, chunk) in values.iter_mut().zip(o.chunks_exact(8)) {
        *out = u64::from_le_bytes(chunk.try_into().unwrap());
    }
    (rc, values)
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
    let (rc, o) = raw_step(
        [
            op,
            amount as u64,
            raw as u64,
            sec,
            nanos as u64,
            final_check as u64,
            mode,
            0,
        ],
        64,
        32,
    );
    if rc != 0 || o[3] != 0 {
        return Err(Error::Contract);
    }
    Ok(o)
}
fn limit(n: usize) -> Result<()> {
    match step(0, n, 0, 0, 0, false, 0)? {
        [10, 0, 0, 0] => Ok(()),
        [9, 0, 0, 0] => Err(Error::Limit),
        _ => Err(Error::Contract),
    }
}
#[cfg(test)]
thread_local! { static SEEN:std::cell::RefCell<Vec<i64>>=const{std::cell::RefCell::new(Vec::new())}; }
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
                let raw = unsafe { tf_timeout_raw(fd, 20, sec, micro) };
                step(3, rem, raw, 0, 0, final_check, mode)?
            }
            [12, sec, micro, 0] if mode == 1 => {
                let raw = unsafe { tf_timeout_raw(fd, 21, sec, micro) };
                step(3, rem, raw, 0, 0, final_check, mode)?
            }
            [3, 0, 0, 0] | [13, 0, 0, 0] if rem > 0 => {
                let raw = match (&mut bytes, action[0]) {
                    (Borrowed::Read(b), 3) => unsafe {
                        tf_recv_raw(fd, b[pos..].as_mut_ptr(), rem)
                    },
                    (Borrowed::Write(b), 13) => unsafe { tf_send_raw(fd, b[pos..].as_ptr(), rem) },
                    _ => return Err(Error::Contract),
                };
                #[cfg(test)]
                SEEN.with(|v| v.borrow_mut().push(raw));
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
            [6, 0, 0, 0] => return Err(Error::Eof),
            [7, 0, 0, 0] => return Err(Error::Deadline),
            [8, n, 0, 0] if n > 0 && n <= 4095 => return Err(Error::Os(n as i32)),
            _ => return Err(Error::Contract),
        }
    }
}
fn read_frame(stream: &TcpStream, deadline: Instant) -> Result<Vec<u8>> {
    let mut prefix = [0; 4];
    transfer(stream, Borrowed::Read(&mut prefix), deadline, true)?;
    let length = u32::from_be_bytes(prefix) as usize;
    limit(length)?;
    let mut data = vec![0; length];
    transfer(stream, Borrowed::Read(&mut data), deadline, true)?;
    Ok(data)
}
fn write_frame(stream: &TcpStream, data: &[u8], deadline: Instant) -> Result<()> {
    limit(data.len())?;
    let prefix = (data.len() as u32).to_be_bytes();
    transfer(stream, Borrowed::Write(&prefix), deadline, false)?;
    transfer(stream, Borrowed::Write(data), deadline, true)
}
// Exact published source included byte-for-byte; shim adapts only the crate Result and ensure symbols.
impl From<&str> for Error {
    fn from(e: &str) -> Self {
        match e {
            "FRAME_DEADLINE" => Self::Deadline,
            "FRAME_EOF" => Self::Eof,
            "FRAME_LIMIT" => Self::Limit,
            _ => Self::Contract,
        }
    }
}
mod reference {
    use super::*;
    fn ensure(ok: bool, msg: &str) -> Result<()> {
        if ok { Ok(()) } else { Err(msg.into()) }
    }
    include!("ingress-original-exact.rs");
    pub fn oracle_read(stream: &mut TcpStream, d: Instant) -> Result<Vec<u8>> {
        read_frame_deadline(stream, d)
    }
    pub fn oracle_write(stream: &mut TcpStream, b: &[u8], d: Instant) -> Result<()> {
        write_frame_deadline(stream, b, d)
    }
    #[cfg(test)]
    mod slow {
        use super::*;
        use std::net::TcpListener;
        use std::thread;
        include!("ingress-slow-original-exact.rs");
        #[test]
        fn unchanged_fixture() {
            test_slow_partial_frame_cannot_extend_the_absolute_deadline();
        }
    }
}
#[cfg(test)]
mod native_slow {
    use super::*;
    use std::{net::TcpListener, thread};
    fn read_frame_budget(stream: &mut TcpStream, budget: Duration) -> Result<Vec<u8>> {
        read_frame(stream, Instant::now() + budget)
    }
    include!("ingress-slow-original-exact.rs");
    #[test]
    fn unchanged_fixture() {
        test_slow_partial_frame_cannot_extend_the_absolute_deadline();
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use std::net::{Shutdown, TcpListener};
    use std::thread;
    fn pair() -> (TcpStream, TcpStream) {
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        let a = TcpStream::connect(l.local_addr().unwrap()).unwrap();
        let (b, _) = l.accept().unwrap();
        (a, b)
    }
    fn future() -> Instant {
        Instant::now() + Duration::from_secs(5)
    }
    fn read(ours: bool, a: &mut TcpStream, d: Instant) -> Result<Vec<u8>> {
        if ours {
            read_frame(a, d)
        } else {
            reference::oracle_read(a, d)
        }
    }
    fn write(ours: bool, a: &mut TcpStream, data: &[u8], d: Instant) -> Result<()> {
        if ours {
            write_frame(a, data, d)
        } else {
            reference::oracle_write(a, data, d)
        }
    }
    #[test]
    fn state_machine_geometry_and_edges() {
        let z = 0;
        let cases = [
            (0, 0, 0, 0, 0, false, 0, [9, 0, 0, 0]),
            (0, 1, 0, 0, 0, false, 0, [10, 0, 0, 0]),
            (0, MAX_FRAME, 0, 0, 0, false, 0, [10, 0, 0, 0]),
            (0, MAX_FRAME + 1, 0, 0, 0, false, 0, [9, 0, 0, 0]),
            (1, 0, 0, 0, 0, false, 0, [5, 0, 0, 0]),
            (1, 0, 0, 0, 0, true, 0, [11, 0, 0, 0]),
            (1, 1, 0, 0, 0, true, 1, [1, 0, 0, 0]),
            (2, 1, 0, 0, 0, true, 0, [7, 0, 0, 0]),
            (2, 1, 0, 0, 1, true, 0, [2, 0, 1, 0]),
            (2, 1, 0, 0, 999, true, 1, [12, 0, 1, 0]),
            (2, 1, 0, 1, 999, true, 1, [12, 1, 0, 0]),
            (2, 1, 0, 0, 1999, true, 0, [2, 0, 1, 0]),
            (
                2,
                1,
                0,
                u64::MAX,
                999999999,
                true,
                1,
                [12, i64::MAX as u64, 999999, 0],
            ),
            (3, 1, 0, 0, 0, true, 0, [3, 0, 0, 0]),
            (3, 1, 0, 0, 0, true, 1, [13, 0, 0, 0]),
            (3, 1, -4, 0, 0, true, 1, [8, 4, 0, 0]),
            (4, 9, -4, 0, 0, true, 0, [1, 0, 0, 0]),
            (4, 9, -11, 0, 0, true, 0, [8, 11, 0, 0]),
            (4, 9, -4095, 0, 0, true, 0, [8, 4095, 0, 0]),
            (4, 9, 0, 0, 0, true, 0, [6, 0, 0, 0]),
            (4, 9, 3, 0, 0, true, 0, [4, 3, 0, 0]),
            (5, 0, 1, 0, 0, true, 0, [5, 0, 0, 0]),
            (5, 0, 0, 0, 0, true, 0, [7, 0, 0, 0]),
        ];
        for (op, a, r, s, n, f, m, expected) in cases {
            assert_eq!(step(op, a, r, s, n, f, m), Ok(expected))
        }
        for bad in [
            [6, z, z, z, z, z, z, z],
            [0, z, z, z, z, 2, z, z],
            [0, z, z, z, z, z, 2, z],
            [0, z, z, z, z, z, z, 1],
            [2, 1, 0, 0, 1000000000, 1, 0, 0],
            [3, 1, 1, 0, 0, 1, 0, 0],
            [4, 1, 2, 0, 0, 1, 0, 0],
            [4, 1, (-4096i64) as u64, 0, 0, 1, 0, 0],
            [5, 0, 2, 0, 0, 1, 0, 0],
        ] {
            let (rc, output) = raw_step(bad, 64, 32);
            assert_eq!(rc as u32, u32::MAX);
            assert_eq!(output, [0xA5A5A5A5A5A5A5A5; 4]);
        }
        let (rc, o) = raw_step([0; 8], 63, 32);
        assert_eq!(rc as u32, u32::MAX);
        assert_eq!(o, [0xA5A5A5A5A5A5A5A5; 4]);
        let (rc, o) = raw_step([0; 8], 64, 31);
        assert_eq!(rc as u32, u32::MAX - 1);
        assert_eq!(o, [0xA5A5A5A5A5A5A5A5; 4]);
    }
    #[test]
    fn loopback_partial_read_and_borrowed_socket_reuse() {
        for ours in [false, true] {
            let (mut a, mut b) = pair();
            let h = thread::spawn(move || {
                for piece in [&[0u8, 0][..], &[0, 3], b"a", b"bc", &[0, 0, 0, 1], b"z"] {
                    b.write_all(piece).unwrap();
                    thread::sleep(Duration::from_millis(10));
                }
                b
            });
            assert_eq!(read(ours, &mut a, future()), Ok(b"abc".to_vec()));
            assert_eq!(read(ours, &mut a, future()), Ok(b"z".to_vec()));
            let mut b = h.join().unwrap();
            write(ours, &mut a, b"x", future()).unwrap();
            let mut actual = [0; 5];
            b.read_exact(&mut actual).unwrap();
            assert_eq!(actual, [0, 0, 0, 1, b'x']);
        }
    }
    #[test]
    fn limit_eof_and_expired_order() {
        for ours in [false, true] {
            for n in [0u32, (MAX_FRAME + 1) as u32] {
                let (mut a, mut b) = pair();
                b.write_all(&n.to_be_bytes()).unwrap();
                assert_eq!(read(ours, &mut a, future()), Err(Error::Limit));
            }
            for e in [vec![], vec![0, 0], vec![0, 0, 0, 2, b'a']] {
                let (mut a, mut b) = pair();
                b.write_all(&e).unwrap();
                b.shutdown(Shutdown::Write).unwrap();
                assert_eq!(read(ours, &mut a, future()), Err(Error::Eof));
            }
            let (mut a, mut b) = pair();
            let deadline = Instant::now() - Duration::from_millis(5);
            assert_eq!(read(ours, &mut a, deadline), Err(Error::Deadline));
            assert_eq!(write(ours, &mut a, &[], deadline), Err(Error::Limit));
            assert_eq!(
                write(ours, &mut a, b"valid", deadline),
                Err(Error::Deadline)
            );
            a.shutdown(Shutdown::Write).unwrap();
            let mut remain = Vec::new();
            b.read_to_end(&mut remain).unwrap();
            assert!(remain.is_empty());
        }
    }
    #[test]
    fn slow_partial_frame_absolute_deadline() {
        for ours in [false, true] {
            let (mut a, mut b) = pair();
            let h = thread::spawn(move || {
                b.write_all(&1000u32.to_be_bytes()).unwrap();
                for _ in 0..40 {
                    if b.write_all(b"x").is_err() {
                        break;
                    }
                    thread::sleep(Duration::from_millis(20));
                }
            });
            let start = Instant::now();
            let result = read(ours, &mut a, start + Duration::from_millis(100));
            assert!(result.is_err());
            assert!(start.elapsed() < Duration::from_millis(500), "{result:?}");
            drop(a);
            h.join().unwrap();
        }
    }
    #[test]
    fn max_frame_roundtrip_and_nonblocking_partial_write() {
        for ours in [false, true] {
            let (mut a, mut b) = pair();
            let data = vec![0x45; MAX_FRAME];
            let h = thread::spawn(move || {
                let mut prefix = [0; 4];
                b.read_exact(&mut prefix).unwrap();
                let mut v = vec![0; u32::from_be_bytes(prefix) as usize];
                b.read_exact(&mut v).unwrap();
                v
            });
            write(ours, &mut a, &data, future()).unwrap();
            assert_eq!(h.join().unwrap(), data);
        }
        unsafe extern "C" {
            fn setsockopt(fd: i32, level: i32, opt: i32, v: *const i32, l: u32) -> i32;
        }
        for ours in [false, true] {
            let (mut a, b) = pair();
            let v = 4096i32;
            assert_eq!(unsafe { setsockopt(a.as_raw_fd(), 1, 7, &v, 4) }, 0);
            a.set_nonblocking(true).unwrap();
            SEEN.with(|v| v.borrow_mut().clear());
            assert_eq!(
                write(ours, &mut a, &vec![1; MAX_FRAME], future()),
                Err(Error::Os(11))
            );
            if ours {
                let seen = SEEN.with(|v| v.borrow().clone());
                assert!(seen.iter().any(|n| *n > 0 && *n < MAX_FRAME as i64));
                assert_eq!(*seen.last().unwrap(), -11);
            }
            drop(b);
        }
    }
    #[test]
    fn broken_peer_is_os_error_not_sigpipe() {
        unsafe extern "C" {
            fn signal(sig: i32, handler: usize) -> usize;
        }
        let old = unsafe { signal(13, 0) };
        assert_ne!(old, usize::MAX);
        for ours in [false, true] {
            let (mut a, b) = pair();
            a.shutdown(Shutdown::Write).unwrap();
            assert_eq!(write(ours, &mut a, b"x", future()), Err(Error::Os(32)));
            drop(b);
        }
        unsafe {
            signal(13, old);
        }
    }
    #[test]
    fn blocking_timeouts_remain_raw_os_errors() {
        for ours in [false, true] {
            let (mut a, _b) = pair();
            let start = Instant::now();
            assert_eq!(
                read(ours, &mut a, start + Duration::from_millis(60)),
                Err(Error::Os(11))
            );
            assert!(start.elapsed() < Duration::from_millis(300));
        }
    }
    #[test]
    fn actual_eintr_retries_under_original_absolute_deadline() {
        unsafe extern "C" {
            fn signal(sig: i32, handler: usize) -> usize;
            fn siginterrupt(sig: i32, flag: i32) -> i32;
            fn pthread_self() -> usize;
            fn pthread_kill(t: usize, sig: i32) -> i32;
        }
        extern "C" fn handler(_: i32) {}
        unsafe {
            assert_ne!(signal(10, handler as *const () as usize), usize::MAX);
            assert_eq!(siginterrupt(10, 1), 0);
        }
        for ours in [false, true] {
            let (mut a, mut b) = pair();
            let tid = unsafe { pthread_self() };
            SEEN.with(|v| v.borrow_mut().clear());
            let h = thread::spawn(move || {
                thread::sleep(Duration::from_millis(25));
                assert_eq!(unsafe { pthread_kill(tid, 10) }, 0);
                thread::sleep(Duration::from_millis(25));
                b.write_all(&[0, 0, 0, 1, b'k']).unwrap();
            });
            assert_eq!(read(ours, &mut a, future()), Ok(b"k".to_vec()));
            h.join().unwrap();
            if ours {
                assert!(SEEN.with(|v| v.borrow().contains(&-4)));
            }
        }
        unsafe {
            signal(10, 0);
        }
    }
}
