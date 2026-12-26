#![deny(unsafe_op_in_unsafe_fn)]
// Standalone functional boundary tests. This file never starts a Node process.
extern crate self as trnm_sqlite_io_boundary;
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs"]
mod native_path_metadata_statx;
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs"]
pub mod node_init_path_validation;

// Preserve the original owned-error injection seam while successful selected
// observations use the complete actual pathname-metadata bridge and native entry.
pub mod node_path_metadata_statx {
    pub use super::native_path_metadata_statx::PathMetadata;

    pub fn observe(path: &std::path::Path) -> std::io::Result<PathMetadata> {
        super::observed_fs::pathname_metadata(path)
    }
}

use node_init_path_validation::{classify, PathObservation, PathVerdict};
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

const HEADER: usize = 16;
const OUTPUT: usize = 8;
const GUARD: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;
const LINKS: [u64; 6] = [0, 1, 2, 1_u64 << 32, 1_u64 << 63, u64::MAX];

unsafe extern "C" {
    #[link_name = "trnm_node_init_path_validate_hia_v1"]
    fn native(i: *const u8, n: usize, o: *mut u8, on: usize, s: *mut u8, sn: usize) -> u64;
    #[link_name = "__real_trnm_node_init_path_validate_hia_v1"]
    fn real_native(i: *const u8, n: usize, o: *mut u8, on: usize, s: *mut u8, sn: usize) -> u64;
    fn mkfifo(path: *const std::ffi::c_char, mode: u32) -> i32;
}
std::thread_local! {
    static NATIVE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}
// The observer forwards every argument and result unchanged to the real HIA
// object. It does not select a verdict and never panics across the FFI boundary.
#[no_mangle]
unsafe extern "C" fn __wrap_trnm_node_init_path_validate_hia_v1(
    i: *const u8,
    n: usize,
    o: *mut u8,
    on: usize,
    s: *mut u8,
    sn: usize,
) -> u64 {
    let _ = NATIVE_CALLS.try_with(|calls| calls.set(calls.get().saturating_add(1)));
    unsafe { real_native(i, n, o, on, s, sn) }
}
fn native_calls() -> usize {
    NATIVE_CALLS.with(|calls| calls.get())
}
fn metadata_frame(regular: u8, symlink: u8, links: u64) -> Vec<u8> {
    let mut frame = vec![0; HEADER];
    frame[..4].copy_from_slice(b"NPV1");
    frame[5] = regular;
    frame[6] = symlink;
    frame[8..16].copy_from_slice(&links.to_le_bytes());
    frame
}
fn error_frame(not_found: u8) -> Vec<u8> {
    let mut frame = metadata_frame(0, 0, 0);
    frame[4] = 1;
    frame[7] = not_found;
    frame
}
fn observe(frame: &[u8], capacity: usize, scratch_len: usize) -> (u64, Vec<u8>) {
    let mut input = vec![SENTINEL; GUARD * 2 + frame.len()];
    input[GUARD..GUARD + frame.len()].copy_from_slice(frame);
    let original = input.clone();
    let mut output = vec![SENTINEL; GUARD * 2 + capacity];
    let mut scratch = vec![SCRATCH; GUARD * 2 + scratch_len];
    let status = unsafe {
        native(
            input.as_ptr().add(GUARD),
            frame.len(),
            output.as_mut_ptr().add(GUARD),
            capacity,
            scratch.as_mut_ptr().add(GUARD),
            scratch_len,
        )
    };
    assert_eq!(input, original, "complete input and guards");
    assert!(
        scratch.iter().all(|&byte| byte == SCRATCH),
        "complete scratch and guards"
    );
    assert!(output[..GUARD].iter().all(|&byte| byte == SENTINEL));
    if status == 0 {
        assert!(capacity >= OUTPUT);
        assert!(output[GUARD + OUTPUT..]
            .iter()
            .all(|&byte| byte == SENTINEL));
    } else {
        assert!(
            output.iter().all(|&byte| byte == SENTINEL),
            "atomic refusal"
        );
    }
    (status, output[GUARD..GUARD + capacity].to_vec())
}
fn action(frame: &[u8], wanted: u64) {
    let (status, output) = observe(frame, OUTPUT + 32, 17);
    assert_eq!(status, 0);
    assert_eq!(
        u64::from_le_bytes(output[..OUTPUT].try_into().unwrap()),
        wanted
    );
}
#[test]
fn native_metadata_matches_original_predicate_at_full_width_link_values() {
    for regular in [false, true] {
        for symlink in [false, true] {
            for links in LINKS {
                let original = regular && !symlink && links == 1;
                action(
                    &metadata_frame(u8::from(regular), u8::from(symlink), links),
                    if original { 0 } else { 1 },
                );
            }
        }
    }
}
#[test]
fn native_not_found_and_other_errors_have_distinct_verdicts() {
    action(&error_frame(1), 0);
    action(&error_frame(0), 2);
}
#[test]
fn native_malformed_frame_precedes_output_capacity_without_writes() {
    let good = metadata_frame(1, 0, 1);
    let mut malformed = (0..HEADER)
        .map(|len| good[..len].to_vec())
        .collect::<Vec<_>>();
    let mut trailing = good.clone();
    trailing.push(0);
    malformed.push(trailing);
    for at in 0..4 {
        let mut frame = good.clone();
        frame[at] ^= 1;
        malformed.push(frame);
    }
    for value in [2, u8::MAX] {
        let mut frame = good.clone();
        frame[4] = value;
        malformed.push(frame);
        for at in [5, 6, 7] {
            let mut frame = good.clone();
            frame[at] = value;
            malformed.push(frame);
        }
    }
    let mut inconsistent_metadata = good;
    inconsistent_metadata[7] = 1;
    malformed.push(inconsistent_metadata);
    for at in [5, 6] {
        let mut frame = error_frame(0);
        frame[at] = 1;
        malformed.push(frame);
    }
    for links in [1_u64, u64::MAX] {
        let mut frame = error_frame(1);
        frame[8..16].copy_from_slice(&links.to_le_bytes());
        malformed.push(frame);
    }
    assert_eq!(malformed.len(), 34);
    for frame in malformed {
        for capacity in [0, OUTPUT - 1, OUTPUT, OUTPUT + 32] {
            for scratch in [0, 17] {
                assert_eq!(observe(&frame, capacity, scratch).0, 0xffff_ffff);
            }
        }
    }
}
#[test]
fn native_every_short_output_is_atomic_for_all_verdict_classes() {
    for frame in [
        metadata_frame(1, 0, 1),
        metadata_frame(0, 0, 1),
        error_frame(1),
        error_frame(0),
    ] {
        for capacity in 0..OUTPUT {
            for scratch in [0, 17] {
                assert_eq!(observe(&frame, capacity, scratch).0, 0xffff_fffe);
            }
        }
        assert_eq!(observe(&frame, OUTPUT, 0).0, 0);
        assert_eq!(observe(&frame, OUTPUT + 32, 17).0, 0);
    }
}
#[test]
fn typed_boundary_matches_the_same_factual_domain_samples() {
    for regular in [false, true] {
        for symlink in [false, true] {
            for links in LINKS {
                let before = native_calls();
                assert_eq!(
                    classify(PathObservation::Metadata {
                        regular,
                        symlink,
                        links
                    })
                    .unwrap(),
                    if regular && !symlink && links == 1 {
                        PathVerdict::Accepted
                    } else {
                        PathVerdict::Namespace
                    }
                );
                assert_eq!(native_calls() - before, 1);
            }
        }
    }
    for not_found in [false, true] {
        let before = native_calls();
        assert_eq!(
            classify(PathObservation::IoError { not_found }).unwrap(),
            if not_found {
                PathVerdict::Accepted
            } else {
                PathVerdict::PropagateIo
            }
        );
        assert_eq!(native_calls() - before, 1);
    }
}

// The included plain and initialization_plain functions are exact source
// regions, checked against the complete prepared store before compilation.
// This standalone fixture uses an owning boxed error container. It tests the
// original io::Error payload's ownership, not the full Node ErrorCode taxonomy.
// The actual Node From<io::Error> implementation remains unchanged and belongs
// to the later original limited Node qualification.
type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
fn ensure(condition: bool, message: &str) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(message.into())
    }
}
mod observed_fs {
    use std::{
        cell::{Cell, RefCell},
        fs::Metadata,
        io,
        path::Path,
    };
    std::thread_local! {
        static NEXT: RefCell<Option<io::Error>> = const { RefCell::new(None) };
        static CALLS: Cell<usize> = const { Cell::new(0) };
        static PATH_BRIDGE_CALLS: Cell<usize> = const { Cell::new(0) };
    }
    pub fn inject(error: io::Error) {
        NEXT.with(|next| assert!(next.borrow_mut().replace(error).is_none()));
    }
    pub fn count() -> usize {
        CALLS.with(|calls| calls.get())
    }
    pub fn path_bridge_count() -> usize {
        PATH_BRIDGE_CALLS.with(|calls| calls.get())
    }
    pub fn pathname_metadata(
        path: &Path,
    ) -> io::Result<super::native_path_metadata_statx::PathMetadata> {
        CALLS.with(|calls| calls.set(calls.get() + 1));
        match NEXT.with(|next| next.borrow_mut().take()) {
            Some(error) => Err(error),
            None => {
                PATH_BRIDGE_CALLS.with(|calls| calls.set(calls.get() + 1));
                super::native_path_metadata_statx::observe(path)
            }
        }
    }
    pub fn symlink_metadata(path: &Path) -> io::Result<Metadata> {
        CALLS.with(|calls| calls.set(calls.get() + 1));
        match NEXT.with(|next| next.borrow_mut().take()) {
            Some(error) => Err(error),
            None => std::fs::symlink_metadata(path),
        }
    }
}
mod node_source {
    use super::{ensure, observed_fs as fs, Result};
    use std::{os::unix::fs::MetadataExt, path::Path};
    include!("node_init_path_plain_source.rs");
    pub fn original(path: &Path) -> Result<()> {
        plain(path)
    }
    pub fn selected(path: &Path) -> Result<()> {
        initialization_plain(path, true)
    }
    pub fn other_route(path: &Path) -> Result<()> {
        initialization_plain(path, false)
    }
}
#[derive(Debug)]
struct Payload {
    token: Arc<()>,
    dropped: Arc<AtomicUsize>,
}
impl std::fmt::Display for Payload {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        out.write_str("NAMESPACE: retained custom I/O payload")
    }
}
impl std::error::Error for Payload {}
impl Drop for Payload {
    fn drop(&mut self) {
        self.dropped.fetch_add(1, Ordering::SeqCst);
    }
}
#[test]
fn exact_node_helper_retains_error_payload_and_one_filesystem_observation() {
    let routes: [(fn(&Path) -> Result<()>, usize); 3] = [
        (node_source::original, 0),
        (node_source::selected, 1),
        (node_source::other_route, 0),
    ];
    for kind in [
        io::ErrorKind::PermissionDenied,
        io::ErrorKind::Interrupted,
        io::ErrorKind::Other,
        io::ErrorKind::NotFound,
    ] {
        for (route, expected_native) in routes {
            let token = Arc::new(());
            let dropped = Arc::new(AtomicUsize::new(0));
            let error = io::Error::new(
                kind,
                Payload {
                    token: Arc::clone(&token),
                    dropped: Arc::clone(&dropped),
                },
            );
            let original_payload =
                error.get_ref().unwrap().downcast_ref::<Payload>().unwrap() as *const Payload;
            observed_fs::inject(error);
            let before_fs = observed_fs::count();
            let before_path_bridge = observed_fs::path_bridge_count();
            let before_native = native_calls();
            let answer = route(Path::new("injected-observation-only"));
            assert_eq!(observed_fs::count() - before_fs, 1);
            assert_eq!(observed_fs::path_bridge_count() - before_path_bridge, 0);
            assert_eq!(native_calls() - before_native, expected_native);
            if kind == io::ErrorKind::NotFound {
                answer.unwrap();
                assert_eq!(dropped.load(Ordering::SeqCst), 1);
            } else {
                assert_eq!(dropped.load(Ordering::SeqCst), 0);
                let retained = answer.unwrap_err();
                let original_error = retained.downcast_ref::<io::Error>().unwrap();
                assert_eq!(original_error.kind(), kind);
                assert_eq!(original_error.raw_os_error(), None);
                let payload = original_error
                    .get_ref()
                    .unwrap()
                    .downcast_ref::<Payload>()
                    .unwrap();
                assert_eq!(
                    payload as *const Payload, original_payload,
                    "payload was replaced"
                );
                assert!(Arc::ptr_eq(&payload.token, &token));
                assert_eq!(dropped.load(Ordering::SeqCst), 0);
                drop(retained);
                assert_eq!(dropped.load(Ordering::SeqCst), 1);
            }
        }
    }
}
fn fixture() -> PathBuf {
    let root = PathBuf::from(
        std::env::var_os("TRNM_NODE_PATH_TEST_ROOT").expect("explicit external fixture root"),
    );
    assert!(root.is_absolute() && root.is_dir());
    let path = root.join("metadata-fixtures");
    fs::create_dir(&path).unwrap();
    path
}
fn summarized(answer: Result<()>) -> (bool, Option<io::ErrorKind>, Option<i32>, String) {
    match answer {
        Ok(()) => (true, None, None, String::new()),
        Err(error) => match error.downcast_ref::<io::Error>() {
            Some(io) => (false, Some(io.kind()), io.raw_os_error(), error.to_string()),
            None => (false, None, None, error.to_string()),
        },
    }
}
#[test]
fn exact_node_helper_matches_original_for_real_path_metadata() {
    use std::os::unix::{ffi::OsStrExt, fs::symlink};
    let root = fixture();
    let regular = root.join("regular");
    fs::write(&regular, b"retained regular source").unwrap();
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    let link = root.join("symlink");
    symlink(&regular, &link).unwrap();
    let hard = root.join("hardlink-original");
    fs::write(&hard, b"two links").unwrap();
    fs::hard_link(&hard, root.join("hardlink-second")).unwrap();
    let fifo = root.join("fifo");
    let fifo_c = std::ffi::CString::new(fifo.as_os_str().as_bytes()).unwrap();
    assert_eq!(unsafe { mkfifo(fifo_c.as_ptr(), 0o600) }, 0);
    let missing = root.join("missing");
    let not_directory = regular.join("child");
    for path in [
        &regular,
        &directory,
        &link,
        &hard,
        &fifo,
        &missing,
        &not_directory,
    ] {
        let fs_before = observed_fs::count();
        let native_before = native_calls();
        let path_bridge_before = observed_fs::path_bridge_count();
        let original = summarized(node_source::original(path));
        assert_eq!(observed_fs::count() - fs_before, 1);
        assert_eq!(native_calls() - native_before, 0);
        assert_eq!(observed_fs::path_bridge_count() - path_bridge_before, 0);
        let fs_before = observed_fs::count();
        let native_before = native_calls();
        let path_bridge_before = observed_fs::path_bridge_count();
        let selected = summarized(node_source::selected(path));
        assert_eq!(observed_fs::count() - fs_before, 1);
        assert_eq!(native_calls() - native_before, 1);
        assert_eq!(observed_fs::path_bridge_count() - path_bridge_before, 1);
        assert_eq!(selected, original, "{}", path.display());
    }
    assert_eq!(fs::read(&regular).unwrap(), b"retained regular source");
    assert_eq!(fs::read(&hard).unwrap(), b"two links");
}
