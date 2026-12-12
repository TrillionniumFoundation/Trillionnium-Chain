//! The retained install, OnceLock and proc functions are inserted unchanged.
//! Pass-through observers record actual rustix/std calls; they never synthesize
//! a success, change arguments, recover an error or supply a claimed identity.
use std::io::{self, Read, Write};
use std::sync::atomic::{AtomicI64, AtomicU32, AtomicU64, Ordering::SeqCst};

static STAGE: AtomicU32 = AtomicU32::new(1);
static PROPERTY: AtomicU32 = AtomicU32::new(u32::MAX);
static INITIAL_ERRNO: AtomicU32 = AtomicU32::new(0);
static SET_ATTEMPTS: AtomicU64 = AtomicU64::new(0);
static WAIT_RETURN: AtomicI64 = AtomicI64::new(-4096);

mod original {
    use super::*;
    use anyhow::{Context, Result};
    use std::fs::File;
    use std::io::ErrorKind;
    use std::os::fd::{AsFd, OwnedFd};
    use std::path::Path;
    use std::sync::OnceLock;
    use rustix::process::{getpid, Pid, PidfdFlags, WaitId, WaitIdOptions, WaitIdStatus};

    fn set_child_subreaper(pid: Option<Pid>) -> rustix::io::Result<()> {
        SET_ATTEMPTS.fetch_add(1, SeqCst);
        let result = rustix::process::set_child_subreaper(pid);
        if let Err(error) = result {
            INITIAL_ERRNO.store(error.raw_os_error() as u32, SeqCst);
        }
        result
    }

    fn child_subreaper() -> rustix::io::Result<Option<Pid>> {
        STAGE.store(2, SeqCst);
        let result = rustix::process::child_subreaper();
        if let Ok(value) = result {
            PROPERTY.store(value.map_or(0, |pid| pid.as_raw_nonzero().get() as u32), SeqCst);
            STAGE.store(if value.is_some() { 4 } else { 3 }, SeqCst);
        }
        result
    }

    mod fs {
        use super::*;
        pub fn read_dir(path: impl AsRef<Path>) -> io::Result<std::fs::ReadDir> {
            STAGE.store(5, SeqCst);
            std::fs::read_dir(path)
        }
    }

    fn pidfd_open(pid: Pid, flags: PidfdFlags) -> rustix::io::Result<OwnedFd> {
        STAGE.store(6, SeqCst);
        rustix::process::pidfd_open(pid, flags)
    }

    fn waitid(id: WaitId<'_>, flags: WaitIdOptions) -> rustix::io::Result<Option<WaitIdStatus>> {
        STAGE.store(7, SeqCst);
        let result = rustix::process::waitid(id, flags);
        WAIT_RETURN.store(result.as_ref().err().map_or(0, |error| -i64::from(error.raw_os_error())), SeqCst);
        result
    }

    include_original_maximum!();
    include_original_installed!();
    include_original_identity_type!();
    include_original_read_bounded!();
    include_original_parse_identity!();
    include_original_identity!();
    include_original_install!();

    pub fn cached_state() -> u32 {
        match INSTALLED.get() {
            None => 0,
            Some(Ok(())) => 1,
            Some(Err(_)) => 2,
        }
    }
}

#[repr(C)]
struct Filter {
    code: u16,
    jt: u8,
    jf: u8,
    k: u32,
}

#[repr(C)]
struct Program {
    length: u16,
    filter: *const Filter,
}

extern "C" {
    fn prctl(option: i32, ...) -> i32;
}

fn install_filter(path: &str) {
    if path == "-" {
        return;
    }
    let raw = std::fs::read(path).unwrap();
    assert!(!raw.is_empty() && raw.len() % 8 == 0 && raw.len() <= 1024);
    let own = rustix::process::getpid().as_raw_nonzero().get() as u32;
    let filters: Vec<_> = raw.chunks_exact(8).map(|bytes| {
        let k = u32::from_le_bytes(bytes[4..8].try_into().unwrap());
        Filter { code: u16::from_le_bytes(bytes[..2].try_into().unwrap()),
                 jt: bytes[2], jf: bytes[3], k: if k == u32::MAX { own } else { k } }
    }).collect();
    let program = Program { length: filters.len() as u16, filter: filters.as_ptr() };
    // The unchanged original runs after its normal dynamic loader and Rust
    // initialization; the same filter bytes are used for the native child.
    unsafe {
        assert_eq!(prctl(38, 1_usize, 0_usize, 0_usize, 0_usize), 0);
        assert_eq!(prctl(22, 2_usize, &program as *const Program, 0_usize, 0_usize), 0);
    }
}

fn errno_from(error: &anyhow::Error) -> Option<u32> {
    error.downcast_ref::<io::Error>().and_then(io::Error::raw_os_error)
        .or_else(|| error.downcast_ref::<rustix::io::Errno>().map(|e| e.raw_os_error()))
        .map(|value| value as u32)
}

fn reader_error(error: &anyhow::Error) -> (u32, u32) {
    if let Some(value) = errno_from(error) {
        return (2, value);
    }
    if error.downcast_ref::<std::str::Utf8Error>().is_some() {
        return (3, 1);
    }
    if let Some(integer) = error.downcast_ref::<std::num::ParseIntError>() {
        let code = match integer.kind() {
            std::num::IntErrorKind::Empty => 4,
            std::num::IntErrorKind::InvalidDigit => 5,
            std::num::IntErrorKind::PosOverflow => 6,
            other => panic!("unexpected original unsigned error: {other:?}"),
        };
        return (3, code);
    }
    match error.to_string().as_str() {
        "worker proc unavailable" => (1, 2),
        "worker proc input limit" => (4, 100),
        "worker proc stat shape" => (3, 2),
        "worker proc pid" => (3, 3),
        "worker proc stat fields" => (3, 7),
        other => panic!("unclassified original proc error: {other}"),
    }
}

fn control(command: u8) -> (u32, u32, u32) {
    if command >= 6 {
        let errno = match command {
            6 | 10 => 5,
            7 | 9 => 9,
            8 | 11 => 4,
            _ => unreachable!(),
        };
        let filters = if command >= 9 { vec![
            Filter { code: 0x20, jt: 0, jf: 0, k: 0 },
            Filter { code: 0x15, jt: 0, jf: 3, k: 72 },
            Filter { code: 0x20, jt: 0, jf: 0, k: 24 },
            Filter { code: 0x15, jt: 0, jf: 1, k: 1 },
            Filter { code: 6, jt: 0, jf: 0, k: 0x50000 | errno },
            Filter { code: 6, jt: 0, jf: 0, k: 0x7fff0000 },
        ] } else { vec![
            Filter { code: 0x20, jt: 0, jf: 0, k: 0 },
            Filter { code: 0x15, jt: 0, jf: 1, k: 3 },
            Filter { code: 6, jt: 0, jf: 0, k: 0x50000 | errno },
            Filter { code: 6, jt: 0, jf: 0, k: 0x7fff0000 },
        ] };
        let program = Program { length: filters.len() as u16, filter: filters.as_ptr() };
        let result = unsafe {
            if prctl(38, 1_usize, 0_usize, 0_usize, 0_usize) != 0 {
                -1
            } else {
                prctl(22, 2_usize, &program as *const Program, 0_usize, 0_usize)
            }
        };
        return if result == 0 { (0, 11, 0) } else {
            (1, 11, io::Error::last_os_error().raw_os_error().unwrap() as u32)
        };
    }
    let stage = if command <= 3 { 9 } else { 10 };
    let result = unsafe {
        match command {
            2 | 3 => prctl(36, usize::from(command == 3), 0_usize, 0_usize, 0_usize),
            4 => prctl(15, b"w) \xff\0".as_ptr(), 0_usize, 0_usize, 0_usize),
            5 => prctl(15, b"w) valid\0".as_ptr(), 0_usize, 0_usize, 0_usize),
            _ => unreachable!(),
        }
    };
    if result < 0 {
        return (1, stage, io::Error::last_os_error().raw_os_error().unwrap() as u32);
    }
    if command <= 3 {
        match rustix::process::child_subreaper() {
            Ok(value) => PROPERTY.store(value.map_or(0, |p| p.as_raw_nonzero().get() as u32), SeqCst),
            Err(error) => return (1, stage, error.raw_os_error() as u32),
        }
    }
    (0, stage, 0)
}

fn observe(command: u8, ordinal: u64) -> [u8; 64] {
    STAGE.store(1, SeqCst);
    PROPERTY.store(u32::MAX, SeqCst);
    WAIT_RETURN.store(-4096, SeqCst);
    let mut reader_kind = u32::MAX;
    let mut reader_detail = 0;
    let (failed, stage, detail) = if command == 1 {
        match original::install() {
            Ok(()) => {
                reader_kind = 0;
                (0, 8, 0)
            }
            Err(error) => {
                eprintln!("original install error: {error:?}");
                let stage = STAGE.load(SeqCst);
                let detail = match stage {
                    1 => INITIAL_ERRNO.load(SeqCst),
                    3 => 0,
                    4 => {
                        (reader_kind, reader_detail) = reader_error(&error);
                        reader_detail
                    }
                    7 => (-WAIT_RETURN.load(SeqCst)).max(0) as u32,
                    _ => errno_from(&error).expect("original errno cause"),
                };
                if stage >= 5 {
                    reader_kind = 0;
                }
                (1, stage, detail)
            }
        }
    } else {
        control(command)
    };
    let mut output = [0_u8; 64];
    let words = [u32::from(command), failed, stage, detail, original::cached_state(),
                 INITIAL_ERRNO.load(SeqCst)];
    for (index, value) in words.into_iter().enumerate() {
        output[index*4..index*4+4].copy_from_slice(&value.to_le_bytes());
    }
    output[24..32].copy_from_slice(&ordinal.to_le_bytes());
    output[32..40].copy_from_slice(&SET_ATTEMPTS.load(SeqCst).to_le_bytes());
    output[40..44].copy_from_slice(&PROPERTY.load(SeqCst).to_le_bytes());
    output[44..48].copy_from_slice(&reader_kind.to_le_bytes());
    output[48..56].copy_from_slice(&WAIT_RETURN.load(SeqCst).to_le_bytes());
    output[56..60].copy_from_slice(&reader_detail.to_le_bytes());
    output
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 3);
    let qualified = args[1] == "qualification";
    assert!(qualified || args[1] == "normal");
    install_filter(&args[2]);
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    let mut command = [0_u8];
    let mut ordinal = 0_u64;
    loop {
        match input.read(&mut command)? {
            0 => break,
            1 if command[0] == 1 || (qualified && (2..=11).contains(&command[0])) => {
                ordinal += 1;
                output.write_all(&observe(command[0], ordinal))?;
                output.flush()?;
            }
            _ => std::process::exit(64),
        }
    }
    Ok(())
}
