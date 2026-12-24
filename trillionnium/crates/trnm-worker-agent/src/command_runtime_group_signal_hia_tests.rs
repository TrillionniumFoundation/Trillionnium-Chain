use super::*;
use rustix::process::{
    getpid, kill_process_group, pidfd_open, waitid, PidfdFlags, Signal, WaitId, WaitIdOptions,
};
use std::{
    os::{
        fd::AsFd,
        unix::process::{CommandExt, ExitStatusExt},
    },
    process::{Child, Command, Stdio},
    sync::atomic::Ordering,
    time::Duration,
};
use wait_timeout::ChildExt;

unsafe extern "C" {
    fn prctl(operation: i32, ...) -> i32;
}
fn fd_count() -> usize {
    std::fs::read_dir("/proc/self/fd").unwrap().count()
}
fn send(group: Pid, native: bool) -> io::Result<()> {
    if native {
        kill_group(group)
    } else {
        kill_process_group(group, Signal::KILL)
    }
}
struct OwnedChild(Child);
impl Drop for OwnedChild {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}
fn spawn_owned(group: i32) -> OwnedChild {
    OwnedChild(
        Command::new("/usr/bin/python3.12")
            .args(["-c", "import sys; sys.stdin.buffer.read(); sys.exit(7)"])
            .process_group(group)
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .unwrap(),
    )
}
fn finish(child: &mut OwnedChild) -> std::process::ExitStatus {
    child
        .0
        .wait_timeout(Duration::from_secs(3))
        .unwrap()
        .expect("created child must finish")
}

#[test]
fn native_group_signal_protocol_and_errno_domain() {
    for group in [1u32, 2, 9, i32::MAX as u32, 0x8000_0000, u32::MAX] {
        let expected = (group as i32).wrapping_neg() as i64 as u64;
        assert_eq!(step(&frame(group)), [1, expected, 9]);
    }
    let mut response = frame(9);
    response[4..8].copy_from_slice(&1u32.to_le_bytes());
    assert_eq!(step(&response), [0, 0, 0]);
    for errno in 1i64..=4095 {
        response[16..24].copy_from_slice(&(-errno).to_le_bytes());
        assert_eq!(step(&response), [2, errno as u64, 0]);
    }
    let mut malformed = vec![frame(0)];
    for at in [0usize, 4, 12, 16, 24, 31] {
        let mut input = frame(9);
        input[at] = if at == 4 { 2 } else { 0xff };
        malformed.push(input);
    }
    for value in [1i64, i32::MAX as i64, i64::MAX, -4096, i64::MIN] {
        let mut input = frame(9);
        input[4..8].copy_from_slice(&1u32.to_le_bytes());
        input[16..24].copy_from_slice(&value.to_le_bytes());
        malformed.push(input);
    }
    for input in malformed {
        let mut out = [0xa5; 48];
        let mut scratch = [0x7d; 17];
        let code = unsafe {
            trnm_worker_group_signal_step_hia_v1(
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
                trnm_worker_group_signal_step_hia_v1(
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
fn owned_group_case(native: bool, exited_leader: bool) {
    let original_fds = fd_count();
    {
        let mut leader = spawn_owned(0);
        let group = Pid::from_child(&leader.0);
        let mut member = spawn_owned(group.as_raw_nonzero().get());
        let mut sentinel = spawn_owned(0);
        let leader_fd = pidfd_open(group, PidfdFlags::empty()).unwrap();
        let member_fd = pidfd_open(Pid::from_child(&member.0), PidfdFlags::empty()).unwrap();
        let old_flags = [
            rustix::io::fcntl_getfd(&leader_fd).unwrap(),
            rustix::io::fcntl_getfd(&member_fd).unwrap(),
        ];
        if exited_leader {
            drop(leader.0.stdin.take());
            assert!(waitid(
                WaitId::PidFd(leader_fd.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOWAIT
            )
            .unwrap()
            .is_some());
        }
        let before_fds = fd_count();
        let before_calls = NATIVE_CALLS.load(Ordering::Relaxed);
        send(group, native).unwrap();
        assert_eq!(
            NATIVE_CALLS.load(Ordering::Relaxed) - before_calls,
            usize::from(native)
        );
        assert_eq!(fd_count(), before_fds);
        assert_eq!(rustix::io::fcntl_getfd(&leader_fd).unwrap(), old_flags[0]);
        assert_eq!(rustix::io::fcntl_getfd(&member_fd).unwrap(), old_flags[1]);
        let leader_status = finish(&mut leader);
        if exited_leader {
            assert_eq!(leader_status.code(), Some(7));
        } else {
            assert_eq!(leader_status.signal(), Some(9));
        }
        assert_eq!(finish(&mut member).signal(), Some(9));
        assert!(
            sentinel.0.try_wait().unwrap().is_none(),
            "separately created group was signaled"
        );
        drop(sentinel.0.stdin.take());
        assert_eq!(finish(&mut sentinel).code(), Some(7));
    }
    assert_eq!(fd_count(), original_fds);
}
#[test]
fn native_group_signal_targets_created_group_and_preserves_owners() {
    for native in [false, true] {
        owned_group_case(native, false);
    }
}
#[test]
fn native_group_signal_retains_exited_leader_cleanup_semantics() {
    for native in [false, true] {
        owned_group_case(native, true);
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
fn fault_kill(errno: u32) {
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
            value: 62,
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
fn native_group_signal_fault_child() {
    let Ok(value) = std::env::var("TRNM_WORKER_GROUP_SIGNAL_FAULT") else {
        return;
    };
    let errno: u32 = value.parse().unwrap();
    assert!([1, 3, 4, 5, 11, 22, 38, 4095].contains(&errno));
    let group = getpid(); // This exact test process was created in its own group.
    let descriptors = fd_count();
    fault_kill(errno); // Every signal is rejected by the kernel before delivery.
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let expected = kill_process_group(group, Signal::KILL);
    let actual = kill_group(group);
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
fn native_group_signal_errno_is_single_call_and_typed() {
    let exe = std::env::current_exe().unwrap();
    for errno in [1, 3, 4, 5, 11, 22, 38, 4095] {
        let output = Command::new(&exe)
            .args([
                "--exact",
                "command_runtime_exec::native_group_signal::tests::native_group_signal_fault_child",
                "--nocapture",
                "--test-threads=1",
            ])
            .process_group(0)
            .env("TRNM_WORKER_GROUP_SIGNAL_FAULT", errno.to_string())
            .output()
            .unwrap();
        assert!(output.status.success(), "errno {errno}: {output:?}");
        assert!(String::from_utf8(output.stdout)
            .unwrap()
            .contains("1 passed; 0 failed"));
    }
}
#[test]
fn native_group_signal_is_selected_once_in_actual_collector_cleanup() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let output = super::super::run_command_with_timeout(
        "/bin/sh",
        &[
            "-c".into(),
            "printf group; printf retained >&2; exit 7".into(),
        ],
        &[],
        Duration::from_secs(4),
    )
    .unwrap();
    assert_eq!(output.status.code(), Some(7));
    assert_eq!(output.stdout, b"group");
    assert_eq!(output.stderr, b"retained");
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 1);
}

#[test]
fn actual_runtime_frontends_share_this_native_collector() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let transaction = crate::run_adapter_with_retry_bounded(
        "/usr/bin/python3.12 -c 'print(\"tx_hash=0123abcd\")'",
        &[],
        0,
        0,
        Duration::from_secs(4),
    )
    .unwrap();
    assert!(transaction.ok);
    assert_eq!(transaction.tx_hash.as_deref(), Some("0123abcd"));
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 1);
    let response = crate::run_llm_adapter_once(
        "/usr/bin/python3.12 -c 'import json;print(json.dumps({\"output_text\":\"actual\"}))'",
        "",
        Duration::from_secs(4),
        &crate::proof_adapter::StandardProofAdapter,
    )
    .unwrap();
    assert_eq!(response.output_text, "actual");
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 2);
}
