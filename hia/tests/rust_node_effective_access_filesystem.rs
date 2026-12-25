//! Actual glibc comparisons and isolated-child ENOSYS fallback checks.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs"]
mod node_effective_access;

use std::ffi::{c_char, c_int, c_void, CString, OsString};
use std::fs;
use std::io;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::{Path, PathBuf};
use std::process::Command;

unsafe extern "C" {
    #[link_name = "faccessat"]
    fn libc_faccessat(fd: c_int, path: *const c_char, mode: c_int, flags: c_int) -> c_int;
    #[link_name = "fstatat"]
    fn libc_fstatat(fd: c_int, path: *const c_char, output: *mut c_void, flags: c_int) -> c_int;
    fn getauxval(kind: usize) -> usize;
    fn prctl(option: c_int, ...) -> c_int;
    fn trnm_node_effective_access_hia_v1(input: *const u8, length: usize) -> u64;
}

type Signature = Result<(), (io::ErrorKind, Option<i32>, String)>;
fn signature(value: io::Result<()>) -> Signature {
    value.map_err(|e| (e.kind(), e.raw_os_error(), e.to_string()))
}
fn libc_result(value: c_int) -> Signature {
    signature(if value == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    })
}
fn oracle_access(path: &Path) -> Signature {
    let name = CString::new(path.as_os_str().as_bytes()).unwrap();
    // SAFETY: CString is valid; all arguments are the fixed glibc contract.
    libc_result(unsafe { libc_faccessat(-100, name.as_ptr(), 0, 512) })
}
fn oracle_following_stat(path: &Path) -> Signature {
    let name = CString::new(path.as_os_str().as_bytes()).unwrap();
    let mut record = [0u64; 18];
    // SAFETY: Linux x86-64 stat is 144 bytes, aligned and caller-owned.
    libc_result(unsafe { libc_fstatat(-100, name.as_ptr(), record.as_mut_ptr().cast(), 0) })
}
fn raw_status(path: &Path, secure: u64) -> u64 {
    let mut input = vec![0x69u8; 16];
    let mut frame = vec![0u8; 32];
    frame[..4].copy_from_slice(b"NEA1");
    frame[8..16].copy_from_slice(&secure.to_le_bytes());
    frame.extend_from_slice(path.as_os_str().as_bytes());
    frame.push(0);
    input.extend_from_slice(&frame);
    input.extend_from_slice(&[0x4d; 16]);
    let before = input.clone();
    // SAFETY: The full frame is live and immutable, between disjoint guards.
    let status = unsafe { trnm_node_effective_access_hia_v1(input.as_ptr().add(16), frame.len()) };
    assert_eq!(input, before);
    status
}
fn raw_check(path: &Path, secure: u64) -> Signature {
    let status = raw_status(path, secure);
    assert!(status <= 4095, "{path:?}: invalid status {status}");
    signature(if status == 0 {
        Ok(())
    } else {
        Err(io::Error::from_raw_os_error(status as i32))
    })
}
fn root() -> PathBuf {
    let root = PathBuf::from(std::env::var_os("TRNM_EFFECTIVE_ACCESS_TEST_ROOT").unwrap());
    assert!(root.is_absolute());
    root
}
fn cases(name: &str) -> Vec<PathBuf> {
    let base = root().join(name);
    fs::create_dir(&base).unwrap();
    fs::set_permissions(&base, fs::Permissions::from_mode(0o700)).unwrap();
    fs::write(base.join("plain"), b"x").unwrap();
    fs::create_dir(base.join("dir")).unwrap();
    fs::create_dir(base.join("denied")).unwrap();
    fs::write(base.join("denied/child"), b"x").unwrap();
    fs::set_permissions(base.join("denied"), fs::Permissions::from_mode(0o000)).unwrap();
    symlink("dir", base.join("dir-link")).unwrap();
    symlink("plain", base.join("file-link")).unwrap();
    symlink("absent", base.join("broken")).unwrap();
    symlink("loop", base.join("loop")).unwrap();
    let raw = base.join(OsString::from_vec(b"raw-\xff-\x80".to_vec()));
    fs::create_dir(&raw).unwrap();
    let mut paths = vec![PathBuf::new(), raw];
    for suffix in [
        "plain",
        "plain/",
        "dir",
        "dir/",
        "dir/.",
        "dir/../plain",
        "file-link",
        "file-link/",
        "dir-link/",
        "broken",
        "loop",
        "missing",
        "plain/child",
        "denied/child",
        "missing/..",
        "missing/.",
    ] {
        paths.push(base.join(suffix));
    }
    paths.push(base.join("z".repeat(256)));
    paths
}

#[repr(C)]
struct Filter {
    code: u16,
    jt: u8,
    jf: u8,
    k: u32,
}
#[repr(C)]
struct Program {
    len: u16,
    filters: *const Filter,
}
fn force_faccessat2_errno(errno: u32) {
    let filters = [
        Filter {
            code: 0x20,
            jt: 0,
            jf: 0,
            k: 4,
        },
        Filter {
            code: 0x15,
            jt: 1,
            jf: 0,
            k: 0xc000_003e,
        },
        Filter {
            code: 0x06,
            jt: 0,
            jf: 0,
            k: 0x8000_0000,
        },
        Filter {
            code: 0x20,
            jt: 0,
            jf: 0,
            k: 0,
        },
        Filter {
            code: 0x15,
            jt: 0,
            jf: 1,
            k: 439,
        },
        Filter {
            code: 0x06,
            jt: 0,
            jf: 0,
            k: 0x0005_0000 | errno,
        },
        Filter {
            code: 0x06,
            jt: 0,
            jf: 0,
            k: 0x7fff_0000,
        },
    ];
    let program = Program {
        len: filters.len() as u16,
        filters: filters.as_ptr(),
    };
    // SAFETY: The filter is applied only in a fresh test subprocess and
    // changes only its faccessat2 result. The kernel copies this live program.
    assert_eq!(unsafe { prctl(38, 1usize, 0usize, 0usize, 0usize) }, 0);
    assert_eq!(unsafe { prctl(22, 2usize, &program as *const Program) }, 0);
}

#[test]
fn ordinary_glibc_and_suffix_path_comparisons() {
    // SAFETY: The Linux startup AT_SECURE fact is a scalar query.
    let secure = u64::from(unsafe { getauxval(23) } as u32 != 0);
    for path in cases("ordinary") {
        let expected = oracle_access(&path);
        assert_eq!(
            signature(node_effective_access::check(&path)),
            expected,
            "{path:?}"
        );
        assert_eq!(raw_check(&path, secure), expected, "{path:?}");
    }
}

#[test]
fn fallback_routes_and_non_enosys_errors() {
    if let Some(mode) = std::env::var_os("TRNM_EFFECTIVE_ACCESS_CHILD") {
        let mode = mode.to_str().unwrap();
        let errno = match mode {
            "enosys" => 38,
            "eintr" => 4,
            "eperm" => 1,
            _ => panic!(),
        };
        let paths = cases(&format!("child-{mode}"));
        // This child supplies synthetic secure=1 only to the raw ABI.
        // Its real startup flag remains 0; no credentials are modified.
        assert_eq!(unsafe { getauxval(23) } as u32, 0);
        force_faccessat2_errno(errno);
        for path in paths {
            let expected = oracle_access(&path);
            assert_eq!(
                signature(node_effective_access::check(&path)),
                expected,
                "{path:?}"
            );
            assert_eq!(raw_check(&path, 0), expected, "{path:?}");
            if errno == 38 {
                assert_eq!(
                    raw_check(&path, 1),
                    oracle_following_stat(&path),
                    "{path:?}"
                );
            } else {
                assert_eq!(expected.as_ref().unwrap_err().1, Some(errno as i32));
                assert_eq!(raw_check(&path, 1), expected, "{path:?}");
            }
        }
        return;
    }
    for mode in ["enosys", "eintr", "eperm"] {
        let output = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "fallback_routes_and_non_enosys_errors",
                "--test-threads=1",
                "--nocapture",
            ])
            .env("TRNM_EFFECTIVE_ACCESS_CHILD", mode)
            .output()
            .unwrap();
        fs::write(root().join(format!("{mode}.stdout.raw")), &output.stdout).unwrap();
        fs::write(root().join(format!("{mode}.stderr.raw")), &output.stderr).unwrap();
        fs::write(
            root().join(format!("{mode}.status.txt")),
            format!("{:?}\n", output.status.code()),
        )
        .unwrap();
        assert_eq!(
            output.status.code(),
            Some(0),
            "{mode}: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(String::from_utf8_lossy(&output.stdout)
            .contains("test result: ok. 1 passed; 0 failed;"));
        assert!(output.stderr.is_empty());
    }
}

#[test]
fn nul_and_invalid_public_frames() {
    let path = PathBuf::from(OsString::from_vec(b"missing\0tail".to_vec()));
    let error = node_effective_access::check(&path).unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(error.raw_os_error(), None);
    assert_eq!(
        error.to_string(),
        "file name contained an unexpected NUL byte"
    );
    for secure in 0..=1 {
        assert_eq!(raw_status(&path, secure), 0x1_0000_0002);
    }
    assert_eq!(raw_status(Path::new("missing"), 2), 0x1_0000_0001);
    let mut good = vec![0u8; 32];
    good[..4].copy_from_slice(b"NEA1");
    good.extend_from_slice(b"missing\0");
    for variant in 0..5 {
        let mut input = good.clone();
        let mut length = input.len();
        match variant {
            0 => input[0] ^= 1,
            1 => input[4] = 1,
            2 => input[24] = 38,
            3 => *input.last_mut().unwrap() = 1,
            4 => length = 32,
            _ => unreachable!(),
        }
        let before = input.clone();
        // SAFETY: Every malformed frame still occupies a valid immutable span.
        let status = unsafe { trnm_node_effective_access_hia_v1(input.as_ptr(), length) };
        assert_eq!(status, 0x1_0000_0001);
        assert_eq!(input, before);
    }
}
