//! Pure existing-owner-lock phase checks; no filesystem operations.
const MAGIC: u32 = 827_082_062;
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;
const NUL: u64 = 0x1_0000_0002;
const BUSY: u64 = 0x1_0000_0003;
const OPEN: [u64; 8] = [1, 0, 0, 257, (-100_i64) as u64, 655_362, 384, 0];

unsafe extern "C" {
    fn trnm_node_existing_owner_lock_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn initial(path: &[u8]) -> Vec<u8> {
    let mut result = vec![0_u8; 25 + path.len()];
    result[..4].copy_from_slice(&MAGIC.to_le_bytes());
    result[24..24 + path.len()].copy_from_slice(path);
    result
}

fn returned(phase: u32, raw: u64, owned: u64) -> Vec<u8> {
    let mut result = vec![0_u8; 24];
    result[..4].copy_from_slice(&MAGIC.to_le_bytes());
    result[4..8].copy_from_slice(&phase.to_le_bytes());
    result[8..16].copy_from_slice(&raw.to_le_bytes());
    result[16..24].copy_from_slice(&owned.to_le_bytes());
    result
}

fn apply(input: &[u8], capacity: usize) -> (u32, [u64; 8]) {
    assert!(capacity <= 80);
    let before = input.to_vec();
    let mut out = [0xa7_u8; 96];
    let mut scratch = [0x5d_u8; 31];
    let status = unsafe {
        trnm_node_existing_owner_lock_step_hia_v1(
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

fn flock(fd: u64) -> [u64; 8] {
    [2, 0, fd, 73, fd, 6, 0, 0]
}

#[test]
fn initial_paths_and_nul_preserve_the_exact_owner_open_request() {
    for path in [
        Vec::new(),
        b"owner.lock".to_vec(),
        b"/tmp/\xff-owner".to_vec(),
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
fn open_errnos_and_flock_results_keep_distinct_retry_and_busy_domains() {
    for fd in [0, 1, 2, 1024, i32::MAX as u64] {
        assert_eq!(apply(&returned(1, fd, 0), 64), (0, flock(fd)));
        assert_eq!(apply(&returned(2, 0, fd), 64), (0, complete(0, fd)));
    }
    for error in 1..=4095_u64 {
        let raw = 0_u64.wrapping_sub(error);
        let expected = if error == 4 { OPEN } else { complete(error, 0) };
        assert_eq!(apply(&returned(1, raw, 0), 64), (0, expected));
        // Even EINTR is a terminal lock failure; there is never a flock retry.
        assert_eq!(apply(&returned(2, raw, 7), 64), (0, complete(BUSY, 0)));
    }
    for raw in [
        i32::MAX as u64 + 1,
        u32::MAX as u64,
        i64::MAX as u64,
        i64::MIN as u64,
        0_u64.wrapping_sub(4096),
    ] {
        assert_eq!(apply(&returned(1, raw, 0), 64).0, INVALID);
        assert_eq!(apply(&returned(2, raw, 7), 64).0, INVALID);
    }
    for raw in [1, 2, i32::MAX as u64] {
        assert_eq!(apply(&returned(2, raw, 7), 64).0, INVALID);
    }
}

#[test]
fn phase_ownership_geometry_and_capacity_rejections_publish_nothing() {
    for length in 0..24 {
        assert_eq!(apply(&vec![0_u8; length], 0).0, INVALID);
        assert_eq!(apply(&vec![0_u8; length], 80).0, INVALID);
    }
    let mut invalid = vec![
        returned(1, 7, 1),
        returned(2, 0, i32::MAX as u64 + 1),
        returned(2, (-11_i64) as u64, u64::MAX),
        returned(3, 0, 0),
    ];
    let mut bad_magic = initial(b"a");
    bad_magic[0] ^= 1;
    invalid.push(bad_magic);
    // The ordinary creating ABI is a different protocol and must be refused.
    let mut creating_abi = initial(b"a");
    creating_abi[..4].copy_from_slice(&827_084_622_u32.to_le_bytes());
    invalid.push(creating_abi);
    let mut bad_phase = initial(b"a");
    bad_phase[4..8].copy_from_slice(&1_u32.to_le_bytes());
    invalid.push(bad_phase);
    for at in [8, 16] {
        let mut stale = initial(b"a");
        stale[at] = 1;
        invalid.push(stale);
    }
    let mut unterminated = initial(b"a\0b");
    *unterminated.last_mut().unwrap() = b'x';
    invalid.push(unterminated);
    let mut no_path = initial(b"");
    no_path.truncate(24);
    invalid.push(no_path);
    for phase in [1, 2] {
        let mut trailing = returned(phase, 0, 0);
        trailing.push(0);
        invalid.push(trailing);
    }
    for input in invalid {
        for capacity in [0, 1, 63, 64, 80] {
            assert_eq!(apply(&input, capacity).0, INVALID);
        }
    }
    for input in [
        initial(b""),
        initial(b"a\0b"),
        returned(1, 0, 0),
        returned(1, (-4_i64) as u64, 0),
        returned(1, (-2_i64) as u64, 0),
        returned(2, 0, 7),
        returned(2, (-4_i64) as u64, 7),
    ] {
        for capacity in 0..64 {
            assert_eq!(apply(&input, capacity).0, SHORT);
        }
    }
}
