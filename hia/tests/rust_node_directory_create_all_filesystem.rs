//! Real filesystem comparison. All writable paths are below the explicit
//! fresh fixture root supplied by the bounded runner. std is only the oracle.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs"]
mod selected;
use std::{
    collections::BTreeMap,
    env,
    ffi::OsStr,
    fs, io,
    os::unix::{
        ffi::OsStrExt,
        fs::{symlink, PermissionsExt},
    },
    path::{Path, PathBuf},
    sync::{Arc, Barrier, Mutex},
    thread,
};
unsafe extern "C" {
    fn umask(mode: u32) -> u32;
}
static SERIAL: Mutex<()> = Mutex::new(());
struct Mask(u32);
impl Mask {
    fn set(value: u32) -> Self {
        Self(unsafe { umask(value) })
    }
}
impl Drop for Mask {
    fn drop(&mut self) {
        unsafe {
            umask(self.0);
        }
    }
}
struct Cwd(PathBuf);
impl Cwd {
    fn enter(path: &Path) -> Self {
        let old = env::current_dir().unwrap();
        env::set_current_dir(path).unwrap();
        Self(old)
    }
}
impl Drop for Cwd {
    fn drop(&mut self) {
        env::set_current_dir(&self.0).unwrap();
    }
}
fn fixture(name: &str) -> PathBuf {
    let base = PathBuf::from(
        env::var_os("TRNM_DIRECTORY_CREATE_ALL_FIXTURE_ROOT").expect("explicit fixture root"),
    );
    assert!(base.is_absolute());
    assert_eq!(base.canonicalize().unwrap(), base);
    assert!(fs::symlink_metadata(&base).unwrap().is_dir());
    let path = base.join(name);
    assert!(!path.exists());
    fs::create_dir(&path).unwrap();
    path
}
fn raw_path(raw: &[u8]) -> &Path {
    Path::new(OsStr::from_bytes(raw))
}
fn outcome(r: io::Result<()>) -> (bool, Option<i32>, Option<io::ErrorKind>) {
    match r {
        Ok(()) => (true, None, None),
        Err(e) => (false, e.raw_os_error(), Some(e.kind())),
    }
}
type Inventory = BTreeMap<Vec<u8>, (u32, Vec<u8>)>;
fn inventory(root: &Path) -> Inventory {
    fn visit(root: &Path, dir: &Path, out: &mut Inventory) {
        let mut entries: Vec<_> = fs::read_dir(dir).unwrap().map(Result::unwrap).collect();
        entries.sort_by_key(|e| e.file_name());
        for entry in entries {
            let p = entry.path();
            let md = fs::symlink_metadata(&p).unwrap();
            let rel = p
                .strip_prefix(root)
                .unwrap()
                .as_os_str()
                .as_bytes()
                .to_vec();
            let data = if md.file_type().is_symlink() {
                fs::read_link(&p).unwrap().as_os_str().as_bytes().to_vec()
            } else if md.is_file() {
                fs::read(&p).unwrap()
            } else {
                Vec::new()
            };
            out.insert(rel, (md.permissions().mode(), data));
            if md.is_dir() {
                visit(root, &p, out);
            }
        }
    }
    let mut out = BTreeMap::new();
    visit(root, root, &mut out);
    out
}
fn setup(root: &Path, kind: u8) {
    match kind {
        0 => {}
        1 => {
            fs::create_dir(root.join("real")).unwrap();
            symlink("real", root.join("link")).unwrap();
        }
        2 => {
            symlink("absent", root.join("link")).unwrap();
        }
        3 => {
            symlink("link", root.join("link")).unwrap();
        }
        4 => {
            fs::write(root.join("file"), b"unchanged").unwrap();
        }
        5 => {
            fs::write(root.join("existing_file"), b"unchanged").unwrap();
        }
        6 => {
            fs::create_dir(root.join("existing")).unwrap();
            fs::set_permissions(root.join("existing"), fs::Permissions::from_mode(0o711)).unwrap();
        }
        _ => unreachable!(),
    }
}
fn compare_at(base: &Path, index: usize, path: &[u8], kind: u8) -> (PathBuf, PathBuf) {
    let original = base.join(format!("{index}-std"));
    let native = base.join(format!("{index}-native"));
    fs::create_dir(&original).unwrap();
    fs::create_dir(&native).unwrap();
    setup(&original, kind);
    setup(&native, kind);
    let expected = {
        let _cwd = Cwd::enter(&original);
        outcome(fs::create_dir_all(raw_path(path)))
    };
    let actual = {
        let _cwd = Cwd::enter(&native);
        outcome(selected::create_dir_all(raw_path(path)))
    };
    assert_eq!(actual, expected, "raw path {path:?}");
    assert_eq!(
        inventory(&native),
        inventory(&original),
        "raw path {path:?}"
    );
    (original, native)
}
#[test]
fn mkdir_filesystem_raw_paths_links_and_errors_match_std() {
    let _serial = SERIAL.lock().unwrap();
    let base = fixture("raw-paths");
    let mut cases = vec![
        (b"".to_vec(), 0),
        (b".".to_vec(), 0),
        (b"./".to_vec(), 0),
        (b"a/b/c".to_vec(), 0),
        (b"a//b///c/".to_vec(), 0),
        (b"./a/b".to_vec(), 0),
        (b"a/../b".to_vec(), 0),
        (b"a/./b".to_vec(), 0),
        (b"a/.".to_vec(), 0),
        (b"a//b/../c".to_vec(), 0),
        (b"\\raw\\name/child".to_vec(), 0),
        (vec![0xff, b'/', 0xfe], 0),
        (b"link".to_vec(), 1),
        (b"link/child/grandchild".to_vec(), 1),
        (b"link/../new".to_vec(), 1),
        (b"link/child".to_vec(), 2),
        (b"link".to_vec(), 3),
        (b"file".to_vec(), 4),
        (b"file/child".to_vec(), 4),
        (b"file/".to_vec(), 4),
        (b"a\0/b".to_vec(), 0),
        (vec![0], 0),
    ];
    for n in [383, 384, 4096] {
        cases.push((vec![b'x'; n], 0));
    }
    for (n, (path, kind)) in cases.iter().enumerate() {
        compare_at(&base, n, path, *kind);
    }
    let _cwd = Cwd::enter(&base);
    let nul = selected::create_dir_all(raw_path(b"a\0b")).unwrap_err();
    assert_eq!(nul.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(
        nul.to_string(),
        "file name contained an unexpected NUL byte"
    );
}
#[test]
fn mkdir_filesystem_umask_existing_modes_and_partial_progress_match_std() {
    let _serial = SERIAL.lock().unwrap();
    let base = fixture("modes-and-progress");
    let _mask = Mask::set(0o027);
    let (_, native) = compare_at(&base, 0, b"parent/child/grandchild", 0);
    for p in ["parent", "parent/child", "parent/child/grandchild"] {
        assert_eq!(
            fs::metadata(native.join(p)).unwrap().permissions().mode() & 0o777,
            0o750
        );
    }
    let (_, native) = compare_at(&base, 1, b"existing/child", 6);
    assert_eq!(
        fs::metadata(native.join("existing"))
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o711
    );
    let (_, native) = compare_at(&base, 2, b"created/../existing_file/leaf", 5);
    assert!(native.join("created").is_dir());
    assert_eq!(
        fs::read(native.join("existing_file")).unwrap(),
        b"unchanged"
    );
    assert!(!native.join("existing_file/leaf").exists());
    // Long raw components fail without inventing a shorter accepted pathname.
    compare_at(&base, 3, &vec![b'q'; 4097], 0);
}
#[test]
fn mkdir_filesystem_concurrent_creators_tolerate_existing_directories() {
    let _serial = SERIAL.lock().unwrap();
    let base = fixture("racing-creators");
    let mut outputs = Vec::new();
    for native in [false, true] {
        let root = base.join(if native { "native" } else { "std" });
        fs::create_dir(&root).unwrap();
        let gate = Arc::new(Barrier::new(4));
        let mut threads = Vec::new();
        for index in 0..4 {
            let root = root.clone();
            let gate = Arc::clone(&gate);
            threads.push(thread::spawn(move || {
                gate.wait();
                for path in [
                    root.join("shared/a/common/leaf"),
                    root.join(format!("shared/a/{index}/leaf")),
                ] {
                    if native {
                        selected::create_dir_all(&path)
                    } else {
                        fs::create_dir_all(&path)
                    }
                    .unwrap();
                }
            }));
        }
        for t in threads {
            t.join().unwrap();
        }
        outputs.push(inventory(&root));
    }
    assert_eq!(outputs[0], outputs[1]);
}
