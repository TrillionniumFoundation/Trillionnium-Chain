#![deny(warnings)]
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;

unsafe extern "C" {
    fn trnm_node_readlink_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(phase: u32, capacity: u64, raw: u64, path: Option<&[u8]>) -> Vec<u8> {
    let mut input = vec![0; 32];
    input[..4].copy_from_slice(b"NRL1");
    input[4..8].copy_from_slice(&phase.to_le_bytes());
    input[8..16].copy_from_slice(&capacity.to_le_bytes());
    input[16..24].copy_from_slice(&raw.to_le_bytes());
    if let Some(path) = path {
        input.extend_from_slice(path);
        input.push(0);
    }
    input
}

fn result(input: &[u8]) -> Vec<u64> {
    let (status, output) = invoke(input, 97, 31);
    assert_eq!(status, 0);
    output
}

fn refusal(input: &[u8]) {
    assert_eq!(invoke(input, 97, 31), (INVALID, vec![]));
    assert_eq!(invoke(input, 0, 0), (INVALID, vec![]));
}

fn invoke(input: &[u8], output_len: usize, scratch_len: usize) -> (u32, Vec<u64>) {
    let mut guarded = vec![0x69; input.len() + 32];
    guarded[16..16 + input.len()].copy_from_slice(input);
    let before = guarded.clone();
    let mut output = vec![0xa7; output_len + 48];
    let mut scratch = vec![0x4d; scratch_len + 32];
    // SAFETY: All three spans are live, disjoint and exactly bounded.
    // This test uses the pinned Selfhost Core-u32 C ABI, not Direct's packed ABI.
    let returned = unsafe {
        trnm_node_readlink_step_hia_v1(
            guarded.as_ptr().add(16),
            input.len(),
            output.as_mut_ptr().add(16),
            output_len,
            scratch.as_mut_ptr().add(16),
            scratch_len,
        )
    };
    assert!(
        matches!(returned, 0 | INVALID | SHORT),
        "return: {returned}"
    );
    assert_eq!(guarded, before, "immutable input changed");
    assert!(scratch.iter().all(|&x| x == 0x4d), "scratch changed");
    assert!(output[..16].iter().all(|&x| x == 0xa7));
    if returned != 0 {
        assert!(output.iter().all(|&x| x == 0xa7), "refusal was not atomic");
        return (returned, vec![]);
    }
    assert!(output_len >= 64);
    assert!(
        output[80..].iter().all(|&x| x == 0xa7),
        "output suffix changed"
    );
    let words = output[16..80]
        .chunks_exact(8)
        .map(|p| u64::from_le_bytes(p.try_into().unwrap()))
        .collect();
    (returned, words)
}

#[test]
fn request_paths_and_atomic_output_bounds() {
    for capacity in [0, 1, 17, 4096, u32::MAX as u64, i64::MAX as u64, u64::MAX] {
        for path in [b"".as_slice(), b"relative/../target", b"/raw/\xff\x80"] {
            let input = frame(0, capacity, 0, Some(path));
            assert_eq!(result(&input), [1, 89, 0, 0, capacity, 1, 0, 0]);
            for size in 0..64 {
                assert_eq!(invoke(&input, size, 0), (SHORT, vec![]));
            }
            assert_eq!(invoke(&input, 64, 0).0, 0);
        }
        for path in [b"\0".as_slice(), b"a\0b", b"/missing\0name"] {
            assert_eq!(
                result(&frame(0, capacity, 0, Some(path))),
                [0, 0, 0x1_0000_0002, 0, capacity, 0, 0, 0]
            );
        }
    }
}

#[test]
fn returned_counts_and_all_linux_errno() {
    for capacity in [
        0,
        1,
        127,
        4096,
        u32::MAX as u64 + 1,
        i64::MAX as u64,
        u64::MAX,
    ] {
        let maximum = capacity.min(i64::MAX as u64);
        for count in [0, maximum / 2, maximum] {
            assert_eq!(
                result(&frame(1, capacity, count, None)),
                [0, 0, 0, count, capacity, 0, 0, 0]
            );
        }
        if capacity < i64::MAX as u64 {
            refusal(&frame(1, capacity, capacity + 1, None));
        }
    }
    for errno in 1u64..=4095 {
        let raw = 0u64.wrapping_sub(errno);
        for capacity in [0, u64::MAX] {
            assert_eq!(
                result(&frame(1, capacity, raw, None)),
                [0, 0, errno, 0, capacity, 0, 0, 0]
            );
        }
    }
    // EINTR is a completed error action; no retry request exists.
    assert_eq!(
        result(&frame(1, 8192, 0u64.wrapping_sub(4), None)),
        [0, 0, 4, 0, 8192, 0, 0, 0]
    );
    for raw in [i64::MAX as u64 + 1, u64::MAX - 4095, u64::MAX / 2 + 1] {
        refusal(&frame(1, u64::MAX, raw, None));
    }
}

#[test]
fn malformed_frames_are_atomic() {
    let input = frame(0, 128, 0, Some(b"target"));
    for size in 0..33 {
        refusal(&input[..size]);
    }
    for phase in [2, 3, u32::MAX] {
        refusal(&frame(phase, 128, 0, None));
        refusal(&frame(phase, 128, 0, Some(b"x")));
    }
    for at in [0, 1, 2, 3, 24, 25, 26, 27, 28, 29, 30, 31] {
        let mut bad = input.clone();
        bad[at] ^= 1;
        refusal(&bad);
    }
    for raw in [1, i64::MAX as u64, u64::MAX] {
        refusal(&frame(0, 128, raw, Some(b"target")));
    }
    let mut unterminated = input.clone();
    *unterminated.last_mut().unwrap() = b'x';
    refusal(&unterminated);
    let mut returned = frame(1, 128, 0, None);
    returned.push(0);
    refusal(&returned);
    assert_eq!(invoke(&frame(1, 0, 0, None), 63, 0), (SHORT, vec![]));
}
