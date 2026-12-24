//! Qualification only. All original operation bodies are inserted unchanged.
use std::io::{self, Read};
use std::os::fd::FromRawFd;
use std::time::{Duration, Instant};
use rustix::process::{waitid, Pid, WaitId, WaitIdOptions};

mod original {
    use anyhow::{Context, Result};
    use rustix::process::{getpid, pidfd_open, waitid, Pid, PidfdFlags, WaitId, WaitIdOptions};
    use std::{collections::BTreeSet, fs::{self, File}, io::{ErrorKind, Read},
              os::fd::AsFd, path::Path, thread, time::{Duration, Instant}};
    include_original_maximum!();
    include_original_identity_type!();
    include_original_read_bounded!();
    include_original_parse_identity!();
    include_original_identity!();
    include_original_vanished_after_pidfd_srch!();
    include_original_child_ids!();
    include_original_retry_malformed_proc_numbers!();
    include_original_reap!();
    include_original_reap_one_complete_scan!();
}

#[repr(C)]
struct Timespec { seconds: i64, nanos: i64 }
#[repr(C)]
struct Filter { code: u16, jt: u8, jf: u8, value: u32 }
#[repr(C)]
struct Program { count: u16, filters: *const Filter }
extern "C" {
    fn mmap(address: *mut u8, length: usize, prot: i32, flags: i32, fd: i32, offset: i64) -> *mut u8;
    fn mprotect(address: *mut u8, length: usize, prot: i32) -> i32;
    fn munmap(address: *mut u8, length: usize) -> i32;
    fn mincore(address: *mut u8, length: usize, value: *mut u8) -> i32;
    fn clock_gettime(clock: i32, result: *mut Timespec) -> i32;
    fn pipe2(fds: *mut i32, flags: i32) -> i32;
    fn fork() -> i32;
    fn setpgid(pid: i32, group: i32) -> i32;
    fn close(fd: i32) -> i32;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn read(fd: i32, bytes: *mut u8, size: usize) -> isize;
    fn write(fd: i32, bytes: *const u8, size: usize) -> isize;
    fn waitpid(pid: i32, status: *mut i32, flags: i32) -> i32;
    fn prctl(option: i32, ...) -> i32;
    fn _exit(status: i32) -> !;
}

fn monotonic_ns() -> u64 {
    let mut value = Timespec { seconds: 0, nanos: 0 };
    assert_eq!(unsafe { clock_gettime(1, &mut value) }, 0);
    u64::try_from(value.seconds).unwrap().checked_mul(1_000_000_000).unwrap()
        .checked_add(u64::try_from(value.nanos).unwrap()).unwrap()
}

fn original_deadline(deadline: u64) -> Instant {
    // Never forge Instant layout. The pre-sample Instant is conservative.
    let before = Instant::now();
    let sample = monotonic_ns();
    if deadline <= sample { before.checked_sub(Duration::from_nanos(1)).unwrap() }
    else { before.checked_add(Duration::from_nanos(deadline - sample)).unwrap() }
}

fn classify(error: &anyhow::Error) -> (u32, u32) {
    if let Some(error) = error.downcast_ref::<io::Error>() {
        return (1, error.raw_os_error().unwrap().try_into().unwrap());
    }
    if let Some(error) = error.downcast_ref::<rustix::io::Errno>() {
        return (2, error.raw_os_error().try_into().unwrap());
    }
    if let Some(error) = error.downcast_ref::<std::num::ParseIntError>() {
        return (3, match error.kind() {
            std::num::IntErrorKind::Empty => 4,
            std::num::IntErrorKind::InvalidDigit => 5,
            std::num::IntErrorKind::PosOverflow => 6,
            other => panic!("unexpected numeric error {other:?}"),
        });
    }
    if error.downcast_ref::<std::str::Utf8Error>().is_some() { return (4, 1); }
    if error.downcast_ref::<std::num::TryFromIntError>().is_some() { return (10, 0); }
    match error.to_string().as_str() {
        "worker proc stat shape" => (5, 2),
        "worker proc pid" => (5, 3),
        "worker proc stat fields" => (5, 7),
        "worker leader identity missing" => (5, 16),
        "worker leader ownership changed" => (5, 17),
        "worker leader pin missing" => (5, 18),
        "worker leader identity changed" => (5, 19),
        "worker adopted child identity changed" => (5, 20),
        "worker child pid" => (5, 21),
        "worker proc input limit" => (6, 100),
        "worker descendant cleanup deadline" => (7, 0),
        "worker task id" => (8, 1),
        "worker task id shape" => (9, 2),
        other => panic!("unclassified original result {other}"),
    }
}

struct NativeImage { address: *mut u8, size: usize }
impl NativeImage {
    fn new() -> Self {
        let bytes = include_bytes!("native-reaper.elf");
        let address = unsafe { mmap(std::ptr::null_mut(), bytes.len(), 3, 0x22, -1, 0) };
        assert_ne!(address as usize, usize::MAX);
        unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), address, bytes.len()); }
        assert_eq!(unsafe { mprotect(address, bytes.len(), 5) }, 0);
        Self { address, size: bytes.len() }
    }
    fn reap(&self, group: u32, deadline: u64) -> ([u8; 128], bool) {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(u32, u64) -> *mut u8>(
            self.address.add(NATIVE_ENTRY_OFFSET!())) };
        let release = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8) -> u64>(
            self.address.add(NATIVE_RELEASE_OFFSET!())) };
        let state = unsafe { call(group, deadline) };
        assert!(!state.is_null());
        let mut record = [0_u8; 128];
        unsafe { std::ptr::copy_nonoverlapping(state.add(768), record.as_mut_ptr(), 128); }
        assert_eq!(&record[..8], b"WDRP0001");
        assert_eq!(unsafe { release(state) }, 0);
        let mut released = true;
        for offset in [0, 1114112 - 4096] {
            let mut resident = 0_u8;
            released &= unsafe { mincore(state.add(offset), 4096, &mut resident) } == -1
                && io::Error::last_os_error().raw_os_error() == Some(12);
        }
        assert!(released, "native result allocation remains mapped");
        (record, released)
    }
}
impl Drop for NativeImage {
    fn drop(&mut self) { assert_eq!(unsafe { munmap(self.address, self.size) }, 0); }
}

fn install_filter(path: &str) {
    if path == "-" { return; }
    let bytes = std::fs::read(path).unwrap();
    assert!(!bytes.is_empty() && bytes.len() % 8 == 0 && bytes.len() <= 1024);
    let filters: Vec<Filter> = bytes.chunks_exact(8).map(|row| Filter {
        code: u16::from_le_bytes(row[..2].try_into().unwrap()), jt: row[2], jf: row[3],
        value: u32::from_le_bytes(row[4..].try_into().unwrap()),
    }).collect();
    let program = Program { count: filters.len() as u16, filters: filters.as_ptr() };
    assert_eq!(unsafe { prctl(38, 1_usize, 0_usize, 0_usize, 0_usize) }, 0);
    assert_eq!(unsafe { prctl(22, 2_usize, &program as *const Program, 0_usize, 0_usize) }, 0);
}

// The pipe announces actual successful forks. No PID list enters native code.
struct Fixture { leader: i32, children: Vec<i32>, release: i32, unrelated: i32 }
impl Fixture {
    fn create(count: usize, leader_live: bool, children_live: bool, unrelated: bool, group: bool) -> Self {
        let mut report = [-1; 2];
        let mut control = [-1; 2];
        assert_eq!(unsafe { pipe2(report.as_mut_ptr(), 0x80000) }, 0);
        assert_eq!(unsafe { pipe2(control.as_mut_ptr(), 0x80000) }, 0);
        let leader = unsafe { fork() };
        assert!(leader >= 0);
        if leader == 0 {
            unsafe {
                close(report[0]); close(control[1]);
                if group && setpgid(0, 0) != 0 { _exit(91); }
                for _ in 0..count {
                    let child = fork();
                    if child < 0 { _exit(92); }
                    if child == 0 {
                        close(report[1]);
                        if children_live {
                            let mut byte = 0_u8;
                            loop {
                                if read(control[0], &mut byte, 1) >= 0 { break; }
                                if io::Error::last_os_error().raw_os_error() != Some(4) { _exit(93); }
                            }
                        }
                        _exit(0);
                    }
                    let bytes = child.to_le_bytes();
                    if write(report[1], bytes.as_ptr(), 4) != 4 { _exit(94); }
                }
                let marker = 0_u32.to_le_bytes();
                if write(report[1], marker.as_ptr(), 4) != 4 { _exit(95); }
                close(report[1]);
                if leader_live {
                    let mut byte = 0_u8;
                    loop {
                        if read(control[0], &mut byte, 1) >= 0 { break; }
                        if io::Error::last_os_error().raw_os_error() != Some(4) { _exit(96); }
                    }
                }
                _exit(0);
            }
        }
        assert_eq!(unsafe { close(report[1]) }, 0);
        assert_eq!(unsafe { close(control[0]) }, 0);
        let mut stream = unsafe { std::fs::File::from_raw_fd(report[0]) };
        let mut children = Vec::new();
        for _ in 0..count {
            let mut raw = [0; 4]; stream.read_exact(&mut raw).unwrap();
            let pid = i32::from_le_bytes(raw); assert!(pid > 0); children.push(pid);
        }
        let mut marker = [1; 4]; stream.read_exact(&mut marker).unwrap(); assert_eq!(marker, [0; 4]);
        drop(stream);
        if !leader_live {
            waitid(WaitId::Pid(Pid::from_raw(leader).unwrap()), WaitIdOptions::EXITED | WaitIdOptions::NOWAIT).unwrap();
        }
        let mut other = -1;
        if unrelated {
            other = unsafe { fork() }; assert!(other >= 0);
            if other == 0 { unsafe { _exit(0); } }
            waitid(WaitId::Pid(Pid::from_raw(other).unwrap()), WaitIdOptions::EXITED | WaitIdOptions::NOWAIT).unwrap();
        }
        Self { leader, children, release: control[1], unrelated: other }
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        assert_eq!(unsafe { close(self.release) }, 0);
        for pid in std::iter::once(&self.leader).chain(self.children.iter()).chain(std::iter::once(&self.unrelated)) {
            if *pid < 0 { continue; }
            let mut status = 0;
            loop {
                let got = unsafe { waitpid(*pid, &mut status, 0) };
                if got == *pid { break; }
                let error = io::Error::last_os_error().raw_os_error();
                if got == -1 && error == Some(4) { continue; }
                assert_eq!((got, error), (-1, Some(10)));
                break;
            }
        }
    }
}

fn still_waitable(pid: i32) -> bool {
    // This is only post-operation inspection/cleanup, never native work.
    let mut status = 0;
    let got = unsafe { waitpid(pid, &mut status, 1) };
    if got >= 0 { return true; }
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(10));
    false
}

fn open_fds() -> usize {
    // Independent actual descriptor observation still works when getdents is
    // deliberately refused. This fixture starts with closed inherited FDs and
    // never opens enough simultaneous descriptors to reach this finite bound.
    (0..1024).filter(|fd| unsafe { fcntl(*fd, 1) } >= 0).count()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    assert_eq!(args.len(), 5);
    let backend = args[1].as_str();
    assert!(backend == "original" || backend == "native");
    let scenario = args[2].as_str();
    let budget: u64 = args[4].parse().unwrap();
    assert!(budget <= 2_000_000_000);
    assert_eq!(unsafe { prctl(36, 1_usize, 0_usize, 0_usize, 0_usize) }, 0);
    let native = NativeImage::new();
    let fixture = match scenario {
        "missing" | "self" => None,
        "wrong-group" => Some(Fixture::create(0, false, false, false, false)),
        "leader-only" | "expired" => Some(Fixture::create(0, false, false, false, true)),
        "live-leader" => Some(Fixture::create(0, true, false, false, true)),
        "one-adopted" => Some(Fixture::create(1, false, false, false, true)),
        "four-adopted" => Some(Fixture::create(4, false, false, false, true)),
        "live-adopted" => Some(Fixture::create(2, false, true, false, true)),
        "foreign-child" => Some(Fixture::create(3, false, false, true, true)),
        other => panic!("unknown scenario {other}"),
    };
    let group = match scenario {
        "missing" => 0x7fffffff,
        "self" => std::process::id(),
        _ => fixture.as_ref().unwrap().leader as u32,
    };
    let before_fds = open_fds();
    install_filter(&args[3]);
    let deadline = if scenario == "expired" { 0 } else { monotonic_ns() + budget };
    let started = monotonic_ns();
    let (category, detail, native_hex, released) = if backend == "original" {
        let result = original::reap(Pid::from_raw(group as i32).unwrap(), original_deadline(deadline));
        let (category, detail) = match result {
            Ok(()) => (0, 0),
            Err(error) => { eprintln!("original reap: {error:?}"); classify(&error) },
        };
        (category, detail, String::new(), true)
    } else {
        let (record, released) = native.reap(group, deadline);
        let category = u32::from_le_bytes(record[8..12].try_into().unwrap());
        let detail = u32::from_le_bytes(record[12..16].try_into().unwrap());
        (category, detail, record.iter().map(|b| format!("{b:02x}")).collect(), released)
    };
    let elapsed = monotonic_ns() - started;
    let after_fds = open_fds();
    let (leader_waitable, children_reaped, unrelated_waitable) = if let Some(fixture) = &fixture {
        let leader = still_waitable(fixture.leader);
        let count = fixture.children.iter().filter(|pid| !still_waitable(**pid)).count();
        let other = fixture.unrelated < 0 || still_waitable(fixture.unrelated);
        (leader, count, other)
    } else { (true, 0, true) };
    println!("{{\"backend\":\"{backend}\",\"scenario\":\"{scenario}\",\"category\":{category},\"detail\":{detail},\"group\":{group},\"deadline_ns\":{deadline},\"elapsed_ns\":{elapsed},\"leader_waitable\":{leader_waitable},\"children_reaped\":{children_reaped},\"unrelated_waitable\":{unrelated_waitable},\"before_fds\":{before_fds},\"after_fds\":{after_fds},\"released\":{released},\"native_hex\":\"{native_hex}\"}}");
    drop(fixture);
}
