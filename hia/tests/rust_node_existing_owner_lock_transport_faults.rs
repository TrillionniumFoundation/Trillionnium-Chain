//! Link only linux_x64.S and this private-step fault mock, never the HIA object.
use std::{
    env,
    fs::{self, File, OpenOptions},
    io,
    os::{fd::AsRawFd, unix::ffi::OsStrExt},
    path::{Path, PathBuf},
    sync::atomic::{AtomicI32, AtomicI64, AtomicUsize, Ordering},
};

static MODE: AtomicUsize = AtomicUsize::new(0);
static EXTERNAL: AtomicI32 = AtomicI32::new(-1);
static OBSERVED_FD: AtomicI32 = AtomicI32::new(-1);
static LOCK_RESULT: AtomicI64 = AtomicI64::new(i64::MIN);
static CALLS: AtomicUsize = AtomicUsize::new(0);
const CONTRACT: u64 = 0x1_0000_0001;
const BUSY: u64 = 0x1_0000_0003;
const GUARD: u64 = 0xd716_9b3f_a5c2_804e;
const UNWRITTEN: u64 = u64::MAX;
const OPEN: [u64; 8] = [1, 0, 0, 257, (-100_i64) as u64, 655_362, 384, 0];

unsafe extern "C" {
    fn trnm_node_existing_owner_lock_hia_v1(
        request: *const u8,
        length: usize,
        descriptor: *mut u64,
    ) -> u64;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn flock(fd: i32, operation: i32) -> i32;
}

fn lock_action(fd: u64) -> [u64; 8] {
    [2, 0, fd, 73, fd, 6, 0, 0]
}

fn complete(status: u64, fd: u64) -> [u64; 8] {
    [0, status, fd, 0, 0, 0, 0, 0]
}

unsafe fn publish(output: *mut u8, values: [u64; 8]) {
    for (index, value) in values.iter().enumerate() {
        let word = value.to_le_bytes();
        unsafe { std::ptr::copy_nonoverlapping(word.as_ptr(), output.add(index * 8), 8) };
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn trnm_node_existing_owner_lock_step_hia_v1(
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
    assert_eq!(&bytes[..4], &827_082_062_u32.to_le_bytes());
    let phase = u32::from_le_bytes(bytes[4..8].try_into().unwrap());
    let mode = MODE.load(Ordering::SeqCst);
    let external = EXTERNAL.load(Ordering::SeqCst) as u64;
    if phase == 0 {
        assert!(length >= 25);
        assert_eq!(&bytes[8..24], &[0; 16]);
        let action = match mode {
            40 => complete(0, external),
            41 => lock_action(external),
            43 => complete(BUSY, 0),
            _ => OPEN,
        };
        unsafe { publish(output, action) };
        return 0;
    }
    assert_eq!(length, 24);
    let raw = i64::from_le_bytes(bytes[8..16].try_into().unwrap());
    let held = u64::from_le_bytes(bytes[16..24].try_into().unwrap());
    if phase == 1 {
        assert_eq!(held, 0);
        if raw < 0 {
            assert!((42..=45).contains(&mode));
            assert_eq!(raw, -2);
            let action = match mode {
                42 => OPEN,
                44 => complete(1, 0),
                45 => complete(0, external),
                _ => complete(BUSY, 0),
            };
            unsafe { publish(output, action) };
            return 0;
        }
        assert!(raw <= i32::MAX as i64);
        OBSERVED_FD.store(raw as i32, Ordering::SeqCst);
        match mode {
            0 => return u32::MAX,
            1 => return u32::MAX - 1,
            _ => {}
        }
        let mut action = match mode {
            2 => complete(0, external),
            3 => complete(BUSY, 0),
            4 => OPEN,
            5 => lock_action(external),
            _ => lock_action(raw as u64),
        };
        match mode {
            6 => action[5] = 7,
            7 => action[7] = 1,
            8 => action[3] = 74,
            _ => {}
        }
        unsafe { publish(output, action) };
        return 0;
    }
    assert_eq!(phase, 2);
    let owned = OBSERVED_FD.load(Ordering::SeqCst);
    assert!(owned >= 0);
    assert_eq!(held, owned as u64);
    LOCK_RESULT.store(raw, Ordering::SeqCst);
    if mode == 20 {
        return u32::MAX;
    }
    let mut action = match mode {
        21 => complete(0, external),
        22 | 27 => lock_action(held),
        23 => complete(BUSY, 0),
        24 => complete(11, 0),
        _ => complete(0, held),
    };
    if mode == 25 {
        action[7] = 1;
    }
    unsafe { publish(output, action) };
    0
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_EXISTING_OWNER_LOCK_TEST_ROOT").expect("explicit external test root"),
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
    let mut result = vec![0_u8; 25 + bytes.len()];
    result[..4].copy_from_slice(&827_082_062_u32.to_le_bytes());
    result[24..24 + bytes.len()].copy_from_slice(bytes);
    result
}

fn invoke(input: &[u8]) -> u64 {
    let before = input.to_vec();
    let mut output = [GUARD, UNWRITTEN, GUARD];
    let status = unsafe {
        trnm_node_existing_owner_lock_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr().add(1),
        )
    };
    assert_eq!(input, before);
    assert_eq!(output, [GUARD, UNWRITTEN, GUARD]);
    status
}

fn reset(mode: usize) {
    MODE.store(mode, Ordering::SeqCst);
    CALLS.store(0, Ordering::SeqCst);
    OBSERVED_FD.store(-1, Ordering::SeqCst);
    LOCK_RESULT.store(i64::MIN, Ordering::SeqCst);
}

fn closed_owned_and_live_external(external: &File) {
    let owned = OBSERVED_FD.load(Ordering::SeqCst);
    assert!(owned >= 0);
    assert_ne!(owned, external.as_raw_fd());
    assert_eq!(unsafe { fcntl(owned, 1) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
}

fn independent_lock_succeeds(path: &Path) {
    let probe = OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .unwrap();
    assert_eq!(unsafe { flock(probe.as_raw_fd(), 6) }, 0);
}

#[test]
fn post_open_faults_close_only_the_actually_acquired_descriptor() {
    let root = scratch("transport-after-open");
    let path = root.join("owner.lock");
    fs::write(&path, b"retained owner data").unwrap();
    let external = File::open(&path).unwrap();
    EXTERNAL.store(external.as_raw_fd(), Ordering::SeqCst);
    let input = request(&path);
    for mode in 0..=8 {
        reset(mode);
        assert_eq!(invoke(&input), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 2);
        assert_eq!(LOCK_RESULT.load(Ordering::SeqCst), i64::MIN);
        closed_owned_and_live_external(&external);
        independent_lock_succeeds(&path);
    }
    assert_eq!(fs::read(&path).unwrap(), b"retained owner data");
}

#[test]
fn post_flock_faults_release_the_owned_lock_and_refuse_a_second_flock() {
    let root = scratch("transport-after-flock");
    let path = root.join("owner.lock");
    fs::write(&path, b"locked file remains").unwrap();
    let external = File::open(&path).unwrap();
    EXTERNAL.store(external.as_raw_fd(), Ordering::SeqCst);
    let input = request(&path);
    for mode in 20..=25 {
        reset(mode);
        assert_eq!(invoke(&input), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 3);
        assert_eq!(LOCK_RESULT.load(Ordering::SeqCst), 0);
        closed_owned_and_live_external(&external);
        independent_lock_succeeds(&path);
    }
    assert_eq!(unsafe { flock(external.as_raw_fd(), 6) }, 0);
    for mode in [26, 27] {
        reset(mode);
        assert_eq!(invoke(&input), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 3);
        assert!((-4095..=-1).contains(&LOCK_RESULT.load(Ordering::SeqCst)));
        closed_owned_and_live_external(&external);
        let probe = File::open(&path).unwrap();
        assert_eq!(unsafe { flock(probe.as_raw_fd(), 6) }, -1);
    }
    drop(external);
    independent_lock_succeeds(&path);
    assert_eq!(fs::read(&path).unwrap(), b"locked file remains");
}

#[test]
fn fabricated_pre_open_ownership_and_non_eintr_retry_have_no_external_effect() {
    let root = scratch("transport-before-open");
    let path = root.join("external");
    fs::write(&path, b"external owner stays live").unwrap();
    let external = File::open(&path).unwrap();
    EXTERNAL.store(external.as_raw_fd(), Ordering::SeqCst);
    for mode in [40, 41, 43] {
        reset(mode);
        assert_eq!(invoke(&request(&path)), CONTRACT);
        assert_eq!(CALLS.load(Ordering::SeqCst), 1);
        assert_eq!(OBSERVED_FD.load(Ordering::SeqCst), -1);
        assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
        independent_lock_succeeds(&path);
    }
    let absent_parent = root.join("absent-parent").join("owner.lock");
    let absent_file = root.join("absent-owner.lock");
    for absent in [&absent_parent, &absent_file] {
        for mode in [42, 44, 45] {
            reset(mode);
            assert_eq!(invoke(&request(&absent)), CONTRACT);
            assert_eq!(CALLS.load(Ordering::SeqCst), 2);
            assert_eq!(OBSERVED_FD.load(Ordering::SeqCst), -1);
            assert!(!root.join("absent-parent").exists());
            assert!(!absent_file.exists());
            assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
        }
    }
    let mut invalid_phase = request(&path);
    invalid_phase[4..8].copy_from_slice(&1_u32.to_le_bytes());
    reset(40);
    assert_eq!(invoke(&invalid_phase), CONTRACT);
    assert_eq!(invoke(&invalid_phase[..24]), CONTRACT);
    let mut guarded = [GUARD, UNWRITTEN, GUARD];
    assert_eq!(
        unsafe {
            trnm_node_existing_owner_lock_hia_v1(std::ptr::null(), 25, guarded.as_mut_ptr().add(1))
        },
        CONTRACT
    );
    assert_eq!(
        unsafe {
            trnm_node_existing_owner_lock_hia_v1(
                invalid_phase.as_ptr(),
                invalid_phase.len(),
                std::ptr::null_mut(),
            )
        },
        CONTRACT
    );
    assert_eq!(guarded, [GUARD, UNWRITTEN, GUARD]);
    assert_eq!(CALLS.load(Ordering::SeqCst), 0);
    assert!(unsafe { fcntl(external.as_raw_fd(), 1) } >= 0);
}
