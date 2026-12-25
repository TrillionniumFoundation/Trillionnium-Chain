//! Names29 routing of exact extracted Node source; explicit ABI/guard doubles.
//! Consumer checks only. Run serially with --test-threads=1.
use std::{
    ffi::OsString,
    fs, io,
    os::unix::ffi::OsStringExt,
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};
#[derive(Debug)]
enum Error {
    Io(io::Error),
    Policy(&'static str),
}
type Result<T> = std::result::Result<T, Error>;
impl From<io::Error> for Error {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}
fn ensure(value: bool, label: &'static str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(Error::Policy(label))
    }
}
#[derive(Clone, Copy)]
enum StateBackend {
    Legacy,
    AuthenticatedV1,
    Other,
}
#[cfg(feature = "hia-node-init-io-native")]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs"]
mod names;
#[cfg(feature = "hia-node-init-io-native")]
mod trnm_sqlite_io_boundary {
    pub mod node_directory_names {
        pub use crate::names::open;
    }
    pub mod node_init_guard_validation {
        pub enum GuardObservation<'a> {
            Entry {
                name: &'a [u8],
                owner_marker_required: bool,
            },
        }
    }
}
#[cfg(feature = "hia-node-init-io-native")]
#[derive(Default)]
struct Mock {
    names: Vec<Vec<u8>>,
    next: usize,
    opens: usize,
    reads: usize,
    closes: usize,
    open_error: Option<u64>,
    read_error_at: Option<usize>,
    guard_error_at: Option<usize>,
    path: Vec<u8>,
    observations: Vec<(Vec<u8>, bool)>,
}
#[cfg(feature = "hia-node-init-io-native")]
static MOCK: std::sync::Mutex<Mock> = std::sync::Mutex::new(Mock {
    names: Vec::new(),
    next: 0,
    opens: 0,
    reads: 0,
    closes: 0,
    open_error: None,
    read_error_at: None,
    guard_error_at: None,
    path: Vec::new(),
    observations: Vec::new(),
});
#[cfg(feature = "hia-node-init-io-native")]
fn initialization_guard_result(
    observation: trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation<'_>,
) -> Result<()> {
    use trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation;
    let GuardObservation::Entry {
        name,
        owner_marker_required,
    } = observation;
    let mut state = MOCK.lock().unwrap();
    state
        .observations
        .push((name.to_vec(), owner_marker_required));
    if state.guard_error_at == Some(state.observations.len()) {
        Err(Error::Policy("INJECTED_GUARD_REFUSAL"))
    } else {
        Ok(())
    }
}
#[cfg(feature = "hia-node-init-io-native")]
fn put(frame: &mut [u8], offset: usize, value: u64) {
    frame[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}
#[cfg(feature = "hia-node-init-io-native")]
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_node_directory_names_hia_v1(
    address: *mut u8,
    length: usize,
    output: *mut u64,
) -> u64 {
    // SAFETY: only the unchanged checked Names wrapper calls this test double,
    // with initialized guarded and disjoint frame/output spans.
    let frame = unsafe { std::slice::from_raw_parts_mut(address, length) };
    let fields = unsafe { std::slice::from_raw_parts_mut(output, 6) };
    let phase = u32::from_le_bytes(frame[4..8].try_into().unwrap());
    let mut state = MOCK.lock().unwrap();
    if phase == 5 {
        assert_eq!(length, 64);
        state.closes += 1;
        return 4;
    }
    if phase == 0 {
        state.opens += 1;
        state.path = frame[64..length - 1].to_vec();
        if let Some(error) = state.open_error {
            return error;
        }
        fields.copy_from_slice(&[7, 32768, 0, 0, 0, 0]);
        return 0;
    }
    assert_eq!(phase, 3);
    assert_eq!(length, 64 + 32768);
    state.reads += 1;
    if state.read_error_at == Some(state.reads) {
        return 5;
    }
    if state.next == state.names.len() {
        return 0x1_0000_0003;
    }
    let name = state.names[state.next].clone();
    state.next += 1;
    let cursor = 20 + name.len();
    assert!(cursor <= 32768 && !name.contains(&0));
    put(frame, 24, cursor as u64);
    put(frame, 32, cursor as u64);
    put(frame, 40, 0);
    frame[64 + 19..64 + 19 + name.len()].copy_from_slice(&name);
    frame[64 + 19 + name.len()] = 0;
    fields.copy_from_slice(&[
        7,
        32768,
        cursor as u64,
        cursor as u64,
        19,
        name.len() as u64,
    ]);
    0
}
include!(env!("TRNM_DIRECTORY_NAMES_CONSUMER_EXTRACT"));
static NEXT: AtomicUsize = AtomicUsize::new(0);
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let root =
            PathBuf::from(std::env::var_os("TRNM_DIRECTORY_NAMES_CONSUMER_FIXTURE").unwrap());
        assert!(root.is_absolute() && root.is_dir());
        let path = root.join(format!(
            "consumer-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn file(&self, name: &str) {
        fs::write(self.0.join(name), []).unwrap();
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn reset() {
    #[cfg(feature = "hia-node-init-io-native")]
    {
        *MOCK.lock().unwrap() = Mock::default();
    }
}
fn no_native_calls() {
    #[cfg(feature = "hia-node-init-io-native")]
    {
        let state = MOCK.lock().unwrap();
        assert_eq!((state.opens, state.reads, state.closes), (0, 0, 0));
        assert!(state.observations.is_empty());
    }
}
fn errno(error: Error) -> Option<i32> {
    match error {
        Error::Io(error) => error.raw_os_error(),
        Error::Policy(_) => None,
    }
}

#[test]
fn original_selection_gate_excludes_other_modes() {
    for backend in [StateBackend::Legacy, StateBackend::AuthenticatedV1] {
        assert!(selected_mode(false, false, backend));
        assert!(!selected_mode(true, false, backend));
        assert!(!selected_mode(false, true, backend));
        assert!(!selected_mode(true, true, backend));
    }
    assert!(!selected_mode(false, false, StateBackend::Other));
}
#[test]
fn nonordinary_directory_uses_original_std_reader() {
    reset();
    let fixture = Fixture::new();
    fixture.file("owner.lock");
    initialization_namespace(&fixture.0, false, false).unwrap();
    no_native_calls();
}
#[test]
fn nonordinary_owner_marker_requirement_is_unchanged() {
    reset();
    let fixture = Fixture::new();
    fixture.file("owner.lock");
    fixture.file("owner-task-policy.required");
    initialization_namespace(&fixture.0, true, false).unwrap();
    assert!(matches!(
        initialization_namespace(&fixture.0, false, false).unwrap_err(),
        Error::Policy("NAMESPACE_NOT_EMPTY")
    ));
    no_native_calls();
}
#[test]
fn nonordinary_io_and_policy_errors_propagate() {
    reset();
    let fixture = Fixture::new();
    assert_eq!(
        errno(initialization_namespace(&fixture.0.join("absent"), false, false).unwrap_err()),
        Some(2)
    );
    fixture.file("unrelated");
    assert!(matches!(
        initialization_namespace(&fixture.0, false, false).unwrap_err(),
        Error::Policy("NAMESPACE_NOT_EMPTY")
    ));
    no_native_calls();
}
#[cfg(not(feature = "hia-node-init-io-native"))]
#[test]
fn feature_off_ordinary_still_uses_std_and_raw_path() {
    reset();
    let fixture = Fixture::new();
    let path = fixture
        .0
        .join(OsString::from_vec(b"directory-\xff".to_vec()));
    fs::create_dir(&path).unwrap();
    fs::write(path.join("owner.lock"), []).unwrap();
    initialization_namespace(&path, false, true).unwrap();
    no_native_calls();
}
#[cfg(not(feature = "hia-node-init-io-native"))]
#[test]
fn feature_off_ordinary_preserves_raw_name_rejection() {
    reset();
    let fixture = Fixture::new();
    fs::write(
        fixture.0.join(OsString::from_vec(b"\xffentry".to_vec())),
        [],
    )
    .unwrap();
    assert!(matches!(
        initialization_namespace(&fixture.0, false, true).unwrap_err(),
        Error::Policy("NAMESPACE_NOT_EMPTY")
    ));
    no_native_calls();
}

#[cfg(feature = "hia-node-init-io-native")]
fn counts() -> (usize, usize, usize) {
    let state = MOCK.lock().unwrap();
    (state.opens, state.reads, state.closes)
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_reader_preserves_path_name_bytes_and_stream_order() {
    reset();
    let fixture = Fixture::new();
    let path = fixture
        .0
        .join(OsString::from_vec(b"no-std-directory-\xff".to_vec()));
    let names = vec![b"owner.lock".to_vec(), b"\xff\x80name".to_vec()];
    MOCK.lock().unwrap().names = names.clone();
    initialization_namespace(&path, true, true).unwrap();
    assert_eq!(counts(), (1, 3, 1));
    let state = MOCK.lock().unwrap();
    assert_eq!(state.path, path.into_os_string().into_vec());
    assert_eq!(
        state.observations,
        names.into_iter().map(|n| (n, true)).collect::<Vec<_>>()
    );
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_owner_marker_flag_reaches_original_guard() {
    let fixture = Fixture::new();
    for required in [false, true] {
        reset();
        MOCK.lock().unwrap().names = vec![b"owner-task-policy.required".to_vec()];
        initialization_namespace(&fixture.0, required, true).unwrap();
        assert_eq!(counts(), (1, 2, 1));
        assert_eq!(
            MOCK.lock().unwrap().observations,
            [(b"owner-task-policy.required".to_vec(), required)]
        );
    }
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_open_error_never_falls_back_to_std() {
    reset();
    let fixture = Fixture::new();
    fixture.file("owner.lock");
    MOCK.lock().unwrap().open_error = Some(13);
    assert_eq!(
        errno(initialization_namespace(&fixture.0, false, true).unwrap_err()),
        Some(13)
    );
    assert_eq!(counts(), (1, 0, 0));
    assert!(MOCK.lock().unwrap().observations.is_empty());
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_first_read_error_closes_once_without_guard() {
    reset();
    let fixture = Fixture::new();
    MOCK.lock().unwrap().read_error_at = Some(1);
    assert_eq!(
        errno(initialization_namespace(&fixture.0, false, true).unwrap_err()),
        Some(5)
    );
    assert_eq!(counts(), (1, 1, 1));
    assert!(MOCK.lock().unwrap().observations.is_empty());
}

#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_later_read_error_preserves_prior_guard_and_stops() {
    reset();
    let fixture = Fixture::new();
    {
        let mut state = MOCK.lock().unwrap();
        state.names = vec![b"owner.lock".to_vec(), b"unused".to_vec()];
        state.read_error_at = Some(2);
    }
    assert_eq!(
        errno(initialization_namespace(&fixture.0, false, true).unwrap_err()),
        Some(5)
    );
    assert_eq!(counts(), (1, 2, 1));
    assert_eq!(
        MOCK.lock().unwrap().observations,
        [(b"owner.lock".to_vec(), false)]
    );
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_guard_error_drops_iterator_before_another_read() {
    reset();
    let fixture = Fixture::new();
    {
        let mut state = MOCK.lock().unwrap();
        state.names = vec![b"first".to_vec(), b"must-not-read".to_vec()];
        state.guard_error_at = Some(1);
    }
    assert!(matches!(
        initialization_namespace(&fixture.0, true, true).unwrap_err(),
        Error::Policy("INJECTED_GUARD_REFUSAL")
    ));
    assert_eq!(counts(), (1, 1, 1));
    assert_eq!(
        MOCK.lock().unwrap().observations,
        [(b"first".to_vec(), true)]
    );
}
#[cfg(feature = "hia-node-init-io-native")]
#[test]
fn selected_empty_stream_closes_once_without_policy_call() {
    reset();
    let fixture = Fixture::new();
    initialization_namespace(&fixture.0, false, true).unwrap();
    assert_eq!(counts(), (1, 1, 1));
    assert!(MOCK.lock().unwrap().observations.is_empty());
}
