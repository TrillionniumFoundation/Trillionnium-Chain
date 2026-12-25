#![deny(warnings)]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize.rs"]
mod node_canonicalize;
#[path = "/home/qian-qi/chain-hia-913b-node-effective-access-design-r1/candidate-r1/trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs"]
mod node_effective_access;
#[path = "/home/qian-qi/chain-hia-913b-node-getcwd-design-r1/candidate-r2/trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs"]
mod node_getcwd;
#[path = "/home/qian-qi/chain-hia-913b-node-readlink-design-r1/candidate-r1/trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs"]
mod node_readlink;
use std::{
    ffi::OsString,
    fs, io,
    os::unix::{
        ffi::{OsStrExt, OsStringExt},
        fs::{symlink, PermissionsExt},
    },
    path::{Path, PathBuf},
    process::Command,
    sync::atomic::{AtomicUsize, Ordering},
};
static CASES: AtomicUsize = AtomicUsize::new(0);
fn base() -> PathBuf {
    PathBuf::from(std::env::var_os("TRNM_CANONICALIZE_TEST_ROOT").unwrap())
}
fn outcome(result: io::Result<PathBuf>) -> Result<Vec<u8>, (io::ErrorKind, Option<i32>, String)> {
    result
        .map(|x| x.into_os_string().into_vec())
        .map_err(|e| (e.kind(), e.raw_os_error(), e.to_string()))
}
fn compare(path: &Path) {
    let ordinary = outcome(fs::canonicalize(path));
    let native = outcome(node_canonicalize::canonicalize_with_fallback(path, |_| {
        panic!("generic cwd fallback is not part of this isolated actual comparison")
    }));
    assert_eq!(
        native,
        ordinary,
        "path bytes {:?}",
        path.as_os_str().as_bytes()
    );
    CASES.fetch_add(1, Ordering::Relaxed);
}
fn suffix(base: &Path, rest: &[u8]) -> PathBuf {
    let mut b = base.as_os_str().as_bytes().to_vec();
    b.extend_from_slice(rest);
    PathBuf::from(OsString::from_vec(b))
}
#[test]
fn real_paths_symlinks_errors_and_growth() {
    let r = base().join("paths");
    fs::create_dir(&r).unwrap();
    fs::create_dir(r.join("dir")).unwrap();
    fs::create_dir(r.join("dir/sub")).unwrap();
    fs::write(r.join("file"), b"payload").unwrap();
    fs::write(r.join("dir/sub/file"), b"x").unwrap();
    symlink("file", r.join("file-link")).unwrap();
    symlink("dir", r.join("dir-link")).unwrap();
    symlink("missing", r.join("broken")).unwrap();
    symlink("loop-b", r.join("loop-a")).unwrap();
    symlink("loop-a", r.join("loop-b")).unwrap();
    symlink(r.join("dir"), r.join("absolute-link")).unwrap();
    symlink("../file", r.join("dir/up-link")).unwrap();
    for rest in [
        b"".as_slice(),
        b"/",
        b"//",
        b"/.",
        b"/..",
        b"/../",
        b"/./dir//sub/../sub/file",
        b"/file",
        b"/file/",
        b"/file/.",
        b"/file/..",
        b"/file/../file",
        b"/dir",
        b"/dir/",
        b"/dir/.",
        b"/dir/..",
        b"/dir/sub/../..",
        b"/missing",
        b"/missing/",
        b"/missing/.",
        b"/missing/..",
        b"/missing/../file",
        b"/file-link",
        b"/file-link/",
        b"/file-link/..",
        b"/dir-link",
        b"/dir-link/",
        b"/dir-link/sub/file",
        b"/dir-link/../file",
        b"/absolute-link/sub/file",
        b"/dir/up-link",
        b"/dir/up-link/",
        b"/broken",
        b"/broken/",
        b"/broken/..",
        b"/loop-a",
        b"/loop-a/x",
    ] {
        compare(&suffix(&r, rest));
    }
    for path in [b"".as_slice(), b"/", b"//", b"///.", b"/../../..", b"/a\0b"] {
        compare(Path::new(&OsString::from_vec(path.to_vec())));
    }
    let raw = OsString::from_vec(b"raw-\xff-\x80".to_vec());
    fs::write(r.join(&raw), b"raw").unwrap();
    symlink(&raw, r.join("raw-link")).unwrap();
    compare(&r.join(&raw));
    compare(&r.join("raw-link"));
    compare(&suffix(&r.join(&raw), b"/"));
    let long_target = format!("{}file", "./".repeat(700));
    symlink(&long_target, r.join("long-target")).unwrap();
    compare(&r.join("long-target"));
    compare(&suffix(&r.join("long-target"), b"/"));
    fs::write(r.join("chain-40"), b"end").unwrap();
    for n in (0..40).rev() {
        symlink(format!("chain-{}", n + 1), r.join(format!("chain-{n}"))).unwrap();
    }
    symlink("chain-0", r.join("chain-extra")).unwrap();
    compare(&r.join("chain-1"));
    compare(&r.join("chain-0"));
    compare(&r.join("chain-extra"));
    let mut deep = r.join("deep");
    fs::create_dir(&deep).unwrap();
    for n in 0..15 {
        deep = deep.join(format!("n{n:02}-{}", "q".repeat(87)));
        fs::create_dir(&deep).unwrap();
    }
    fs::write(deep.join("file"), b"x").unwrap();
    assert!(deep.as_os_str().as_bytes().len() > 1024);
    compare(&deep);
    compare(&deep.join("file"));
    compare(&deep.join(".././"));
    let mut many = vec![b'/'; 6000];
    many.extend_from_slice(&r.as_os_str().as_bytes()[1..]);
    many.extend_from_slice(b"/file");
    compare(Path::new(&OsString::from_vec(many)));
    fs::create_dir(r.join("denied")).unwrap();
    fs::write(r.join("denied/file"), b"x").unwrap();
    fs::set_permissions(r.join("denied"), fs::Permissions::from_mode(0)).unwrap();
    compare(&r.join("denied/file"));
    compare(&r.join("denied/../file"));
    fs::set_permissions(r.join("denied"), fs::Permissions::from_mode(0o700)).unwrap();
    let count = CASES.load(Ordering::Relaxed);
    fs::write(base().join("paths.count"), format!("{count}\n")).unwrap();
}
#[test]
fn cwd_children() {
    if let Some(role) = std::env::var_os("TRNM_CANONICALIZE_CHILD") {
        let role = role.to_str().unwrap();
        if role == "relative" {
            for bytes in [
                b".".as_slice(),
                b"./",
                b"..",
                b"../.",
                b"file",
                b"./file",
                b"file/..",
                b"missing",
                b"missing/..",
                b"link",
                b"link/../file",
            ] {
                compare(Path::new(&OsString::from_vec(bytes.to_vec())));
            }
        } else {
            assert_eq!(role, "deleted");
            let original = std::env::var_os("TRNM_CANONICALIZE_CHILD_CWD").unwrap();
            fs::remove_dir(Path::new(&original)).unwrap();
            compare(Path::new("."));
            compare(Path::new("missing"));
            compare(Path::new("/"));
        }
        fs::write(
            base().join(format!("cwd-{role}.count")),
            format!("{}\n", CASES.load(Ordering::Relaxed)),
        )
        .unwrap();
        return;
    }
    let r = base().join("cwd");
    fs::create_dir(&r).unwrap();
    let mut deep = r.join("relative");
    fs::create_dir(&deep).unwrap();
    for n in 0..15 {
        deep = deep.join(format!("d{n:02}-{}", "w".repeat(87)));
        fs::create_dir(&deep).unwrap();
    }
    fs::write(deep.join("file"), b"x").unwrap();
    symlink(".", deep.join("link")).unwrap();
    let deleted = r.join("deleted");
    fs::create_dir(&deleted).unwrap();
    for (role, cwd) in [("relative", deep), ("deleted", deleted)] {
        let output = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "cwd_children", "--test-threads=1", "--nocapture"])
            .current_dir(&cwd)
            .env("TRNM_CANONICALIZE_CHILD", role)
            .env("TRNM_CANONICALIZE_CHILD_CWD", &cwd)
            .output()
            .unwrap();
        fs::write(
            base().join(format!("cwd-{role}.stdout.raw")),
            &output.stdout,
        )
        .unwrap();
        fs::write(
            base().join(format!("cwd-{role}.stderr.raw")),
            &output.stderr,
        )
        .unwrap();
        fs::write(
            base().join(format!("cwd-{role}.status.txt")),
            format!("{:?}\n", output.status.code()),
        )
        .unwrap();
        assert!(
            output.status.success(),
            "child {role}: {}\n{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
    }
}
