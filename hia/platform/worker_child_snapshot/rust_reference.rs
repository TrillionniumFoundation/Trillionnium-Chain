//! Qualification only: unchanged original child_ids, real owned fixtures, and
//! a deadline-only call into the same actual native scan used by the ELF owner.
use std::collections::BTreeSet;
use std::io::{self, Read, Write};
use std::time::{Duration, Instant};

mod original {
    use super::*;
    use anyhow::{Context, Result};
    use std::fs::{self, File};
    use std::io::ErrorKind;
    use std::path::Path;

    include_original_maximum!();
    include_original_read_bounded!();
    include_original_child_ids!();

    pub fn snapshot(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {
        child_ids(deadline)
    }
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
    fn mincore(address: *mut u8, length: usize, result: *mut u8) -> i32;
    fn clock_gettime(clock: i32, result: *mut Timespec) -> i32;
    fn pipe2(fds: *mut i32, flags: i32) -> i32;
    fn fork() -> i32;
    fn close(fd: i32) -> i32;
    fn read(fd: i32, bytes: *mut u8, size: usize) -> isize;
    fn waitpid(pid: i32, status: *mut i32, options: i32) -> i32;
    fn syscall(number: i64, ...) -> i64;
    fn prctl(option: i32, ...) -> i32;
    fn _exit(status: i32) -> !;
}

fn monotonic_ns() -> u64 {
    let mut value = Timespec { seconds: 0, nanos: 0 };
    assert_eq!(unsafe { clock_gettime(1, &mut value) }, 0);
    u64::try_from(value.seconds).unwrap().checked_mul(1_000_000_000).unwrap()
        .checked_add(u64::try_from(value.nanos).unwrap()).unwrap()
}

fn deadline(value: u64) -> (Instant, u64, u64) {
    // Instant has private layout. Never forge it. The pre-sample Instant gives
    // a conservative deadline; record the actual conversion window. Tests use
    // expired or ample-margin values, not unproved nanosecond-edge equality.
    let before = Instant::now();
    let sample = monotonic_ns();
    let after = Instant::now();
    let converted = if value <= sample {
        before.checked_sub(Duration::from_nanos(1)).unwrap()
    } else {
        before.checked_add(Duration::from_nanos(value - sample)).unwrap()
    };
    (converted, sample, u64::try_from(after.duration_since(before).as_nanos()).unwrap())
}

fn classify(error: &anyhow::Error) -> (u32, u32) {
    if let Some(io) = error.downcast_ref::<io::Error>() {
        return (1, io.raw_os_error().unwrap().try_into().unwrap());
    }
    if error.downcast_ref::<std::str::Utf8Error>().is_some() { return (5, 1); }
    if let Some(number) = error.downcast_ref::<std::num::ParseIntError>() {
        return match number.kind() {
            std::num::IntErrorKind::Empty => (6, 4),
            std::num::IntErrorKind::InvalidDigit => (7, 5),
            std::num::IntErrorKind::PosOverflow => (8, 6),
            other => panic!("unexpected original unsigned number error: {other:?}"),
        };
    }
    match error.to_string().as_str() {
        "worker descendant cleanup deadline" => (2, 0),
        "worker task id" => (3, 1),
        "worker task id shape" => (4, 2),
        "worker proc input limit" => (9, 100),
        other => panic!("unclassified original snapshot error: {other}"),
    }
}

fn original_record(value: u64) -> Vec<u8> {
    let (converted, sample, window) = deadline(value);
    let (outcome, detail, changed, children) = match original::snapshot(converted) {
        Ok((children, changed)) => (0_u32, 0_u32, u32::from(changed), children),
        Err(error) => {
            eprintln!("original child_ids: {error:?}");
            let (outcome, detail) = classify(&error);
            (outcome, detail, 0, BTreeSet::new())
        }
    };
    let mut result = Vec::new();
    for word in [outcome, detail, changed, 0] { result.extend(word.to_le_bytes()); }
    for word in [children.len() as u64, value, sample, window] { result.extend(word.to_le_bytes()); }
    for child in children { result.extend(child.to_le_bytes()); }
    result
}

struct NativeImage {
    base: *mut u8,
    size: usize,
    scan: unsafe extern "C" fn(u64) -> *mut u8,
    release: unsafe extern "C" fn(*mut u8) -> u64,
}

impl NativeImage {
    fn new() -> Self {
        let bytes = include_bytes!("native-snapshot.elf");
        let base = unsafe { mmap(std::ptr::null_mut(), bytes.len(), 3, 0x22, -1, 0) };
        assert_ne!(base as usize, usize::MAX);
        unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), base, bytes.len()); }
        assert_eq!(unsafe { mprotect(base, bytes.len(), 5) }, 0);
        let scan = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(u64) -> *mut u8>(
            base.add(NATIVE_ENTRY_OFFSET!())) };
        let release = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8) -> u64>(
            base.add(NATIVE_RELEASE_OFFSET!())) };
        Self { base, size: bytes.len(), scan, release }
    }

    fn snapshot(&self, deadline: u64) -> NativeState {
        let handle = unsafe { (self.scan)(deadline) };
        assert!(!handle.is_null());
        NativeState { handle, release: self.release }
    }
}

impl Drop for NativeImage {
    fn drop(&mut self) { assert_eq!(unsafe { munmap(self.base, self.size) }, 0); }
}

struct NativeState {
    handle: *mut u8,
    release: unsafe extern "C" fn(*mut u8) -> u64,
}

impl NativeState {
    fn word(&self, offset: usize) -> u64 {
        unsafe { std::ptr::read_unaligned(self.handle.add(offset).cast::<u64>()) }
    }

    fn record(&self) -> Vec<u8> {
        // Inspect only the actual returned result. No result or PID bytes are
        // sent into the native operation; it receives only the deadline.
        let header = unsafe { std::slice::from_raw_parts(self.handle.add(256), 112) };
        assert_eq!(&header[..8], b"WCHD0001");
        let count = u64::from_le_bytes(header[32..40].try_into().unwrap());
        let pointer = self.word(120);
        let capacity = self.word(128);
        assert!(count <= capacity / 4 && (count == 0 || pointer != 0));
        let mut result = Vec::new();
        for word in [self.handle as u64, 0x311000, pointer, capacity, self.word(144), self.word(152)] {
            result.extend(word.to_le_bytes());
        }
        result.extend(header);
        if count != 0 {
            let bytes = usize::try_from(count.checked_mul(4).unwrap()).unwrap();
            result.extend(unsafe { std::slice::from_raw_parts(pointer as *const u8, bytes) });
        }
        result
    }
}

impl Drop for NativeState {
    fn drop(&mut self) {
        let ranges = [(self.handle as u64, 0x311000), (self.word(120), self.word(128)),
                      (self.word(144), self.word(152))];
        assert_eq!(unsafe { (self.release)(self.handle) }, 0);
        self.handle = std::ptr::null_mut();
        for (address, length) in ranges {
            if length != 0 {
                for page in [address, address + length - 4096] {
                    let mut resident = 0_u8;
                    assert_eq!(unsafe { mincore(page as *mut u8, 4096, &mut resident) }, -1);
                    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(12));
                }
            }
        }
    }
}

fn filter(path: &str) {
    if path == "-" { return; }
    let raw = std::fs::read(path).unwrap();
    assert!(!raw.is_empty() && raw.len() % 8 == 0 && raw.len() <= 1024);
    let filters: Vec<_> = raw.chunks_exact(8).map(|bytes| Filter {
        code: u16::from_le_bytes(bytes[..2].try_into().unwrap()), jt: bytes[2], jf: bytes[3],
        value: u32::from_le_bytes(bytes[4..8].try_into().unwrap()),
    }).collect();
    let program = Program { count: filters.len() as u16, filters: filters.as_ptr() };
    assert_eq!(unsafe { prctl(38, 1_usize, 0_usize, 0_usize, 0_usize) }, 0);
    assert_eq!(unsafe { prctl(22, 2_usize, &program as *const Program, 0_usize, 0_usize) }, 0);
}

struct Child { pid: i32, writer: i32 }

fn spawn_child(previous_writers: &[i32]) -> Child {
    let mut pipe = [-1_i32; 2];
    assert_eq!(unsafe { pipe2(pipe.as_mut_ptr(), 0x80000) }, 0);
    let pid = unsafe { fork() };
    assert!(pid >= 0);
    if pid == 0 {
        // The post-fork child uses only async-signal-safe C syscalls, even when
        // created by a real Rust worker thread. It never runs a Rust allocator.
        unsafe {
            close(pipe[1]);
            for writer in previous_writers { if *writer >= 0 { close(*writer); } }
            close(0); close(1); close(2);
            let mut byte = 0_u8;
            loop {
                let count = read(pipe[0], &mut byte, 1);
                if count >= 0 { _exit(0); }
                if io::Error::last_os_error().raw_os_error() != Some(4) { _exit(1); }
            }
        }
    }
    assert_eq!(unsafe { close(pipe[0]) }, 0);
    Child { pid, writer: pipe[1] }
}

fn release_children(children: &mut Vec<Child>) {
    for child in children.iter_mut() {
        if child.writer >= 0 { assert_eq!(unsafe { close(child.writer) }, 0); child.writer = -1; }
    }
    for child in children.drain(..) {
        let mut status = -1_i32;
        loop {
            let waited = unsafe { waitpid(child.pid, &mut status, 0) };
            if waited == child.pid { break; }
            assert!(waited == -1 && io::Error::last_os_error().raw_os_error() == Some(4));
        }
        assert_eq!(status, 0);
    }
}

fn control_record(pid: u32, tid: u32, children: usize, threads: usize) -> Vec<u8> {
    let mut output = Vec::new();
    output.extend(pid.to_le_bytes()); output.extend(tid.to_le_bytes());
    for value in [children as u64, threads as u64, u64::from(std::process::id())] {
        output.extend(value.to_le_bytes());
    }
    output
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let mode = args[1].as_str();
    assert!(matches!(mode, "original" | "native" | "pair"));
    let image = NativeImage::new();
    let deferred = args[2].strip_prefix("late:");
    if deferred.is_none() { filter(&args[2]); }
    let mut children = Vec::<Child>::new();
    let mut threads = Vec::new();
    let mut held = Vec::<NativeState>::new();
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut packet = [0_u8; 9];
        match input.read(&mut packet[..1])? {
            0 => break,
            1 => input.read_exact(&mut packet[1..])?,
            _ => unreachable!(),
        }
        let command = packet[0];
        let value = u64::from_le_bytes(packet[1..].try_into().unwrap());
        let (kind, payload) = match command {
            1 => match mode {
                "original" => (1_u32, original_record(value)),
                "native" => { let state = image.snapshot(value); (2, state.record()) },
                "pair" => {
                    let mut record = original_record(value);
                    let state = image.snapshot(value);
                    record.extend(state.record());
                    (3, record)
                }
                _ => unreachable!(),
            },
            2 => {
                assert_eq!(value, 0);
                let writers: Vec<_> = children.iter().map(|child| child.writer).collect();
                let child = spawn_child(&writers); let pid = child.pid as u32;
                children.push(child);
                (0, control_record(pid, 0, children.len(), threads.len()))
            }
            3 => {
                assert_eq!(value, 0); release_children(&mut children);
                (0, control_record(0, 0, children.len(), threads.len()))
            }
            4 => {
                let fd = i32::try_from(value).unwrap(); assert!(fd >= 3);
                let writers: Vec<_> = children.iter().map(|child| child.writer).collect();
                let (send, receive) = std::sync::mpsc::channel();
                let thread = std::thread::spawn(move || {
                    let child = spawn_child(&writers);
                    let tid = unsafe { syscall(186) } as u32;
                    send.send((child, tid)).unwrap();
                    let mut byte = 0_u8;
                    loop {
                        let count = unsafe { read(fd, &mut byte, 1) };
                        if count >= 0 { break; }
                        assert_eq!(io::Error::last_os_error().raw_os_error(), Some(4));
                    }
                    assert_eq!(unsafe { close(fd) }, 0);
                });
                let (child, tid) = receive.recv().unwrap(); let pid = child.pid as u32;
                children.push(child); threads.push(thread);
                (0, control_record(pid, tid, children.len(), threads.len()))
            }
            5 => {
                assert_eq!(value, 0);
                for thread in threads.drain(..) { thread.join().unwrap(); }
                (0, control_record(0, 0, children.len(), threads.len()))
            }
            6 if mode == "native" => {
                assert!(held.is_empty());
                let first = image.snapshot(value); let second = image.snapshot(value);
                let mut record = first.record(); record.extend(second.record());
                held.push(first); held.push(second);
                (4, record)
            }
            7 if mode == "native" => {
                assert_eq!(value, 0); assert_eq!(held.len(), 2);
                drop(held.pop()); drop(held.pop());
                (0, control_record(0, 0, children.len(), threads.len()))
            }
            8 => {
                assert_eq!(value, 0);
                for child in children.iter_mut() {
                    if child.writer >= 0 {
                        assert_eq!(unsafe { close(child.writer) }, 0); child.writer = -1;
                    }
                }
                (0, control_record(0, 0, children.len(), threads.len()))
            }
            9 => {
                assert_eq!(value, 0); filter(deferred.expect("explicit deferred owned filter"));
                (0, control_record(0, 0, children.len(), threads.len()))
            }
            _ => std::process::exit(64),
        };
        output.write_all(b"WSQH0001")?;
        output.write_all(&u32::from(command).to_le_bytes())?;
        output.write_all(&kind.to_le_bytes())?;
        output.write_all(&(payload.len() as u64).to_le_bytes())?;
        output.write_all(&payload)?; output.flush()?;
    }
    assert!(held.is_empty() && threads.is_empty());
    release_children(&mut children);
    Ok(())
}
