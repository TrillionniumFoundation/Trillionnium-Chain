//! Transport-only fake private step. Never link a production step into this ELF.
#![deny(warnings)]
use std::{
    cell::RefCell,
    env, fs,
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU8, Ordering},
};

const CONTRACT: u64 = 0x1_0000_0001;
const NUL: u64 = 0x1_0000_0002;
const GUARD: u64 = 0xc759_43a2_917d_680f;

thread_local! {
    static PLAN: RefCell<Vec<([u64; 10], u32)>> = const { RefCell::new(Vec::new()) };
    static FRAMES: RefCell<Vec<Vec<u8>>> = const { RefCell::new(Vec::new()) };
}

unsafe extern "C" {
    fn trnm_node_directory_metadata_statx_hia_v1(
        input: *const u8,
        input_len: usize,
        availability: *mut u8,
        fields: *mut u64,
    ) -> u64;
}

#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_metadata_statx_step_hia_v1(
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    output_len: usize,
    scratch: *mut u8,
    scratch_len: usize,
) -> u32 {
    assert_eq!(output_len, 80);
    assert_eq!(scratch_len, 0);
    assert!(!scratch.is_null());
    let observed = unsafe { std::slice::from_raw_parts(input, input_len) }.to_vec();
    let index = FRAMES.with(|frames| {
        let mut frames = frames.borrow_mut();
        let index = frames.len();
        frames.push(observed);
        index
    });
    let next = PLAN.with(|plan| plan.borrow().get(index).copied());
    let Some((words, status)) = next else {
        return u32::MAX;
    };
    for (index, word) in words.iter().enumerate() {
        for (byte, value) in word.to_le_bytes().into_iter().enumerate() {
            unsafe { output.add(index * 8 + byte).write(value) };
        }
    }
    status
}

fn invoke(
    path: &Path,
    initial: u8,
    plan: Vec<([u64; 10], u32)>,
) -> (u64, [u64; 5], u8, Vec<Vec<u8>>) {
    let path = path.as_os_str().as_bytes();
    let size = 33 + path.len();
    let mut input = vec![0xa7; size + 32];
    input[16..48].fill(0);
    input[16..20].copy_from_slice(b"NDM1");
    input[24..28].copy_from_slice(&u32::from(initial).to_le_bytes());
    input[28..32].copy_from_slice(&u32::from(initial).to_le_bytes());
    input[48..48 + path.len()].copy_from_slice(path);
    input[48 + path.len()] = 0;
    let before = input.clone();
    let cache = [
        AtomicU8::new(0xa3),
        AtomicU8::new(initial),
        AtomicU8::new(0x5c),
    ];
    let mut output = [
        GUARD,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        u64::MAX,
        GUARD,
    ];
    PLAN.with(|value| *value.borrow_mut() = plan);
    FRAMES.with(|value| value.borrow_mut().clear());
    let status = unsafe {
        trnm_node_directory_metadata_statx_hia_v1(
            input.as_mut_ptr().add(16).cast_const(),
            size,
            cache[1].as_ptr(),
            output.as_mut_ptr().add(1),
        )
    };
    assert_eq!(input, before);
    assert_eq!(cache[0].load(Ordering::Relaxed), 0xa3);
    assert_eq!(cache[2].load(Ordering::Relaxed), 0x5c);
    assert_eq!(output[0], GUARD);
    assert_eq!(output[6], GUARD);
    let fields = [output[1], output[2], output[3], output[4], output[5]];
    if status != 0 {
        assert_eq!(fields, [u64::MAX; 5], "error changed the public output");
    }
    let frames = FRAMES.with(|value| value.borrow().clone());
    (status, fields, cache[1].load(Ordering::Relaxed), frames)
}

fn completed(fields: [u64; 5], cache: u64) -> [u64; 10] {
    [
        0, cache, 0, 0, fields[0], fields[1], fields[2], fields[3], 0, fields[4],
    ]
}

fn field(frame: &[u8], offset: usize, width: usize) -> u64 {
    let mut bytes = [0_u8; 8];
    bytes[..width].copy_from_slice(&frame[offset..offset + width]);
    u64::from_le_bytes(bytes)
}

#[test]
fn directory_metadata_transport_rejects_noncanonical_actions_atomically() {
    let good = completed([0o40700, 2, u64::MAX, u64::MAX, 1], 0);
    let mut invalid = Vec::new();
    for (index, values) in [
        (0, vec![4, 1 << 32, u64::MAX]),
        (1, vec![2, 3, 1 << 32, u64::MAX]),
        (2, vec![1, 262, 332, u64::MAX]),
        (3, vec![4096, 1 << 32, NUL + 1, u64::MAX]),
        (4, vec![1 << 32, u64::MAX]),
        (8, vec![1, 3, u64::MAX]),
        (9, vec![3, 1 << 32, u64::MAX]),
    ] {
        for value in values {
            let mut changed = good;
            changed[index] = value;
            invalid.push(changed);
        }
    }
    for status in [1, 4, 4095, NUL] {
        let mut changed = good;
        changed[3] = status;
        invalid.push(changed);
    }
    for action in 1..=3 {
        let request = [
            action,
            0,
            if action == 3 { 262 } else { 332 },
            if action == 2 { 13 } else { 0 },
            0,
            0,
            0,
            0,
            action,
            0,
        ];
        for index in [4, 5, 6, 7, 9] {
            let mut changed = request;
            changed[index] = 1;
            invalid.push(changed);
        }
        let mut wrong_syscall = request;
        wrong_syscall[2] = if action == 3 { 332 } else { 262 };
        invalid.push(wrong_syscall);
        let mut wrong_cache = request;
        wrong_cache[1] = 1;
        invalid.push(wrong_cache);
        for status in if action == 2 {
            vec![0, 4096, u64::MAX]
        } else {
            vec![1, 4095, u64::MAX]
        } {
            let mut changed = request;
            changed[3] = status;
            invalid.push(changed);
        }
    }
    let mut nul_cache = [0, 1, 0, NUL, 0, 0, 0, 0, 0, 0];
    invalid.push(nul_cache);
    nul_cache[1] = 2;
    invalid.push(nul_cache);
    for action in invalid {
        let (status, _, cache, frames) = invoke(Path::new("not-accessed"), 0, vec![(action, 0)]);
        assert_eq!(status, CONTRACT, "{action:?}");
        assert_eq!(cache, 0, "invalid action changed availability");
        assert_eq!(
            frames.len(),
            1,
            "invalid action issued another private step"
        );
    }
    for private_status in [u32::MAX, u32::MAX - 1, 1] {
        let (status, _, cache, frames) =
            invoke(Path::new("not-accessed"), 0, vec![(good, private_status)]);
        assert_eq!(status, CONTRACT);
        assert_eq!(cache, 0);
        assert_eq!(frames.len(), 1);
    }
    let (status, fields, cache, frames) = invoke(
        Path::new("not-accessed"),
        0,
        vec![(
            completed([u32::MAX as u64, u64::MAX, u64::MAX, u64::MAX, 2], 1),
            0,
        )],
    );
    assert_eq!(
        (status, fields, cache),
        (0, [u32::MAX as u64, u64::MAX, u64::MAX, u64::MAX, 2], 1)
    );
    assert_eq!(frames.len(), 1);
}

#[test]
fn directory_metadata_transport_keeps_request_and_returned_layouts_exact() {
    let root = PathBuf::from(
        env::var_os("TRNM_DIRECTORY_METADATA_TEST_ROOT").expect("explicit owned root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let path = root.join("transport-metadata");
    fs::create_dir(&path).unwrap();
    let observed = fs::symlink_metadata(&path).unwrap();
    let fields = [
        u64::from(observed.mode()),
        observed.nlink(),
        observed.dev(),
        observed.ino(),
        1,
    ];
    for (initial, action) in [
        (0_u8, [1, 0, 332, 0, 0, 0, 0, 0, 1, 0]),
        (2, [3, 0, 262, 0, 0, 0, 0, 0, 3, 0]),
    ] {
        let update = u64::from(initial == 0);
        let (status, actual, cache, frames) = invoke(
            &path,
            initial,
            vec![(action, 0), (completed(fields, update), 0)],
        );
        assert_eq!(status, 0);
        assert_eq!(actual, fields);
        assert_eq!(cache, if initial == 0 { 1 } else { 2 });
        assert_eq!(frames.len(), 2);
        let returned = &frames[1];
        assert_eq!(returned.len(), 288);
        assert_eq!(&returned[..4], b"NDM1");
        assert_eq!(field(returned, 4, 4), action[0]);
        assert_eq!(field(returned, 8, 4), u64::from(initial));
        assert_eq!(field(returned, 12, 4), u64::from(initial));
        assert_eq!(field(returned, 16, 8), 0);
        assert_eq!(field(returned, 24, 8), 0);
        if initial == 0 {
            assert_eq!(field(returned, 48, 4), observed.nlink());
            assert_eq!(field(returned, 60, 2), u64::from(observed.mode()));
            assert_eq!(field(returned, 64, 8), observed.ino());
            let major = field(returned, 168, 4);
            let minor = field(returned, 172, 4);
            let device = ((major & 0xfff) << 8)
                | ((major & 0xffff_f000) << 32)
                | (minor & 0xff)
                | ((minor & 0xffff_ff00) << 12);
            assert_eq!(device, observed.dev());
        } else {
            assert_eq!(field(returned, 32, 8), observed.dev());
            assert_eq!(field(returned, 40, 8), observed.ino());
            assert_eq!(field(returned, 48, 8), observed.nlink());
            assert_eq!(field(returned, 56, 4), u64::from(observed.mode()));
            assert!(returned[32 + 144..].iter().all(|&byte| byte == 0));
        }
    }
    // Only the EFAULT probe itself is a real syscall here. The preceding EACCES
    // and all private actions are mock requests, not injected kernel failures.
    let probe = [2, 0, 332, 13, 0, 0, 0, 0, 2, 0];
    let error = [0, 1, 0, 13, 0, 0, 0, 0, 0, 0];
    let (status, _, cache, frames) = invoke(&path, 0, vec![(probe, 0), (error, 0)]);
    assert_eq!((status, cache), (13, 1));
    assert_eq!(frames.len(), 2);
    assert_eq!(field(&frames[1], 4, 4), 2);
    assert_eq!(field(&frames[1], 16, 8), 14_u64.wrapping_neg());
    assert_eq!(field(&frames[1], 24, 8), 13);
    assert!(frames[1][32..].iter().all(|&byte| byte == 0));
    assert_eq!(fs::symlink_metadata(&path).unwrap().ino(), observed.ino());
}
