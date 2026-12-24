//! Runtime comparison against exact original public_v2/public_v3 functions.
use std::{
    io::{self, Read, Write},
    net::{Shutdown, TcpListener, TcpStream},
    os::fd::AsRawFd,
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};
#[derive(Debug)]
enum Error {
    Text(String),
    Io(io::Error),
}
type Result<T> = std::result::Result<T, Error>;
impl From<&str> for Error {
    fn from(s: &str) -> Self {
        Self::Text(s.to_owned())
    }
}
impl From<io::Error> for Error {
    fn from(e: io::Error) -> Self {
        Self::Io(e)
    }
}
fn ensure(ok: bool, message: &str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}
mod v2 {
    use super::*;
    include!("public_v2-client-write-original.rs");
    pub fn write(s: &mut TcpStream, b: &[u8], d: Instant) -> Result<()> {
        client_write(s, b, d)
    }
}
mod v3 {
    use super::*;
    include!("public_v3-client-write-original.rs");
    pub fn write(s: &mut TcpStream, b: &[u8], d: Instant) -> Result<()> {
        client_write(s, b, d)
    }
}
include!("selected-adapter.rs");
type Writer = fn(&mut TcpStream, &[u8], Instant) -> Result<()>;
const WRITERS: [Writer; 3] = [v2::write, v3::write, public_client_write_native];
fn pair() -> (TcpStream, TcpStream) {
    let l = TcpListener::bind("127.0.0.1:0").unwrap();
    let a = TcpStream::connect(l.local_addr().unwrap()).unwrap();
    let (b, _) = l.accept().unwrap();
    (a, b)
}
fn future() -> Instant {
    Instant::now() + Duration::from_secs(5)
}
fn text(e: Error, s: &str) {
    match e {
        Error::Text(x) => assert_eq!(x, s),
        x => panic!("unexpected {x:?}"),
    }
}
fn os(e: Error, n: i32) {
    match e {
        Error::Io(x) => assert_eq!(x.raw_os_error(), Some(n)),
        x => panic!("unexpected {x:?}"),
    }
}
unsafe extern "C" {
    fn setsockopt(fd: i32, l: i32, o: i32, v: *const i32, n: u32) -> i32;
    fn signal(sig: i32, handler: usize) -> usize;
    fn siginterrupt(sig: i32, flag: i32) -> i32;
    fn pthread_self() -> usize;
    fn pthread_kill(t: usize, sig: i32) -> i32;
    fn trnm_tcp_frame_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
}
fn small_sendbuf(a: &TcpStream) {
    let v = 4096;
    assert_eq!(unsafe { setsockopt(a.as_raw_fd(), 1, 7, &v, 4) }, 0);
}
#[test]
fn uncapped_raw_payload_without_prefix_and_borrowed_socket_reuse() {
    for write in WRITERS {
        let (mut a, mut b) = pair();
        let size = 2 * 1024 * 1024 + 4096;
        let h = thread::spawn(move || {
            let mut data = vec![0; size + 3];
            b.read_exact(&mut data).unwrap();
            data
        });
        write(&mut a, &vec![0x6A; size], future()).unwrap();
        write(&mut a, b"end", future()).unwrap();
        let data = h.join().unwrap();
        assert!(data[..size].iter().all(|&x| x == 0x6A));
        assert_eq!(&data[size..], b"end");
    }
}
#[test]
fn empty_and_expired_deadline_error_precede_io_even_with_closed_write() {
    for write in WRITERS {
        let (mut a, mut b) = pair();
        a.shutdown(Shutdown::Write).unwrap();
        write(&mut a, &[], future()).unwrap();
        text(
            write(&mut a, &[], Instant::now()).unwrap_err(),
            "PUBLIC_CLIENT_DEADLINE",
        );
        text(
            write(&mut a, b"x", Instant::now() - Duration::from_millis(1)).unwrap_err(),
            "PUBLIC_CLIENT_DEADLINE",
        );
        let mut bytes = Vec::new();
        b.read_to_end(&mut bytes).unwrap();
        assert!(bytes.is_empty());
    }
}
#[test]
fn broken_pipe_retains_os_error_and_never_sigpipe() {
    let old = unsafe { signal(13, 0) };
    assert_ne!(old, usize::MAX);
    for write in WRITERS {
        let (mut a, _b) = pair();
        a.shutdown(Shutdown::Write).unwrap();
        os(write(&mut a, b"x", future()).unwrap_err(), 32);
    }
    unsafe {
        signal(13, old);
    }
}
#[test]
fn nonblocking_partial_write_exact_raw_errno_and_peer_bytes() {
    for write in WRITERS {
        let (mut a, mut b) = pair();
        small_sendbuf(&a);
        a.set_nonblocking(true).unwrap();
        let bytes = vec![0x71; 2 * 1024 * 1024 + 4096];
        os(write(&mut a, &bytes, future()).unwrap_err(), 11);
        b.set_nonblocking(true).unwrap();
        let mut received = Vec::new();
        assert_eq!(
            b.read_to_end(&mut received).unwrap_err().kind(),
            io::ErrorKind::WouldBlock
        );
        assert!(!received.is_empty() && received.len() < bytes.len());
        assert!(received.iter().all(|&x| x == 0x71));
    }
}
#[test]
fn slow_partial_write_cannot_extend_original_absolute_deadline() {
    for write in WRITERS {
        let (mut a, mut b) = pair();
        small_sendbuf(&a);
        let h = thread::spawn(move || {
            let mut chunk = [0; 1024];
            // Progress is intentionally slow, then close. Writer must not renew its deadline.
            for _ in 0..25 {
                if b.read(&mut chunk).unwrap_or(0) == 0 {
                    break;
                }
                thread::sleep(Duration::from_millis(20));
            }
        });
        let start = Instant::now();
        let err = write(
            &mut a,
            &vec![0x42; 4 * 1024 * 1024],
            start + Duration::from_millis(100),
        )
        .unwrap_err();
        match err {
            Error::Text(x) => assert_eq!(x, "PUBLIC_CLIENT_DEADLINE"),
            Error::Io(x) => assert_eq!(x.raw_os_error(), Some(11)),
        }
        assert!(
            start.elapsed() < Duration::from_millis(450),
            "absolute guard exceeded"
        );
        drop(a);
        h.join().unwrap();
    }
}
static SIGNALLED: AtomicBool = AtomicBool::new(false);
extern "C" fn handler(_: i32) {
    SIGNALLED.store(true, Ordering::SeqCst);
}
fn actual_signal_retry(write: Writer) {
    // Constrain the receiver window before TCP handshake and sender buffer.
    // Keep peer unread until signal; require repeated stable EAGAIN after
    // pending ACKs settle to test a genuinely zero-progress interrupted send.
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let recvbuf = 4096i32;
    assert_eq!(
        unsafe { setsockopt(listener.as_raw_fd(), 1, 8, &recvbuf, 4) },
        0
    );
    let mut a = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (mut b, _) = listener.accept().unwrap();
    small_sendbuf(&a);
    a.set_nodelay(true).unwrap();
    a.set_nonblocking(true).unwrap();
    let mut filled = 0;
    let filler = [0x41; 8192];
    let mut stable = 0;
    for _ in 0..20 {
        let before = filled;
        loop {
            match a.write(&filler) {
                Ok(n) if n > 0 => filled += n,
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => break,
                other => panic!("unexpected fill result {other:?}"),
            }
            assert!(filled < 4 * 1024 * 1024);
        }
        if filled == before {
            stable += 1;
        } else {
            stable = 0;
        }
        if stable >= 4 {
            break;
        }
        thread::sleep(Duration::from_millis(100));
    }
    assert!(stable >= 4, "sender never reached stable blocked state");
    a.set_nonblocking(false).unwrap();
    SIGNALLED.store(false, Ordering::SeqCst);
    let old = unsafe { signal(10, handler as *const () as usize) };
    assert_ne!(old, usize::MAX);
    assert_eq!(unsafe { siginterrupt(10, 1) }, 0);
    let tid = unsafe { pthread_self() };
    let payload = vec![0x72; 64 * 1024];
    let amount = payload.len();
    let h = thread::spawn(move || {
        thread::sleep(Duration::from_millis(50));
        assert_eq!(unsafe { pthread_kill(tid, 10) }, 0);
        thread::sleep(Duration::from_millis(100));
        let mut all = vec![0; filled + amount];
        b.read_exact(&mut all).unwrap();
        all
    });
    write(&mut a, &payload, future()).unwrap();
    assert!(SIGNALLED.load(Ordering::SeqCst));
    let all = h.join().unwrap();
    assert!(all[..filled].iter().all(|&x| x == 0x41));
    assert_eq!(&all[filled..], &payload);
    unsafe {
        signal(10, old);
    }
}
#[test]
fn signal_retry_v2() {
    actual_signal_retry(v2::write)
}
#[test]
fn signal_retry_v3() {
    actual_signal_retry(v3::write)
}
#[test]
fn signal_retry_selected() {
    actual_signal_retry(public_client_write_native)
}
// Nonempty TCP send normally yields positive byte count or errno; real closed
// peer above is EPIPE, not a fabricated natural zero. Exercise the actual
// linked HIA result transition for a zero observation separately.
#[test]
fn actual_hia_eof_eintr_and_invalid_transition_guard() {
    use trnm_transport::tcp_frame::FrameError;
    text(map_public_client_write_error(FrameError::Eof), "PUBLIC_EOF");
    text(
        map_public_client_write_error(FrameError::Deadline),
        "PUBLIC_CLIENT_DEADLINE",
    );
    os(
        map_public_client_write_error(FrameError::Io(io::Error::from_raw_os_error(11))),
        11,
    );
    fn step(op: u64, raw: i64, len: usize) -> (u64, [u8; 64], [u8; 48]) {
        let fields = [op, 1, raw as u64, 0, 0, 1, 1, 0];
        let mut i = [0xB5; 64];
        for (c, v) in i.chunks_exact_mut(8).zip(fields) {
            c.copy_from_slice(&v.to_le_bytes());
        }
        let original = i;
        let mut o = [0xA7; 48];
        let mut scratch = [0xCD; 8];
        let rc = unsafe {
            trnm_tcp_frame_step_hia_v1(
                i.as_ptr(),
                i.len(),
                o[8..].as_mut_ptr(),
                len,
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(i, original);
        assert_eq!(scratch, [0xCD; 8]);
        assert_eq!(&o[..8], &[0xA7; 8]);
        assert_eq!(&o[40..], &[0xA7; 8]);
        (rc, i, o)
    }
    for (op, raw, action) in [(4, 0, 6u64), (4, -4, 1), (3, -4, 8), (4, -11, 8)] {
        let (rc, _, o) = step(op, raw, 32);
        assert_eq!(rc, 0);
        assert_eq!(u64::from_le_bytes(o[8..16].try_into().unwrap()), action);
    }
    let (rc, _, o) = step(4, 2, 32);
    assert_eq!(rc as u32, u32::MAX);
    assert_eq!(o, [0xA7; 48]);
    let (rc, _, o) = step(4, 0, 31);
    assert_eq!(rc as u32, u32::MAX - 1);
    assert_eq!(o, [0xA7; 48]);
}
