#![deny(warnings)]
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;

unsafe extern "C" {
    fn trnm_node_path_metadata_statx_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(phase: u32, initial: u32, current: u32, raw: u64, saved: u64) -> Vec<u8> {
    let mut input = vec![0xa5; if phase == 0 { 33 } else { 288 }];
    input[..4].copy_from_slice(b"NPM1");
    input[4..8].copy_from_slice(&phase.to_le_bytes());
    input[8..12].copy_from_slice(&initial.to_le_bytes());
    input[12..16].copy_from_slice(&current.to_le_bytes());
    input[16..24].copy_from_slice(&raw.to_le_bytes());
    input[24..32].copy_from_slice(&saved.to_le_bytes());
    if phase == 0 {
        input[32] = 0;
    }
    input
}

fn pathname(path: &[u8], cache: u32) -> Vec<u8> {
    let mut value = frame(0, cache, cache, 0, 0);
    value.resize(33 + path.len(), 0);
    value[32..32 + path.len()].copy_from_slice(path);
    value
}

fn file_kind(mode: u32) -> u64 {
    match mode & 0o170000 {
        0o100000 => 1,
        0o120000 => 2,
        _ => 0,
    }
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
        trnm_node_path_metadata_statx_step_hia_v1(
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
fn availability_transitions_preserve_errno_and_no_follow_fallback() {
    for initial in 0..=2 {
        for current in 0..=2 {
            let f = frame(0, initial, current, 0, 0);
            if initial != current {
                refusal(&f);
            } else if initial == 2 {
                assert_eq!(result(&f), [3, 0, 262, 0, 0, 0, 3, 0]);
            } else {
                assert_eq!(result(&f), [1, 0, 332, 0, 0, 0, 1, 0]);
            }
        }
    }
    for errno in 1u64..=4095 {
        for initial in 0..=1 {
            for current in 0..=2 {
                let f = frame(1, initial, current, errno.wrapping_neg(), 0);
                let expected = if current == 1 {
                    [0, 0, 0, errno, 0, 0, 0, 0]
                } else {
                    [2, 0, 332, errno, 0, 0, 2, 0]
                };
                assert_eq!(result(&f), expected, "statx {initial}/{current}/{errno}");
            }
        }
        for (initial, current, saved) in [(2, 2, 0), (0, 0, 321), (1, 2, 123)] {
            assert_eq!(
                result(&frame(3, initial, current, errno.wrapping_neg(), saved)),
                [0, 0, 0, errno, 0, 0, 0, 0],
                "newfstatat errno {errno}"
            );
        }
    }
    for probe_errno in 0u64..=4095 {
        for initial in 0..=1 {
            for current in [0, 2] {
                let expected = if probe_errno == 14 {
                    [0, 1, 0, 123, 0, 0, 0, 0]
                } else {
                    [3, 2, 262, 0, 0, 0, 3, 0]
                };
                assert_eq!(
                    result(&frame(2, initial, current, probe_errno.wrapping_neg(), 123)),
                    expected,
                    "probe {initial}/{current}/{probe_errno}"
                );
            }
        }
    }
    for saved in [1, 4, 14, 4095] {
        assert_eq!(
            result(&frame(2, 0, 0, 14u64.wrapping_neg(), saved)),
            [0, 1, 0, saved, 0, 0, 0, 0]
        );
    }
}

#[test]
fn file_kind_masks_link_widths_and_unobserved_bytes_are_exact() {
    let mut modes = vec![0u32, 1, u16::MAX as u32, 1 << 16, u32::MAX];
    for kind in 0..16_u32 {
        for permissions in [0, 1, 0xfff] {
            modes.push((kind << 12) | permissions);
            modes.push(0xa5a5_0000 | (kind << 12) | permissions);
        }
    }
    for bit in 0..32 {
        modes.push(1 << bit);
        modes.push(!(1 << bit));
    }
    let mut links = vec![0u64, 1, u32::MAX as u64, 1 << 32, u64::MAX];
    for bit in 0..64 {
        links.push(1 << bit);
        links.push(!(1 << bit));
    }
    for &mode in &modes {
        for &nlink in &links {
            let mut f = frame(3, 2, 2, 0, 0);
            f[48..56].copy_from_slice(&nlink.to_le_bytes());
            f[56..60].copy_from_slice(&mode.to_le_bytes());
            assert_eq!(
                result(&f),
                [0, 0, 0, 0, mode as u64, nlink, 0, file_kind(mode)]
            );
        }
    }
    for initial in 0..=1 {
        for current in 0..=2 {
            for &mode in &modes {
                for &nlink in &links[..5] {
                    let mut f = frame(1, initial, current, 0, 0);
                    f[48..52].copy_from_slice(&(nlink as u32).to_le_bytes());
                    f[60..62].copy_from_slice(&(mode as u16).to_le_bytes());
                    assert_eq!(
                        result(&f),
                        [
                            0,
                            u64::from(initial == 0),
                            0,
                            0,
                            (mode as u16) as u64,
                            (nlink as u32) as u64,
                            0,
                            file_kind((mode as u16) as u32)
                        ]
                    );
                }
            }
        }
    }
    for phase in [1, 3] {
        let mut f = if phase == 1 {
            frame(1, 0, 2, 0, 0)
        } else {
            frame(3, 2, 2, 0, 0)
        };
        let baseline = result(&f);
        let fields = if phase == 1 {
            vec![48, 49, 50, 51, 60, 61]
        } else {
            (48..60).collect()
        };
        for position in 32..288 {
            if fields.contains(&position) {
                continue;
            }
            let saved = f[position];
            f[position] ^= 0xff;
            assert_eq!(
                result(&f),
                baseline,
                "phase {phase} unobserved byte {position}"
            );
            f[position] = saved;
        }
    }
}

#[test]
fn path_geometry_nul_and_refusal_atomicity_are_complete() {
    let f = pathname(b"path", 0);
    for length in 0..f.len() {
        refusal(&f[..length]);
    }
    for valid in [
        frame(1, 0, 0, 0, 0),
        frame(2, 0, 0, 0, 1),
        frame(3, 2, 2, 0, 0),
    ] {
        for length in 0..=320 {
            if length == 288 {
                continue;
            }
            let mut changed = valid.clone();
            changed.resize(length, 0);
            refusal(&changed);
        }
    }
    for cache in 0..=2 {
        for path in [
            Vec::new(),
            b"relative/marker".to_vec(),
            b"/tmp/non-utf8-\xff".to_vec(),
            vec![b'x'; 383],
            vec![b'y'; 384],
            vec![b'z'; 8192],
        ] {
            let request = pathname(&path, cache);
            let expected = if cache == 2 {
                [3, 0, 262, 0, 0, 0, 3, 0]
            } else {
                [1, 0, 332, 0, 0, 0, 1, 0]
            };
            assert_eq!(result(&request), expected);
            let mut unterminated = request;
            *unterminated.last_mut().unwrap() = b'x';
            refusal(&unterminated);
        }
        for path in [
            b"\0".to_vec(),
            b"prefix\0suffix".to_vec(),
            [vec![b'x'; 384], vec![0], vec![b'y'; 33]].concat(),
        ] {
            assert_eq!(
                result(&pathname(&path, cache)),
                [0, 0, 0, 0x1_0000_0002, 0, 0, 0, 0]
            );
        }
    }
    for position in 0..4 {
        for value in 0..=u8::MAX {
            if value == f[position] {
                continue;
            }
            let mut changed = f.clone();
            changed[position] = value;
            refusal(&changed);
        }
    }
    for position in [4, 8, 12] {
        for value in [4u32, 255, 256, 1 << 16, 1 << 31, u32::MAX] {
            let mut changed = f.clone();
            changed[position..position + 4].copy_from_slice(&value.to_le_bytes());
            refusal(&changed);
        }
    }
    for position in [8, 12] {
        for cache in 3..=255_u32 {
            let mut changed = f.clone();
            changed[position..position + 4].copy_from_slice(&cache.to_le_bytes());
            refusal(&changed);
        }
    }
    for raw in [1u64, 4095, 4096, 1 << 63, u64::MAX - 4095] {
        refusal(&frame(0, 0, 0, raw, 0));
        refusal(&frame(1, 0, 1, raw, 0));
        refusal(&frame(2, 0, 0, raw, 123));
        refusal(&frame(3, 2, 2, raw, 0));
    }
    for saved in [1u64, 4, 4095, 4096, u64::MAX] {
        refusal(&frame(0, 0, 0, 0, saved));
        refusal(&frame(1, 0, 0, 0, saved));
    }
    for saved in [0u64, 4096, u64::MAX] {
        refusal(&frame(2, 0, 0, 0, saved));
    }
    for invalid in [
        frame(1, 2, 2, 0, 0),
        frame(2, 2, 0, 0, 1),
        frame(2, 0, 1, 0, 1),
        frame(3, 0, 0, 0, 0),
        frame(3, 2, 0, 0, 0),
        frame(3, 2, 2, 0, 1),
        frame(3, 0, 1, 0, 1),
    ] {
        refusal(&invalid);
    }
    for valid in [
        f,
        pathname(b"a\0b", 0),
        pathname(b"long\0path", 2),
        frame(1, 0, 0, 0, 0),
        frame(2, 0, 0, 0, 1),
        frame(3, 2, 2, 0, 0),
    ] {
        for length in 0..64 {
            assert_eq!(invoke(&valid, length, 0), (SHORT, vec![]));
        }
        for (output, scratch) in [(64, 0), (65, 1), (128, 99)] {
            assert_eq!(invoke(&valid, output, scratch).0, 0);
        }
    }
}
