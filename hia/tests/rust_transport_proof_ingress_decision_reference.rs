//! Test reference using unchanged proof-admission policy, with no node or network.
use std::io::{self, BufRead};
#[path = "../../trillionnium/crates/trnm-transport/src/proof_admission.rs"]
mod original;

use original::{bounded_ingress, Refusal};

fn fixed(data: &[u8], at: usize) -> [u8; 32] {
    data[at..at + 32].try_into().unwrap()
}

fn observe(data: &[u8]) -> u32 {
    assert_eq!(&data[..8], b"TPID0001");
    assert_eq!(&data[10..16], &[0; 6]);
    let (public, recovery) = bounded_ingress();
    let mut held = Vec::new();
    let chunks = data[80..].chunks_exact(65);
    assert!(chunks.remainder().is_empty());
    for row in chunks {
        let permit = match row[0] {
            0 => public.try_acquire(fixed(row, 1), fixed(row, 33)),
            1 => {
                assert_eq!(fixed(row, 1), [0; 32]);
                recovery.try_acquire(fixed(row, 33))
            }
            _ => panic!("Invalid typed held permit"),
        };
        held.push(permit.expect("Every declared prior permit was actually acquired"));
    }
    // Stop and resume the existing owner while holding old permits. This
    // preserves their capacity and duplicate checks without changing the
    // typed snapshot's count or inventing newly admitted work.
    recovery.stop().unwrap();
    match data[9] {
        0 => recovery.resume().unwrap(),
        1 => {}
        _ => panic!("Invalid stopped flag"),
    }
    assert!(held.iter().all(|permit| permit.cancelled()));
    let result = match data[8] {
        0 => public.try_acquire(fixed(data, 16), fixed(data, 48)),
        1 => {
            assert_eq!(fixed(data, 16), [0; 32]);
            recovery.try_acquire(fixed(data, 48))
        }
        _ => panic!("Invalid lane"),
    };
    match result {
        Ok(_) => 0,
        Err(Refusal::GlobalBusy) => 16,
        Err(Refusal::PeerBusy) => 17,
        Err(Refusal::Duplicate) => 18,
        Err(Refusal::Stopped) => 19,
        Err(Refusal::Poisoned) => panic!("Controlled original mutex was unexpectedly poisoned"),
    }
}

fn main() -> io::Result<()> {
    for line in io::stdin().lock().lines() {
        let line = line?;
        assert_eq!(line.len() % 2, 0);
        let raw: Vec<_> = line
            .as_bytes()
            .chunks_exact(2)
            .map(|b| u8::from_str_radix(std::str::from_utf8(b).unwrap(), 16).unwrap())
            .collect();
        println!("{}", observe(&raw));
    }
    Ok(())
}
