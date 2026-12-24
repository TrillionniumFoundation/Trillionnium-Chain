//! The active original child_ids token loop is inserted byte-for-byte.
use std::collections::BTreeSet;
use std::io::{self, Read, Write};

fn original_children(bytes: &[u8]) -> Result<Vec<u32>, Box<dyn std::error::Error>> {
    let mut children: BTreeSet<u32> = BTreeSet::new();
    include_original_children_loop!();
    Ok(children.into_iter().collect())
}

fn observe(bytes: &[u8]) -> (u32, Vec<u32>) {
    match original_children(bytes) {
        Ok(values) => (0, values),
        Err(error) if error.downcast_ref::<std::str::Utf8Error>().is_some() => (1, Vec::new()),
        Err(error) => {
            let integer = error.downcast_ref::<std::num::ParseIntError>().expect("original integer error");
            let code = match integer.kind() {
                std::num::IntErrorKind::Empty => 4,
                std::num::IntErrorKind::InvalidDigit => 5,
                std::num::IntErrorKind::PosOverflow => 6,
                other => panic!("unexpected original child ID error: {other:?}"),
            };
            (code, Vec::new())
        }
    }
}

fn main() -> io::Result<()> {
    let mut wire = Vec::new();
    io::stdin().read_to_end(&mut wire)?;
    let mut rest = wire.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert!(rest.len() >= 4);
        let length = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        assert!(length <= 1024 * 1024 && rest.len() >= length + 4);
        let (status, values) = observe(&rest[4..length + 4]);
        output.write_all(&status.to_le_bytes())?;
        output.write_all(&(values.len() as u32).to_le_bytes())?;
        for value in values {
            output.write_all(&value.to_le_bytes())?;
        }
        rest = &rest[length + 4..];
    }
    output.flush()
}
