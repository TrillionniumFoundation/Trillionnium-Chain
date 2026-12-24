use super::*;
use rustix::process::{getpid, pidfd_open, waitid, PidfdFlags, WaitId, WaitIdOptions};
use std::{
    os::fd::{AsFd, AsRawFd},
    process::{Child, Command, Stdio},
    sync::atomic::Ordering,
    time::Duration,
};

unsafe extern "C" {
    fn close(descriptor: i32) -> i32;
    fn fcntl(descriptor: i32, operation: i32, ...) -> i32;
    fn prctl(operation: i32, ...) -> i32;
}
fn fd_count() -> usize {
    std::fs::read_dir("/proc/self/fd").unwrap().count()
}
fn paused_child() -> Child {
    Command::new("/usr/bin/python3.12")
        .args(["-c", "import sys; sys.stdin.buffer.read(); sys.exit(5)"])
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap()
}
fn acquire(pid: Pid, native: bool) -> io::Result<OwnedFd> {
    if native {
        open_owned(pid)
    } else {
        pidfd_open(pid, PidfdFlags::empty())
    }
}

#[test]
fn native_pidfd_protocol_and_errno_domain() {
    for pid in [1, i32::MAX as u32, 0x8000_0000, u32::MAX] {
        assert_eq!(step(&frame(pid)), [1, pid as u64, 0]);
    }
    let mut response = frame(1);
    response[4..8].copy_from_slice(&1u32.to_le_bytes());
    for descriptor in [0i64, 1, i32::MAX as i64] {
        response[16..24].copy_from_slice(&descriptor.to_le_bytes());
        assert_eq!(step(&response), [0, descriptor as u64, 0]);
    }
    for errno in 1i64..=4095 {
        response[16..24].copy_from_slice(&(-errno).to_le_bytes());
        assert_eq!(step(&response), [2, errno as u64, 0]);
    }
    let mut malformed = vec![frame(0)];
    for at in [0usize, 4, 12, 16, 24, 31] {
        let mut value = frame(1);
        value[at] = if at == 4 { 2 } else { 0xff };
        malformed.push(value);
    }
    for value in [2147483648i64, -4096, i64::MIN] {
        let mut data = frame(1);
        data[4..8].copy_from_slice(&1u32.to_le_bytes());
        data[16..24].copy_from_slice(&value.to_le_bytes());
        malformed.push(data);
    }
    for input in malformed {
        let mut out = [0xa5; 48];
        let mut scratch = [0x7d; 17];
        let code = unsafe {
            trnm_worker_pidfd_step_hia_v1(
                input.as_ptr(),
                input.len(),
                out.as_mut_ptr().add(8),
                24,
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(code, u32::MAX);
        assert_eq!(out, [0xa5; 48]);
        assert_eq!(scratch, [0x7d; 17]);
    }
    for length in [0, 31, 32, 33] {
        for capacity in [0, 23, 24, 40] {
            let input = frame(9);
            let mut out = [0xa5; 64];
            let mut scratch = [0x7d; 17];
            let code = unsafe {
                trnm_worker_pidfd_step_hia_v1(
                    input.as_ptr(),
                    length,
                    out.as_mut_ptr().add(8),
                    capacity,
                    scratch.as_mut_ptr(),
                    scratch.len(),
                )
            };
            let expected = if length != 32 {
                u32::MAX
            } else if capacity < 24 {
                u32::MAX - 1
            } else {
                0
            };
            assert_eq!(code, expected);
            assert_eq!(&out[..8], &[0xa5; 8]);
            assert_eq!(&out[32..], &[0xa5; 32]);
            if code != 0 {
                assert_eq!(out, [0xa5; 64]);
            }
            assert_eq!(scratch, [0x7d; 17]);
        }
    }
}

#[test]
fn native_pidfd_real_owner_flags_drop_and_child_identity() {
    for native in [false, true] {
        let before = fd_count();
        let fd = acquire(getpid(), native).unwrap();
        let raw = fd.as_raw_fd();
        assert!(rustix::io::fcntl_getfd(&fd)
            .unwrap()
            .contains(rustix::io::FdFlags::CLOEXEC));
        assert_eq!(fd_count(), before + 1);
        assert_eq!(
            waitid(
                WaitId::PidFd(fd.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
            )
            .map(|_| ()),
            Err(io::Errno::CHILD)
        );
        drop(fd);
        assert_eq!(unsafe { fcntl(raw, 1) }, -1);
        assert_eq!(std::io::Error::last_os_error().raw_os_error(), Some(9));
        assert_eq!(fd_count(), before);

        let mut child = paused_child();
        let fd = acquire(Pid::from_child(&child), native).unwrap();
        let flags = rustix::io::fcntl_getfd(&fd).unwrap();
        assert!(waitid(
            WaitId::PidFd(fd.as_fd()),
            WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
        )
        .unwrap()
        .is_none());
        drop(child.stdin.take());
        assert!(waitid(
            WaitId::PidFd(fd.as_fd()),
            WaitIdOptions::EXITED | WaitIdOptions::NOWAIT
        )
        .unwrap()
        .is_some());
        assert_eq!(child.wait().unwrap().code(), Some(5));
        assert_eq!(rustix::io::fcntl_getfd(&fd).unwrap(), flags);
        assert_eq!(
            waitid(
                WaitId::PidFd(fd.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
            )
            .map(|_| ()),
            Err(io::Errno::CHILD)
        );
        drop(fd);
        assert_eq!(fd_count(), before);
    }
}

#[repr(C)]
struct Filter {
    code: u16,
    jt: u8,
    jf: u8,
    value: u32,
}
#[repr(C)]
struct FilterProgram {
    length: u16,
    filter: *const Filter,
}
fn fault_pidfd(errno: u32) {
    let filters = [
        Filter {
            code: 0x20,
            jt: 0,
            jf: 0,
            value: 0,
        },
        Filter {
            code: 0x15,
            jt: 0,
            jf: 1,
            value: 434,
        },
        Filter {
            code: 0x06,
            jt: 0,
            jf: 0,
            value: 0x50000 | errno,
        },
        Filter {
            code: 0x06,
            jt: 0,
            jf: 0,
            value: 0x7fff0000,
        },
    ];
    let program = FilterProgram {
        length: filters.len() as u16,
        filter: filters.as_ptr(),
    };
    unsafe {
        assert_eq!(prctl(38, 1usize, 0usize, 0usize, 0usize), 0);
        assert_eq!(
            prctl(22, 2usize, &program as *const FilterProgram, 0usize, 0usize),
            0
        );
    }
}
#[test]
fn native_pidfd_fault_child() {
    let Ok(value) = std::env::var("TRNM_WORKER_PIDFD_FAULT") else {
        return;
    };
    let errno: u32 = value.parse().unwrap();
    assert!([1, 4, 5, 9, 11, 24, 38, 4095].contains(&errno));
    let pid = getpid();
    let descriptors = fd_count();
    fault_pidfd(errno);
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let expected = pidfd_open(pid, PidfdFlags::empty()).map(drop);
    let actual = open_owned(pid).map(drop);
    assert_eq!(actual, expected);
    assert_eq!(actual.unwrap_err().raw_os_error(), errno as i32);
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 1);
    assert_eq!(fd_count(), descriptors);
    let error: anyhow::Error = actual.unwrap_err().into();
    assert_eq!(
        error.downcast_ref::<io::Errno>().unwrap().raw_os_error(),
        errno as i32
    );
    assert!(error.downcast_ref::<std::io::Error>().is_none());
}
#[test]
fn native_pidfd_real_errno_is_single_call_without_fd_leak() {
    let exe = std::env::current_exe().unwrap();
    for errno in [1, 4, 5, 9, 11, 24, 38, 4095] {
        let output = Command::new(&exe)
            .args([
                "--exact",
                "command_runtime_exec::native_pidfd::tests::native_pidfd_fault_child",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("TRNM_WORKER_PIDFD_FAULT", errno.to_string())
            .output()
            .unwrap();
        assert!(output.status.success(), "errno {errno}: {output:?}");
        assert!(String::from_utf8(output.stdout)
            .unwrap()
            .contains("1 passed; 0 failed"));
    }
}
#[test]
fn native_pidfd_zero_descriptor_child() {
    if std::env::var_os("TRNM_WORKER_PIDFD_ZERO").is_none() {
        return;
    }
    assert_eq!(unsafe { close(0) }, 0);
    for native in [false, true] {
        let fd = acquire(getpid(), native).unwrap();
        assert_eq!(fd.as_raw_fd(), 0);
        assert!(rustix::io::fcntl_getfd(&fd)
            .unwrap()
            .contains(rustix::io::FdFlags::CLOEXEC));
        drop(fd);
        assert_eq!(unsafe { fcntl(0, 1) }, -1);
        assert_eq!(std::io::Error::last_os_error().raw_os_error(), Some(9));
    }
}
#[test]
fn native_pidfd_zero_is_owned_and_closed_once() {
    let output = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "command_runtime_exec::native_pidfd::tests::native_pidfd_zero_descriptor_child",
            "--nocapture",
            "--test-threads=1",
        ])
        .env("TRNM_WORKER_PIDFD_ZERO", "1")
        .output()
        .unwrap();
    assert!(output.status.success(), "{output:?}");
    assert!(String::from_utf8(output.stdout)
        .unwrap()
        .contains("1 passed; 0 failed"));
}
#[test]
fn native_pidfd_is_selected_in_actual_collector_installation() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    #[cfg(all(feature = "worker-native-owner-candidate", worker_native_owner_hia))]
    let owner_before = super::super::native_owner::INSTALL_CALLS.load(Ordering::Relaxed);
    let output = super::super::run_command_with_timeout(
        "/bin/sh",
        &[
            "-c".into(),
            "printf pidfd; printf retained >&2; exit 7".into(),
        ],
        &[],
        Duration::from_secs(4),
    )
    .unwrap();
    assert_eq!(output.status.code(), Some(7));
    assert_eq!(output.stdout, b"pidfd");
    assert_eq!(output.stderr, b"retained");
    #[cfg(not(all(feature = "worker-native-owner-candidate", worker_native_owner_hia)))]
    assert!(NATIVE_CALLS.load(Ordering::Relaxed) > before);
    #[cfg(all(feature = "worker-native-owner-candidate", worker_native_owner_hia))]
    {
        // The complete native owner now performs its own exact self-pidfd
        // capability probe. The standalone leaf must not add a second probe.
        assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed), before);
        assert_eq!(
            super::super::native_owner::INSTALL_CALLS.load(Ordering::Relaxed),
            owner_before + 1
        );
    }
}
