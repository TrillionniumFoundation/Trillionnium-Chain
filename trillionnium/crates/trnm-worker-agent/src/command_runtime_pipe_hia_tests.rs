use super::*;
use std::io::{Read, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

fn command(script: &str) -> std::process::Child {
    Command::new("/usr/bin/python3")
        .args(["-c", script])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap()
}
fn original_drain<R: Read>(
    pipe: &mut Option<R>,
    bytes: &mut Vec<u8>,
    remaining: &mut usize,
) -> Result<bool> {
    let Some(reader) = pipe.as_mut() else {
        return Ok(false);
    };
    let mut progressed = false;
    let mut buffer = [0u8; 8192];
    for _ in 0..8 {
        match reader.read(&mut buffer) {
            Ok(0) => {
                *pipe = None;
                return Ok(true);
            }
            Ok(n) => {
                anyhow::ensure!(
                    n <= *remaining,
                    "worker adapter output limit exceeded ({} bytes)",
                    super::super::MAX_OUTPUT_BYTES
                );
                *remaining -= n;
                bytes.extend_from_slice(&buffer[..n]);
                progressed = true;
            }
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => break,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e.into()),
        }
    }
    Ok(progressed)
}

#[test]
fn nonblocking_preserves_flags_fd_ownership_and_rustix_error_type() {
    let mut child = command("import sys; sys.stdin.buffer.read()");
    let pipe = child.stdout.take().unwrap();
    let fd = pipe.as_raw_fd();
    let flags = rustix::fs::fcntl_getfl(&pipe).unwrap();
    nonblocking(&pipe).unwrap();
    assert_eq!(
        rustix::fs::fcntl_getfl(&pipe).unwrap(),
        flags | rustix::fs::OFlags::NONBLOCK
    );
    nonblocking(&pipe).unwrap();
    assert_eq!(
        rustix::fs::fcntl_getfl(&pipe).unwrap(),
        flags | rustix::fs::OFlags::NONBLOCK
    );
    assert_eq!(pipe.as_raw_fd(), fd);
    let only_path = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(0x200000)
        .open("/dev/null")
        .unwrap();
    let native = nonblocking(&only_path).unwrap_err();
    let original = rustix::fs::fcntl_setfl(
        &only_path,
        rustix::fs::fcntl_getfl(&only_path).unwrap() | rustix::fs::OFlags::NONBLOCK,
    )
    .unwrap_err();
    assert_eq!(native.downcast_ref::<rustix::io::Errno>(), Some(&original));
    assert!(native.downcast_ref::<io::Error>().is_none());
    drop(child.stdin.take());
    child.wait().unwrap();
}

#[test]
fn empty_pipe_progress_append_and_original_eof_drop() {
    let script = "import os,sys\nsys.stdin.buffer.read(1)\nos.write(1,bytes(range(256))*47)\nsys.stdin.buffer.read(1)\n";
    for selected in [false, true] {
        let mut child = command(script);
        let mut pipe = child.stdout.take();
        let fd = pipe.as_ref().unwrap().as_raw_fd();
        if selected {
            nonblocking(pipe.as_ref().unwrap()).unwrap();
        } else {
            rustix::fs::fcntl_setfl(
                pipe.as_ref().unwrap(),
                rustix::fs::fcntl_getfl(pipe.as_ref().unwrap()).unwrap()
                    | rustix::fs::OFlags::NONBLOCK,
            )
            .unwrap();
        }
        let mut bytes = vec![0x5a; 3];
        let mut remaining = 8 * 1024 * 1024;
        let cap = bytes.capacity();
        let ptr = bytes.as_ptr();
        let result = if selected {
            drain(&mut pipe, &mut bytes, &mut remaining)
        } else {
            original_drain(&mut pipe, &mut bytes, &mut remaining)
        };
        assert!(!result.unwrap());
        assert_eq!(bytes, [0x5a; 3]);
        assert_eq!(bytes.capacity(), cap);
        assert_eq!(bytes.as_ptr(), ptr);
        assert_eq!(remaining, 8 * 1024 * 1024);
        assert!(pipe.is_some());
        child.stdin.as_mut().unwrap().write_all(b"a").unwrap();
        let deadline = Instant::now() + Duration::from_secs(5);
        while bytes.len() < 3 + 256 * 47 {
            assert!(Instant::now() < deadline);
            if selected {
                drain(&mut pipe, &mut bytes, &mut remaining).unwrap();
            } else {
                original_drain(&mut pipe, &mut bytes, &mut remaining).unwrap();
            }
            std::thread::yield_now();
        }
        assert!(pipe.is_some());
        assert_eq!(remaining, 8 * 1024 * 1024 - 256 * 47);
        assert_eq!(
            &bytes[3..],
            (0u8..=255).cycle().take(256 * 47).collect::<Vec<_>>()
        );
        child.stdin.as_mut().unwrap().write_all(b"b").unwrap();
        child.wait().unwrap();
        let eof = if selected {
            drain(&mut pipe, &mut bytes, &mut remaining)
        } else {
            original_drain(&mut pipe, &mut bytes, &mut remaining)
        };
        assert!(eof.unwrap());
        assert!(pipe.is_none());
        assert_eq!(unsafe { trnm_worker_pipe_fcntl_once_v1(fd, 1, 0) }, -9);
        let absent = if selected {
            drain(&mut pipe, &mut bytes, &mut remaining)
        } else {
            original_drain(&mut pipe, &mut bytes, &mut remaining)
        };
        assert!(!absent.unwrap());
    }
}

#[test]
fn limit_consumes_read_but_preserves_vec_budget_and_owner() {
    for selected in [false, true] {
        let mut child = command("import os; os.write(1,b'0123456789abcdef')");
        let mut pipe = child.stdout.take();
        child.wait().unwrap();
        nonblocking(pipe.as_ref().unwrap()).unwrap();
        let mut bytes = vec![0x5a, 0x5b];
        let mut remaining = 3;
        let before = (bytes.as_ptr(), bytes.capacity());
        let error = if selected {
            drain(&mut pipe, &mut bytes, &mut remaining)
        } else {
            original_drain(&mut pipe, &mut bytes, &mut remaining)
        }
        .unwrap_err();
        assert_eq!(
            error.to_string(),
            "worker adapter output limit exceeded (8388608 bytes)"
        );
        assert_eq!(bytes, [0x5a, 0x5b]);
        assert_eq!(remaining, 3);
        assert!(pipe.is_some());
        assert_eq!((bytes.as_ptr(), bytes.capacity()), before);
        let mut tail = Vec::new();
        pipe.as_mut().unwrap().read_to_end(&mut tail).unwrap();
        assert!(tail.is_empty());
    }
}

#[test]
fn stdout_limit_does_not_read_stderr_and_shared_budget_matches() {
    for selected in [false, true] {
        let mut child =
            command("import os; os.write(1,b'0123456789abcdef'); os.write(2,b'untouched-stderr')");
        let mut stdout = child.stdout.take();
        let mut stderr = child.stderr.take();
        child.wait().unwrap();
        nonblocking(stdout.as_ref().unwrap()).unwrap();
        nonblocking(stderr.as_ref().unwrap()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let mut budget = 3;
        let collected = (|| -> Result<()> {
            if selected {
                drain(&mut stdout, &mut out, &mut budget)?;
                drain(&mut stderr, &mut err, &mut budget)?;
            } else {
                original_drain(&mut stdout, &mut out, &mut budget)?;
                original_drain(&mut stderr, &mut err, &mut budget)?;
            }
            Ok(())
        })();
        assert_eq!(
            collected.unwrap_err().to_string(),
            "worker adapter output limit exceeded (8388608 bytes)"
        );
        assert!(out.is_empty() && err.is_empty());
        assert_eq!(budget, 3);
        assert!(stdout.is_some() && stderr.is_some());
        stderr.as_mut().unwrap().read_to_end(&mut err).unwrap();
        assert_eq!(err, b"untouched-stderr");
    }
}
