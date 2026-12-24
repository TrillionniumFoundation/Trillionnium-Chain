use std::io::{self, Read, Write};
use std::time::{SystemTime, UNIX_EPOCH};

include_original_now_ms!();

extern "C" {
    fn trnm_clock_fixture_set(mode: u64, seconds: i64, nanoseconds: i64, error: i32);
    fn trnm_clock_fixture_calls() -> u64;
}

fn word(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    assert_eq!(input.len() % 32, 0);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for row in input.chunks_exact(32) {
        unsafe { trnm_clock_fixture_set(word(row, 0), word(row, 8) as i64,
                                        word(row, 16) as i64, word(row, 24) as i32) };
        let observed = std::panic::catch_unwind(now_ms);
        let calls = unsafe { trnm_clock_fixture_calls() };
        let (status, value) = match observed {
            Ok(value) => (0_u64, value),
            Err(_) => (1_u64, u128::MAX),
        };
        for part in [status, calls, value as u64, (value >> 64) as u64] {
            out.write_all(&part.to_le_bytes())?;
        }
    }
    out.flush()
}
