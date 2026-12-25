//! Native/std+libc comparisons for existing-only owner.lock acquisition.
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_existing_owner_lock.rs"]
mod boundary;

use boundary::OwnerLockError;
use std::{
    env,
    ffi::OsString,
    fs::{self, File, OpenOptions},
    io::{self, Read, Seek, SeekFrom, Write},
    os::{
        fd::AsRawFd,
        unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::{symlink, MetadataExt, OpenOptionsExt, PermissionsExt},
        },
    },
    path::{Path, PathBuf},
    process::Command,
};

const FLAGS: i32 = 0xa0000;
const F_GETFD: i32 = 1;
const F_GETFL: i32 = 3;
const EXCLUSIVE_NONBLOCKING: i32 = 6;
const EXEC_CHILD: &str = "exec_child_observes_no_inherited_owner_file";

unsafe extern "C" {
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn flock(fd: i32, operation: i32) -> i32;
}

fn scratch(name: &str) -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_EXISTING_OWNER_LOCK_TEST_ROOT").expect("explicit external test root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    let directory = root.join(name);
    fs::create_dir(&directory).unwrap();
    directory
}

fn original(path: &Path) -> Result<File, OwnerLockError> {
    let file = OpenOptions::new()
        .create(false)
        .truncate(false)
        .read(true)
        .write(true)
        .mode(0o600)
        .custom_flags(FLAGS)
        .open(path)
        .map_err(OwnerLockError::Io)?;
    // The pinned fs2 0.4.3 Unix implementation makes this one libc call.
    if unsafe { flock(file.as_raw_fd(), EXCLUSIVE_NONBLOCKING) } < 0 {
        Err(OwnerLockError::Busy)
    } else {
        Ok(file)
    }
}

fn flags(file: &File) -> (i32, i32) {
    let status = unsafe { fcntl(file.as_raw_fd(), F_GETFL) };
    let descriptor = unsafe { fcntl(file.as_raw_fd(), F_GETFD) };
    assert!(status >= 0 && descriptor >= 0);
    (status, descriptor)
}

fn as_io(error: OwnerLockError) -> io::Error {
    match error {
        OwnerLockError::Io(value) => value,
        OwnerLockError::Busy => panic!("expected an open error, got WRITER_BUSY"),
    }
}

fn same_open_error(path: &Path) {
    let expected = as_io(original(path).unwrap_err());
    let actual = as_io(boundary::acquire_existing(path).unwrap_err());
    assert_eq!(actual.kind(), expected.kind());
    assert_eq!(actual.raw_os_error(), expected.raw_os_error());
    assert_eq!(actual.to_string(), expected.to_string());
}

fn live_fd_count() -> usize {
    fs::read_dir("/proc/self/fd").unwrap().count()
}

fn child_audit_root() -> PathBuf {
    let root = PathBuf::from(
        env::var_os("TRNM_EXISTING_OWNER_LOCK_CHILD_AUDIT_ROOT")
            .expect("explicit external child audit root"),
    );
    assert!(root.is_absolute());
    assert_eq!(root.canonicalize().unwrap(), root);
    let source = Path::new(file!()).canonicalize().unwrap();
    assert!(!root.starts_with(source.ancestors().nth(3).unwrap()));
    root
}

fn child_audit_write(name: &str, bytes: &[u8]) {
    let root = child_audit_root();
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(root.join(name))
        .unwrap();
    file.write_all(bytes).unwrap();
}

fn child_arguments() -> [&'static str; 6] {
    [
        "--exact",
        EXEC_CHILD,
        "--ignored",
        "--test-threads=1",
        "--format=pretty",
        "--show-output",
    ]
}

fn child_event(phase: &str) -> String {
    let executable = env::current_exe().unwrap().canonicalize().unwrap();
    let executable = executable
        .to_str()
        .expect("private test executable has a UTF-8 path");
    assert!(!executable.contains('\n') && !executable.contains('\r'));
    let mut event = format!(
        "schema=trnm.node-existing-owner-lock.child-event.v1\nphase={phase}\npid={}\nexecutable={executable}\n",
        std::process::id()
    );
    for name in [
        "TRNM_EXISTING_OWNER_LOCK_EXEC_FD",
        "TRNM_EXISTING_OWNER_LOCK_EXEC_DEVICE",
        "TRNM_EXISTING_OWNER_LOCK_EXEC_INODE",
    ] {
        let value = env::var(name).unwrap();
        assert!(!value.is_empty() && value.bytes().all(|byte| byte.is_ascii_digit()));
        event.push_str(&format!("{name}={value}\n"));
    }
    event
}

fn exact_length_path(root: &Path, label: &str, length: usize) -> PathBuf {
    let mut directory = root.join(label);
    fs::create_dir(&directory).unwrap();
    assert!(directory.as_os_str().as_bytes().len() + 2 < length);
    while directory.as_os_str().as_bytes().len() + 1 + 240 < length {
        directory.push("d".repeat(64));
        fs::create_dir(&directory).unwrap();
    }
    let remaining = length - directory.as_os_str().as_bytes().len() - 1;
    assert!((1..=240).contains(&remaining));
    let path = directory.join("p".repeat(remaining));
    assert_eq!(path.as_os_str().as_bytes().len(), length);
    path
}

#[test]
fn existing_only_flags_modes_and_open_failures_match_the_original() {
    let root = scratch("existing-only");
    let native_path = root.join("native-existing");
    let baseline_path = root.join("std-existing");
    for path in [&native_path, &baseline_path] {
        assert!(!path.exists());
        same_open_error(path);
        assert!(!path.exists());
    }
    assert_eq!(fs::read_dir(&root).unwrap().count(), 0);
    for path in [&native_path, &baseline_path] {
        fs::write(path, b"").unwrap();
        fs::set_permissions(path, fs::Permissions::from_mode(0o640)).unwrap();
    }
    let mut native = boundary::acquire_existing(&native_path).unwrap();
    let baseline = original(&baseline_path).unwrap();
    assert_eq!(flags(&native), flags(&baseline));
    assert_eq!(flags(&native).0 & 3, 2);
    assert_eq!(flags(&native).0 & (0x400 | 0x800), 0);
    assert_ne!(flags(&native).1 & 1, 0);
    let mode = native.metadata().unwrap().mode() & 0o777;
    assert_eq!(mode, baseline.metadata().unwrap().mode() & 0o777);
    assert_eq!(mode, 0o640);
    native.write_all(b"owner-data").unwrap();
    native.seek(SeekFrom::Start(0)).unwrap();
    let mut content = Vec::new();
    native.read_to_end(&mut content).unwrap();
    assert_eq!(content, b"owner-data");
    let native_fd = native.as_raw_fd();
    let external_fd = baseline.as_raw_fd();
    drop(native);
    assert_eq!(unsafe { fcntl(native_fd, F_GETFD) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    assert!(unsafe { fcntl(external_fd, F_GETFD) } >= 0);
    fs::set_permissions(&native_path, fs::Permissions::from_mode(0o640)).unwrap();
    let reopened = boundary::acquire_existing(&native_path).unwrap();
    assert_eq!(reopened.metadata().unwrap().mode() & 0o777, 0o640);
    assert_eq!(fs::read(&native_path).unwrap(), b"owner-data");
    drop(reopened);
    let baseline_reopened = original(&native_path).unwrap();
    assert_eq!(baseline_reopened.metadata().unwrap().mode() & 0o777, 0o640);
    drop(baseline_reopened);
    let directory = root.join("directory");
    fs::create_dir(&directory).unwrap();
    same_open_error(&directory);
    let link = root.join("link");
    symlink(&native_path, &link).unwrap();
    same_open_error(&link);
    let dangling = root.join("dangling");
    symlink(root.join("absent-target"), &dangling).unwrap();
    same_open_error(&dangling);
    assert!(!root.join("absent-target").exists());
    let absent_parent = root.join("absent-parent").join("owner.lock");
    same_open_error(&absent_parent);
    assert!(!root.join("absent-parent").exists());
}

#[test]
fn contention_release_and_cloned_owner_preserve_one_shared_lock() {
    let root = scratch("contention");
    let path = root.join("owner.lock");
    fs::write(&path, b"retained contention owner").unwrap();
    let owner = boundary::acquire_existing(&path).unwrap();
    let external = File::open(&path).unwrap();
    let before = live_fd_count();
    for _ in 0..32 {
        assert!(matches!(
            boundary::acquire_existing(&path),
            Err(OwnerLockError::Busy)
        ));
        assert!(matches!(original(&path), Err(OwnerLockError::Busy)));
    }
    assert_eq!(live_fd_count(), before);
    assert!(unsafe { fcntl(external.as_raw_fd(), F_GETFD) } >= 0);
    let duplicate = owner.try_clone().unwrap();
    assert_ne!(duplicate.as_raw_fd(), owner.as_raw_fd());
    assert_ne!(flags(&duplicate).1 & 1, 0);
    let first_fd = owner.as_raw_fd();
    drop(owner);
    assert_eq!(unsafe { fcntl(first_fd, F_GETFD) }, -1);
    assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
    assert!(matches!(
        boundary::acquire_existing(&path),
        Err(OwnerLockError::Busy)
    ));
    assert!(matches!(original(&path), Err(OwnerLockError::Busy)));
    drop(duplicate);
    let reacquired = boundary::acquire_existing(&path).unwrap();
    assert!(matches!(original(&path), Err(OwnerLockError::Busy)));
    drop(reacquired);
    let original_owner = original(&path).unwrap();
    assert!(matches!(
        boundary::acquire_existing(&path),
        Err(OwnerLockError::Busy)
    ));
    drop(original_owner);
    drop(boundary::acquire_existing(&path).unwrap());
}

#[test]
fn pathname_encoding_limits_and_exec_inheritance_match_std() {
    let root = scratch("paths-and-exec");
    let mut paths = vec![
        root.join("short"),
        root.join(OsString::from_vec(b"owner-\xff-\xfe".to_vec())),
    ];
    paths.push(exact_length_path(&root, "below-stack", 383));
    paths.push(exact_length_path(&root, "at-stack", 384));
    paths.push(exact_length_path(&root, "long", 1024));
    for path in &paths {
        same_open_error(path);
        assert!(!path.exists());
        fs::write(path, b"retained path owner").unwrap();
        let actual = boundary::acquire_existing(path).unwrap();
        let actual_flags = flags(&actual);
        drop(actual);
        let expected = original(path).unwrap();
        assert_eq!(actual_flags, flags(&expected));
        drop(expected);
    }
    same_open_error(Path::new(""));
    same_open_error(&root.join(OsString::from_vec(vec![b'x'; 8192])));
    for bytes in [
        b"\0".to_vec(),
        [root.as_os_str().as_bytes(), b"/prefix\0suffix"].concat(),
        [vec![b'x'; 384], vec![0], vec![b'y'; 17]].concat(),
    ] {
        let path = PathBuf::from(OsString::from_vec(bytes));
        let error = as_io(boundary::acquire_existing(&path).unwrap_err());
        assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(error.raw_os_error(), None);
        assert_eq!(
            error.to_string(),
            "file name contained an unexpected NUL byte"
        );
        same_open_error(&path);
    }
    let path = root.join("exec-owner");
    fs::write(&path, b"retained exec owner").unwrap();
    let owner = boundary::acquire_existing(&path).unwrap();
    let metadata = owner.metadata().unwrap();
    let executable = env::current_exe().unwrap().canonicalize().unwrap();
    let arguments = child_arguments();
    let descriptor = owner.as_raw_fd().to_string();
    let device = metadata.dev().to_string();
    let inode = metadata.ino().to_string();
    assert_eq!(fs::read_dir(child_audit_root()).unwrap().count(), 0);
    let executable_text = executable.to_str().unwrap();
    assert!(!executable_text.contains('\n') && !executable_text.contains('\r'));
    let mut launch = format!(
        "schema=trnm.node-existing-owner-lock.child-launch.v1\nparent_pid={}\nexecutable={executable_text}\nargc={}\nTRNM_EXISTING_OWNER_LOCK_EXEC_FD={descriptor}\nTRNM_EXISTING_OWNER_LOCK_EXEC_DEVICE={device}\nTRNM_EXISTING_OWNER_LOCK_EXEC_INODE={inode}\n",
        std::process::id(),
        arguments.len()
    );
    for (index, argument) in arguments.iter().enumerate() {
        launch.push_str(&format!("argv.{index}={argument}\n"));
    }
    child_audit_write("launch.txt", launch.as_bytes());
    let child = Command::new(&executable)
        .args(arguments)
        .env("TRNM_EXISTING_OWNER_LOCK_EXEC_FD", &descriptor)
        .env("TRNM_EXISTING_OWNER_LOCK_EXEC_DEVICE", &device)
        .env("TRNM_EXISTING_OWNER_LOCK_EXEC_INODE", &inode)
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::piped())
        .spawn()
        .unwrap();
    let child_pid = child.id();
    child_audit_write(
        "spawned.txt",
        format!("schema=trnm.node-existing-owner-lock.child-spawned.v1\npid={child_pid}\n")
            .as_bytes(),
    );
    let child = child.wait_with_output().unwrap();
    child_audit_write("stdout.raw", &child.stdout);
    child_audit_write("stderr.raw", &child.stderr);
    use std::os::unix::process::ExitStatusExt;
    child_audit_write(
        "completion.txt",
        format!(
            "schema=trnm.node-existing-owner-lock.child-completion.v1\npid={child_pid}\nexit_code={}\nsignal={}\nsuccess={}\n",
            child
                .status
                .code()
                .map_or_else(|| "none".to_owned(), |value| value.to_string()),
            child
                .status
                .signal()
                .map_or_else(|| "none".to_owned(), |value| value.to_string()),
            child.status.success()
        )
        .as_bytes(),
    );
    assert!(
        child.status.success(),
        "child stderr: {}",
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(String::from_utf8_lossy(&child.stdout).contains("1 passed; 0 failed;"));
    assert!(matches!(original(&path), Err(OwnerLockError::Busy)));
    drop(owner);
    drop(boundary::acquire_existing(&path).unwrap());
}

#[test]
#[ignore = "only the one declared exec probe launched by the parent filesystem case"]
fn exec_child_observes_no_inherited_owner_file() {
    let expected: Vec<String> = child_arguments()
        .iter()
        .map(|value| value.to_string())
        .collect();
    assert_eq!(env::args().skip(1).collect::<Vec<_>>(), expected);
    child_audit_write("child-start.txt", child_event("started").as_bytes());
    let descriptor: i32 = env::var("TRNM_EXISTING_OWNER_LOCK_EXEC_FD")
        .unwrap()
        .parse()
        .unwrap();
    let device: u64 = env::var("TRNM_EXISTING_OWNER_LOCK_EXEC_DEVICE")
        .unwrap()
        .parse()
        .unwrap();
    let inode: u64 = env::var("TRNM_EXISTING_OWNER_LOCK_EXEC_INODE")
        .unwrap()
        .parse()
        .unwrap();
    assert!(descriptor >= 0);
    if let Ok(metadata) = fs::metadata(format!("/proc/self/fd/{descriptor}")) {
        // The runtime may reuse the numeric slot. It must not retain this file.
        assert_ne!((metadata.dev(), metadata.ino()), (device, inode));
    }
    for entry in fs::read_dir("/proc/self/fd").unwrap() {
        let entry = entry.unwrap();
        if let Ok(metadata) = fs::metadata(entry.path()) {
            assert_ne!((metadata.dev(), metadata.ino()), (device, inode));
        }
    }
    child_audit_write("child-finish.txt", child_event("passed").as_bytes());
}
