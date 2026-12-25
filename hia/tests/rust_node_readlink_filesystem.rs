//! Bounded comparisons against one libc readlink call on the same live paths.
#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs"]
mod node_readlink;

use std::ffi::{c_char, CString, OsStr, OsString};
use std::fs;
use std::io;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{symlink, PermissionsExt};
use std::path::{Path, PathBuf};

unsafe extern "C" {
    #[link_name = "readlink"]
    fn libc_readlink(path: *const c_char, output: *mut c_char, capacity: usize) -> isize;
    fn trnm_node_readlink_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        capacity: usize,
        written: *mut usize,
    ) -> u64;
}

fn directory(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("TRNM_READLINK_TEST_ROOT").unwrap());
    assert!(root.is_absolute());
    assert_eq!(fs::canonicalize(&root).unwrap(), root);
    let path = root.join(name);
    fs::create_dir(&path).unwrap();
    fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
    path
}

fn signature(result: io::Result<usize>) -> Result<usize, (io::ErrorKind, Option<i32>, String)> {
    result.map_err(|error| (error.kind(), error.raw_os_error(), error.to_string()))
}

fn compare(path: &Path, capacity: usize) -> Result<usize, (io::ErrorKind, Option<i32>, String)> {
    let path_c = CString::new(path.as_os_str().as_bytes()).unwrap();
    let mut expected = vec![0xa7; capacity + 32];
    // SAFETY: CString is terminated and output has capacity bytes inside guards.
    let returned = unsafe {
        libc_readlink(
            path_c.as_ptr(),
            expected.as_mut_ptr().add(16).cast(),
            capacity,
        )
    };
    let oracle = signature(if returned < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(returned as usize)
    });
    let mut actual = vec![0xa7; capacity + 32];
    let observed = signature(node_readlink::read_link_once(
        path,
        &mut actual[16..16 + capacity],
    ));
    assert_eq!(observed, oracle, "bridge: {path:?}, capacity {capacity}");
    assert_eq!(actual, expected, "bytes: {path:?}, capacity {capacity}");
    assert!(actual[..16]
        .iter()
        .chain(&actual[16 + capacity..])
        .all(|&b| b == 0xa7));
    if let Ok(used) = observed {
        assert!(actual[16 + used..].iter().all(|&b| b == 0xa7));
    }

    let mut input = vec![0u8; 32];
    input[..4].copy_from_slice(b"NRL1");
    input[8..16].copy_from_slice(&(capacity as u64).to_le_bytes());
    input.extend_from_slice(path.as_os_str().as_bytes());
    input.push(0);
    let before = input.clone();
    let mut raw_output = vec![0xa7; capacity + 32];
    let mut count = [
        0x1234_5678_9abc_def0usize,
        usize::MAX,
        0xfedc_ba98_7654_3210,
    ];
    // SAFETY: All spans are live, disjoint, exactly bounded and guarded.
    let status = unsafe {
        trnm_node_readlink_hia_v1(
            input.as_ptr(),
            input.len(),
            raw_output.as_mut_ptr().add(16),
            capacity,
            count.as_mut_ptr().add(1),
        )
    };
    assert_eq!(input, before);
    assert_eq!(count[0], 0x1234_5678_9abc_def0);
    assert_eq!(count[2], 0xfedc_ba98_7654_3210);
    assert_eq!(raw_output, expected);
    match &oracle {
        Ok(used) => {
            assert_eq!(status, 0);
            assert_eq!(count[1], *used);
        }
        Err((_, Some(errno), _)) => {
            assert_eq!(status, *errno as u64);
            assert_eq!(count[1], usize::MAX);
        }
        error => panic!("unexpected oracle error {error:?}"),
    }
    oracle
}

#[test]
fn target_bytes_truncation_and_path_resolution() {
    let root = directory("targets");
    let raw_target = OsString::from_vec(b"../raw-\xff/target-\x80".to_vec());
    let targets = [
        OsString::from("relative/../target"),
        root.join("absolute-missing").into_os_string(),
        OsString::from("missing-target"),
        raw_target,
        OsString::from("z".repeat(3000)),
    ];
    let mut comparisons = 0;
    for (index, target) in targets.iter().enumerate() {
        let link = root.join(format!("link-{index}"));
        symlink(target, &link).unwrap();
        let bytes = target.as_bytes();
        for capacity in [
            0,
            1,
            3,
            bytes.len().saturating_sub(1),
            bytes.len(),
            bytes.len() + 1,
            4096,
        ] {
            let result = compare(&link, capacity);
            if capacity != 0 {
                assert_eq!(result.unwrap(), capacity.min(bytes.len()));
            }
            comparisons += 1;
        }
    }
    let raw_name = root.join(OsString::from_vec(b"link-\xff-\x80".to_vec()));
    symlink(&targets[3], &raw_name).unwrap();
    assert_eq!(
        compare(&raw_name, 128).unwrap(),
        targets[3].as_bytes().len()
    );
    fs::create_dir(root.join("real")).unwrap();
    symlink("real", root.join("alias")).unwrap();
    symlink("../payload", root.join("real/child")).unwrap();
    for suffix in [
        "alias/child",
        "./alias/child",
        "real/../alias/child",
        "alias/./child",
    ] {
        assert_eq!(compare(&root.join(suffix), 128).unwrap(), 10);
        comparisons += 1;
    }
    let old_cwd = std::env::current_dir().unwrap();
    struct Restore(PathBuf);
    impl Drop for Restore {
        fn drop(&mut self) {
            std::env::set_current_dir(&self.0).unwrap();
        }
    }
    let _restore = Restore(old_cwd);
    std::env::set_current_dir(&root).unwrap();
    assert_eq!(compare(Path::new("alias/child"), 128).unwrap(), 10);
    println!(
        "actual readlink successful/truncating comparisons: {}",
        comparisons + 2
    );
}

#[test]
fn original_errno_and_final_symlink_no_follow() {
    let root = directory("errors");
    fs::write(root.join("plain"), b"plain").unwrap();
    fs::create_dir(root.join("directory")).unwrap();
    symlink("missing", root.join("broken")).unwrap();
    symlink("loop", root.join("loop")).unwrap();
    symlink("plain", root.join("file-link")).unwrap();
    symlink("directory", root.join("directory-link")).unwrap();
    let cases = [
        (root.join("plain"), 22),
        (root.join("directory"), 22),
        (root.join("missing"), 2),
        (root.join("plain/child"), 20),
        (root.join("loop/child"), 40),
        (root.join("file-link/"), 20),
        (root.join("directory-link/"), 22),
        (root.join("a".repeat(256)), 36),
        (PathBuf::new(), 2),
    ];
    for (path, errno) in cases {
        for capacity in [0, 1, 4096] {
            let error = compare(&path, capacity).unwrap_err();
            assert_eq!(error.1, Some(if capacity == 0 { 22 } else { errno }));
        }
    }
    assert_eq!(compare(&root.join("broken"), 128).unwrap(), 7);
    assert_eq!(compare(&root.join("loop"), 128).unwrap(), 4);
    println!("actual readlink error/final-no-follow comparisons: 29");
}

#[test]
fn embedded_nul_and_invalid_frames_publish_no_count() {
    let path = Path::new(OsStr::from_bytes(b"missing\0tail"));
    let mut bytes = [0xa7; 64];
    let error = node_readlink::read_link_once(path, &mut bytes).unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
    assert_eq!(error.raw_os_error(), None);
    assert_eq!(
        error.to_string(),
        "file name contained an unexpected NUL byte"
    );
    assert_eq!(bytes, [0xa7; 64]);
    let mut valid = vec![0u8; 32];
    valid[..4].copy_from_slice(b"NRL1");
    valid[8..16].copy_from_slice(&16u64.to_le_bytes());
    valid.extend_from_slice(b"missing\0");
    for variant in 0..6 {
        let mut input = valid.clone();
        let mut size = input.len();
        match variant {
            0 => input[0] ^= 1,
            1 => input[4] = 1,
            2 => input[24] = 1,
            3 => input[8] = 15,
            4 => *input.last_mut().unwrap() = b'x',
            5 => size = 32,
            _ => unreachable!(),
        }
        let before = input.clone();
        let mut output = [0xa7; 48];
        let mut count = [0x69usize, usize::MAX, 0x4d];
        // SAFETY: Even refused frames have valid input/output/count spans.
        let status = unsafe {
            trnm_node_readlink_hia_v1(
                input.as_ptr(),
                size,
                output.as_mut_ptr().add(16),
                16,
                count.as_mut_ptr().add(1),
            )
        };
        assert_eq!(status, 0x1_0000_0001);
        assert_eq!(input, before);
        assert_eq!(output, [0xa7; 48]);
        assert_eq!(count, [0x69, usize::MAX, 0x4d]);
    }
}
