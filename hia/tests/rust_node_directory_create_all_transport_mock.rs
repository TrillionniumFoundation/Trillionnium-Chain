//! Assembly-only controls: this binary links the transport and a private step
//! mock. It does not link the HIA object and is never a production archive.
use std::{
    env, fs,
    os::unix::ffi::OsStrExt,
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicU8, AtomicUsize, Ordering},
        Mutex,
    },
};
const CONTRACT: u64 = 0x1_0000_0001;
static MODE: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static PREFIX: AtomicUsize = AtomicUsize::new(0);
static ORIGINAL: Mutex<Vec<u8>> = Mutex::new(Vec::new());
static SERIAL: Mutex<()> = Mutex::new(());
unsafe extern "C" {
    fn trnm_node_directory_create_all_hia_v1(input: *mut u8, length: usize, cache: *mut u8) -> u64;
}
fn mkdir(extent: usize, direction: u64, depth: u64, pending: u64) -> [u64; 16] {
    [
        1,
        0,
        direction,
        depth,
        pending,
        extent as u64,
        0,
        0,
        0,
        83,
        511,
        0,
        1,
        0,
        0,
        0,
    ]
}
fn metadata(extent: usize, fallback: bool) -> [u64; 16] {
    let action = if fallback { 4 } else { 2 };
    [
        action,
        0,
        0,
        0,
        0,
        extent as u64,
        17,
        0,
        0,
        if fallback { 262 } else { 332 },
        0,
        if fallback { 0 } else { 4095 },
        action,
        0,
        0,
        0,
    ]
}
fn get(frame: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(frame[at..at + 8].try_into().unwrap())
}
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_create_all_step_hia_v1(
    input: *const u8,
    length: usize,
    output: *mut u8,
    capacity: usize,
    _scratch: *mut u8,
    scratch_length: usize,
) -> u32 {
    assert!(length >= 97);
    assert_eq!(capacity, 128);
    assert_eq!(scratch_length, 0);
    let f = unsafe { std::slice::from_raw_parts(input, length) };
    assert_eq!(
        &f[96..],
        ORIGINAL.lock().unwrap().as_slice(),
        "prefix must be restored before each HIA call"
    );
    let call = CALLS.fetch_add(1, Ordering::SeqCst);
    let mode = MODE.load(Ordering::SeqCst);
    let end = length - 97;
    let mut words = mkdir(end, 0, 0, 0);
    if mode < 100 {
        assert_eq!(call, 0);
        match mode {
            0 => words[0] = 5,
            1 => words[12] = 2,
            2 => words[13] = 1,
            3 => words[14] = 1,
            4 => words[15] = 1,
            5 => words[8] = 3,
            6 => words[9] = 84,
            7 => words[10] = 448,
            8 => words[11] = 1,
            9 => words[1] = 1,
            10 => words[5] = 0,
            11 => words[5] = end as u64 + 1,
            12 => words[2] = 2,
            13 => words[3] = end as u64 + 1,
            14 => words[4] = end as u64 + 1,
            15 => words[6] = 1,
            16 => words[7] = 1,
            17 => return u32::MAX,
            18 => return 0,
            19 => {
                words = [0; 16];
                words[1] = 4096;
            }
            20 => {
                words = [0; 16];
                words[1] = 1;
            }
            21 => {
                words = metadata(end, false);
                words[9] = 333;
            }
            22 => {
                words = metadata(end, false);
                words[11] = 0;
            }
            23 => {
                words = metadata(end, true);
                words[9] = 4;
            }
            24 => {
                words = metadata(end, true);
                words[7] = 1;
            }
            25 => {
                words = metadata(end, false);
                words[0] = 3;
                words[12] = 3;
            }
            _ => unreachable!(),
        }
    } else if mode <= 102 {
        let prefix = PREFIX.load(Ordering::SeqCst);
        match call {
            0 => words = mkdir(prefix, 0, 1, 1),
            1 => {
                assert_eq!((f[4], get(f, 48)), (1, 0));
                assert_eq!((get(f, 8), get(f, 16), get(f, 24)), (0, 1, 1));
                words = mkdir(end, 1, 0, 1);
                if mode == 101 {
                    words[15] = 1;
                }
                if mode == 102 {
                    return u32::MAX;
                }
            }
            2 => {
                assert_eq!((f[4], get(f, 48)), (1, 0));
                assert_eq!((get(f, 8), get(f, 16), get(f, 24)), (1, 0, 1));
                words = [0; 16];
            }
            _ => panic!("unexpected extra mechanical syscall"),
        }
    } else {
        let fallback = mode == 104;
        match call {
            0 => words = mkdir(end, 0, 0, 0),
            1 => {
                assert_eq!((f[4], get(f, 48)), (1, (-17_i64) as u64));
                words = metadata(end, fallback);
            }
            2 => {
                assert_eq!(f[4], if fallback { 4 } else { 2 });
                assert_eq!(get(f, 48), 0);
                assert_eq!(get(f, 56) & 0o170000, 0o040000);
                words = [0; 16];
            }
            _ => panic!("unexpected extra metadata syscall"),
        }
    }
    for (index, value) in words.iter().enumerate() {
        unsafe {
            std::ptr::copy_nonoverlapping(value.to_le_bytes().as_ptr(), output.add(index * 8), 8);
        }
    }
    0
}
fn root(name: &str) -> PathBuf {
    let base =
        PathBuf::from(env::var_os("TRNM_DIRECTORY_CREATE_ALL_FIXTURE_ROOT").expect("owned root"));
    assert!(base.is_absolute());
    assert_eq!(base.canonicalize().unwrap(), base);
    assert_eq!(env::current_dir().unwrap(), base);
    let p = base.join(name);
    assert!(!p.exists());
    fs::create_dir(&p).unwrap();
    p
}
fn request(path: &Path, cache: u8) -> Vec<u8> {
    let mut frame = vec![0; 96];
    frame[..4].copy_from_slice(b"NDA1");
    frame[32..40].copy_from_slice(&u64::from(cache).to_le_bytes());
    frame[40..48].copy_from_slice(&u64::from(cache).to_le_bytes());
    frame.extend_from_slice(path.as_os_str().as_bytes());
    frame.push(0);
    frame
}
fn invoke(path: &Path, mode: usize) -> u64 {
    let cache = AtomicU8::new(if mode == 104 { 2 } else { 0 });
    let f = request(path, cache.load(Ordering::Relaxed));
    let length = f.len();
    let mut storage = vec![0xa7; length + 32];
    storage[16..16 + length].copy_from_slice(&f);
    *ORIGINAL.lock().unwrap() = f[96..].to_vec();
    MODE.store(mode, Ordering::SeqCst);
    CALLS.store(0, Ordering::SeqCst);
    let status = unsafe {
        trnm_node_directory_create_all_hia_v1(storage.as_mut_ptr().add(16), length, cache.as_ptr())
    };
    assert_eq!(&storage[..16], &[0xa7; 16]);
    assert_eq!(&storage[16..16 + length], f);
    assert_eq!(&storage[16 + length..], &[0xa7; 16]);
    assert!(cache.load(Ordering::Relaxed) <= 2);
    status
}
#[test]
fn mkdir_transport_rejects_bad_actions_before_any_creation() {
    let _serial = SERIAL.lock().unwrap();
    let base = root("transport-invalid");
    for mode in 0..=25 {
        let p = base.join(format!("case-{mode}"));
        assert_eq!(invoke(&p, mode), CONTRACT, "mode {mode}");
        assert!(!p.exists());
        assert_eq!(CALLS.load(Ordering::SeqCst), 1);
    }
    let cache = AtomicU8::new(0);
    let mut frame = request(&base, 0);
    CALLS.store(0, Ordering::SeqCst);
    for length in 0..97 {
        assert_eq!(
            unsafe {
                trnm_node_directory_create_all_hia_v1(frame.as_mut_ptr(), length, cache.as_ptr())
            },
            CONTRACT
        );
    }
    assert_eq!(
        unsafe { trnm_node_directory_create_all_hia_v1(std::ptr::null_mut(), 97, cache.as_ptr()) },
        CONTRACT
    );
    assert_eq!(
        unsafe {
            trnm_node_directory_create_all_hia_v1(
                frame.as_mut_ptr(),
                frame.len(),
                std::ptr::null_mut(),
            )
        },
        CONTRACT
    );
    frame[4] = 1;
    assert_eq!(
        unsafe {
            trnm_node_directory_create_all_hia_v1(frame.as_mut_ptr(), frame.len(), cache.as_ptr())
        },
        CONTRACT
    );
    assert_eq!(CALLS.load(Ordering::SeqCst), 0);
}
#[test]
fn mkdir_transport_restores_prefix_and_preserves_completed_effects() {
    let _serial = SERIAL.lock().unwrap();
    let base = root("transport-mechanical");
    for mode in 100..=102 {
        let first = base.join(format!("first-{mode}"));
        let full = first.join("second");
        PREFIX.store(first.as_os_str().as_bytes().len(), Ordering::SeqCst);
        assert_eq!(invoke(&full, mode), if mode == 100 { 0 } else { CONTRACT });
        assert!(first.is_dir());
        assert_eq!(full.is_dir(), mode == 100);
        assert_eq!(
            CALLS.load(Ordering::SeqCst),
            if mode == 100 { 3 } else { 2 }
        );
    }
    for mode in [103, 104] {
        let existing = base.join(format!("existing-{mode}"));
        fs::create_dir(&existing).unwrap();
        assert_eq!(invoke(&existing, mode), 0);
        assert_eq!(CALLS.load(Ordering::SeqCst), 3);
        assert!(existing.is_dir());
    }
}
