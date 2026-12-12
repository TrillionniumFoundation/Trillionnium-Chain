use std::io::{self, Read, Write};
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

include_original_identity!();
include_original_parse_identity!();

fn observe(raw: &[u8]) -> [u8; 24] {
    let mut output = [0_u8; 24];
    let code = match parse_identity(raw) {
        Ok(identity) => {
            output[4..8].copy_from_slice(&identity.pid.to_le_bytes());
            output[8..12].copy_from_slice(&identity.parent.to_le_bytes());
            output[12..16].copy_from_slice(&identity.group.to_le_bytes());
            output[16..24].copy_from_slice(&identity.starttime.to_le_bytes());
            0_u32
        }
        Err(error) => {
            if error.downcast_ref::<std::str::Utf8Error>().is_some() {
                1
            } else if let Some(integer) = error.downcast_ref::<std::num::ParseIntError>() {
                match integer.kind() {
                    std::num::IntErrorKind::Empty => 4,
                    std::num::IntErrorKind::InvalidDigit => 5,
                    std::num::IntErrorKind::PosOverflow => 6,
                    other => panic!("unexpected retained unsigned parse error: {other:?}"),
                }
            } else {
                match error.to_string().as_str() {
                    "worker proc stat shape" => 2,
                    "worker proc pid" => 3,
                    "worker proc stat fields" => 7,
                    other => panic!("unexpected retained identity error: {other}"),
                }
            }
        }
    };
    output[..4].copy_from_slice(&code.to_le_bytes());
    output
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert!(rest.len() >= 4);
        let length = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        assert!(length <= 1024 * 1024 && rest.len() >= 4 + length);
        output.write_all(&observe(&rest[4..4 + length]))?;
        rest = &rest[4 + length..];
    }
    output.flush()
}
