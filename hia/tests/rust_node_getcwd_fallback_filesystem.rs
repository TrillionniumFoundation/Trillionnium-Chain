#![deny(warnings)]
#[cfg(not(test))]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd_fallback.rs"]
mod node_getcwd_fallback;

#[cfg(not(test))]
mod child {
    use super::node_getcwd_fallback;
    use std::{
        env,
        ffi::{CStr, OsString},
        fs, io,
        os::unix::{
            ffi::{OsStrExt, OsStringExt},
            fs::{symlink, MetadataExt, PermissionsExt},
        },
        path::{Path, PathBuf},
    };
    unsafe extern "C" {
        fn trnm_reference_generic_getcwd(buffer: *mut i8, size: usize) -> *mut i8;
        fn getcwd(buffer: *mut i8, size: usize) -> *mut i8;
        fn __errno_location() -> *mut i32;
        fn gnu_get_libc_version() -> *const i8;
        fn geteuid() -> u32;
        fn syscall(number: i64, ...) -> i64;
    }
    fn identity() -> (u64, u64) {
        let stat = fs::metadata(".").unwrap();
        (stat.dev(), stat.ino())
    }
    fn descriptors() -> usize {
        fs::read_dir("/proc/self/fd").unwrap().count()
    }
    fn intact(bytes: &[u8], capacity: usize) {
        assert!(bytes[..16]
            .iter()
            .chain(bytes[16 + capacity..].iter())
            .all(|v| *v == 0xb6));
    }
    fn reference(capacity: usize) -> io::Result<Vec<u8>> {
        let mut bytes = vec![0xb6; capacity + 32];
        bytes[16..16 + capacity].fill(0x5c);
        // SAFETY: exact guarded writable span; the pinned upstream generic
        // source is compiled under its documented non-libc compatibility names.
        let returned = unsafe {
            *__errno_location() = 0;
            trnm_reference_generic_getcwd(bytes.as_mut_ptr().add(16).cast(), capacity)
        };
        let errno = unsafe { *__errno_location() };
        intact(&bytes, capacity);
        if returned.is_null() {
            return Err(io::Error::from_raw_os_error(errno));
        }
        assert_eq!(returned, unsafe { bytes.as_mut_ptr().add(16).cast() });
        let count = bytes[16..16 + capacity]
            .iter()
            .position(|v| *v == 0)
            .unwrap()
            + 1;
        Ok(bytes[16..16 + count].to_vec())
    }
    fn observe(capacity: usize) -> io::Result<Vec<u8>> {
        let mut bytes = vec![0xb6; capacity + 32];
        bytes[16..16 + capacity].fill(0x5c);
        let returned = node_getcwd_fallback::getcwd_fallback(&mut bytes[16..16 + capacity]);
        intact(&bytes, capacity);
        returned.map(|count| {
            assert!((2..=capacity).contains(&count));
            assert_eq!(bytes[16 + count - 1], 0);
            assert!(!bytes[16..16 + count - 1].contains(&0));
            bytes[16..16 + count].to_vec()
        })
    }
    fn compare(capacity: usize, expected: Option<&[u8]>, observations: &mut usize) -> Option<i32> {
        let before = identity();
        let fds = descriptors();
        let old = reference(capacity);
        let new = observe(capacity);
        *observations += 1;
        assert_eq!(identity(), before, "caller cwd changed");
        assert_eq!(descriptors(), fds, "directory descriptor leaked");
        match (old, new) {
            (Ok(left), Ok(right)) => {
                assert_eq!(left, right, "capacity={capacity}");
                if let Some(bytes) = expected {
                    assert_eq!(left, bytes);
                }
                None
            }
            (Err(left), Err(right)) => {
                assert_eq!(
                    left.raw_os_error(),
                    right.raw_os_error(),
                    "capacity={capacity}, right={right}"
                );
                assert!(left.raw_os_error().is_some());
                left.raw_os_error()
            }
            (left, right) => panic!("capacity={capacity} reference={left:?} actual={right:?}"),
        }
    }
    fn absolute(path: &Path) -> Vec<u8> {
        let mut raw = path.as_os_str().as_bytes().to_vec();
        raw.push(0);
        raw
    }
    fn libc_fixed(capacity: usize, expected: &[u8]) {
        let mut bytes = vec![0xb6; capacity + 32];
        // SAFETY: exact writable fixed span with external guards.
        let returned = unsafe { getcwd(bytes.as_mut_ptr().add(16).cast(), capacity) };
        assert!(
            !returned.is_null(),
            "public libc getcwd: {}",
            io::Error::last_os_error()
        );
        intact(&bytes, capacity);
        assert_eq!(&bytes[16..16 + expected.len()], expected);
    }
    struct RestoreMode(PathBuf);
    impl Drop for RestoreMode {
        fn drop(&mut self) {
            let _ = fs::set_permissions(&self.0, fs::Permissions::from_mode(0o755));
        }
    }
    pub fn run(case: &str, root: &Path) {
        let initial = descriptors();
        let mut comparisons = 0;
        let mut long_bytes = 0;
        let mut public_calls = 0;
        let mut raw_calls = 0;
        let mut permissions_observed = false;
        let uid = unsafe { geteuid() };
        match case {
            "ordinary" => {
                let target = root.join(OsString::from_vec(b"raw-\xff space".to_vec()));
                fs::create_dir(&target).unwrap();
                fs::create_dir(target.join("nested")).unwrap();
                symlink(target.join("nested"), root.join("alias")).unwrap();
                env::set_current_dir(root.join("alias")).unwrap();
                let expected = absolute(&target.join("nested"));
                for cap in [
                    0,
                    1,
                    2,
                    expected.len() - 1,
                    expected.len(),
                    expected.len() + 17,
                    4096,
                ] {
                    compare(cap, Some(&expected), &mut comparisons);
                }
                env::set_current_dir(root).unwrap();
            }
            "root" => {
                env::set_current_dir("/").unwrap();
                for cap in [0, 1, 2, 3, 64] {
                    compare(cap, Some(b"/\0"), &mut comparisons);
                }
                env::set_current_dir(root).unwrap();
            }
            "identity" => {
                fs::create_dir(root.join("live")).unwrap();
                env::set_current_dir(root.join("live")).unwrap();
                compare(4096, Some(&absolute(&root.join("live"))), &mut comparisons);
                fs::rename(root.join("live"), root.join("moved")).unwrap();
                fs::create_dir(root.join("live")).unwrap();
                compare(4096, Some(&absolute(&root.join("moved"))), &mut comparisons);
                fs::remove_dir(root.join("moved")).unwrap();
                for (cap, errno) in [(0, 22), (1, 34), (2, 2), (4096, 2)] {
                    assert_eq!(compare(cap, None, &mut comparisons), Some(errno));
                }
                env::set_current_dir(root).unwrap();
            }
            "permissions" => {
                let blocked = root.join("blocked");
                fs::create_dir(&blocked).unwrap();
                fs::create_dir(blocked.join("child")).unwrap();
                env::set_current_dir(blocked.join("child")).unwrap();
                fs::set_permissions(&blocked, fs::Permissions::from_mode(0o111)).unwrap();
                let _restore = RestoreMode(blocked);
                for cap in [0, 1, 2, 4096] {
                    let error = compare(cap, None, &mut comparisons);
                    if uid != 0 && cap >= 2 {
                        assert_eq!(error, Some(13));
                        permissions_observed = true;
                    }
                }
                env::set_current_dir(root).unwrap();
            }
            "long" => {
                env::set_current_dir(root).unwrap();
                let mut expected = root.as_os_str().as_bytes().to_vec();
                let mut names = Vec::new();
                for n in 0..22 {
                    let mut name = vec![b'a' + (n % 26) as u8; 230];
                    name[..4].copy_from_slice(format!("{n:04}").as_bytes());
                    if n == 8 {
                        name[8] = 0xfe;
                    }
                    let component = OsString::from_vec(name.clone());
                    fs::create_dir(&component).unwrap();
                    env::set_current_dir(&component).unwrap();
                    expected.push(b'/');
                    expected.extend_from_slice(&name);
                    names.push(component);
                }
                expected.push(0);
                long_bytes = expected.len();
                assert!(long_bytes > 4096 && long_bytes < 8192);
                for cap in [
                    0,
                    1,
                    2,
                    4096,
                    long_bytes - 1,
                    long_bytes,
                    long_bytes + 19,
                    8192,
                ] {
                    compare(cap, Some(&expected), &mut comparisons);
                }
                let before = identity();
                libc_fixed(8192, &expected);
                public_calls += 1;
                let mut raw_buffer = vec![0_u8; 8192];
                // Independent kernel oracle demonstrates why the long cwd
                // needs the generic path. This does not call the old HIA leaf.
                let status = unsafe { syscall(79, raw_buffer.as_mut_ptr(), raw_buffer.len()) };
                assert_eq!(status, -1);
                assert_eq!(io::Error::last_os_error().raw_os_error(), Some(36));
                raw_calls += 1;
                assert_eq!(identity(), before);
                for name in names.iter().rev() {
                    env::set_current_dir("..").unwrap();
                    fs::remove_dir(name).unwrap();
                }
                assert!(fs::read_dir(root).unwrap().next().is_none());
            }
            _ => panic!("unknown child case"),
        }
        assert_eq!(descriptors(), initial);
        let libc = unsafe { CStr::from_ptr(gnu_get_libc_version()) }
            .to_str()
            .unwrap();
        assert_eq!(libc, "2.39");
        println!("{{\"case\":\"{case}\",\"comparisons\":{comparisons},\"hia_observations\":{comparisons},\"generic_oracle_calls\":{comparisons},\"public_libc_calls\":{public_calls},\"raw_kernel_oracle_calls\":{raw_calls},\"long_path_bytes_with_nul\":{long_bytes},\"uid\":{uid},\"permission_denied_observed\":{permissions_observed},\"fd_balanced\":true,\"cwd_identity_preserved\":true,\"child_only_cwd\":true,\"glibc_version\":\"{libc}\"}}");
    }
}
#[cfg(not(test))]
fn main() {
    let args: Vec<_> = std::env::args_os().collect();
    assert_eq!(args.len(), 4);
    assert_eq!(args[1], "--case");
    child::run(args[2].to_str().unwrap(), std::path::Path::new(&args[3]));
}

#[cfg(test)]
mod tests {
    use std::{env, fs, os::unix::ffi::OsStrExt, path::PathBuf, process::Command};
    fn hex(bytes: &[u8]) -> String {
        bytes.iter().map(|v| format!("{v:02x}")).collect()
    }
    fn child(case: &str) {
        let parent_cwd = env::current_dir().unwrap();
        let root = PathBuf::from(env::var_os("TRNM_GETCWD_FALLBACK_TEST_ROOT").unwrap());
        let directory = root.join(case);
        fs::create_dir(&directory).unwrap();
        let executable = PathBuf::from(env::var_os("TRNM_GETCWD_FALLBACK_CHILD").unwrap());
        let result = Command::new(&executable)
            .args(["--case", case])
            .arg(&directory)
            .current_dir(&directory)
            .env("PWD", "/irrelevant-logical-name")
            .output()
            .unwrap();
        fs::write(root.join(format!("{case}.stdout.raw")), &result.stdout).unwrap();
        fs::write(root.join(format!("{case}.stderr.raw")), &result.stderr).unwrap();
        let command = format!("{{\"case\":\"{case}\",\"program_hex\":\"{}\",\"fixture_hex\":\"{}\",\"success\":{},\"exit_code\":{}}}\n",
            hex(executable.as_os_str().as_bytes()), hex(directory.as_os_str().as_bytes()),
            result.status.success(), result.status.code().unwrap_or(-1));
        fs::write(root.join(format!("{case}.command.json")), command).unwrap();
        assert_eq!(env::current_dir().unwrap(), parent_cwd);
        assert!(
            result.status.success(),
            "{case}: {}\n{}",
            String::from_utf8_lossy(&result.stdout),
            String::from_utf8_lossy(&result.stderr)
        );
        assert!(result.stderr.is_empty());
        let metrics = String::from_utf8(result.stdout).unwrap();
        for claim in [
            "\"fd_balanced\":true",
            "\"cwd_identity_preserved\":true",
            "\"child_only_cwd\":true",
        ] {
            assert!(metrics.contains(claim), "{case}: {metrics}");
        }
        if case == "long" {
            assert!(fs::read_dir(&directory).unwrap().next().is_none());
        }
        fs::remove_dir_all(&directory).unwrap();
    }
    #[test]
    fn ordinary_physical_and_arbitrary_byte_names() {
        child("ordinary");
        child("root");
    }
    #[test]
    fn rename_replacement_removal_and_permission_errors() {
        child("identity");
        child("permissions");
    }
    #[test]
    fn deep_generic_traversal_matches_pinned_glibc_source() {
        child("long");
    }
}
