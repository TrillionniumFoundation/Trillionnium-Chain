//! Pure HIA phase contract; this harness never performs a filesystem syscall.
const MAGIC: u32 = 827_343_950;
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;
const NUL: u64 = 0x1_0000_0002;
const REQUEST: [u64; 8] = [1, 0, 0, 90, 448, 0, 0, 0];

unsafe extern "C" {
    fn trnm_node_directory_permissions_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn initial(path: &[u8]) -> Vec<u8> {
    let mut bytes = Vec::from(MAGIC.to_le_bytes());
    bytes.extend_from_slice(&[0; 12]);
    bytes.extend_from_slice(path);
    bytes.push(0);
    bytes
}

fn returned(raw: u64) -> Vec<u8> {
    let mut bytes = Vec::from(MAGIC.to_le_bytes());
    bytes.extend_from_slice(&1_u32.to_le_bytes());
    bytes.extend_from_slice(&raw.to_le_bytes());
    bytes
}

fn invoke(input: &[u8], capacity: usize) -> (u32, [u64; 8]) {
    assert!(capacity <= 128);
    let before = input.to_vec();
    let mut output = [0xa7_u8; 160];
    let mut scratch = [0x39_u8; 32];
    // The three live spans are disjoint. Extra output and scratch bytes are
    // sentinels, not part of the permitted 64-byte publication.
    let status = unsafe {
        trnm_node_directory_permissions_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr().add(16),
            capacity,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(input, before);
    assert_eq!(scratch, [0x39; 32]);
    assert_eq!(&output[..16], &[0xa7; 16]);
    let mut words = [0; 8];
    if status == 0 {
        assert!(capacity >= 64);
        for (i, word) in words.iter_mut().enumerate() {
            *word = u64::from_le_bytes(output[16 + i * 8..24 + i * 8].try_into().unwrap());
        }
        assert_eq!(&output[80..], &[0xa7; 80]);
    } else {
        assert_eq!(output, [0xa7; 160]);
    }
    (status, words)
}

#[test]
fn permissions_step_preserves_request_errno_and_eintr_decisions() {
    for path in [
        Vec::new(),
        b"relative/../target".to_vec(),
        vec![0xff],
        vec![b'x'; 383],
        vec![b'y'; 384],
        vec![b'z'; 4096],
    ] {
        assert_eq!(invoke(&initial(&path), 64), (0, REQUEST));
    }
    assert_eq!(invoke(&returned(0), 64), (0, [0; 8]));
    for errno in 1..=4095_u64 {
        let expected = if errno == 4 {
            REQUEST
        } else {
            [0, errno, 0, 0, 0, 0, 0, 0]
        };
        assert_eq!(
            invoke(&returned(0_u64.wrapping_sub(errno)), 64),
            (0, expected)
        );
    }
    for path in [
        vec![0],
        b"a\0b".to_vec(),
        vec![0; 384],
        [vec![b'x'; 900], vec![0], vec![b'y'; 50]].concat(),
    ] {
        assert_eq!(invoke(&initial(&path), 64), (0, [0, NUL, 0, 0, 0, 0, 0, 0]));
    }
}

#[test]
fn permissions_step_rejects_malformed_frames_before_capacity_and_writes() {
    let seed = initial(b"path");
    let mut bad: Vec<Vec<u8>> = (0..17).map(|n| seed[..n].to_vec()).collect();
    let mut magic = seed.clone();
    magic[0] ^= 1;
    bad.push(magic);
    let mut phase = seed.clone();
    phase[4] = 2;
    bad.push(phase);
    let mut raw = seed.clone();
    raw[8] = 1;
    bad.push(raw);
    let mut terminal = seed;
    *terminal.last_mut().unwrap() = b'x';
    bad.push(terminal);
    let mut trailing = returned(0);
    trailing.push(0);
    bad.push(trailing);
    for raw in [
        1,
        i32::MAX as u64,
        u32::MAX as u64,
        1_u64 << 32,
        i64::MAX as u64,
        1_u64 << 63,
        0_u64.wrapping_sub(4096),
    ] {
        bad.push(returned(raw));
    }
    for input in bad {
        for capacity in [0, 1, 63, 64, 128] {
            assert_eq!(invoke(&input, capacity).0, INVALID);
        }
    }
}

#[test]
fn permissions_step_short_output_and_reserved_words_are_atomic() {
    for input in [
        initial(b"x"),
        initial(b"x\0y"),
        returned(0),
        returned(u64::MAX),
        returned(0_u64.wrapping_sub(4)),
    ] {
        for capacity in 0..64 {
            assert_eq!(invoke(&input, capacity).0, SHORT);
        }
        let exact = invoke(&input, 64);
        assert_eq!(exact.0, 0);
        assert_eq!(invoke(&input, 65), exact);
        assert_eq!(invoke(&input, 128), exact);
        assert_eq!(exact.1[2], 0);
        assert_eq!(&exact.1[5..], &[0; 3]);
        if exact.1[0] == 0 {
            assert_eq!(&exact.1[3..], &[0; 5]);
        }
    }
}
