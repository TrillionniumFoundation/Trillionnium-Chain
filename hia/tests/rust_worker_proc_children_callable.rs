//! Execute the exact original child_ids loop and the typed native adapter.
use std::collections::BTreeSet;
use std::io::{self, Read, Write};

fn original_children(bytes: &[u8]) -> Result<Vec<u32>, Box<dyn std::error::Error + Send + Sync>> {
    let mut children: BTreeSet<u32> = BTreeSet::new();
    include_original_children_loop!();
    Ok(children.into_iter().collect())
}

include_native_binding!();

fn observe(raw: &[u8], native: bool) -> Vec<u8> {
    let result = if native {
        binding::parse_children(raw)
    } else {
        original_children(raw)
    };
    let mut utf8_at = u64::MAX;
    let mut utf8_length = u64::MAX;
    let (code, values, display, debug) = match result {
        Ok(values) => (0_u32, values, String::new(), String::new()),
        Err(error) => {
            let code = if let Some(utf8) = error.downcast_ref::<std::str::Utf8Error>() {
                utf8_at = utf8.valid_up_to() as u64;
                utf8_length = utf8.error_len().map_or(u64::MAX, |value| value as u64);
                1
            } else if let Some(integer) = error.downcast_ref::<std::num::ParseIntError>() {
                match integer.kind() {
                    std::num::IntErrorKind::Empty => 4,
                    std::num::IntErrorKind::InvalidDigit => 5,
                    std::num::IntErrorKind::PosOverflow => 6,
                    other => panic!("unexpected original unsigned error: {other:?}"),
                }
            } else if error.downcast_ref::<binding::InvalidNativeChildren>().is_some() {
                255
            } else {
                match error.to_string().as_str() {
                    "worker proc input limit" => 100,
                    other => panic!("unexpected child-list error: {other}"),
                }
            };
            (code, Vec::new(), error.to_string(), format!("{error:?}"))
        }
    };
    let mut output = Vec::new();
    output.extend_from_slice(&code.to_le_bytes());
    output.extend_from_slice(&(values.len() as u32).to_le_bytes());
    output.extend_from_slice(&utf8_at.to_le_bytes());
    output.extend_from_slice(&utf8_length.to_le_bytes());
    for value in values {
        output.extend_from_slice(&value.to_le_bytes());
    }
    for value in [&display, &debug] {
        output.extend_from_slice(&(value.len() as u32).to_le_bytes());
        output.extend_from_slice(value.as_bytes());
    }
    output
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 2);
    assert!(args[1] == "native" || args[1] == "original");
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert!(rest.len() >= 4);
        let length = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        assert!(length <= 1024 * 1024 + 1 && rest.len() >= 4 + length);
        let row = observe(&rest[4..4 + length], args[1] == "native");
        output.write_all(&(row.len() as u32).to_le_bytes())?;
        output.write_all(&row)?;
        rest = &rest[4 + length..];
    }
    output.flush()
}
