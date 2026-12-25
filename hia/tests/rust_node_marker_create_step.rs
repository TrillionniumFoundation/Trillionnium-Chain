//! Pure phase checks for the marker exclusive-create owner; no filesystem operations here.

const MAGIC: u32 = 826_494_286;
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;
const NUL: u64 = 0x1_0000_0002;
const OPEN: [u64; 8] = [1, 0, 0, 257, (-100_i64) as u64, 655_553, 384, 0];

unsafe extern "C" {
    fn trnm_node_marker_create_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn initial(path: &[u8]) -> Vec<u8> {
    let mut result = vec![0_u8; 17 + path.len()];
    result[..4].copy_from_slice(&MAGIC.to_le_bytes());
    result[16..16 + path.len()].copy_from_slice(path);
    result
}

fn returned(raw: u64) -> Vec<u8> {
    let mut result = vec![0_u8; 16];
    result[..4].copy_from_slice(&MAGIC.to_le_bytes());
    result[4..8].copy_from_slice(&1_u32.to_le_bytes());
    result[8..16].copy_from_slice(&raw.to_le_bytes());
    result
}

fn apply(input: &[u8], capacity: usize) -> (u32, [u64; 8]) {
    assert!(capacity <= 80);
    let before = input.to_vec();
    let mut out = [0xa7_u8; 96];
    let mut scratch = [0x5d_u8; 31];
    let status = unsafe {
        trnm_node_marker_create_step_hia_v1(
            input.as_ptr(),
            input.len(),
            out.as_mut_ptr().add(8),
            capacity,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(input, before);
    assert_eq!(scratch, [0x5d_u8; 31]);
    assert_eq!(&out[..8], &[0xa7; 8]);
    if status == 0 {
        assert!(capacity >= 64);
        assert_eq!(&out[72..], &[0xa7; 24]);
    } else {
        assert_eq!(out, [0xa7_u8; 96]);
    }
    let fields = std::array::from_fn(|index| {
        u64::from_le_bytes(out[8 + index * 8..16 + index * 8].try_into().unwrap())
    });
    (status, fields)
}

fn complete(status: u64, fd: u64) -> [u64; 8] {
    [0, status, fd, 0, 0, 0, 0, 0]
}

#[test]
fn initial_paths_and_nul_preserve_the_exact_create_request() {
    for path in [
        Vec::new(),
        b"initializing.json".to_vec(),
        b"/tmp/\xff-marker".to_vec(),
        vec![b'a'; 383],
        vec![b'b'; 384],
        vec![b'c'; 8192],
    ] {
        for capacity in [64, 65, 80] {
            assert_eq!(apply(&initial(&path), capacity), (0, OPEN));
        }
    }
    for path in [
        b"\0".to_vec(),
        b"prefix\0suffix".to_vec(),
        [vec![b'x'; 384], vec![0], vec![b'z'; 31]].concat(),
    ] {
        assert_eq!(apply(&initial(&path), 64), (0, complete(NUL, 0)));
    }
}

#[test]
fn every_errno_and_descriptor_boundary_preserves_eintr_only_retry() {
    for fd in [0, 1, 2, 1024, i32::MAX as u64] {
        assert_eq!(apply(&returned(fd), 64), (0, complete(0, fd)));
    }
    for error in 1..=4095_u64 {
        let expected = if error == 4 { OPEN } else { complete(error, 0) };
        assert_eq!(
            apply(&returned(0_u64.wrapping_sub(error)), 64),
            (0, expected)
        );
    }
    for raw in [
        i32::MAX as u64 + 1,
        u32::MAX as u64,
        i64::MAX as u64,
        i64::MIN as u64,
        0_u64.wrapping_sub(4096),
    ] {
        assert_eq!(apply(&returned(raw), 64).0, INVALID);
    }
}

#[test]
fn complete_validation_precedes_capacity_and_rejections_publish_nothing() {
    for length in 0..16 {
        assert_eq!(apply(&vec![0_u8; length], 0).0, INVALID);
        assert_eq!(apply(&vec![0_u8; length], 80).0, INVALID);
    }
    let mut invalid = Vec::new();
    let mut bad_magic = initial(b"a");
    bad_magic[0] ^= 1;
    invalid.push(bad_magic);
    let mut bad_phase = initial(b"a");
    bad_phase[4..8].copy_from_slice(&2_u32.to_le_bytes());
    invalid.push(bad_phase);
    let mut stale_raw = initial(b"a");
    stale_raw[8] = 1;
    invalid.push(stale_raw);
    let mut unterminated = initial(b"a\0b");
    *unterminated.last_mut().unwrap() = b'x';
    invalid.push(unterminated);
    let mut no_path = initial(b"");
    no_path.truncate(16);
    invalid.push(no_path);
    let mut trailing = returned(0);
    trailing.push(0);
    invalid.push(trailing);
    for input in invalid {
        for capacity in [0, 1, 63, 64, 80] {
            assert_eq!(apply(&input, capacity).0, INVALID);
        }
    }
    for input in [
        initial(b""),
        initial(b"a\0b"),
        returned(0),
        returned((-4_i64) as u64),
        returned((-2_i64) as u64),
    ] {
        for capacity in 0..64 {
            assert_eq!(apply(&input, capacity).0, SHORT);
        }
    }
}
