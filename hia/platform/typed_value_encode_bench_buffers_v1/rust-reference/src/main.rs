//! Synthetic typed Value serialization oracle only. The input is the existing
//! public test tape's positive typed cases, not a network or admission parser.
//! All emitted JSON bytes come from the actual pinned serde_json Value.
use serde_json::{Map, Number, Value};
use std::io::{self, Read, Write};

fn take<'a>(input: &'a [u8], pos: &mut usize, n: usize) -> &'a [u8] {
    let end = pos.checked_add(n).expect("positive synthetic tape extent");
    let out = input.get(*pos..end).expect("complete positive tape");
    *pos = end;
    out
}
fn u32_at(input: &[u8], pos: &mut usize) -> usize {
    u32::from_le_bytes(take(input, pos, 4).try_into().unwrap()) as usize
}
fn u64_at(input: &[u8], pos: &mut usize) -> u64 {
    u64::from_le_bytes(take(input, pos, 8).try_into().unwrap())
}
fn typed_node(input: &[u8], pos: &mut usize, depth: usize) -> Value {
    assert!(depth <= 128, "positive typed fixture depth");
    let tag = take(input, pos, 1)[0];
    let len = u32_at(input, pos);
    let body = take(input, pos, len);
    let mut at = 0;
    let result = match tag {
        0 => Value::Null,
        1 => Value::Bool(false),
        2 => Value::Bool(true),
        3 => Value::Number(Number::from(u64_at(body, &mut at))),
        4 => Value::Number(Number::from(u64_at(body, &mut at) as i64)),
        5 => {
            let float = f64::from_bits(u64_at(body, &mut at));
            Value::Number(Number::from_f64(float).expect("finite positive typed float"))
        }
        6 => {
            let text = std::str::from_utf8(take(body, &mut at, len)).unwrap();
            Value::String(text.to_owned())
        }
        7 => {
            let count = u32_at(body, &mut at);
            let mut rows = Vec::with_capacity(count);
            for _ in 0..count {
                rows.push(typed_node(body, &mut at, depth + 1));
            }
            Value::Array(rows)
        }
        8 => {
            let count = u32_at(body, &mut at);
            let mut rows = Map::new();
            for _ in 0..count {
                let key_len = u32_at(body, &mut at);
                let key = std::str::from_utf8(take(body, &mut at, key_len)).unwrap();
                assert!(rows
                    .insert(key.to_owned(), typed_node(body, &mut at, depth + 1))
                    .is_none());
            }
            Value::Object(rows)
        }
        _ => panic!("non-positive typed fixture tag"),
    };
    assert_eq!(at, body.len(), "complete positive typed payload");
    result
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut pos = 0;
    let count = u32_at(&input, &mut pos);
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    out.write_all(&(count as u32).to_le_bytes())?;
    for _ in 0..count {
        let n = usize::try_from(u64_at(&input, &mut pos)).unwrap();
        let tape = take(&input, &mut pos, n);
        assert_eq!(&tape[..4], b"JVT2");
        assert!(tape[4] <= 1);
        let mut at = 5;
        let value = typed_node(tape, &mut at, tape[4] as usize);
        assert_eq!(at, tape.len());
        let bytes = serde_json::to_vec(&value).expect("actual original Value serialization");
        out.write_all(&(bytes.len() as u64).to_le_bytes())?;
        out.write_all(&bytes)?;
    }
    assert_eq!(pos, input.len());
    out.flush()
}
