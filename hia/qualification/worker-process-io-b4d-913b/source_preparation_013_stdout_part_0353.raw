//! Complete deterministic guarded replay of the corrected fixed-timeout owner.
//! All natural errno transitions from the original fixture plus exact edges.
use std::{
    io::{self, Write},
    time::Duration,
};
unsafe extern "C" {
    fn f0(i: *const u8, n: usize, o: *mut u8, m: usize, s: *mut u8, k: usize) -> u64;
}
const MARK: u8 = 0xa7;
const INVALID: u64 = u32::MAX as u64;
const SHORT: u64 = (u32::MAX - 1) as u64;
fn fields(phase: u64, kind: u64, dur: Option<Duration>, raw: i64) -> [u64; 7] {
    let (p, s, n) = match dur {
        None => (0, 0, 0),
        Some(d) => (1, d.as_secs(), d.subsec_nanos() as u64),
    };
    [phase, kind, p, s, n, raw as u64, 0]
}
fn oracle(kind: u64, dur: Option<Duration>) -> [u64; 8] {
    match dur {
        Some(d) if d.is_zero() => [4, 0, 0, 0, 0, 0, 0, 0],
        Some(d) => {
            let s = d.as_secs().min(i64::MAX as u64);
            let mut m = d.subsec_micros() as u64;
            if s == 0 && m == 0 {
                m = 1;
            }
            [1, 54, 1, 20 + kind, s, m, 16, 0]
        }
        None => [1, 54, 1, 20 + kind, 0, 0, 16, 0],
    }
}
fn observe(
    out: &mut impl Write,
    input: [u64; 7],
    ni: usize,
    no: usize,
    expected_rc: u64,
    expected: Option<[u64; 8]>,
) {
    let mut i = [MARK; 88];
    let mut o = [MARK; 112];
    let mut s = [MARK; 40];
    for (c, v) in i[16..72].chunks_exact_mut(8).zip(input) {
        c.copy_from_slice(&v.to_le_bytes());
    }
    let original = i;
    assert!(ni <= 56 && no <= 80);
    let rc = unsafe {
        f0(
            i.as_ptr().add(16),
            ni,
            o.as_mut_ptr().add(16),
            no,
            s.as_mut_ptr().add(16),
            8,
        )
    };
    assert_eq!(rc, expected_rc);
    assert_eq!(i, original);
    assert_eq!(s, [MARK; 40]);
    let mut expected_out = [MARK; 112];
    if let Some(values) = expected {
        for (c, v) in expected_out[16..80].chunks_exact_mut(8).zip(values) {
            c.copy_from_slice(&v.to_le_bytes());
        }
    }
    assert_eq!(o, expected_out);
    out.write_all(&rc.to_le_bytes()).unwrap();
    out.write_all(&i).unwrap();
    out.write_all(&o).unwrap();
    out.write_all(&s).unwrap();
}
fn main() {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut count = 0;
    let mut test = |h, ni, no, rc, v| {
        observe(&mut out, h, ni, no, rc, v);
        count += 1;
    };
    let durations = [
        None,
        Some(Duration::ZERO),
        Some(Duration::from_nanos(1)),
        Some(Duration::from_nanos(999)),
        Some(Duration::from_nanos(1000)),
        Some(Duration::from_nanos(1999)),
        Some(Duration::from_nanos(999_999_999)),
        Some(Duration::new(1, 1)),
        Some(Duration::new(i64::MAX as u64, 999_999_999)),
        Some(Duration::new(i64::MAX as u64 + 1, 123_456_789)),
        Some(Duration::MAX),
    ];
    for kind in [0, 1] {
        for dur in [None, Some(Duration::from_nanos(1))] {
            for errno in 1..=4095u64 {
                test(
                    fields(1, kind, dur, -(errno as i64)),
                    56,
                    64,
                    0,
                    Some([3, errno, 0, 0, 0, 0, 0, 0]),
                );
            }
            for raw in [0, i64::from(i32::MAX)] {
                test(
                    fields(1, kind, dur, raw),
                    56,
                    64,
                    0,
                    Some([2, 0, 0, 0, 0, 0, 0, 0]),
                );
            }
            for raw in [-4096, i64::from(i32::MAX) + 1] {
                test(fields(1, kind, dur, raw), 56, 64, INVALID, None);
            }
        }
        for dur in durations {
            test(fields(0, kind, dur, 0), 56, 64, 0, Some(oracle(kind, dur)));
        }
    }
    let valid = fields(0, 0, Some(Duration::from_nanos(1)), 0);
    for n in 0..56 {
        test(valid, n, 64, INVALID, None);
    }
    for n in 0..64 {
        test(valid, 56, n, SHORT, None);
    }
    test(valid, 55, 63, INVALID, None);
    test(
        valid,
        56,
        72,
        0,
        Some(oracle(0, Some(Duration::from_nanos(1)))),
    );
    for bad in [
        [2, 0, 1, 0, 1, 0, 0],
        [0, 2, 1, 0, 1, 0, 0],
        [0, 0, 2, 0, 1, 0, 0],
        [0, 0, 1, 0, 1_000_000_000, 0, 0],
        [0, 0, 0, 1, 0, 0, 0],
        [0, 0, 0, 0, 1, 0, 0],
        [0, 0, 1, 0, 1, 1, 0],
        [0, 0, 1, 0, 1, 0, 1],
        [1, 0, 1, 0, 0, 0, 0],
        [1, 0, 1, 0, 1, 1u64 << 63, 0],
    ] {
        test(bad, 56, 64, INVALID, None);
    }
    drop(test);
    out.flush().unwrap();
    assert_eq!(count, 16550);
    eprintln!("{count} guarded exact records including 16380 natural errno transitions");
}
