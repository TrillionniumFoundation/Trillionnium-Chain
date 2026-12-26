//! Link only linux_x64.S and this private-step fault mock, never the HIA object.
use std::{
    env,
    fs::{self, File},
    io,
    os::{fd::AsRawFd, unix::ffi::OsStrExt},
    path::{Path, PathBuf},
    sync::atomic::{AtomicI32, AtomicUsize, Ordering},
};

static MODE: AtomicUsize = AtomicUsize::new(0);
static EXTERNAL: AtomicI32 = AtomicI32::new(-1);
static OBSERVED_FD: AtomicI32 = AtomicI32::new(-1);
static CALLS: AtomicUsize = AtomicUsize::new(0);
const CONTRACT: u64 = 0x1_0000_0001;
const GUARD: u64 = 0xd716_9b3f_a5c2_804e;
const UNWRITTEN: u64 = u64::MAX;
const OPEN: [u64; 8] = [1, 0, 0, 257, (-100_i64) as u64, 655_553, 384, 0];

unsafe extern "C" {
    fn trnm_node_marker_create_hia_v1(
        request: *const u8,
        length: usize,
        descriptor: *mut u64,
    ) -> u64;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
}

unsafe fn publish(output: *mut u8, values: [u64; 8]) {
    for (index, value) in values.iter().enumerate() {
        let word = value.to_le_bytes();
        unsafe { std::ptr::copy_nonoverlapping(word.as_ptr(), output.add(index * 8), 8) };
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn trnm_node_marker_create_step_hia_v1(
    input: *const u8,
    length: usize,
    output: *mut u8,
    capacity: usize,
    _scratch: *mut u8,
    scratch_len: usize,
) -> u32 {
    CALLS.fetch_add(1, Ordering::SeqCst);
    assert_eq!(capacity, 64);
    assert_eq!(scratch_len, 0);
    let bytes = unsafe { std::slice::from_raw_parts(input, length) };
    assert_eq!(&bytes[..4], &826_494_286_u32.to_le_bytes());
    let phase = u32::from_le_bytes(bytes[4..8].try_into().unwrap());
    let mode = MODE.load(Ordering::SeqCst);
    if phase == 0 {
        if mode == 10 {
            unsafe {
                publish(
                    output,
                    [0, 0, EXTERNAL.load(Ordering::SeqCst) as u64, 0, 0, 0, 0, 0],
                )
            };
        } else {
            unsafe { publish(output, OPEN) };
        }
        return 0;
    }
    assert_eq!(phase, 1);
    assert_eq!(length, 16);
    let raw = i64::from_le_bytes(bytes[8..16].try_into().unwrap());
    if raw < 0 {
        assert_eq!(mode, 11);
        assert_eq!(raw, -2);
        unsafe { publish(output, OPEN) };
        return 0;
    }
    assert!(raw <= i32::MAX as i64);
    OBSERVED_FD.store(raw as i32, Ordering::SeqCst);
    match mode {
        0 => u32::MAX,
        1 => u32::MAX - 1,
        2 => {
            unsafe {
                publish(
                    output,
                    [0, 0, EXTERNAL.load(Ordering::SeqCst) as u64, 0, 0, 0, 0, 0],
                )
            };
            0
        }
        3 => {
            unsafe { publish(output, [0, 5, 0, 0, 0, 0, 0, 0]) };
            0
        }
        4 => {
            unsafe { publish(output, OPEN) };
            0
        }
        5 => {
            unsafe { publish(output, [0, 0, raw as u64, 0, 0, 0, 0, 1]) };
            0
        }
        6 => {
            unsafe { publish(output, [0, 0, 1_u64 << 32, 0, 0, 0, 0, 0]) };
            0
        }
        _ => u32::MAX,
    }
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_MARKER_CREATE_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    path
}

fn request(path: &Path) -> Vec<u8> {
    let bytes = path.as_os_str().as_bytes();
    let mut result = vec![0_u8; 17 + bytes.len()];
    result[..4].copy_from_slice(&826_494_286_u32.to_le_bytes());
    result[16..16 + bytes.len()].copy_from_slice(bytes);
    result
}

fn invoke(input: &[u8]) -> u64 {
    let before = input.to_vec();
    let mut output = [GUARD, UNWRITTEN, GUARD];
    let status = unsafe {
        trnm_node_marker_create_hia_v1(input.as_ptr(), input.len(), output.as_mut_ptr().add(1))
    };
    assert_eq!(input, before);
    assert_eq!(output, [GUARD, UNWRITTEN, GUARD]);
    status
}

fn fd_count() -> usize {
    fs::read_dir("/proc/self/fd")
        .unwrap()
        .map(|row| row.unwrap())
        .count()
}

#[test]
fn post_open_private_faults_close_only_the_actually_owned_descriptor() {
    let root = scratch("transport-post-open");
    let external_path = root.join("external-file");
    let external_content = b"unrelated file must remain open";
    fs::write(&external_path, external_content).unwrap();
    let external = File::open(&external_path).unwrap();
    EXTERNAL.store(external.as_raw_fd(), Ordering::SeqCst);
    for mode in 0..=6 {
        // Every injected post-open fault follows a real successful exclusive
        // creation; reusing an existing leaf would only exercise EEXIST.
        let path = root.join(format!("new-marker-{mode}"));
        assert!(!path.exists());
        let input = request(&path);
        let before = fd_count();
        MODE.store(mode, Ordering::SeqCst);
        CALLS.store(0, Ordering::SeqCst);
        OBSERVED_FD.store(-1, Ordering::SeqCst);
        assert_eq!(invoke(&input), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 2);
        let owned = OBSERVED_FD.load(Ordering::SeqCst);
        assert!(owned >= 0);
        assert_ne!(owned, external.as_raw_fd());
        assert_eq!(unsafe { fcntl(owned, 1) }, -1);
        assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
        assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
        assert_eq!(fd_count(), before);
        // A failed ABI completion must close only its FD. It must not unlink
        // the pathname or roll back the successful kernel creation.
        let created = fs::symlink_metadata(&path).unwrap();
        assert!(created.is_file());
        assert_eq!(created.len(), 0);
        assert_eq!(fs::read(&path).unwrap(), b"");
        assert_eq!(fs::read(&external_path).unwrap(), external_content);
    }
}

#[test]
fn false_success_and_non_eintr_retry_never_close_an_external_descriptor() {
    let root = scratch("transport-pre-open");
    let path = root.join("external");
    fs::write(&path, b"must remain open").unwrap();
    let external = File::open(&path).unwrap();
    EXTERNAL.store(external.as_raw_fd(), Ordering::SeqCst);
    let fresh = root.join("forged-success");
    let before = fd_count();
    MODE.store(10, Ordering::SeqCst);
    CALLS.store(0, Ordering::SeqCst);
    OBSERVED_FD.store(-1, Ordering::SeqCst);
    assert_eq!(invoke(&request(&fresh)), CONTRACT);
    assert_eq!(CALLS.load(Ordering::SeqCst), 1);
    assert_eq!(OBSERVED_FD.load(Ordering::SeqCst), -1);
    assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
    assert!(!fresh.exists());
    assert_eq!(fd_count(), before);

    MODE.store(11, Ordering::SeqCst);
    CALLS.store(0, Ordering::SeqCst);
    // An absent leaf would be a successful create. A missing parent forces the
    // genuine non-EINTR ENOENT result required by this retry-refusal control.
    let missing_parent = root.join("missing-parent");
    assert_eq!(invoke(&request(&missing_parent.join("marker"))), CONTRACT);
    assert_eq!(CALLS.load(Ordering::SeqCst), 2);
    assert_eq!(OBSERVED_FD.load(Ordering::SeqCst), -1);
    assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
    assert!(!missing_parent.exists());
    assert_eq!(fd_count(), before);

    let mut invalid_phase = request(&fresh);
    invalid_phase[4..8].copy_from_slice(&1_u32.to_le_bytes());
    CALLS.store(0, Ordering::SeqCst);
    assert_eq!(invoke(&invalid_phase), CONTRACT);
    assert_eq!(invoke(&invalid_phase[..16]), CONTRACT);
    assert_eq!(CALLS.load(Ordering::SeqCst), 0);
    assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
    assert!(!fresh.exists());
    assert_eq!(fs::read(&path).unwrap(), b"must remain open");
    assert_eq!(fd_count(), before);
}
