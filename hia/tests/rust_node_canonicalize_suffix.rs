#![deny(warnings)]

use std::ffi::{c_char, CString};
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize_suffix.rs"]
mod node_canonicalize_suffix;

const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;

unsafe extern "C" {
    fn trnm_node_canonicalize_suffix_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
    fn trnm_glibc_suffix_oracle(input: *const c_char) -> i32;
}

fn invoke(input: &[u8], output_len: usize, scratch_len: usize) -> (u32, Option<bool>) {
    let mut guarded = vec![0x69; input.len() + 32];
    guarded[16..16 + input.len()].copy_from_slice(input);
    let before = guarded.clone();
    let mut output = vec![0xa7; output_len + 32];
    let mut scratch = vec![0x4d; scratch_len + 32];
    // SAFETY: The three spans are live, disjoint and exactly bounded.
    // This is the pinned Selfhost Core-u32 ABI, not Direct's packed ABI.
    let returned = unsafe {
        trnm_node_canonicalize_suffix_hia_v1(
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
    assert!(scratch.iter().all(|&b| b == 0x4d), "scratch changed");
    assert!(output[..16].iter().all(|&b| b == 0xa7));
    if returned != 0 {
        assert!(output.iter().all(|&b| b == 0xa7), "refusal was not atomic");
        return (returned, None);
    }
    assert!(output_len >= 1);
    assert!(
        output[17..].iter().all(|&b| b == 0xa7),
        "output suffix changed"
    );
    assert!(output[16] <= 1, "invalid decision byte");
    (returned, Some(output[16] == 1))
}

fn compare(bytes: &[u8]) -> bool {
    let input = CString::new(bytes).unwrap();
    // SAFETY: input is a live NUL-terminated C string. The pinned C oracle
    // only reads it and returns a boolean integer.
    let expected = unsafe { trnm_glibc_suffix_oracle(input.as_ptr()) } != 0;
    assert_eq!(
        invoke(input.as_bytes_with_nul(), 1, 0),
        (0, Some(expected)),
        "{bytes:?}"
    );
    assert_eq!(
        node_canonicalize_suffix::requires_directory(&input).unwrap(),
        expected,
        "{bytes:?}"
    );
    expected
}

#[test]
fn exhaustive_short_suffixes_match_pinned_glibc() {
    let alphabet = [b'/', b'.', b'x', 0xff];
    let mut cases = 0usize;
    for length in 0..=9 {
        let count = 4usize.pow(length as u32);
        let mut input = vec![0u8; length];
        for mut value in 0..count {
            for octet in &mut input {
                *octet = alphabet[value & 3];
                value >>= 2;
            }
            compare(&input);
            cases += 1;
        }
    }
    assert_eq!(cases, 349_525);
}

#[test]
fn all_byte_classes_and_named_paths_match_pinned_glibc() {
    let cases: &[(&[u8], bool)] = &[
        (b"", false),
        (b"/", true),
        (b"////", true),
        (b"/.", true),
        (b"/..", true),
        (b"/../ordinary", true),
        (b"/./", true),
        (b"/./.", true),
        (b"/./..", true),
        (b"/./../ordinary", true),
        (b"/./ordinary", false),
        (b"/ordinary/..", false),
        (b"/...", false),
        (b"/..x", false),
        (b"x", false),
        (b".", false),
        (b"..", false),
        (b"//././/../tail", true),
    ];
    for &(suffix, expected) in cases {
        assert_eq!(compare(suffix), expected, "{suffix:?}");
    }
    let mut count = 0usize;
    for octet in 1u8..=255 {
        let suffixes = [
            vec![octet],
            vec![b'/', octet],
            vec![b'/', b'.', octet],
            vec![b'/', b'.', b'.', octet],
            vec![b'/', b'.', b'/', octet],
            vec![b'/', b'/', octet, b'/', b'.', b'.'],
            vec![b'/', b'.', b'.', b'/', octet],
        ];
        for suffix in suffixes {
            compare(&suffix);
            count += 1;
        }
    }
    assert_eq!(count, 1785);
}

#[test]
fn long_suffixes_and_output_bounds_match_pinned_glibc() {
    for length in [1usize, 2, 17, 255, 4096, 65_536] {
        let mut variants = vec![vec![b'/'; length], vec![b'.'; length], vec![b'x'; length]];
        let mut repeated = b"/.".repeat(length);
        repeated.extend_from_slice(b"/../tail");
        variants.push(repeated);
        for suffix in variants {
            let expected = compare(&suffix);
            let input = CString::new(suffix).unwrap();
            assert_eq!(invoke(input.as_bytes_with_nul(), 0, 37), (SHORT, None));
            for output in [1usize, 2, 8, 64] {
                for scratch in [0usize, 37] {
                    assert_eq!(
                        invoke(input.as_bytes_with_nul(), output, scratch),
                        (0, Some(expected))
                    );
                }
            }
        }
    }
    for output in [1usize, 2, 64] {
        assert_eq!(invoke(b"\0", output, 37), (0, Some(false)));
    }
}

#[test]
fn malformed_suffixes_refuse_atomically() {
    for invalid in [
        b"".as_slice(),
        b"/",
        b"/.",
        b"\0\0",
        b"/\0x\0",
        b"/./\0tail",
        b"/../ordinary\0\0",
        b"\xff\0\x80\0",
    ] {
        for output in [0usize, 1, 19] {
            for scratch in [0usize, 47] {
                assert_eq!(invoke(invalid, output, scratch), (INVALID, None));
            }
        }
    }
    let valid = b"/./../long-component\0";
    for end in 0..valid.len() {
        assert_eq!(invoke(&valid[..end], 19, 47), (INVALID, None));
    }
}
