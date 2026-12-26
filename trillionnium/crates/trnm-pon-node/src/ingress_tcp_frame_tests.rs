//! Ordinary ingress call-site comparisons using the real Node Error type.
use super::{read_exact_deadline, read_frame_deadline, write_frame_deadline};
use crate::{ensure, Error, ErrorCode, ErrorKind, Result};
use std::error::Error as _;
use std::io::{Read, Write};
use std::net::{Shutdown, TcpListener, TcpStream};
use std::os::fd::AsRawFd;
use std::thread;
use std::time::{Duration, Instant};

mod reference {
    use super::*;
    const MAX_FRAME: usize = 2 * 1024 * 1024;
    include!("ingress_tcp_frame_original.rs");
    pub(super) fn read(stream: &mut TcpStream, deadline: Instant) -> Result<Vec<u8>> {
        read_frame_deadline(stream, deadline)
    }
    pub(super) fn write(stream: &mut TcpStream, bytes: &[u8], deadline: Instant) -> Result<()> {
        write_frame_deadline(stream, bytes, deadline)
    }
    pub(super) fn exact(stream: &mut TcpStream, bytes: &mut [u8], deadline: Instant) -> Result<()> {
        read_exact_deadline(stream, bytes, deadline)
    }
    // Keep the original wrappers live as part of the unchanged reference.
    #[test]
    fn original_wrappers_preserve_five_second_budget() {
        let (mut a, mut b) = pair();
        write_frame(&mut a, b"wrapper").unwrap();
        assert_eq!(read_frame(&mut b).unwrap(), b"wrapper");
    }
}
type ErrorView = (
    Option<ErrorCode>,
    ErrorKind,
    String,
    bool,
    Option<(std::io::ErrorKind, Option<i32>)>,
);
fn error_view(error: &Error) -> ErrorView {
    let cause = error.source();
    let io = cause.and_then(|source| source.downcast_ref::<std::io::Error>());
    assert_eq!(
        cause.is_some(),
        io.is_some(),
        "the original boxed io::Error must be retained"
    );
    (
        error.code(),
        error.kind(),
        error.to_string(),
        error.requires_owner_stop(),
        io.map(|e| (e.kind(), e.raw_os_error())),
    )
}
fn frame(which: bool, stream: &mut TcpStream, deadline: Instant) -> Result<Vec<u8>> {
    if which {
        read_frame_deadline(stream, deadline)
    } else {
        reference::read(stream, deadline)
    }
}
fn send(which: bool, stream: &mut TcpStream, bytes: &[u8], deadline: Instant) -> Result<()> {
    if which {
        write_frame_deadline(stream, bytes, deadline)
    } else {
        reference::write(stream, bytes, deadline)
    }
}
fn exact(which: bool, stream: &mut TcpStream, bytes: &mut [u8], deadline: Instant) -> Result<()> {
    if which {
        read_exact_deadline(stream, bytes, deadline)
    } else {
        reference::exact(stream, bytes, deadline)
    }
}
fn pair() -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let first = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (second, _) = listener.accept().unwrap();
    (first, second)
}
fn future() -> Instant {
    Instant::now() + Duration::from_secs(5)
}

#[test]
fn prefix_body_progress_and_socket_borrow_are_preserved() {
    for which in [false, true] {
        let (mut a, mut b) = pair();
        let fd = a.as_raw_fd();
        let local = a.local_addr().unwrap();
        let peer = a.peer_addr().unwrap();
        a.set_nodelay(true).unwrap();
        let task = thread::spawn(move || {
            for bytes in [&[0u8, 0][..], &[0, 3], b"a", b"bc", &[0, 0, 0, 1], b"z"] {
                b.write_all(bytes).unwrap();
                thread::sleep(Duration::from_millis(3));
            }
            b
        });
        assert_eq!(frame(which, &mut a, future()).unwrap(), b"abc");
        assert_eq!(frame(which, &mut a, future()).unwrap(), b"z");
        let mut b = task.join().unwrap();
        send(which, &mut a, b"still-owned", future()).unwrap();
        let mut expected = [0u8; 15];
        b.read_exact(&mut expected).unwrap();
        assert_eq!(&expected[..4], &11u32.to_be_bytes());
        assert_eq!(&expected[4..], b"still-owned");
        assert_eq!(a.as_raw_fd(), fd);
        assert_eq!(a.local_addr().unwrap(), local);
        assert_eq!(a.peer_addr().unwrap(), peer);
        assert!(a.nodelay().unwrap());
    }
}

#[test]
fn eof_and_frame_limits_keep_real_error_identity() {
    let mut observations = Vec::new();
    for which in [false, true] {
        let mut observed = Vec::new();
        for n in [0u32, 2 * 1024 * 1024 + 1] {
            let (mut a, mut b) = pair();
            b.write_all(&n.to_be_bytes()).unwrap();
            let error = frame(which, &mut a, future()).unwrap_err();
            assert_eq!(error.to_string(), "FRAME_LIMIT");
            assert!(error.source().is_none());
            observed.push(error_view(&error));
        }
        for bytes in [vec![], vec![0, 0], vec![0, 0, 0, 2, b'a']] {
            let (mut a, mut b) = pair();
            b.write_all(&bytes).unwrap();
            b.shutdown(Shutdown::Write).unwrap();
            let error = frame(which, &mut a, future()).unwrap_err();
            assert_eq!(error.code(), Some(ErrorCode::FrameEof));
            assert_eq!(error.kind(), ErrorKind::Transport);
            observed.push(error_view(&error));
        }
        observations.push(observed);
    }
    assert_eq!(observations[0], observations[1]);
}

#[test]
fn expired_deadline_and_invalid_write_keep_first_error_and_no_bytes() {
    let mut observations = Vec::new();
    for which in [false, true] {
        let (mut a, mut b) = pair();
        let deadline = Instant::now() - Duration::from_secs(1);
        let mut observed = Vec::new();
        observed.push(error_view(&frame(which, &mut a, deadline).unwrap_err()));
        for payload in [
            Vec::new(),
            vec![0u8; 2 * 1024 * 1024 + 1],
            b"valid".to_vec(),
        ] {
            observed.push(error_view(
                &send(which, &mut a, &payload, deadline).unwrap_err(),
            ));
        }
        assert_eq!(observed[0].0, Some(ErrorCode::FrameDeadline));
        assert_eq!(observed[0].1, ErrorKind::Cancelled);
        assert_eq!(observed[1].2, "FRAME_LIMIT");
        assert_eq!(observed[2].2, "FRAME_LIMIT");
        assert_eq!(observed[3].0, Some(ErrorCode::FrameDeadline));
        a.shutdown(Shutdown::Write).unwrap();
        let mut remaining = Vec::new();
        b.read_to_end(&mut remaining).unwrap();
        assert!(remaining.is_empty());
        observations.push(observed);
    }
    assert_eq!(observations[0], observations[1]);
}

#[test]
fn os_errors_remain_boxed_io_errors_and_do_not_become_deadline_codes() {
    let mut observations = Vec::new();
    for which in [false, true] {
        let mut observed = Vec::new();
        let (mut a, b) = pair();
        a.set_nonblocking(true).unwrap();
        let error = frame(which, &mut a, future()).unwrap_err();
        assert_eq!(error.kind(), ErrorKind::Transport);
        assert!(error.code().is_none());
        let cause = error
            .source()
            .unwrap()
            .downcast_ref::<std::io::Error>()
            .unwrap();
        assert_eq!(cause.raw_os_error(), Some(11));
        observed.push(error_view(&error));
        a.set_nonblocking(false).unwrap();
        let error = frame(which, &mut a, Instant::now() + Duration::from_millis(50)).unwrap_err();
        assert_eq!(
            error
                .source()
                .unwrap()
                .downcast_ref::<std::io::Error>()
                .unwrap()
                .raw_os_error(),
            Some(11)
        );
        observed.push(error_view(&error));
        a.shutdown(Shutdown::Write).unwrap();
        let error = send(which, &mut a, b"x", future()).unwrap_err();
        assert_eq!(
            error
                .source()
                .unwrap()
                .downcast_ref::<std::io::Error>()
                .unwrap()
                .raw_os_error(),
            Some(32)
        );
        observed.push(error_view(&error));
        drop(b);
        observations.push(observed);
    }
    assert_eq!(observations[0], observations[1]);
}

#[test]
fn exact_read_preserves_partial_buffer_and_final_empty_check() {
    let mut observations = Vec::new();
    for which in [false, true] {
        let mut observed = Vec::new();
        let (mut a, mut b) = pair();
        b.write_all(b"ab").unwrap();
        b.shutdown(Shutdown::Write).unwrap();
        let mut bytes = [0xA5u8; 4];
        let error = exact(which, &mut a, &mut bytes, future()).unwrap_err();
        assert_eq!(bytes, [b'a', b'b', 0xA5, 0xA5]);
        observed.push(error_view(&error));
        exact(which, &mut a, &mut [], future()).unwrap();
        let error = exact(
            which,
            &mut a,
            &mut [],
            Instant::now() - Duration::from_secs(1),
        )
        .unwrap_err();
        observed.push(error_view(&error));
        observations.push(observed);
    }
    assert_eq!(observations[0], observations[1]);
}

#[test]
fn maximum_frame_roundtrip_preserves_allocation_and_payload() {
    for which in [false, true] {
        let (mut a, mut b) = pair();
        let bytes = vec![0x37u8; 2 * 1024 * 1024];
        let task = thread::spawn(move || {
            let mut prefix = [0; 4];
            b.read_exact(&mut prefix).unwrap();
            assert_eq!(u32::from_be_bytes(prefix), 2 * 1024 * 1024);
            let mut got = vec![0; 2 * 1024 * 1024];
            b.read_exact(&mut got).unwrap();
            b.write_all(&prefix).unwrap();
            b.write_all(&got).unwrap();
            got
        });
        send(which, &mut a, &bytes, future()).unwrap();
        let got = frame(which, &mut a, future()).unwrap();
        assert_eq!(got.len(), bytes.len());
        assert_eq!(got.capacity(), bytes.len());
        assert_eq!(got, bytes);
        assert_eq!(task.join().unwrap(), bytes);
    }
}
