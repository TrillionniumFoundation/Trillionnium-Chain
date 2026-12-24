// Standalone adapter for the exact original delta/encoded-packet comparison.
use std::io::{self, Read, Write};

struct Error(&'static str);
impl From<&str> for Error {
    fn from(message: &str) -> Self {
        // The frozen ensure has only one bounded literal in this projection.
        assert_eq!(message, "STORAGE_WRITE");
        Self("STORAGE_WRITE")
    }
}
impl Error {
    fn local_integrity(self) -> Self {
        self
    }
}

type Result<T> = std::result::Result<T, Error>;
type Delta = (String, Option<Vec<u8>>, Option<Vec<u8>>);
enum ExecutionProgress {
    BeforeDurableCommit,
}

struct Packet<'a>(&'a [u8]);
impl Packet<'_> {
    fn encode_for_settings(&self, _: &()) -> Result<Vec<u8>> {
        Ok(self.0.to_vec())
    }
}
struct OriginalBoundary<'a> {
    actual_deltas: Vec<Delta>,
    packet: &'a [u8],
    settings: (),
}
impl OriginalBoundary<'_> {
    fn delta_rows_with_progress(
        &self,
        _: [u8; 32],
        checkpoint: &mut dyn FnMut() -> Result<()>,
    ) -> Result<Vec<Delta>> {
        checkpoint()?;
        Ok(self.actual_deltas.clone())
    }
    fn packet(&self, _: [u8; 32]) -> Result<Packet<'_>> {
        Ok(Packet(self.packet))
    }
}

include!("frozen_admission_readback.rs");

fn word(raw: &mut &[u8]) -> Option<u64> {
    let (field, rest) = raw.split_at_checked(8)?;
    *raw = rest;
    Some(u64::from_le_bytes(field.try_into().ok()?))
}
fn take<'a>(raw: &mut &'a [u8], size: u64) -> Option<&'a [u8]> {
    let (field, rest) = raw.split_at_checked(usize::try_from(size).ok()?)?;
    *raw = rest;
    Some(field)
}
fn optional(raw: &mut &[u8]) -> Option<Option<Vec<u8>>> {
    match word(raw)? {
        u64::MAX => Some(None),
        n => Some(Some(take(raw, n)?.to_vec())),
    }
}
fn rows(mut raw: &[u8]) -> Option<Vec<Delta>> {
    let count = word(&mut raw)?;
    if count > 256 {
        return None;
    }
    let mut rows = Vec::new();
    for _ in 0..count {
        let key_len = word(&mut raw)?;
        let key = String::from_utf8(take(&mut raw, key_len)?.to_vec()).ok()?;
        rows.push((key, optional(&mut raw)?, optional(&mut raw)?));
    }
    if !raw.is_empty() {
        return None;
    }
    Some(rows)
}
fn check(input: &[u8]) -> Option<u8> {
    if !(40..=1_048_576).contains(&input.len()) {
        return None;
    }
    let mut raw = input.strip_prefix(b"HIAARB01")?;
    let sizes = [
        word(&mut raw)?,
        word(&mut raw)?,
        word(&mut raw)?,
        word(&mut raw)?,
    ];
    if sizes.into_iter().any(|size| size > 1_048_576) {
        return None;
    }
    let expected = rows(take(&mut raw, sizes[0])?)?;
    let actual = rows(take(&mut raw, sizes[1])?)?;
    let bytes = take(&mut raw, sizes[2])?;
    let packet = take(&mut raw, sizes[3])?;
    if !raw.is_empty() {
        return None;
    }
    match (OriginalBoundary {
        actual_deltas: actual,
        packet,
        settings: (),
    })
    .exact_readback(expected, bytes)
    {
        Ok(()) => Some(0),
        Err(Error("STORAGE_WRITE")) => Some(1),
        Err(Error(other)) => panic!("Unexpected original refusal: {other}"),
    }
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut raw = input.as_slice();
    let mut out = Vec::new();
    while !raw.is_empty() {
        let Some((prefix, rest)) = raw.split_at_checked(4) else {
            break;
        };
        let len = u32::from_le_bytes(prefix.try_into().unwrap()) as usize;
        let Some((row, next)) = rest.split_at_checked(len) else {
            break;
        };
        out.push(check(row).unwrap_or(100));
        raw = next;
    }
    if !raw.is_empty() {
        return Err(io::Error::other("incomplete projection batch"));
    }
    io::stdout().write_all(&out)
}
