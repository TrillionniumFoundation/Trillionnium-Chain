//! Transport fault controls; link transport plus this private mock, never HIA.
use std::{
    fs,
    os::unix::{
        ffi::OsStrExt,
        fs::{MetadataExt, PermissionsExt},
    },
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicUsize, Ordering},
        Mutex,
    },
};
const CONTRACT: u64 = 0x1_0000_0001;
static MODE: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static SERIAL: Mutex<()> = Mutex::new(());

unsafe extern "C" {
    fn trnm_node_directory_permissions_hia_v1(request: *const u8, length: usize) -> u64;
}

#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_permissions_step_hia_v1(
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    output_len: usize,
    _scratch: *mut u8,
    scratch_len: usize,
) -> u32 {
    assert!(input_len >= 16);
    assert_eq!(output_len, 64);
    assert_eq!(scratch_len, 0);
    assert!(!input.is_null());
    assert!(!output.is_null());
    CALLS.fetch_add(1, Ordering::SeqCst);
    let frame = unsafe { std::slice::from_raw_parts(input, input_len) };
    let phase = u32::from_le_bytes(frame[4..8].try_into().unwrap());
    assert_eq!(
        u32::from_le_bytes(frame[..4].try_into().unwrap()),
        827_343_950
    );
    let mode = MODE.load(Ordering::SeqCst);
    let request: [u64; 8] = [1, 0, 0, 90, 448, 0, 0, 0];
    let mut words = if phase == 0 { request } else { [0; 8] };
    if phase == 0 {
        match mode {
            0 => words = [0; 8],
            1 => words[0] = 2,
            2 => words[3] = 89,
            3 => words[4] = 511,
            4 => words[7] = 1,
            5 => return u32::MAX,
            6 => return 0,
            7 => return 0x1_0000,
            _ => {}
        }
    } else {
        assert_eq!(phase, 1);
        assert_eq!(input_len, 16);
        let raw = u64::from_le_bytes(frame[8..16].try_into().unwrap());
        assert!(raw == 0 || raw == 0_u64.wrapping_sub(2));
        match mode {
            10 => return u32::MAX,
            11 | 16 => words = request,
            12 => words[1] = 13,
            13 => words[5] = 1,
            14 => words[1] = 0x1_0000_0002,
            15 | 18 => words = [0; 8],
            17 => words[3] = 90,
            _ => unreachable!(),
        }
    }
    for (i, word) in words.iter().enumerate() {
        // Only the provided mutable output span is written. Input is read-only.
        unsafe { std::ptr::copy_nonoverlapping(word.to_le_bytes().as_ptr(), output.add(i * 8), 8) };
    }
    0
}
fn case_root(name: &str) -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_DIRECTORY_PERMISSIONS_TEST_ROOT").expect("owned root"),
    );
    assert!(root.is_absolute());
    assert_eq!(fs::canonicalize(&root).unwrap(), root);
    assert_eq!(std::env::current_dir().unwrap(), root);
    let out = root.join(name);
    fs::create_dir(&out).unwrap();
    out
}
fn request(path: &Path) -> Vec<u8> {
    let mut frame = Vec::from(827_343_950_u32.to_le_bytes());
    frame.extend_from_slice(&[0; 12]);
    frame.extend_from_slice(path.as_os_str().as_bytes());
    frame.push(0);
    frame
}
fn invoke(path: &Path, mode: usize) -> u64 {
    MODE.store(mode, Ordering::SeqCst);
    CALLS.store(0, Ordering::SeqCst);
    let frame = request(path);
    let before = frame.clone();
    let status = unsafe { trnm_node_directory_permissions_hia_v1(frame.as_ptr(), frame.len()) };
    assert_eq!(frame, before);
    status
}
fn fresh_dir(path: &Path) {
    fs::create_dir(path).unwrap();
    fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
}
fn permissions(path: &Path) -> u32 {
    fs::metadata(path).unwrap().mode() & 0o7777
}

#[test]
fn permissions_transport_rejects_forged_success_and_bad_actions_before_chmod() {
    let _serial = SERIAL.lock().unwrap();
    let root = case_root("permissions-transport-before");
    for mode in 0..8 {
        let path = root.join(format!("case-{mode}"));
        fresh_dir(&path);
        assert_eq!(invoke(&path, mode), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 1);
        assert_eq!(permissions(&path), 0o755);
    }
    let frame = request(&root);
    CALLS.store(0, Ordering::SeqCst);
    for length in 0..17 {
        assert_eq!(
            unsafe { trnm_node_directory_permissions_hia_v1(frame.as_ptr(), length) },
            CONTRACT
        );
    }
    assert_eq!(
        unsafe { trnm_node_directory_permissions_hia_v1(std::ptr::null(), 17) },
        CONTRACT
    );
    let mut wrong_phase = frame;
    wrong_phase[4] = 1;
    assert_eq!(
        unsafe { trnm_node_directory_permissions_hia_v1(wrong_phase.as_ptr(), wrong_phase.len()) },
        CONTRACT
    );
    assert_eq!(CALLS.load(Ordering::SeqCst), 0);
}

#[test]
fn permissions_transport_rejects_false_retry_and_keeps_completed_chmod_effects() {
    let _serial = SERIAL.lock().unwrap();
    let root = case_root("permissions-transport-after");
    for mode in [10, 11, 12, 13, 14, 17] {
        let path = root.join(format!("case-{mode}"));
        fresh_dir(&path);
        let before = fs::metadata(&path).unwrap();
        assert_eq!(invoke(&path, mode), CONTRACT);
        let after = fs::metadata(&path).unwrap();
        assert_eq!((before.dev(), before.ino()), (after.dev(), after.ino()));
        assert_eq!(
            permissions(&path),
            0o700,
            "no rollback after an actual successful chmod"
        );
        assert_eq!(CALLS.load(Ordering::SeqCst), 2);
    }
    for mode in [15, 16] {
        let path = root.join(format!("missing-{mode}"));
        assert_eq!(invoke(&path, mode), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 2);
        assert!(!path.exists());
    }
    let path = root.join("valid-completion");
    fresh_dir(&path);
    assert_eq!(invoke(&path, 18), 0);
    assert_eq!(CALLS.load(Ordering::SeqCst), 2);
    assert_eq!(permissions(&path), 0o700);
}
