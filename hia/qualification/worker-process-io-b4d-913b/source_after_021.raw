use std::convert::TryInto;
extern "C" {
    fn trnm_worker_pipe_step_hia_v1(
        i: *const u8,
        ni: usize,
        o: *mut u8,
        no: usize,
        s: *mut u8,
        ns: usize,
    ) -> u32;
}
fn input(
    phase: u32,
    remaining: u64,
    attempt: u64,
    progress: u64,
    returned: i64,
    present: u64,
) -> [u8; 64] {
    let mut bytes = [0u8; 64];
    bytes[..4].copy_from_slice(b"WPB1");
    bytes[4..8].copy_from_slice(&phase.to_le_bytes());
    for (at, value) in [
        (8, remaining),
        (16, attempt),
        (24, progress),
        (32, returned as u64),
        (48, present),
    ] {
        bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
    }
    bytes
}
fn invoke(i: &[u8], output_len: usize) -> (u32, [u8; 64]) {
    let old = i.to_vec();
    let mut output = [0xa5u8; 64];
    let mut scratch = [0x5au8; 17];
    let code = unsafe {
        trnm_worker_pipe_step_hia_v1(
            i.as_ptr(),
            i.len(),
            output[8..].as_mut_ptr(),
            output_len,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(i, old);
    assert_eq!(scratch, [0x5a; 17]);
    assert_eq!(&output[..8], &[0xa5; 8]);
    assert_eq!(&output[56..], &[0xa5; 8]);
    (code, output)
}
fn decide(i: &[u8; 64]) -> [u64; 6] {
    let (code, output) = invoke(i, 48);
    assert_eq!(code, 0, "{i:?}");
    std::array::from_fn(|n| u64::from_le_bytes(output[8 + n * 8..16 + n * 8].try_into().unwrap()))
}
#[derive(Debug, PartialEq, Eq)]
struct Outcome {
    reads: usize,
    remaining: u64,
    appended: Vec<u64>,
    dropped: bool,
    progress: bool,
    errno: Option<i64>,
    limit: bool,
}
fn reference(events: &[i64], remaining: u64, present: bool) -> Outcome {
    let mut o = Outcome {
        reads: 0,
        remaining,
        appended: vec![],
        dropped: false,
        progress: false,
        errno: None,
        limit: false,
    };
    if !present {
        return o;
    }
    for _ in 0..8 {
        let n = events.get(o.reads).copied().unwrap_or(-11);
        o.reads += 1;
        if n == 0 {
            o.dropped = true;
            o.progress = true;
            return o;
        }
        if n > 0 {
            if n as u64 > o.remaining {
                o.limit = true;
                return o;
            }
            o.remaining -= n as u64;
            o.appended.push(n as u64);
            o.progress = true;
        } else if n == -11 {
            break;
        } else if n == -4 {
            continue;
        } else {
            o.errno = Some(-n);
            return o;
        }
    }
    o
}
fn native(events: &[i64], remaining: u64, present: bool) -> Outcome {
    let mut o = Outcome {
        reads: 0,
        remaining,
        appended: vec![],
        dropped: false,
        progress: false,
        errno: None,
        limit: false,
    };
    let mut i = input(0, remaining, 0, 0, 0, u64::from(present));
    for _ in 0..20 {
        let a = decide(&i);
        match a[0] {
            0 => {
                o.progress = a[3] != 0;
                return o;
            }
            1 => {
                assert_eq!(a[4], 8192);
                let n = events.get(o.reads).copied().unwrap_or(-11);
                o.reads += 1;
                i = input(a[5] as u32, a[1], a[2], a[3], n, 1);
            }
            2 => {
                o.remaining = a[1];
                o.appended.push(a[4]);
                o.progress = true;
                i = input(a[5] as u32, a[1], a[2], a[3], 0, 1);
            }
            3 => {
                o.dropped = true;
                o.progress = true;
                return o;
            }
            4 => {
                o.errno = Some(a[4] as i64);
                return o;
            }
            5 => {
                o.limit = true;
                return o;
            }
            _ => panic!("unexpected drain action {a:?}"),
        }
    }
    panic!("native action loop exceeded original eight attempts");
}
#[test]
fn original_read_order_budget_eof_and_eight_attempts() {
    let values = [0, 1, 17, 8192, -4, -11, -5];
    let budgets = [0, 1, 16, 8191, 8192, 65536, 8388608, u64::MAX];
    let mut cases = 0u64;
    for size in 0..=4usize {
        for mut word in 0..values.len().pow(size as u32) {
            let mut events = Vec::new();
            for _ in 0..size {
                events.push(values[word % values.len()]);
                word /= values.len();
            }
            for budget in budgets {
                assert_eq!(
                    native(&events, budget, true),
                    reference(&events, budget, true),
                    "{events:?} / {budget}"
                );
                cases += 1;
            }
        }
    }
    for events in [
        vec![-4; 9],
        vec![1; 9],
        vec![8192; 9],
        vec![-4, 1, -4, 1, -4, 1, -4, 1, 0],
        vec![1, 0, 8192],
        vec![8192, -5, 1],
    ] {
        for budget in budgets {
            assert_eq!(
                native(&events, budget, true),
                reference(&events, budget, true)
            );
            cases += 1;
        }
    }
    assert_eq!(native(&[1], 7, false), reference(&[1], 7, false));
    println!("new HIA protocol compared {cases} event/budget traces; absent pipe unchanged");
}
#[test]
fn all_kernel_errno_and_nonblocking_flags_are_preserved() {
    for errno in 1..=4095i64 {
        for attempt in [1u64, 8] {
            for progress in [0u64, 1] {
                let a = decide(&input(1, 777, attempt, progress, -errno, 1));
                if errno == 4 {
                    assert_eq!(a[0], if attempt == 8 { 0 } else { 1 });
                    assert_eq!(a[2], if attempt == 8 { 8 } else { attempt + 1 });
                } else if errno == 11 {
                    assert_eq!(a[0], 0);
                } else {
                    assert_eq!(a[0], 4);
                    assert_eq!(a[4], errno as u64);
                }
                assert_eq!(a[1], 777);
                assert_eq!(a[3], progress);
            }
        }
        for phase in [4, 5] {
            assert_eq!(
                decide(&input(phase, 0, 0, 0, -errno, 0)),
                [8, 0, 0, 0, errno as u64, 0]
            );
        }
    }
    assert_eq!(decide(&input(3, 0, 0, 0, 0, 0)), [6, 0, 0, 0, 0, 4]);
    for flags in [0, 1, 1024, 2047, 2048, 4095, 1073741824, 2147483647]
        .into_iter()
        .chain((0..256i64).map(|v| (v * 8388593) & 0x7fffffff))
    {
        assert_eq!(
            decide(&input(4, 0, 0, 0, flags, 0)),
            [7, 0, 0, 0, (flags | 2048) as u64, 5]
        );
    }
    assert_eq!(decide(&input(5, 0, 0, 0, 0, 0)), [0; 6]);
}
#[test]
fn invalid_and_short_frames_refuse_atomically() {
    let valid = input(0, 8388608, 0, 0, 0, 1);
    let mut bad = vec![
        input(6, 0, 0, 0, 0, 0),
        input(0, 7, 1, 0, 0, 1),
        input(0, 7, 0, 1, 0, 1),
        input(0, 7, 0, 0, 1, 1),
        input(0, 7, 0, 0, 0, 2),
        input(1, 7, 0, 0, 1, 1),
        input(1, 7, 9, 0, 1, 1),
        input(1, 7, 1, 2, 1, 1),
        input(1, 7, 1, 0, 8193, 1),
        input(1, 7, 1, 0, -4096, 1),
        input(1, 7, 1, 0, i64::MIN, 1),
        input(1, 7, 1, 0, i64::MAX, 1),
        input(1, 7, 1, 0, 1, 0),
        input(2, 7, 1, 0, 0, 1),
        input(2, 7, 1, 1, 1, 1),
        input(3, 1, 0, 0, 0, 0),
        input(3, 0, 1, 0, 0, 0),
        input(3, 0, 0, 1, 0, 0),
        input(3, 0, 0, 0, 0, 1),
        input(3, 0, 0, 0, 1, 0),
        input(4, 0, 0, 0, 2147483648, 0),
        input(4, 0, 0, 0, -4096, 0),
        input(5, 0, 0, 0, 1, 0),
        input(5, 0, 0, 0, -4096, 0),
    ];
    for at in [0, 40, 56] {
        let mut b = valid;
        b[at] ^= 1;
        bad.push(b);
    }
    for b in bad {
        let (code, bytes) = invoke(&b, 48);
        assert_eq!(code, u32::MAX);
        assert_eq!(bytes, [0xa5; 64]);
    }
    for length in 0..64 {
        let (code, bytes) = invoke(&valid[..length], 48);
        assert_eq!(code, u32::MAX);
        assert_eq!(bytes, [0xa5; 64]);
    }
    for length in 0..48 {
        let (code, bytes) = invoke(&valid, length);
        assert_eq!(code, u32::MAX - 1);
        assert_eq!(bytes, [0xa5; 64]);
    }
    let mut long = valid.to_vec();
    long.push(0);
    let (code, bytes) = invoke(&long, 48);
    assert_eq!(code, u32::MAX);
    assert_eq!(bytes, [0xa5; 64]);
}
