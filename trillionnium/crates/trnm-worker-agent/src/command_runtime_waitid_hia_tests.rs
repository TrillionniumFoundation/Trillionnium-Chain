use super::*;
use rustix::process::{getpid, pidfd_open, waitid, PidfdFlags, WaitId, WaitIdOptions};
use std::{
    fs::File,
    os::fd::{AsFd, AsRawFd},
    process::{Child, Command, Stdio},
    sync::atomic::Ordering,
    time::Duration,
};

#[cfg(target_arch = "aarch64")]
const TEST_PYTHON: &str = "/usr/bin/python3";
#[cfg(not(target_arch = "aarch64"))]
const TEST_PYTHON: &str = "/usr/bin/python3.12";

#[cfg(target_arch = "aarch64")]
const TEST_SYSCALL_NUMBER: u32 = 95;
#[cfg(not(target_arch = "aarch64"))]
const TEST_SYSCALL_NUMBER: u32 = 247;

fn paused_child(code: u8) -> Child {
    Command::new(TEST_PYTHON)
        .args([
            "-c",
            &format!("import sys; sys.stdin.buffer.read(); sys.exit({code})"),
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap()
}

fn released(child: &mut Child) -> Pid {
    drop(child.stdin.take());
    let pid = Pid::from_child(child);
    assert!(waitid(
        WaitId::Pid(pid),
        WaitIdOptions::EXITED | WaitIdOptions::NOWAIT
    )
    .unwrap()
    .is_some());
    pid
}

#[test]
fn native_waitid_protocol_and_errno_domain() {
    for (mode, id, expected) in [
        (0, 1, [1, 1, 1, 0x0100_0005]),
        (0, i32::MAX as u32, [1, 1, i32::MAX as u64, 0x0100_0005]),
        (1, 0, [1, 3, 0, 5]),
        (1, i32::MAX as u32, [1, 3, i32::MAX as u64, 5]),
    ] {
        assert_eq!(step(&frame(mode, id)), expected);
    }
    let mut input = frame(0, 1);
    input[4..8].copy_from_slice(&1u32.to_le_bytes());
    // rustix 1.1.6 classifies si_pid, not si_signo, uid or exit code.
    input[32..].fill(0xa5);
    input[48..52].fill(0);
    assert_eq!(step(&input), [0, 0, 0, 0]);
    input[32..].fill(0);
    for pid in [1u32, i32::MAX as u32, u32::MAX] {
        input[48..52].copy_from_slice(&pid.to_le_bytes());
        assert_eq!(step(&input), [0, 1, 0, 0]);
    }
    for errno in 1i64..=4095 {
        input[24..32].copy_from_slice(&(-errno).to_le_bytes());
        assert_eq!(step(&input), [2, errno as u64, 0, 0]);
    }
    let mut malformed = vec![frame(0, 0), frame(0, 0x8000_0000), frame(2, 1)];
    let mut dirty = frame(1, 0);
    dirty[159] = 1;
    malformed.push(dirty);
    let mut reserved = frame(1, 0);
    reserved[23] = 1;
    malformed.push(reserved);
    for returned in [1i64, -4096, i64::MIN] {
        let mut bad = frame(0, 1);
        bad[4..8].copy_from_slice(&1u32.to_le_bytes());
        bad[24..32].copy_from_slice(&returned.to_le_bytes());
        malformed.push(bad);
    }
    for data in malformed {
        let mut output = [0xa5; 48];
        let mut scratch = [0x7d; 17];
        let status = unsafe {
            trnm_worker_waitid_step_hia_v1(
                data.as_ptr(),
                data.len(),
                output.as_mut_ptr().add(8),
                32,
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(status, u32::MAX);
        assert_eq!(output, [0xa5; 48]);
        assert_eq!(scratch, [0x7d; 17]);
    }
    for capacity in [0, 31, 32, 48] {
        let data = frame(0, 7);
        let mut output = [0xa5; 64];
        let mut scratch = [0x7d; 17];
        let status = unsafe {
            trnm_worker_waitid_step_hia_v1(
                data.as_ptr(),
                data.len(),
                output.as_mut_ptr().add(8),
                capacity,
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(status, if capacity < 32 { u32::MAX - 1 } else { 0 });
        assert_eq!(&output[..8], &[0xa5; 8]);
        assert_eq!(&output[40..], &[0xa5; 24]);
        if capacity < 32 {
            assert_eq!(output, [0xa5; 64]);
        }
        assert_eq!(scratch, [0x7d; 17]);
    }
}

#[test]
fn native_waitid_leader_nowait_keeps_owner_and_foreign_child() {
    let mut first = paused_child(7);
    let mut unrelated = paused_child(9);
    let pid = Pid::from_child(&first);
    assert_eq!(observe_leader(pid), Ok(false));
    assert!(waitid(
        WaitId::Pid(pid),
        WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
    )
    .unwrap()
    .is_none());
    let other = released(&mut unrelated);
    released(&mut first);
    for _ in 0..3 {
        assert_eq!(observe_leader(pid), Ok(true));
        assert!(waitid(
            WaitId::Pid(pid),
            WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
        )
        .unwrap()
        .is_some());
    }
    assert_eq!(first.wait().unwrap().code(), Some(7));
    assert_eq!(observe_leader(pid), Err(io::Errno::CHILD));
    assert!(waitid(
        WaitId::Pid(other),
        WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
    )
    .unwrap()
    .is_some());
    assert_eq!(unrelated.wait().unwrap().code(), Some(9));
}

#[test]
fn native_waitid_pidfd_consumption_and_borrowed_lifetime() {
    for native in [false, true] {
        let mut child = paused_child(4);
        let descriptor = pidfd_open(Pid::from_child(&child), PidfdFlags::empty()).unwrap();
        let flags = rustix::io::fcntl_getfd(&descriptor).unwrap();
        if native {
            reap_adopted(descriptor.as_fd()).unwrap();
        } else {
            assert!(waitid(
                WaitId::PidFd(descriptor.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG,
            )
            .unwrap()
            .is_none());
        }
        released(&mut child);
        if native {
            reap_adopted(descriptor.as_fd()).unwrap();
        } else {
            assert!(waitid(
                WaitId::PidFd(descriptor.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG,
            )
            .unwrap()
            .is_some());
        }
        assert_eq!(rustix::io::fcntl_getfd(&descriptor).unwrap(), flags);
        assert_eq!(reap_adopted(descriptor.as_fd()), Err(io::Errno::CHILD));
        assert_eq!(child.wait().unwrap_err().raw_os_error(), Some(10));
        assert!(descriptor.as_raw_fd() >= 0);
    }
    let file = File::open("/dev/null").unwrap();
    let expected = waitid(
        WaitId::PidFd(file.as_fd()),
        WaitIdOptions::EXITED | WaitIdOptions::NOHANG,
    )
    .map(|_| ());
    assert!(expected.is_err());
    assert_eq!(reap_adopted(file.as_fd()), expected);
    let descriptor = pidfd_open(getpid(), PidfdFlags::empty()).unwrap();
    let expected = waitid(
        WaitId::PidFd(descriptor.as_fd()),
        WaitIdOptions::EXITED | WaitIdOptions::NOHANG,
    )
    .map(|_| ());
    assert_eq!(reap_adopted(descriptor.as_fd()), expected);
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
unsafe extern "C" {
    fn prctl(operation: i32, ...) -> i32;
}

fn fault_waitid(errno: u32) {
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
            value: TEST_SYSCALL_NUMBER,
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
fn native_waitid_fault_child() {
    let Ok(value) = std::env::var("TRNM_WORKER_WAITID_FAULT") else {
        return;
    };
    let errno: u32 = value.parse().unwrap();
    assert!([1, 4, 5, 10, 11, 13, 38, 4095].contains(&errno));
    let file = File::open("/dev/null").unwrap();
    let pid = getpid();
    fault_waitid(errno);
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let expected = waitid(
        WaitId::Pid(pid),
        WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
    )
    .map(|value| value.is_some());
    assert_eq!(observe_leader(pid), expected);
    assert_eq!(reap_adopted(file.as_fd()), expected.map(|_| ()));
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 2);
    let error: anyhow::Error = expected.unwrap_err().into();
    assert_eq!(
        error.downcast_ref::<io::Errno>().unwrap().raw_os_error(),
        errno as i32
    );
    assert!(error.downcast_ref::<std::io::Error>().is_none());
}

#[test]
fn native_waitid_real_errno_does_not_retry_or_retype() {
    let exe = std::env::current_exe().unwrap();
    for errno in [1, 4, 5, 10, 11, 13, 38, 4095] {
        let output = Command::new(&exe)
            .args([
                "--exact",
                "command_runtime_exec::native_wait::tests::native_waitid_fault_child",
                "--nocapture",
                "--test-threads=1",
            ])
            .env("TRNM_WORKER_WAITID_FAULT", errno.to_string())
            .output()
            .unwrap();
        assert!(output.status.success(), "errno {errno}: {output:?}");
        let text = String::from_utf8(output.stdout).unwrap();
        assert!(text.contains("1 passed; 0 failed"), "{text}");
    }
}

#[test]
fn native_waitid_is_selected_in_the_actual_collector() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let output = super::super::run_command_with_timeout(
        "/bin/sh",
        &[
            "-c".into(),
            "printf bounded; printf diagnostics >&2; exit 7".into(),
        ],
        &[],
        Duration::from_secs(4),
    )
    .unwrap();
    assert_eq!(output.status.code(), Some(7));
    assert_eq!(output.stdout, b"bounded");
    assert_eq!(output.stderr, b"diagnostics");
    assert!(NATIVE_CALLS.load(Ordering::Relaxed) > before);
}
