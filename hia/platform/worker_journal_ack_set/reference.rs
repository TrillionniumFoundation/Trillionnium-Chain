//! Typed-input observer for the unchanged load_acked/is_task_acked functions.
//! The fixture replaces the preceding JSON/filesystem admission boundary only.
use std::collections::HashSet;
use std::io::{Read, Write};
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
struct ObservedAck { task_id: u64, status: String }
struct Cursor<'a> { raw: &'a [u8], at: usize }
impl<'a> Cursor<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8]> {
        let end = self.at.checked_add(count).ok_or("fixture extent")?;
        let value = self.raw.get(self.at..end).ok_or("fixture extent")?;
        self.at = end;
        Ok(value)
    }
    fn word(&mut self) -> Result<u64> { Ok(u64::from_le_bytes(self.take(8)?.try_into()?)) }
}
fn load_ack_records(path: &Path) -> Result<Vec<ObservedAck>> {
    let raw = std::fs::read(path)?;
    let mut cursor = Cursor { raw: &raw, at: 0 };
    if cursor.take(8)? != b"WJAKOR01" { return Err("fixture tag".into()); }
    let count = usize::try_from(cursor.word()?)?;
    let mut rows = Vec::with_capacity(count);
    for _ in 0..count {
        let task_id = cursor.word()?;
        let size = usize::try_from(cursor.word()?)?;
        let status = std::str::from_utf8(cursor.take(size)?)?.to_owned();
        rows.push(ObservedAck { task_id, status });
    }
    if cursor.at != raw.len() { return Err("fixture trailing bytes".into()); }
    Ok(rows)
}

// ORIGINAL_LOAD_ACKED
// ORIGINAL_IS_TASK_ACKED

fn main() -> Result<()> {
    let path = std::env::args_os().nth(1).ok_or("typed fixture path")?;
    let path = Path::new(&path);
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input)?;
    let mut queries = Cursor { raw: &input, at: 0 };
    let count = queries.word()?;
    let mut set: Vec<u64> = load_acked(path)?.into_iter().collect();
    set.sort_unstable();
    let mut out = std::io::stdout().lock();
    out.write_all(&(set.len() as u64).to_le_bytes())?;
    out.write_all(&count.to_le_bytes())?;
    for item in set { out.write_all(&item.to_le_bytes())?; }
    for _ in 0..count {
        let query = queries.word()?;
        out.write_all(&[u8::from(is_task_acked(path, query)?)])?;
    }
    if queries.at != input.len() { return Err("query trailing bytes".into()); }
    out.flush()?;
    Ok(())
}
