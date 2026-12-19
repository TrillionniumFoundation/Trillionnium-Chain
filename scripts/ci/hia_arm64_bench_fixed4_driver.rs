// Diagnostic transport only. No host formatter or reference code.
use std::io::{self, BufRead, Write};
unsafe extern "C" {
    fn bench_fixed4_test(len: u64, cap: u64, space: u64, selector: u64,
                         w0: u64, w1: u64, w2: u64) -> u64;
}
fn main() {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let tokens: Vec<&str> = line.split_ascii_whitespace().collect();
        assert_eq!(tokens.len(), 6);
        let n: u64 = tokens[0].parse().unwrap();
        let cap: u64 = tokens[1].parse().unwrap();
        let space: u64 = tokens[2].parse().unwrap();
        let a = u64::from_str_radix(tokens[3], 16).unwrap();
        let b = u64::from_str_radix(tokens[4], 16).unwrap();
        let c = u64::from_str_radix(tokens[5], 16).unwrap();
        assert!(n <= 17 && cap <= 340 && space <= 4625);
        let status = unsafe { bench_fixed4_test(n, cap, space, 0, a, b, c) };
        assert!(matches!(status, 0 | 1 | 2 | 3 | 100));
        write!(out, "{status}").unwrap();
        if status == 0 {
            write!(out, " ").unwrap();
            for offset in (0..cap).step_by(8) {
                let value = unsafe { bench_fixed4_test(n, cap, space, 1 + offset / 8, a, b, c) };
                assert_ne!(value, u64::MAX);
                assert_ne!(value, u64::MAX - 1);
                for byte in value.to_le_bytes().iter().take((cap - offset).min(8) as usize) {
                    write!(out, "{byte:02x}").unwrap();
                }
            }
        }
        writeln!(out).unwrap();
    }
}
