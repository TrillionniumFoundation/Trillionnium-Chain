// Typed projection adapter for the byte-for-byte original receiver-pair predicate.
use std::io::{self, Read, Write};
type Result<T> = std::result::Result<T, String>;

struct Claim<'a> {
    parent: &'a str,
    generation: u64,
    native_task: &'a str,
    instance_class: &'a str,
    task_binding: &'a str,
}

mod hex {
    pub(super) fn encode(bytes: [u8; 32]) -> String {
        use std::fmt::Write;
        let mut text = String::with_capacity(64);
        for byte in bytes {
            write!(text, "{byte:02x}").unwrap();
        }
        text
    }
}

include!("frozen_receiver_pair.rs");

fn word(raw: &[u8], at: usize) -> Option<u64> {
    Some(u64::from_le_bytes(raw.get(at..at.checked_add(8)?)?.try_into().ok()?))
}

fn compare(raw: &[u8]) -> Option<u8> {
    if !(128..=4096).contains(&raw.len()) || raw.get(..8)? != b"HIAHRP01" {
        return None;
    }
    let parent = raw.get(8..40)?.try_into().ok()?;
    let mut offset = 128usize;
    let mut fields = [""; 8];
    for (index, item) in fields.iter_mut().enumerate() {
        let length = usize::try_from(word(raw, 64 + 8 * index)?).ok()?;
        let end = offset.checked_add(length)?;
        *item = std::str::from_utf8(raw.get(offset..end)?).ok()?;
        offset = end;
    }
    if offset != raw.len() {
        return None;
    }
    let v = Claim {
        generation: word(raw, 48)?,
        parent: fields[0],
        native_task: fields[2],
        instance_class: fields[4],
        task_binding: fields[6],
    };
    let a = Claim {
        generation: word(raw, 56)?,
        parent: fields[1],
        native_task: fields[3],
        instance_class: fields[5],
        task_binding: fields[7],
    };
    match exact_receiver_pair(parent, word(raw, 40)?, v, a) {
        Ok(()) => Some(0),
        Err(error) if error == "OWNER_CONTINUOUS_RECEIVER_PAIR" => Some(1),
        Err(other) => panic!("changed original error: {other}"),
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut out = Vec::new();
    while !rest.is_empty() {
        let Some((prefix, body)) = rest.split_at_checked(4) else {
            break;
        };
        let len = u32::from_le_bytes(prefix.try_into().unwrap()) as usize;
        let Some((row, next)) = body.split_at_checked(len) else {
            break;
        };
        out.push(compare(row).unwrap_or(100));
        rest = next;
    }
    if !rest.is_empty() {
        return Err(io::Error::other("incomplete comparator input"));
    }
    io::stdout().write_all(&out)
}
