// Thin standalone adapter for the original private validate_page body.
// packet contents are immaterial to that function; real String lengths are not.
use std::io::{self, Read, Write};

type Hash = [u8; 32];
type Result<T> = std::result::Result<T, String>;

struct Settings {
    mode: bool,
    hashes: [Hash; 3],
}
impl Settings {
    fn is_native_pq_application_v6(&self) -> bool {
        self.mode
    }
    fn network(&self) -> Hash {
        self.hashes[0]
    }
    fn parameters(&self) -> Hash {
        self.hashes[1]
    }
    fn genesis(&self) -> Hash {
        self.hashes[2]
    }
}

struct Page {
    schema: String,
    network: String,
    parameters: String,
    genesis: String,
    tip: String,
    after: String,
    packets: Vec<String>,
    complete: bool,
}

mod hex {
    pub(super) fn encode(hash: super::Hash) -> String {
        use std::fmt::Write;
        let mut out = String::with_capacity(64);
        for byte in hash {
            write!(out, "{byte:02x}").unwrap();
        }
        out
    }
}

include!("frozen_validate_page.rs");

fn u64_at(raw: &[u8], at: usize) -> Option<usize> {
    let field = raw.get(at..at.checked_add(8)?)?;
    usize::try_from(u64::from_le_bytes(field.try_into().ok()?)).ok()
}

fn flag(raw: &[u8], at: usize) -> Option<bool> {
    match u64_at(raw, at)? {
        0 => Some(false),
        1 => Some(true),
        _ => None,
    }
}

fn decode(raw: &[u8]) -> Option<(Settings, Page, Hash, Hash)> {
    if !(240..=4096).contains(&raw.len()) || raw.get(..8)? != b"HIAHIP01" {
        return None;
    }
    let mode = flag(raw, 8)?;
    let complete = flag(raw, 16)?;
    let count = u64_at(raw, 24)?;
    if count > 64 {
        return None;
    }
    let hash = |index: usize| -> Option<Hash> {
        let at = 32 + 32 * index;
        raw.get(at..at + 32)?.try_into().ok()
    };
    let mut offset = 240usize;
    let mut string = |index| -> Option<String> {
        let width = u64_at(raw, 192 + 8 * index)?;
        let end = offset.checked_add(width)?;
        let value = std::str::from_utf8(raw.get(offset..end)?).ok()?.to_owned();
        offset = end;
        Some(value)
    };
    let schema = string(0usize)?;
    let network = string(1)?;
    let parameters = string(2)?;
    let genesis = string(3)?;
    let tip = string(4)?;
    let after = string(5)?;
    if raw.len() != offset.checked_add(count * 8)? {
        return None;
    }

    let mut widths = Vec::with_capacity(count);
    let mut aggregate = 0usize;
    for index in 0..count {
        let width = u64_at(raw, offset + 8 * index)?;
        aggregate = aggregate.checked_add(width)?;
        widths.push(width);
    }
    // The std-only fixture materializes actual Strings but never reserves
    // more than four MiB. Larger synthetic projections are not Rust cases.
    if aggregate > 4 * 1024 * 1024 {
        return None;
    }
    let packets = widths.into_iter().map(|width| "0".repeat(width)).collect();
    Some((
        Settings { mode, hashes: [hash(0)?, hash(1)?, hash(2)?] },
        Page { schema, network, parameters, genesis, tip, after, packets, complete },
        hash(3)?,
        hash(4)?,
    ))
}

fn observe(frame: &[u8]) -> u8 {
    let Some((settings, page, tip, after)) = decode(frame) else {
        return 100;
    };
    match validate_page(&settings, &page, tip, after) {
        Ok(()) => 0,
        Err(err) => match err.as_str() {
            "PAGE_CONTEXT" => 1,
            "PAGE_CURSOR" => 2,
            "EMPTY_PAGE" => 3,
            "PAGE_LIMIT" => 4,
            _ => panic!("unknown original page error: {err}"),
        },
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().take(256 * (8192 + 4) + 1).read_to_end(&mut input)?;
    if input.len() > 256 * (8192 + 4) {
        return Err(io::Error::other("oversize comparator batch"));
    }
    let mut out = io::stdout().lock();
    let mut remaining = input.as_slice();
    while !remaining.is_empty() {
        let Some((length, rest)) = remaining.split_first_chunk::<4>() else {
            return Err(io::Error::other("short comparator batch length"));
        };
        let n = u32::from_le_bytes(*length) as usize;
        let Some((frame, next)) = rest.split_at_checked(n) else {
            return Err(io::Error::other("short comparator batch frame"));
        };
        out.write_all(&[observe(frame)])?;
        remaining = next;
    }
    out.flush()
}
