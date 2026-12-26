#![deny(warnings)]
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;

unsafe extern "C" {
    fn trnm_node_owner_metadata_statx_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(phase: u32, initial: u32, current: u32, raw: u64, saved: u64) -> Vec<u8> {
    let mut input = vec![0xa5; 288];
    input[..4].copy_from_slice(b"NST1");
    input[4..8].copy_from_slice(&phase.to_le_bytes());
    input[8..12].copy_from_slice(&initial.to_le_bytes());
    input[12..16].copy_from_slice(&current.to_le_bytes());
    input[16..24].copy_from_slice(&raw.to_le_bytes());
    input[24..32].copy_from_slice(&saved.to_le_bytes());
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
        trnm_node_owner_metadata_statx_step_hia_v1(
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

fn gnu_device(major: u32, minor: u32) -> u64 {
    let major = u64::from(major);
    let minor = u64::from(minor);
    ((major & 0xfff) << 8)
        | ((major & 0xffff_f000) << 32)
        | (minor & 0xff)
        | ((minor & 0xffff_ff00) << 12)
}

#[test]
fn both_kernel_layouts_preserve_complete_device_and_inode() {
    let mut wide = vec![0_u64, u64::MAX];
    for bit in 0..64 {
        wide.push(1_u64 << bit);
        wide.push(!(1_u64 << bit));
    }
    for &device in &wide {
        let inode = !device;
        let mut f = frame(3, 2, 2, 0, 0);
        f[32..40].copy_from_slice(&device.to_le_bytes());
        f[40..48].copy_from_slice(&inode.to_le_bytes());
        assert_eq!(result(&f), [0, 0, 0, 0, device, inode, 0, 0]);
    }
    let boundaries = [0, 1, 255, 256, 4095, 4096, 0x8000_0000, u32::MAX];
    let mut devices = Vec::new();
    for major in boundaries {
        for minor in boundaries {
            devices.push((major, minor));
        }
    }
    for bit in 0..32 {
        devices.push((1_u32 << bit, u32::MAX));
        devices.push((u32::MAX, 1_u32 << bit));
        devices.push((!(1_u32 << bit), 0));
        devices.push((0, !(1_u32 << bit)));
    }
    for (major, minor) in devices {
        for inode in [0, 1, 1_u64 << 32, 1_u64 << 63, u64::MAX] {
            for initial in [0, 1] {
                let mut f = frame(1, initial, initial, 0, 0);
                f[64..72].copy_from_slice(&inode.to_le_bytes());
                f[168..172].copy_from_slice(&major.to_le_bytes());
                f[172..176].copy_from_slice(&minor.to_le_bytes());
                assert_eq!(
                    result(&f),
                    [
                        0,
                        u64::from(initial == 0),
                        0,
                        0,
                        gnu_device(major, minor),
                        inode,
                        0,
                        0
                    ]
                );
            }
        }
    }
}

#[test]
fn identity_extractors_ignore_unconsumed_fields() {
    for phase in [1, 3] {
        let mut f = if phase == 1 {
            frame(1, 0, 0, 0, 0)
        } else {
            frame(3, 2, 2, 0, 0)
        };
        let baseline = result(&f);
        for byte in 32..288 {
            let observed = if phase == 1 {
                (64..72).contains(&byte) || (168..176).contains(&byte)
            } else {
                (32..48).contains(&byte)
            };
            if observed {
                continue;
            }
            f[byte] ^= 0xff;
            assert_eq!(result(&f), baseline, "phase {phase}, unused byte {byte}");
            f[byte] ^= 0xff;
        }
    }
}

#[test]
fn original_availability_errno_and_atomic_refusals_remain() {
    assert_eq!(result(&frame(0, 0, 0, 0, 0)), [1, 0, 332, 0, 0, 0, 1, 0]);
    assert_eq!(result(&frame(0, 2, 2, 0, 0)), [3, 0, 5, 0, 0, 0, 3, 0]);
    for errno in [1_u64, 4, 9, 14, 38, 4095] {
        assert_eq!(
            result(&frame(1, 1, 1, errno.wrapping_neg(), 0)),
            [0, 0, 0, errno, 0, 0, 0, 0]
        );
        assert_eq!(
            result(&frame(1, 0, 0, errno.wrapping_neg(), 0)),
            [2, 0, 332, errno, 0, 0, 2, 0]
        );
        assert_eq!(
            result(&frame(2, 0, 0, 14_u64.wrapping_neg(), errno)),
            [0, 1, 0, errno, 0, 0, 0, 0]
        );
        assert_eq!(
            result(&frame(2, 0, 0, 38_u64.wrapping_neg(), errno)),
            [3, 2, 5, 0, 0, 0, 3, 0]
        );
        assert_eq!(
            result(&frame(3, 2, 2, errno.wrapping_neg(), 0)),
            [0, 0, 0, errno, 0, 0, 0, 0]
        );
    }
    let valid = frame(0, 0, 0, 0, 0);
    for length in [0, 1, 287, 289] {
        let mut f = valid.clone();
        f.resize(length, 0);
        refusal(&f);
    }
    let mut invalid = valid.clone();
    invalid[0] ^= 1;
    refusal(&invalid);
    refusal(&frame(0, 3, 3, 0, 0));
    for length in [0, 1, 63] {
        assert_eq!(invoke(&valid, length, 0), (SHORT, vec![]));
    }
}
