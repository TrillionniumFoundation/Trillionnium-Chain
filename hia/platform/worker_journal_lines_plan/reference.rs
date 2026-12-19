use std::io::{Read, Write};
fn main() {
    let mut raw = Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    let mut status = 0u64;
    if raw.len() > 67_108_864 { status = 0xffff_fffd; }
    else if !raw.is_empty() && raw.last() != Some(&b'\n') { status = 0xffff_fffc; }
    let mut rows = Vec::new();
    let mut maximum = 0usize;
    let mut physical = 0usize;
    if status == 0 {
        let text = std::str::from_utf8(&raw).unwrap();
        for (number, line) in text.lines().enumerate() {
            physical = number + 1;
            if line.trim().is_empty() { continue; }
            if rows.len() == 100_000 { status = 0xffff_fff9; break; }
            maximum = maximum.max(line.len());
            rows.push((line.as_ptr() as usize - text.as_ptr() as usize, line.len(), number + 1));
        }
    }
    let mut out = std::io::stdout().lock();
    out.write_all(&status.to_le_bytes()).unwrap();
    if status != 0 { return; }
    let words = [u64::from_le_bytes(*b"WJLINES1"), rows.len() as u64, maximum as u64,
                 raw.len() as u64, physical as u64, (64 + 24 * rows.len()) as u64, 0, 0];
    for value in words { out.write_all(&value.to_le_bytes()).unwrap(); }
    for (offset, length, line) in rows {
        for value in [offset, length, line] { out.write_all(&(value as u64).to_le_bytes()).unwrap(); }
    }
}
