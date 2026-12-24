// The runner prepends byte-identical declarations from the retained Worker main.rs.
// This adapter supplies input framing only; the actual original function decides.
use std::io::{self, Read, Write};

fn main() -> io::Result<()> {
    assert_eq!(usize::BITS, 64, "the original Worker target is 64-bit");
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let mut remaining = bytes.as_slice();
    let mut verdicts = Vec::new();
    while !remaining.is_empty() {
        let header = remaining.get(..16).ok_or_else(|| {
            io::Error::new(io::ErrorKind::UnexpectedEof, "incomplete oracle header")
        })?;
        let length = usize::try_from(u64::from_le_bytes(header[..8].try_into().unwrap()))
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "oracle extent"))?;
        let maximum = usize::try_from(u64::from_le_bytes(header[8..].try_into().unwrap()))
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "oracle maximum"))?;
        let after = remaining.get(16..).unwrap();
        let raw = after.get(..length).ok_or_else(|| {
            io::Error::new(io::ErrorKind::UnexpectedEof, "incomplete oracle value")
        })?;
        let code = match std::str::from_utf8(raw) {
            Ok(text) => match verify_model_output(text, maximum) {
                ("accepted", "ok") => 0,
                ("rejected", "empty_output") => 1,
                ("rejected", "output_too_long") => 2,
                _ => {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "unknown original verdict",
                    ))
                }
            },
            // Invalid bytes cannot inhabit the original &str argument.
            Err(_) => 255,
        };
        verdicts.push(code);
        remaining = &after[length..];
    }
    io::stdout().write_all(&verdicts)
}
