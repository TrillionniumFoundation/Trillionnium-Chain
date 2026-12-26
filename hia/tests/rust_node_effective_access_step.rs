#![deny(warnings)]
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;

unsafe extern "C" {
    fn trnm_node_effective_access_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(phase: u32, secure: u64, raw: u64, saved: u64, path: Option<&[u8]>) -> Vec<u8> {
    let mut input = vec![0; 32];
    input[..4].copy_from_slice(b"NEA1");
    input[4..8].copy_from_slice(&phase.to_le_bytes());
    input[8..16].copy_from_slice(&secure.to_le_bytes());
    input[16..24].copy_from_slice(&raw.to_le_bytes());
    input[24..32].copy_from_slice(&saved.to_le_bytes());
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
        trnm_node_effective_access_step_hia_v1(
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
fn request_paths_and_output_atomicity() {
    for secure in 0..=1 {
        for path in [b"".as_slice(), b"/relative/../dir/", b"/raw-\xff/"] {
            let input = frame(0, secure, 0, 0, Some(path));
            assert_eq!(result(&input), [1, 439, 0, 1, secure, 0, 0, 0]);
            for size in 0..64 {
                assert_eq!(invoke(&input, size, 0), (SHORT, vec![]));
            }
            assert_eq!(invoke(&input, 64, 0).0, 0);
        }
        for path in [b"\0".as_slice(), b"a\0b"] {
            assert_eq!(
                result(&frame(0, secure, 0, 0, Some(path))),
                [0, 0, 0x1_0000_0002, 0, secure, 0, 0, 0]
            );
        }
    }
}

#[test]
fn exact_enosys_fallback_and_all_errno() {
    for secure in 0..=1 {
        assert_eq!(
            result(&frame(1, secure, 0, 0, None)),
            [0, 0, 0, 0, secure, 0, 0, 0]
        );
        for errno in 1u64..=4095 {
            let raw = 0u64.wrapping_sub(errno);
            let expected = if errno == 38 {
                [
                    1,
                    if secure == 0 { 269 } else { 262 },
                    0,
                    2 + secure,
                    secure,
                    38,
                    0,
                    0,
                ]
            } else {
                [0, 0, errno, 0, secure, 0, 0, 0]
            };
            assert_eq!(result(&frame(1, secure, raw, 0, None)), expected);
            assert_eq!(
                result(&frame((2 + secure) as u32, secure, raw, 38, None)),
                [0, 0, errno, 0, secure, 38, 0, 0]
            );
        }
        assert_eq!(
            result(&frame((2 + secure) as u32, secure, 0, 38, None)),
            [0, 0, 0, 0, secure, 38, 0, 0]
        );
        assert_eq!(
            result(&frame(1, secure, 0u64.wrapping_sub(4), 0, None))[0],
            0
        );
        assert_eq!(
            result(&frame(
                (2 + secure) as u32,
                secure,
                0u64.wrapping_sub(38),
                38,
                None
            ))[0],
            0
        );
    }
}

#[test]
fn malformed_contexts_refuse_without_writes() {
    let input = frame(0, 0, 0, 0, Some(b"x"));
    for size in 0..33 {
        refusal(&input[..size]);
    }
    for phase in [4, u32::MAX] {
        refusal(&frame(phase, 0, 0, 0, None));
    }
    for secure in [2, u32::MAX as u64, u64::MAX] {
        refusal(&frame(0, secure, 0, 0, Some(b"x")));
        refusal(&frame(1, secure, 0, 0, None));
    }
    for phase in 1..=3 {
        let secure = u64::from(phase == 3);
        let saved = if phase == 1 { 0 } else { 38 };
        for raw in [1, i64::MAX as u64, i64::MAX as u64 + 1, u64::MAX - 4095] {
            refusal(&frame(phase, secure, raw, saved, None));
        }
    }
    refusal(&frame(2, 1, 0, 38, None));
    refusal(&frame(3, 0, 0, 38, None));
    refusal(&frame(0, 0, 1, 0, Some(b"x")));
    for saved in [1, 38, u64::MAX] {
        refusal(&frame(0, 0, 0, saved, Some(b"x")));
        refusal(&frame(1, 1, 0, saved, None));
    }
    for saved in [0, 1, 37, 39, u64::MAX] {
        refusal(&frame(2, 0, 0, saved, None));
        refusal(&frame(3, 1, 0, saved, None));
    }
    for at in 0..4 {
        let mut bad = input.clone();
        bad[at] ^= 1;
        refusal(&bad);
    }
    let mut missing_nul = input.clone();
    *missing_nul.last_mut().unwrap() = 1;
    refusal(&missing_nul);
    let mut returned = frame(1, 0, 0, 0, None);
    returned.push(0);
    refusal(&returned);
}
