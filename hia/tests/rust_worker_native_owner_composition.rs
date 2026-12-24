use super::*;
use std::{
    os::unix::process::CommandExt,
    process::{Command, Stdio},
    sync::atomic::Ordering,
    time::Duration,
};
unsafe extern "C" {
    fn prctl(option: i32, ...) -> i32;
}
#[repr(C)]
struct Filter {
    code: u16,
    yes: u8,
    no: u8,
    value: u32,
}
#[repr(C)]
struct Program {
    length: u16,
    filter: *const Filter,
}
fn deny(number: u32, argument: Option<u32>, errno: u32) {
    let mut rows = vec![
        Filter {
            code: 0x20,
            yes: 0,
            no: 0,
            value: 0,
        },
        Filter {
            code: 0x15,
            yes: 0,
            no: if argument.is_some() { 3 } else { 1 },
            value: number,
        },
    ];
    if let Some(value) = argument {
        rows.push(Filter {
            code: 0x20,
            yes: 0,
            no: 0,
            value: 16,
        });
        rows.push(Filter {
            code: 0x15,
            yes: 0,
            no: 1,
            value,
        });
    }
    rows.push(Filter {
        code: 6,
        yes: 0,
        no: 0,
        value: 0x50000 | errno,
    });
    rows.push(Filter {
        code: 6,
        yes: 0,
        no: 0,
        value: 0x7fff0000,
    });
    let program = Program {
        length: rows.len() as u16,
        filter: rows.as_ptr(),
    };
    unsafe {
        assert_eq!(prctl(38, 1usize, 0usize, 0usize, 0usize), 0);
        assert_eq!(
            prctl(22, 2usize, &program as *const Program, 0usize, 0usize),
            0
        );
    }
}
fn run_child(case: &str) {
    let output = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "command_runtime_exec::native_owner::tests::native_owner_isolated_child",
            "--nocapture",
            "--test-threads=1",
        ])
        .env("TRNM_NATIVE_OWNER_CASE", case)
        .output()
        .unwrap();
    assert!(output.status.success(), "{case}: {output:?}");
    assert!(String::from_utf8_lossy(&output.stdout).contains("1 passed; 0 failed"));
}
#[test]
fn native_owner_isolated_child() {
    let Ok(case) = std::env::var("TRNM_NATIVE_OWNER_CASE") else {
        return;
    };
    images().unwrap();
    match case.as_str() {
        "cached-set" => {
            deny(157, Some(36), 1);
            let original: std::result::Result<(), String> =
                rustix::process::set_child_subreaper(Some(rustix::process::getpid()))
                    .map_err(|error| error.to_string());
            for ordinal in 1..=3 {
                let state = shared_state().unwrap();
                let record = state.record(b"WSHC0001").unwrap();
                assert_eq!(u64_at(record, 40), 1);
                assert_eq!(u64_at(record, 32), ordinal);
                assert_eq!(u32_at(record, 24), 2);
                let error = install_result(record, state.bytes()).unwrap_err();
                assert_eq!(
                    error.to_string(),
                    format!("worker subreaper install: {original:?}")
                );
            }
        }
        "disabled" => {
            install().unwrap();
            assert_eq!(unsafe { prctl(36, 0usize, 0usize, 0usize, 0usize) }, 0);
            let state = shared_state().unwrap();
            let record = state.record(b"WSHC0001").unwrap();
            assert_eq!(u64_at(record, 40), 1);
            assert_eq!(
                install_result(record, state.bytes())
                    .unwrap_err()
                    .to_string(),
                "worker subreaper was disabled"
            );
        }
        "utf8" => {
            // libtest runs this body on a worker thread. The retained owner
            // observes /proc/<getpid>/stat, whose comm belongs to the thread
            // group leader. Rename only that leader in this isolated child.
            std::fs::write(
                format!("/proc/self/task/{}/comm", std::process::id()),
                b"owner\xffcase",
            )
            .unwrap();
            let raw = std::fs::read("/proc/self/stat").unwrap();
            let original = std::str::from_utf8(&raw).unwrap_err();
            let error = install().unwrap_err();
            let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
            assert_eq!(
                (actual.valid_up_to(), actual.error_len(), actual.to_string()),
                (
                    original.valid_up_to(),
                    original.error_len(),
                    original.to_string()
                )
            );
        }
        "pidfd-error" => {
            deny(434, None, 13);
            let error = install().unwrap_err();
            assert_eq!(
                error
                    .downcast_ref::<rustix::io::Errno>()
                    .unwrap()
                    .raw_os_error(),
                13
            );
            assert!(error.downcast_ref::<std::io::Error>().is_none());
        }
        "proc-open-error" => {
            deny(257, None, 13);
            let error = install().unwrap_err();
            assert_eq!(
                error
                    .downcast_ref::<std::io::Error>()
                    .unwrap()
                    .raw_os_error(),
                Some(13)
            );
            assert!(error.downcast_ref::<rustix::io::Errno>().is_none());
        }
        "unexpected-wait-error" => {
            deny(247, None, 30);
            let original: std::result::Result<Option<rustix::process::WaitIdStatus>, _> =
                Err(rustix::io::Errno::ROFS);
            assert_eq!(
                install().unwrap_err().to_string(),
                format!("worker pidfd wait availability: {original:?}")
            );
        }
        _ => panic!("unknown owned child case"),
    }
}
#[test]
fn native_owner_actual_errors_keep_once_and_public_types() {
    for case in [
        "cached-set",
        "disabled",
        "utf8",
        "pidfd-error",
        "proc-open-error",
        "unexpected-wait-error",
    ] {
        run_child(case);
    }
}
#[test]
fn native_owner_concurrent_single_once_and_live_mapping_permissions() {
    let first = install_observed().unwrap();
    assert_eq!(u64_at(&first, 40), 1);
    // Offset 120 is the original Once futex-wait counter, not a waitid
    // counter. This first completed install precedes the concurrent calls;
    // they must not add a new Once wait or repeat SET.
    let once_wait_attempts = u64_at(&first, 120);
    let threads: Vec<_> = (0..8)
        .map(|_| {
            std::thread::spawn(move || {
                let record = install_observed().unwrap();
                assert_eq!(u64_at(&record, 40), 1);
                assert_eq!(u32_at(&record, 16), 8);
                assert_eq!(u64_at(&record, 120), once_wait_attempts);
                u64_at(&record, 32)
            })
        })
        .collect();
    let mut ordinals: Vec<_> = threads.into_iter().map(|t| t.join().unwrap()).collect();
    ordinals.sort_unstable();
    ordinals.dedup();
    assert_eq!(ordinals.len(), 8);
    let images = images().unwrap();
    let maps = std::fs::read_to_string("/proc/self/maps").unwrap();
    for (image, rx) in [
        (&images.shared, SHARED_RX),
        (&images.reap, (REAP_BYTES + 4095) & !4095),
    ] {
        let address = image.address.as_ptr() as usize;
        let row = maps
            .lines()
            .find(|line| {
                let range = line.split_whitespace().next().unwrap();
                let (start, end) = range.split_once('-').unwrap();
                usize::from_str_radix(start, 16).unwrap() <= address
                    && usize::from_str_radix(end, 16).unwrap() >= address + rx
            })
            .unwrap();
        assert!(row.split_whitespace().nth(1).unwrap().starts_with("r-x"));
        let loaded = unsafe { std::slice::from_raw_parts(image.address.as_ptr(), rx) };
        let static_bytes: &[u8] = if rx == SHARED_RX {
            unsafe { &trnm_worker_subreaper_shared_image[..SHARED_RX] }
        } else {
            unsafe { &trnm_worker_descendant_reap_image }
        };
        assert_eq!(&loaded[..static_bytes.len()], static_bytes);
    }
    let state = images.shared.address.as_ptr() as usize + SHARED_RX;
    let row = maps
        .lines()
        .find(|line| {
            let (start, end) = line
                .split_whitespace()
                .next()
                .unwrap()
                .split_once('-')
                .unwrap();
            usize::from_str_radix(start, 16).unwrap() <= state
                && usize::from_str_radix(end, 16).unwrap() > state
        })
        .unwrap();
    assert!(row.split_whitespace().nth(1).unwrap().starts_with("rw-"));
}
#[test]
fn native_owner_exact_error_transport_uses_original_public_types() {
    let mut state = vec![0u8; STATE_BYTES];
    let mut record = [0u8; 128];
    record[..8].copy_from_slice(b"WDRP0001");
    for raw in [
        b"x\xff".as_slice(),
        b"valid\xe2\x82".as_slice(),
        b"\xf0\x80z".as_slice(),
    ] {
        state[280..288].copy_from_slice(&(raw.len() as u64).to_le_bytes());
        state[4096..4096 + raw.len()].copy_from_slice(raw);
        record[8..12].copy_from_slice(&4u32.to_le_bytes());
        let error = reap_result(&record, &state).unwrap_err();
        let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
        let original = std::str::from_utf8(raw).unwrap_err();
        assert_eq!(
            (actual.valid_up_to(), actual.error_len()),
            (original.valid_up_to(), original.error_len())
        );
    }
    for (detail, token) in [(4u32, ""), (5, "bad"), (6, "4294967296")] {
        record[8..12].copy_from_slice(&3u32.to_le_bytes());
        record[12..16].copy_from_slice(&detail.to_le_bytes());
        let error = reap_result(&record, &state).unwrap_err();
        let actual = error.downcast_ref::<std::num::ParseIntError>().unwrap();
        assert_eq!(actual.kind(), token.parse::<u32>().unwrap_err().kind());
    }
    for (category, std_kind) in [(1u32, true), (2u32, false)] {
        record[8..12].copy_from_slice(&category.to_le_bytes());
        record[12..16].copy_from_slice(&3u32.to_le_bytes());
        let error = reap_result(&record, &state).unwrap_err();
        assert_eq!(error.downcast_ref::<std::io::Error>().is_some(), std_kind);
        assert_eq!(
            error.downcast_ref::<rustix::io::Errno>().is_some(),
            !std_kind
        );
    }
}
#[test]
fn native_owner_real_expired_deadline_leaves_owned_leader_unreaped() {
    install().unwrap();
    let mut child = Command::new("/usr/bin/python3.12")
        .args([
            "-c",
            "import sys;sys.stdin.buffer.read();raise SystemExit(7)",
        ])
        .process_group(0)
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let group = Pid::from_child(&child);
    let error = reap(group, Instant::now()).unwrap_err();
    assert_eq!(error.to_string(), "worker descendant cleanup deadline");
    assert!(child.try_wait().unwrap().is_none());
    drop(child.stdin.take());
    assert_eq!(child.wait().unwrap().code(), Some(7));
}
#[test]
fn native_owner_actual_collector_calls_shared_owner_and_retains_output() {
    let calls = INSTALL_CALLS.load(Ordering::Relaxed);
    let output = super::super::run_command_with_timeout(
        "/bin/sh",
        &[
            "-c".into(),
            "printf owned; printf errors >&2; exit 7".into(),
        ],
        &[],
        Duration::from_secs(4),
    )
    .unwrap();
    assert_eq!(output.status.code(), Some(7));
    assert_eq!(output.stdout, b"owned");
    assert_eq!(output.stderr, b"errors");
    assert_eq!(INSTALL_CALLS.load(Ordering::Relaxed), calls + 1);
}
