use anyhow::Result;
use std::{
    ffi::CString,
    fs,
    io::{self, Write},
    os::unix::{ffi::OsStrExt, fs::PermissionsExt},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
    time::{Duration, Instant},
};
extern "C" {
    fn trnm_worker_bounded_read_exact_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u32;
    fn bounded_reset_reads();
    fn bounded_read_calls() -> u64;
    fn bounded_read_positive() -> u64;
    fn bounded_read_eintr() -> u64;
    fn bounded_read_max() -> u64;
    fn bounded_fd_changed() -> i32;
    fn bounded_cloexec() -> i32;
    fn bounded_last_fd_closed() -> i32;
    fn bounded_read_active() -> i32;
    fn bounded_signal_start() -> i32;
    fn bounded_signal_stop() -> i32;
    fn bounded_thread() -> u64;
    fn bounded_signal_thread(t: u64) -> i32;
    fn bounded_observed_signals() -> i32;
    fn bounded_make_fifo(p: *const std::ffi::c_char) -> i32;
    fn getuid() -> u32;
}
#[derive(Debug, PartialEq, Eq)]
enum Observation {
    Bytes(Vec<u8>),
    Io(io::ErrorKind, Option<i32>, String),
    Other(String),
}
fn observe(r: Result<Vec<u8>>) -> Observation {
    match r {
        Ok(b) => Observation::Bytes(b),
        Err(e) => match e.downcast_ref::<io::Error>() {
            Some(x) => Observation::Io(x.kind(), x.raw_os_error(), x.to_string()),
            None => Observation::Other(e.to_string()),
        },
    }
}
static SERIAL: AtomicU64 = AtomicU64::new(0);
fn directory(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("BOUNDED_READ_FIXTURE_ROOT").expect("owned ext4 fixture root"),
    );
    let out = root.join(format!(
        "{}-{}-{}",
        name,
        std::process::id(),
        SERIAL.fetch_add(1, Ordering::Relaxed)
    ));
    fs::create_dir(&out).unwrap();
    out
}
fn same(path: &Path) -> Observation {
    let expected = observe(super::original::invoke(path));
    unsafe { bounded_reset_reads() };
    let got = observe(super::selected::read_bounded(path));
    assert!(
        got == expected,
        "literal original/native result differs at {path:?}"
    );
    unsafe {
        if bounded_read_calls() > 0 {
            assert_eq!(bounded_last_fd_closed(), 1, "owned FD leaked");
            assert_eq!(bounded_fd_changed(), 0, "held FD changed");
            assert_eq!(bounded_cloexec(), 1, "File::open close-on-exec changed");
            assert!(bounded_read_max() <= 1_048_577);
            assert!(bounded_read_positive() <= 1_048_577);
        }
    }
    got
}
#[test]
fn actual_file_bytes_at_all_limit_and_chunk_boundaries() {
    let dir = directory("boundaries");
    let sizes = [
        0, 1, 2, 31, 32, 33, 63, 64, 65, 255, 256, 257, 4095, 4096, 4097, 8191, 8192, 8193, 65535,
        65536, 65537, 1_048_575, 1_048_576, 1_048_577, 1_048_578, 2_097_152,
    ];
    for len in sizes {
        let path = dir.join(len.to_string());
        let bytes: Vec<u8> = (0..len)
            .map(|n| ((n * 37 + (n >> 9)) % 256) as u8)
            .collect();
        fs::write(&path, &bytes).unwrap();
        match same(&path) {
            Observation::Bytes(b) => {
                assert!(len <= 1_048_576);
                assert!(b == bytes);
            }
            Observation::Other(s) => {
                assert!(len > 1_048_576);
                assert_eq!(s, "worker proc input limit");
                assert_eq!(unsafe { bounded_read_positive() }, 1_048_577);
            }
            other => panic!("unexpected result: {other:?}"),
        }
    }
}
#[test]
fn open_errors_retain_type_errno_message_and_notfound_priority() {
    let dir = directory("open-errors");
    let missing = dir.join("missing");
    assert!(matches!(
        same(&missing),
        Observation::Io(io::ErrorKind::NotFound, Some(2), _)
    ));
    assert_eq!(unsafe { bounded_read_calls() }, 0);
    let file = dir.join("file");
    fs::write(&file, b"x").unwrap();
    assert!(matches!(
        same(&file.join("child")),
        Observation::Io(io::ErrorKind::NotADirectory, Some(20), _)
    ));
    let nul = dir.join(std::ffi::OsStr::from_bytes(b"nul\0path"));
    assert!(matches!(
        same(&nul),
        Observation::Io(io::ErrorKind::InvalidInput, None, _)
    ));
    let long = dir.join("x".repeat(4096));
    assert!(matches!(same(&long), Observation::Io(_, Some(36), _)));
    let link = dir.join("dangling");
    std::os::unix::fs::symlink("absent", &link).unwrap();
    assert!(matches!(
        same(&link),
        Observation::Io(io::ErrorKind::NotFound, Some(2), _)
    ));
    let looped = dir.join("loop");
    std::os::unix::fs::symlink("loop", &looped).unwrap();
    assert!(matches!(same(&looped), Observation::Io(_, Some(40), _)));
    assert_eq!(unsafe { bounded_read_calls() }, 0);
}

#[test]
fn actual_directory_read_error_closes_the_same_descriptor() {
    let dir = directory("directory-error");
    assert!(matches!(
        same(&dir),
        Observation::Io(io::ErrorKind::IsADirectory, Some(21), _)
    ));
    assert_eq!(unsafe { bounded_read_calls() }, 1);
}
#[test]
fn actual_permission_error_and_binary_filename_keep_open_semantics() {
    assert_ne!(
        unsafe { getuid() },
        0,
        "permission fixture requires the actual unprivileged host"
    );
    let dir = directory("permissions");
    let file = dir.join("denied");
    fs::write(&file, b"private").unwrap();
    fs::set_permissions(&file, fs::Permissions::from_mode(0o000)).unwrap();
    let got = same(&file);
    fs::set_permissions(&file, fs::Permissions::from_mode(0o600)).unwrap();
    assert!(matches!(
        got,
        Observation::Io(io::ErrorKind::PermissionDenied, Some(13), _)
    ));
    assert_eq!(unsafe { bounded_read_calls() }, 0);
    let binary = dir.join(std::ffi::OsStr::from_bytes(b"raw-\xff-name"));
    fs::write(&binary, b"\0\xffbytes\n").unwrap();
    assert!(matches!(same(&binary), Observation::Bytes(_)));
}
#[test]
fn repeated_success_limit_and_error_paths_have_no_descriptor_growth() {
    let dir = directory("fd-lifetime");
    let small = dir.join("small");
    let big = dir.join("big");
    fs::write(&small, b"bounded").unwrap();
    fs::write(&big, vec![b'x'; 1_048_577]).unwrap();
    fn count() -> usize {
        fs::read_dir("/proc/self/fd").unwrap().count()
    }
    let before = count();
    for _ in 0..32 {
        same(&small);
        same(&big);
        same(&dir);
        same(&dir.join("missing"));
    }
    assert_eq!(before, count());
}
struct SignalGuard;
impl SignalGuard {
    fn start() -> Self {
        assert_eq!(unsafe { bounded_signal_start() }, 0);
        Self
    }
}
impl Drop for SignalGuard {
    fn drop(&mut self) {
        assert_eq!(unsafe { bounded_signal_stop() }, 0);
    }
}
fn interrupted_read(selected: bool) -> Observation {
    let dir = directory(if selected {
        "native-eintr"
    } else {
        "original-eintr"
    });
    let path = dir.join("pipe");
    let c = CString::new(path.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { bounded_make_fifo(c.as_ptr()) }, 0);
    let _guard = SignalGuard::start();
    unsafe { bounded_reset_reads() };
    let thread = unsafe { bounded_thread() };
    let writer_path = path.clone();
    let writer = std::thread::spawn(move || {
        let mut file = fs::OpenOptions::new()
            .write(true)
            .open(writer_path)
            .unwrap();
        if selected {
            let deadline = Instant::now() + Duration::from_secs(2);
            while unsafe { bounded_read_eintr() } == 0 && Instant::now() < deadline {
                if unsafe { bounded_read_active() } != 0 {
                    assert_eq!(unsafe { bounded_signal_thread(thread) }, 0);
                }
                std::thread::sleep(Duration::from_millis(2));
            }
            assert!(
                unsafe { bounded_read_eintr() } > 0,
                "no actual interrupted syscall observed"
            );
        } else {
            std::thread::sleep(Duration::from_millis(50));
            assert_eq!(unsafe { bounded_signal_thread(thread) }, 0);
            std::thread::sleep(Duration::from_millis(20));
        }
        file.write_all(b"after actual signal\n").unwrap();
    });
    let value = observe(if selected {
        super::selected::read_bounded(&path)
    } else {
        super::original::invoke(&path)
    });
    writer.join().unwrap();
    assert!(unsafe { bounded_observed_signals() } > 0);
    if selected {
        assert!(unsafe { bounded_read_eintr() } > 0);
        assert_eq!(unsafe { bounded_last_fd_closed() }, 1);
    }
    value
}
#[test]
fn actual_eintr_is_retried_without_changing_result_or_fd_owner() {
    let original = interrupted_read(false);
    let native = interrupted_read(true);
    assert_eq!(
        original,
        Observation::Bytes(b"after actual signal\n".to_vec())
    );
    assert_eq!(native, original);
}

fn frame(values: (u32, u64, u64, i64, u64, u64, u64, u64)) -> Vec<u8> {
    let (phase, total, capacity, raw, requested, planned, maximum, shorts) = values;
    let mut b = vec![0u8; 96];
    b[..4].copy_from_slice(b"BRD2");
    b[4..8].copy_from_slice(&phase.to_le_bytes());
    for (at, value) in [
        (8, total),
        (16, capacity),
        (24, raw as u64),
        (32, requested),
        (40, planned),
        (48, maximum),
        (56, shorts),
    ] {
        b[at..at + 8].copy_from_slice(&value.to_le_bytes());
    }
    b
}
fn native_step(input: &[u8], length: usize) -> (u32, [u8; 96]) {
    let mut out = [0xA5; 96];
    let mut scratch = [0x66; 17];
    let before = input.to_vec();
    let code = unsafe {
        trnm_worker_bounded_read_exact_step_hia_v1(
            input.as_ptr(),
            input.len(),
            out.as_mut_ptr(),
            length,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(input, &before);
    assert_eq!(scratch, [0x66; 17]);
    (code, out)
}
#[test]
fn hia_policy_probe_reserve_adaptive_read_and_limit_actions() {
    let examples = [
        (
            frame((0, 0, 0, 0, 0, 0, 8192, 0)),
            [1, 0, 32, 32, 8192, 0, 1, 0],
        ),
        (
            frame((1, 0, 0, 0, 32, 32, 8192, 0)),
            [0, 0, 0, 0, 8192, 0, 0, 0],
        ),
        (
            frame((1, 0, 0, -4, 32, 32, 8192, 0)),
            [1, 0, 32, 32, 8192, 0, 1, 0],
        ),
        (
            frame((1, 0, 0, 32, 32, 32, 8192, 0)),
            [2, 32, 32, 0, 8192, 0, 2, 0],
        ),
        (
            frame((2, 32, 32, 0, 0, 0, 8192, 0)),
            [3, 32, 32, 0, 8192, 0, 3, 0],
        ),
        (
            frame((3, 32, 64, 0, 0, 0, 8192, 0)),
            [4, 32, 32, 32, 8192, 0, 4, 0],
        ),
        (
            frame((4, 32, 64, 32, 32, 32, 8192, 0)),
            [5, 64, 32, 0, 8192, 0, 5, 0],
        ),
        (
            frame((4, 32, 64, -11, 32, 32, 8192, 0)),
            [6, 32, 11, 0, 8192, 0, 0, 0],
        ),
        (
            frame((4, 8192, 16384, 8192, 8192, 8192, 8192, 0)),
            [5, 16384, 8192, 0, 16384, 0, 5, 0],
        ),
        (
            frame((4, 64, 256, 1, 192, 192, 8192, 1)),
            [5, 65, 1, 0, u64::MAX, 2, 5, 0],
        ),
        (
            frame((5, 1_048_576, 2_097_152, 0, 0, 0, 1_048_576, 0)),
            [4, 1_048_576, 1, 1_048_576, 1_048_576, 0, 4, 0],
        ),
        (
            frame((5, 1_048_577, 2_097_152, 0, 0, 0, u64::MAX, 2)),
            [7, 1_048_577, 0, 0, u64::MAX, 2, 0, 0],
        ),
    ];
    for (input, want) in examples {
        let (code, out) = native_step(&input, 96);
        assert_eq!(code, 0);
        let got: [u64; 8] =
            std::array::from_fn(|n| u64::from_le_bytes(out[n * 8..n * 8 + 8].try_into().unwrap()));
        assert_eq!(got, want);
        assert_eq!(&out[64..], &[0xA5; 32]);
    }
}
#[test]
fn hia_invalid_state_refuses_before_output_publication() {
    let mut cases = vec![
        vec![],
        vec![0; 95],
        vec![0; 97],
        frame((6, 0, 0, 0, 0, 0, 8192, 0)),
        frame((0, 1, 1, 0, 0, 0, 8192, 0)),
        frame((0, 0, 1, 0, 0, 0, 8192, 0)),
        frame((0, 0, 0, 1, 0, 0, 8192, 0)),
        frame((0, 0, 0, 0, 1, 0, 8192, 0)),
        frame((0, 0, 0, 0, 0, 0, 0, 0)),
        frame((1, 0, 0, 33, 32, 32, 8192, 0)),
        frame((1, 0, 0, -4096, 32, 32, 8192, 0)),
        frame((1, 0, 0, i64::MIN, 32, 32, 8192, 0)),
        frame((2, 33, 64, 0, 0, 0, 8192, 0)),
        frame((3, 32, 63, 0, 0, 0, 8192, 0)),
        frame((4, 32, 64, 33, 32, 32, 8192, 0)),
        frame((4, 32, 64, 1, 31, 32, 8192, 0)),
        frame((4, 32, 64, 1, 32, 33, 8192, 0)),
        frame((5, 33, 32, 0, 0, 0, 8192, 0)),
        frame((5, 1_048_578, 2_097_152, 0, 0, 0, 8192, 0)),
        frame((5, 32, 64, 0, 0, 0, 8192, 33)),
    ];
    let mut magic = frame((0, 0, 0, 0, 0, 0, 8192, 0));
    magic[0] ^= 1;
    cases.push(magic);
    for at in [64, 72, 80, 88] {
        let mut b = frame((0, 0, 0, 0, 0, 0, 8192, 0));
        b[at] = 1;
        cases.push(b);
    }
    for b in cases {
        for len in [0, 63, 64, 96] {
            let (code, out) = native_step(&b, len);
            assert_eq!(code, u32::MAX);
            assert_eq!(out, [0xA5; 96]);
        }
    }
    for len in [0, 1, 63] {
        let (code, out) = native_step(&frame((0, 0, 0, 0, 0, 0, 8192, 0)), len);
        assert_eq!(code, u32::MAX - 1);
        assert_eq!(out, [0xA5; 96]);
    }
}

extern "C" {
    fn bounded_watch_start(path: *const std::ffi::c_char, kind: i32, at: i32, failure: u64) -> i32;
    fn bounded_watch_stop();
    fn bounded_trace_count() -> u32;
    fn bounded_trace_request(n: u32) -> u64;
    fn bounded_trace_return(n: u32) -> i64;
    fn bounded_mutation_result() -> i32;
    fn bounded_disable_core() -> i32;
}
#[derive(Debug, PartialEq, Eq)]
struct Trace {
    reads: Vec<(u64, i64)>,
    allocations: Vec<[u64; 4]>,
    attempts: u64,
    mutation: i32,
}
struct WatchGuard;
impl Drop for WatchGuard {
    fn drop(&mut self) {
        unsafe {
            bounded_watch_stop();
        }
    }
}
fn traced(path: &Path, selected: bool, kind: i32, at: i32, failure: u64) -> (Observation, Trace) {
    let c = CString::new(path.as_os_str().as_bytes()).unwrap();
    unsafe {
        bounded_reset_reads();
        assert_eq!(bounded_watch_start(c.as_ptr(), kind, at, failure), 0);
    }
    let guard = WatchGuard;
    let value = if selected {
        super::selected::read_bounded(path)
    } else {
        super::original::invoke(path)
    };
    drop(guard);
    let count = unsafe { bounded_trace_count() };
    assert!(count < 4096);
    let trace = Trace {
        reads: (0..count)
            .map(|n| unsafe { (bounded_trace_request(n), bounded_trace_return(n)) })
            .collect(),
        allocations: super::allocation::rows(),
        attempts: super::allocation::attempts(),
        mutation: unsafe { bounded_mutation_result() },
    };
    (observe(value), trace)
}

#[test]
fn stable_files_preserve_complete_syscall_and_allocation_traces() {
    let dir = directory("exact-traces");
    for len in [
        0, 1, 7, 8, 17, 31, 32, 33, 63, 64, 65, 8191, 8192, 8193, 65537, 1_048_576, 1_048_577,
        1_048_578,
    ] {
        let path = dir.join(len.to_string());
        let content: Vec<u8> = (0..len).map(|n| ((n * 19 + 5) % 256) as u8).collect();
        fs::write(&path, content).unwrap();
        let original = traced(&path, false, 0, 0, 0);
        let selected = traced(&path, true, 0, 0, 0);
        assert!(
            original == selected,
            "full read/allocation trace differs at size {len}: {:?} versus {:?}",
            original.1,
            selected.1
        );
        assert!(
            !selected.1.reads.is_empty(),
            "original observer did not intercept actual read"
        );
        assert_eq!(selected.1.reads[0].0, 32);
        assert!(
            selected
                .1
                .reads
                .iter()
                .filter(|(_, n)| *n > 0)
                .map(|(_, n)| *n as u64)
                .sum::<u64>()
                <= 1_048_577
        );
    }
}
#[test]
fn truncate_append_replace_and_unlink_at_real_read_boundaries_match() {
    let dir = directory("dynamic-files");
    for kind in 1..=4 {
        for at in [1, 3, 7] {
            let bytes: Vec<u8> = (0..65537).map(|n| ((n * 11 + 3) % 256) as u8).collect();
            let first = dir.join(format!("original-{kind}-{at}"));
            let second = dir.join(format!("selected-{kind}-{at}"));
            fs::write(&first, &bytes).unwrap();
            fs::write(&second, &bytes).unwrap();
            let original = traced(&first, false, kind, at, 0);
            let selected = traced(&second, true, kind, at, 0);
            assert_eq!(original.1.mutation, 0);
            assert_eq!(selected.1.mutation, 0);
            assert!(
                original == selected,
                "dynamic case {kind}/{at} differs: {:?} versus {:?}",
                original.1,
                selected.1
            );
        }
    }
}

#[test]
fn allocation_failure_child() {
    let Some(role) = std::env::var_os("BOUNDED_ALLOC_ROLE") else {
        return;
    };
    assert_eq!(unsafe { bounded_disable_core() }, 0);
    let path = PathBuf::from(std::env::var_os("BOUNDED_ALLOC_PATH").unwrap());
    let failure = std::env::var("BOUNDED_ALLOC_FAILURE")
        .unwrap()
        .parse::<u64>()
        .unwrap();
    let selected = role == "selected";
    let (value, trace) = traced(&path, selected, 0, 0, failure);
    match value {
        Observation::Io(kind, raw, message) => {
            assert_eq!(kind, io::ErrorKind::OutOfMemory);
            assert_eq!(raw, None);
            println!("ALLOC_RESULT {:?} {:?} {} {:?}", kind, raw, message, trace);
        }
        value => panic!("allocation fixture did not fail: {value:?}"),
    }
}
#[test]
fn infallible_probe_and_fallible_growth_match_in_isolated_processes() {
    use std::os::unix::process::ExitStatusExt;
    let dir = directory("allocation");
    let path = dir.join("payload");
    fs::write(&path, vec![0x7Fu8; 65537]).unwrap();
    let exe = std::env::current_exe().unwrap();
    for failure in [1u64, 2, 3, 6, 10] {
        let run = |role: &str| {
            let observed = std::process::Command::new(&exe)
                .args([
                    "--exact",
                    "tests::allocation_failure_child",
                    "--test-threads=1",
                    "--nocapture",
                ])
                .env("BOUNDED_ALLOC_ROLE", role)
                .env("BOUNDED_ALLOC_PATH", &path)
                .env("BOUNDED_ALLOC_FAILURE", failure.to_string())
                .output()
                .unwrap();
            let prefix = format!("failure-{failure}-{role}");
            fs::write(dir.join(format!("{prefix}.stdout.raw")), &observed.stdout).unwrap();
            fs::write(dir.join(format!("{prefix}.stderr.raw")), &observed.stderr).unwrap();
            fs::write(
                dir.join(format!("{prefix}.status.txt")),
                format!(
                    "code={:?}\nsignal={:?}\n",
                    observed.status.code(),
                    observed.status.signal()
                ),
            )
            .unwrap();
            observed
        };
        let original = run("original");
        let selected = run("selected");
        assert_eq!(
            original.status.code(),
            selected.status.code(),
            "exit code differs for failure {failure}"
        );
        assert_eq!(
            original.status.signal(),
            selected.status.signal(),
            "signal differs for failure {failure}"
        );
        if failure == 1 {
            assert_eq!(
                original.status.signal(),
                Some(6),
                "original probe must use infallible append"
            );
            assert_eq!(
                original.stderr, selected.stderr,
                "allocation abort evidence differs"
            );
        } else {
            assert!(
                original.status.success(),
                "original growth fixture failed: {}",
                String::from_utf8_lossy(&original.stderr)
            );
            assert!(
                selected.status.success(),
                "native growth fixture failed: {}",
                String::from_utf8_lossy(&selected.stderr)
            );
            let lines = |b: &[u8]| {
                String::from_utf8_lossy(b)
                    .lines()
                    .filter(|s| s.contains("ALLOC_RESULT"))
                    .map(str::to_string)
                    .collect::<Vec<_>>()
            };
            assert_eq!(
                lines(&original.stdout),
                lines(&selected.stdout),
                "allocation error trace differs at {failure}"
            );
            assert_eq!(lines(&selected.stdout).len(), 1);
        }
    }
}

extern "C" {
    fn bounded_reads_started() -> u32;
    fn bounded_started_request() -> u64;
}
fn exact_short_fifo(selected: bool) -> (Observation, Trace) {
    let dir = directory(if selected {
        "native-short-fifo"
    } else {
        "original-short-fifo"
    });
    let path = dir.join("pipe");
    let c = CString::new(path.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { bounded_make_fifo(c.as_ptr()) }, 0);
    let write_path = path.clone();
    let writer = std::thread::spawn(move || {
        let mut file = fs::OpenOptions::new().write(true).open(write_path).unwrap();
        for n in 1u32..=14 {
            let deadline = Instant::now() + Duration::from_secs(5);
            while unsafe { bounded_reads_started() } < n && Instant::now() < deadline {
                std::thread::sleep(Duration::from_millis(1));
            }
            assert_eq!(
                unsafe { bounded_reads_started() },
                n,
                "reader did not wait for this actual short chunk"
            );
            assert!(unsafe { bounded_started_request() } > 0);
            file.write_all(&[n as u8]).unwrap();
        }
    });
    let value = traced(&path, selected, 0, 0, 0);
    writer.join().unwrap();
    assert_eq!(value.0, Observation::Bytes((1u8..=14).collect()));
    assert_eq!(value.1.reads.len(), 15);
    assert_eq!(value.1.reads[0].0, 32);
    assert_eq!(value.1.reads[1], (7, 1));
    assert_eq!(value.1.reads[2], (6, 1));
    value
}
#[test]
fn actual_short_fifo_reads_preserve_uncapping_and_allocation_order() {
    let original = exact_short_fifo(false);
    let selected = exact_short_fifo(true);
    assert_eq!(original, selected);
}
