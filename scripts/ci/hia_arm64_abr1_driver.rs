// Experimental AArch64 LLVM diagnostic. Not a stock backend or runtime API.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64",
    target_endian = "little"
)))]
compile_error!("ABR1 diagnostic requires little-endian Linux AArch64 LP64");

use std::io::{self, Read, Write};

const MAX: usize = 1 << 20;
const FIXTURES: usize = 24;
const MAX_FRAME: usize = 8_372;

unsafe extern "C" {
    fn f0(i: *const u8, il: u64, o: *mut u8, ol: u64, w: *mut u8, wl: u64) -> u64;
}

fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    if bytes.is_empty() {
        return "-".into();
    }
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(out, "{b:02x}").unwrap();
    }
    out
}

fn unhex(s: &str) -> Vec<u8> {
    if s == "-" {
        return Vec::new();
    }
    fn nibble(b: u8) -> u8 {
        match b {
            b'0'..=b'9' => b - b'0',
            b'a'..=b'f' => b - b'a' + 10,
            _ => panic!("invalid lowercase hex"),
        }
    }
    assert!(s.len() % 2 == 0 && s.len() <= 2 * MAX_FRAME);
    s.as_bytes()
        .chunks_exact(2)
        .map(|x| (nibble(x[0]) << 4) | nibble(x[1]))
        .collect()
}

fn parts(r: u64) -> (u32, u32) {
    ((r >> 32) as u32, r as u32)
}

fn cases() {
    let mut stdin = String::new();
    let limit = (FIXTURES * (2 * MAX_FRAME + 16) + 1) as u64;
    io::stdin().lock().take(limit).read_to_string(&mut stdin).unwrap();
    assert!((stdin.len() as u64) < limit && stdin.ends_with('\n'));
    let lines: Vec<_> = stdin.lines().collect();
    assert_eq!(lines.len(), FIXTURES);
    let mut stdout = io::BufWriter::new(io::stdout().lock());
    for (id, line) in lines.into_iter().enumerate() {
        let (raw, n) = line.split_once(' ').unwrap();
        let i = unhex(raw);
        let il = i.len();
        let ol: usize = match n {
            "31" => 31,
            "36" => 36,
            _ => panic!("unsupported original fixture output length"),
        };
        let mut o = vec![0xa5; ol];
        let mut w = [0x7d; 4];
        let before = (hex(&i), hex(&o), hex(&w));
        // SAFETY: fixed ABI with three live independent allocations. The
        // read-only input is loaned for exactly its extent, and zero is allowed.
        let (abi, core) = parts(unsafe {
            f0(i.as_ptr(), il as u64, o.as_mut_ptr(), ol as u64, w.as_mut_ptr(), 4)
        });
        writeln!(stdout, "{id} {abi} {core} {} {} {} {} {} {}",
                 before.0, before.1, before.2, hex(&i), hex(&o), hex(&w))
            .unwrap();
    }
    stdout.flush().unwrap();
}

const DONE: [u8; 20] = [
    b'A', b'B', b'R', b'1', 2, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
];

#[derive(Clone, Copy)]
struct Loan(Option<usize>, usize);

fn ptr(base: *mut u8, cap: usize, loan: Loan) -> *mut u8 {
    match loan {
        Loan(Some(off), len) => {
            assert!(off <= cap && len <= cap - off);
            // SAFETY: the entire specified loan lies in the allocation
            // or is one-past only for an empty extent.
            unsafe { base.add(off) }
        }
        Loan(None, _) => std::ptr::null_mut(),
    }
}

fn guard(name: &str, loans: [Loan; 3], status: u32, success: bool) {
    let [i, o, w] = loans;
    let mut backing = vec![0xa5; MAX + 128];
    backing[..20].copy_from_slice(&DONE);
    let mut expected = backing.clone();
    if success {
        let at = o.0.unwrap();
        expected[at..at + 32].fill(0);
        expected[at] = 2;
        expected[at + 8] = 1;
    }
    let p = backing.as_mut_ptr();
    let cap = backing.len();
    // SAFETY: no Rust references are held across the fixed native guard.
    // Every non-null pointer has a real backing extent; negative controls
    // require ABI rejection before interpreting any of the loans.
    let (abi, core) = parts(unsafe {
        f0(ptr(p, cap, i), i.1 as u64, ptr(p, cap, o), o.1 as u64,
           ptr(p, cap, w), w.1 as u64)
    });
    assert_eq!((abi, core), (status, 0), "{name}: status");
    assert!(backing == expected, "{name}: backing changed unexpectedly");
    println!("{name} {abi} {core} exact_backing");
}

fn guards() {
    let i = Loan(Some(0), 20);
    let o = Loan(Some(20), 36);
    let w = Loan(Some(56), 4);
    guard("adjacent_success", [i, o, w], 0, true);
    guard("null_empty_scratch_success", [i, o, Loan(None, 0)], 0, true);
    guard("extent_exact_success", [i, Loan(Some(20), MAX), Loan(None, 0)], 0, true);
    guard("extent_input", [Loan(Some(0), MAX + 1), o, w], 1, false);
    guard("extent_output", [i, Loan(Some(20), MAX + 1), w], 1, false);
    guard("extent_scratch", [i, o, Loan(Some(56), MAX + 1)], 1, false);
    guard("null_input", [Loan(None, 20), o, w], 2, false);
    guard("null_output", [i, Loan(None, 36), w], 2, false);
    guard("null_scratch", [i, o, Loan(None, 4)], 2, false);
    guard("alias_input_output", [i, Loan(Some(19), 36), w], 4, false);
    guard("alias_input_scratch", [i, o, Loan(Some(19), 1)], 4, false);
    guard("alias_output_scratch", [i, o, Loan(Some(55), 4)], 4, false);
    guard("priority_same_loan_extent_before_null",
          [Loan(None, MAX + 1), o, w], 1, false);
    guard("priority_input_null_before_output_extent",
          [Loan(None, 20), Loan(Some(20), MAX + 1), w], 2, false);
    guard("priority_output_null_before_scratch_extent",
          [i, Loan(None, 36), Loan(Some(56), MAX + 1)], 2, false);
    guard("priority_scratch_null_before_alias",
          [i, Loan(Some(19), 36), Loan(None, 4)], 2, false);
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 2);
    match args[1].as_str() {
        "--cases" => cases(),
        "--guards" => guards(),
        _ => panic!("expected --cases or --guards"),
    }
}
