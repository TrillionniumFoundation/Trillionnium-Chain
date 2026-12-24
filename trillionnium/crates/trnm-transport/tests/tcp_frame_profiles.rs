//! Public crate integration for the explicitly selected native TCP frame profile.
#![cfg(all(feature = "hia-tcp-frame-native", target_os = "linux"))]

use std::io::{Read, Write};
use std::net::{Shutdown, TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};
use trnm_transport::tcp_frame::{
    read_exact_deadline, read_frame_deadline, write_exact_deadline, write_frame_deadline,
    FrameError,
};
use trnm_transport::MAX_CANDIDATE_PEER_FRAME_BYTES_V0 as MAX_FRAME;

fn pair() -> (TcpStream, TcpStream) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let (server, _) = listener.accept().unwrap();
    (client, server)
}

fn future() -> Instant {
    Instant::now() + Duration::from_secs(5)
}

#[test]
fn fragmented_frames_keep_the_borrowed_socket_usable() {
    let (mut reader, mut writer) = pair();
    let worker = thread::spawn(move || {
        for piece in [&[0u8, 0][..], &[0, 3], b"a", b"bc", &[0, 0, 0, 1], b"z"] {
            writer.write_all(piece).unwrap();
            thread::sleep(Duration::from_millis(10));
        }
        writer
    });
    assert_eq!(read_frame_deadline(&mut reader, future()).unwrap(), b"abc");
    assert_eq!(read_frame_deadline(&mut reader, future()).unwrap(), b"z");
    let mut writer = worker.join().unwrap();
    write_frame_deadline(&mut reader, b"x", future()).unwrap();
    let mut wire = [0; 5];
    writer.read_exact(&mut wire).unwrap();
    assert_eq!(wire, [0, 0, 0, 1, b'x']);
}

#[test]
fn maximum_frame_roundtrip_uses_both_public_native_entries() {
    let (mut reader, mut writer) = pair();
    let payload = vec![0x45; MAX_FRAME];
    let expected = payload.clone();
    let worker = thread::spawn(move || {
        write_frame_deadline(&mut writer, &payload, future()).unwrap();
        writer
    });
    assert_eq!(
        read_frame_deadline(&mut reader, future()).unwrap(),
        expected
    );
    let mut writer = worker.join().unwrap();
    write_frame_deadline(&mut reader, b"after-maximum", future()).unwrap();
    assert_eq!(
        read_frame_deadline(&mut writer, future()).unwrap(),
        b"after-maximum"
    );
}

#[test]
fn raw_exact_io_has_no_frame_prefix_or_frame_size_limit() {
    let (mut reader, mut writer) = pair();
    let payload: Vec<u8> = (0..MAX_FRAME + 257).map(|i| (i % 251) as u8).collect();
    let expected = payload.clone();
    let worker = thread::spawn(move || {
        write_exact_deadline(&mut writer, &payload, future()).unwrap();
        writer.shutdown(Shutdown::Write).unwrap();
    });
    let mut actual = vec![0; expected.len()];
    read_exact_deadline(&mut reader, &mut actual, future()).unwrap();
    assert_eq!(actual, expected);
    let mut trailing = [0; 1];
    assert_eq!(reader.read(&mut trailing).unwrap(), 0);
    worker.join().unwrap();
}

#[test]
fn frame_limits_precede_write_deadlines_without_emitting_bytes() {
    for length in [0, MAX_FRAME + 1] {
        let (mut reader, mut writer) = pair();
        writer.write_all(&(length as u32).to_be_bytes()).unwrap();
        assert!(matches!(
            read_frame_deadline(&mut reader, future()),
            Err(FrameError::Limit)
        ));
    }
    let (mut writer, mut reader) = pair();
    let expired = Instant::now() - Duration::from_millis(5);
    for data in [Vec::new(), vec![0; MAX_FRAME + 1]] {
        assert!(matches!(
            write_frame_deadline(&mut writer, &data, expired),
            Err(FrameError::Limit)
        ));
    }
    assert!(matches!(
        write_frame_deadline(&mut writer, b"valid", expired),
        Err(FrameError::Deadline)
    ));
    assert!(matches!(
        read_frame_deadline(&mut writer, expired),
        Err(FrameError::Deadline)
    ));
    assert!(matches!(
        write_exact_deadline(&mut writer, &[], expired),
        Err(FrameError::Deadline)
    ));
    assert!(matches!(
        read_exact_deadline(&mut writer, &mut [], expired),
        Err(FrameError::Deadline)
    ));
    writer.shutdown(Shutdown::Write).unwrap();
    let mut wire = Vec::new();
    reader.read_to_end(&mut wire).unwrap();
    assert!(wire.is_empty());
}

#[test]
fn incomplete_prefix_and_body_preserve_eof() {
    for bytes in [vec![], vec![0, 0], vec![0, 0, 0, 2, b'a']] {
        let (mut reader, mut writer) = pair();
        writer.write_all(&bytes).unwrap();
        writer.shutdown(Shutdown::Write).unwrap();
        assert!(matches!(
            read_frame_deadline(&mut reader, future()),
            Err(FrameError::Eof)
        ));
    }
}

#[test]
fn nonblocking_would_block_retains_raw_os_error() {
    let (mut reader, _writer) = pair();
    reader.set_nonblocking(true).unwrap();
    match read_frame_deadline(&mut reader, future()) {
        Err(FrameError::Io(error)) => assert_eq!(error.raw_os_error(), Some(11)),
        value => panic!("expected raw EAGAIN, got {value:?}"),
    }
}

#[test]
fn closed_write_half_returns_epipe() {
    let (mut writer, _reader) = pair();
    writer.shutdown(Shutdown::Write).unwrap();
    match write_frame_deadline(&mut writer, b"x", future()) {
        Err(FrameError::Io(error)) => assert_eq!(error.raw_os_error(), Some(32)),
        value => panic!("expected raw EPIPE, got {value:?}"),
    }
}

#[test]
fn blocking_timeout_and_slow_input_keep_the_absolute_budget() {
    let (mut reader, _writer) = pair();
    let start = Instant::now();
    match read_frame_deadline(&mut reader, start + Duration::from_millis(60)) {
        Err(FrameError::Io(error)) => assert_eq!(error.raw_os_error(), Some(11)),
        value => panic!("expected socket timeout EAGAIN, got {value:?}"),
    }
    assert!(start.elapsed() < Duration::from_millis(500));
    let (mut reader, mut writer) = pair();
    let worker = thread::spawn(move || {
        writer.write_all(&1000u32.to_be_bytes()).unwrap();
        for _ in 0..40 {
            if writer.write_all(b"x").is_err() {
                break;
            }
            thread::sleep(Duration::from_millis(20));
        }
    });
    let start = Instant::now();
    let result = read_frame_deadline(&mut reader, start + Duration::from_millis(100));
    assert!(matches!(
        result,
        Err(FrameError::Deadline) | Err(FrameError::Io(_))
    ));
    assert!(start.elapsed() < Duration::from_millis(500));
    drop(reader);
    worker.join().unwrap();
}
