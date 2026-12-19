//! Test-only observer. Production normalization and reverse selection functions
//! are inserted unchanged from the exact original main.rs before compilation.
//! Typed fixture input replaces only the preceding journal read boundary.
#![allow(dead_code)]

use std::io::{self, Read, Write};
use std::path::Path;

type Result<T> = std::result::Result<T, io::Error>;

#[derive(Clone)]
struct AckRecord {
    task_id: u64,
    commit_tx_hash: Option<String>,
    reveal_tx_hash: Option<String>,
}

struct PersistedAckHashes {
    commit_tx_hash: Option<String>,
    reveal_tx_hash: Option<String>,
}

fn word(input: &mut &[u8]) -> u64 {
    let (head, tail) = input.split_at(8);
    *input = tail;
    u64::from_le_bytes(head.try_into().unwrap())
}

fn string(input: &mut &[u8]) -> Option<String> {
    let tag = input[0];
    *input = &input[1..];
    let count = usize::try_from(word(input)).unwrap();
    let (head, tail) = input.split_at(count);
    *input = tail;
    match tag {
        0 => {
            assert!(head.is_empty());
            None
        }
        1 => Some(std::str::from_utf8(head).unwrap().to_owned()),
        _ => panic!("invalid observer option tag"),
    }
}

fn emit(output: &mut Vec<u8>, value: Option<String>) {
    match value {
        None => {
            output.push(0);
            output.extend_from_slice(&0_u64.to_le_bytes());
        }
        Some(value) => {
            output.push(1);
            output.extend_from_slice(&(value.len() as u64).to_le_bytes());
            output.extend_from_slice(value.as_bytes());
        }
    }
}

fn load_ack_records(path: &Path) -> Result<Vec<AckRecord>> {
    let bytes = std::fs::read(path)?;
    assert_eq!(&bytes[..8], b"WJPOR02\0");
    let mut input = &bytes[8..];
    let count = word(&mut input);
    let mut records = Vec::new();
    for _ in 0..count {
        records.push(AckRecord {
            task_id: word(&mut input),
            commit_tx_hash: string(&mut input),
            reveal_tx_hash: string(&mut input),
        });
    }
    assert!(input.is_empty());
    Ok(records)
}

// ORIGINAL_IS_RECEIPT_QUOTE_WRAPPER
// ORIGINAL_IS_RECEIPT_BRACKET_WRAPPER
// ORIGINAL_IS_INVISIBLE_FILLER
// ORIGINAL_NORMALIZE_CANDIDATE_TX_HASH
// ORIGINAL_PARSE_TX_HASH
// ORIGINAL_NORMALIZE_PERSISTED_TX_HASH
// ORIGINAL_PERSISTED_ACK_HASHES_FOR_TASK

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes).unwrap();
    let mut input = bytes.as_slice();
    let count = word(&mut input);
    let mut output = count.to_le_bytes().to_vec();
    match args[1].as_str() {
        "normalize" => {
            for _ in 0..count {
                emit(&mut output, normalize_persisted_tx_hash(string(&mut input)));
            }
        }
        "select" => {
            let path = Path::new(&args[2]);
            for _ in 0..count {
                let result = persisted_ack_hashes_for_task(path, word(&mut input)).unwrap();
                emit(&mut output, result.commit_tx_hash);
                emit(&mut output, result.reveal_tx_hash);
            }
        }
        _ => panic!("invalid observer operation"),
    }
    assert!(input.is_empty());
    io::stdout().write_all(&output).unwrap();
}
