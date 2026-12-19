//! Qualification driver. The five retained Worker declarations are inserted
//! verbatim; this file supplies only error projection and owned fault setup.
use std::fs::File;
use std::io::{self, ErrorKind, Read, Write};
use std::path::Path;

extern crate self as anyhow;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

trait Context<T> {
    fn context(self, message: &'static str) -> Result<T>;
}

impl<T> Context<T> for Option<T> {
    fn context(self, message: &'static str) -> Result<T> {
        self.ok_or_else(|| io::Error::other(message).into())
    }
}

#[macro_export]
macro_rules! ensure {
    ($condition:expr, $message:expr) => {
        if !$condition {
            return Err(io::Error::other($message).into());
        }
    };
}

include_original_maximum!();
include_original_identity_type!();
include_original_read_bounded!();
include_original_parse_identity!();
include_original_identity!();

#[repr(C)]
struct Filter {
    code: u16,
    jt: u8,
    jf: u8,
    k: u32,
}

#[repr(C)]
struct Program {
    len: u16,
    filter: *const Filter,
}

extern "C" {
    fn prctl(option: i32, ...) -> i32;
}

fn install_owned_fault(number: i32, errno: u32) {
    if number < 0 {
        assert_eq!(errno, 0);
        return;
    }
    assert!(matches!(number, 0 | 3 | 257) && (1..=4095).contains(&errno));
    let rows = if number == 0 {
        // Leave stdin transport and stdout alone; the original File owns fd >= 3.
        vec![(0x20, 0, 0, 0), (0x15, 0, 3, 0), (0x20, 0, 0, 16),
             (0x35, 0, 1, 3), (0x06, 0, 0, 0x50000 | errno),
             (0x06, 0, 0, 0x7fff0000)]
    } else {
        vec![(0x20, 0, 0, 0), (0x15, 0, 1, number as u32),
             (0x06, 0, 0, 0x50000 | errno), (0x06, 0, 0, 0x7fff0000)]
    };
    let filters: Vec<_> = rows.into_iter()
        .map(|(code, jt, jf, k)| Filter { code, jt, jf, k }).collect();
    let program = Program { len: filters.len() as u16, filter: filters.as_ptr() };
    // Applied inside this newly spawned oracle only, after its dynamic loader.
    unsafe {
        assert_eq!(prctl(38, 1_usize, 0_usize, 0_usize, 0_usize), 0);
        assert_eq!(prctl(22, 2_usize, &program as *const Program, 0_usize, 0_usize), 0);
    }
}

fn observe(result: Result<Option<Identity>>) -> [u8; 28] {
    let mut output = [0_u8; 28];
    let (kind, detail) = match result {
        Ok(Some(value)) => {
            output[8..12].copy_from_slice(&value.pid.to_le_bytes());
            output[12..16].copy_from_slice(&value.parent.to_le_bytes());
            output[16..20].copy_from_slice(&value.group.to_le_bytes());
            output[20..28].copy_from_slice(&value.starttime.to_le_bytes());
            (0_u32, 0_u32)
        }
        Ok(None) => (1, 2),
        Err(error) => {
            if let Some(errno) = error.downcast_ref::<io::Error>().and_then(io::Error::raw_os_error) {
                (2, errno as u32)
            } else if error.downcast_ref::<std::str::Utf8Error>().is_some() {
                (3, 1)
            } else if let Some(integer) = error.downcast_ref::<std::num::ParseIntError>() {
                let code = match integer.kind() {
                    std::num::IntErrorKind::Empty => 4,
                    std::num::IntErrorKind::InvalidDigit => 5,
                    std::num::IntErrorKind::PosOverflow => 6,
                    other => panic!("unexpected retained parse error: {other:?}"),
                };
                (3, code)
            } else {
                match error.to_string().as_str() {
                    "worker proc input limit" => (4, 100),
                    "worker proc stat shape" => (3, 2),
                    "worker proc pid" => (3, 3),
                    "worker proc stat fields" => (3, 7),
                    other => panic!("unexpected retained proc error: {other}"),
                }
            }
        }
    };
    output[..4].copy_from_slice(&kind.to_le_bytes());
    output[4..8].copy_from_slice(&detail.to_le_bytes());
    output
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 5);
    let fault: i32 = args[3].parse().unwrap();
    let errno: u32 = args[4].parse().unwrap();
    let pid = if args[1] == "pid" { Some(args[2].parse().unwrap()) } else { None };
    assert!(args[1] == "pid" || args[1] == "path");
    install_owned_fault(fault, errno);
    let result = match pid {
        Some(value) => identity(value),
        None => read_bounded(Path::new(&args[2])).and_then(|raw| parse_identity(&raw).map(Some)),
    };
    io::stdout().write_all(&observe(result))
}
