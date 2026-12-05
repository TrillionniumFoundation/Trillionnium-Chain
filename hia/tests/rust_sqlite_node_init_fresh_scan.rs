// Source-only draft for frozen original private native_ancestry_tests only.
// Existing Store lock stays in Rust; only the new directory description goes to child.
type PrivateFreshScan = (std::path::PathBuf, u64, u64, std::time::Instant, u8);
thread_local! {
    static HIA_FRESH_SCAN: std::cell::RefCell<Option<PrivateFreshScan>> =
        const { std::cell::RefCell::new(None) };
}
pub(super) fn private_native_fresh_scan(
    path: &std::path::Path, source: &std::fs::Metadata, owner: &std::fs::File,
    without_policy_marker: bool,
) -> Result<bool> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    use std::process::{Command, Stdio};
    use std::time::{Duration, Instant};
    let armed = HIA_FRESH_SCAN.with(|value| value.borrow().clone());
    let Some((expected, dev, ino, deadline, count)) = armed else { return Ok(false) };
    // Disarmed or unavailable modes retain the unchanged original enumeration.
    if !without_policy_marker || path != expected {
        return Ok(false);
    }
    assert_eq!(count,0);
    assert_eq!((source.dev(),source.ino()),(dev,ino));
    assert!(source.is_dir() && source.mode() & 0o7777 == 0o700);
    let locked = owner.metadata()?;
    assert!(locked.is_file());
    let fresh = std::fs::OpenOptions::new().read(true)
        .custom_flags(libc::O_DIRECTORY|libc::O_NOFOLLOW|libc::O_CLOEXEC).open(path)?;
    let held = fresh.metadata()?;
    assert_eq!((held.dev(),held.ino(),held.mode()),(dev,ino,source.mode()));
    if Instant::now() >= deadline {
        return Err(Error::from("TEST_NATIVE_FRESH_SCAN_TIMEOUT"));
    }
    // The exact pinned image is selected in the outer owned fixture. No path,
    // lock fd, write fd or SQLite fd is delivered to it. stdout/stderr are null.
    let image = std::env::var_os("TRNM_TEST_INIT_FRESH_SCAN_IMAGE").unwrap();
    let mut child = Command::new(image).env_clear().stdin(Stdio::from(fresh))
        .stdout(Stdio::null()).stderr(Stdio::null()).spawn()?;
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if Instant::now() < deadline => std::thread::sleep(
                Duration::from_millis(1).min(deadline.saturating_duration_since(Instant::now()))),
            result => {
                let _ = child.kill();
                child.wait()?;
                return match result {
                    Err(e) => Err(e.into()),
                    _ => Err(Error::from("TEST_NATIVE_FRESH_SCAN_TIMEOUT")),
                };
            }
        }
    };
    if Instant::now() >= deadline {
        return Err(Error::from("TEST_NATIVE_FRESH_SCAN_TIMEOUT"));
    }
    let after = std::fs::symlink_metadata(path)?;
    let still_locked = owner.metadata()?;
    assert_eq!((after.dev(),after.ino(),after.mode()),(dev,ino,source.mode()));
    assert_eq!((locked.dev(),locked.ino()),(still_locked.dev(),still_locked.ino()));
    assert!(!path.join("initializing.json").exists());
    assert!(!path.join("native.sqlite").exists());
    HIA_FRESH_SCAN.with(|value| value.borrow_mut().as_mut().unwrap().4 += 1);
    match status.code() {
        Some(0) => { println!("HIA_FRESH_SCAN normal"); Ok(true) },
        Some(71) => { println!("HIA_FRESH_SCAN nonempty"); Err(Error::from("NAMESPACE_NOT_EMPTY")) },
        _ => Err(Error::from("TEST_NATIVE_FRESH_SCAN_UNSUPPORTED")),
    }
}

#[test]
fn private_native_original_fresh_scan_ordinary_roster() {
    use std::os::unix::fs::{MetadataExt, PermissionsExt};
    use std::time::{Duration, Instant};
    let settings = Settings::development(Some(1)).unwrap();
    for authenticated in [false,true] {
        let open = |root: &std::path::Path| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root,settings.clone(),1,None)
            } else {
                Node::open_with_fault(root,settings.clone(),1,None)
            }
        };
        let fixture = |native:bool, notes:bool| {
            let tmp=tempfile::tempdir().unwrap();
            let root=std::fs::canonicalize(tmp.path()).unwrap();
            std::fs::set_permissions(&root,std::fs::Permissions::from_mode(0o700)).unwrap();
            let actual=std::fs::metadata(&root).unwrap();
            if notes { std::fs::write(root.join("notes.txt"), b"ordinary private note").unwrap(); }
            if native {
                HIA_FRESH_SCAN.with(|slot| assert!(slot.replace(Some((
                    root.clone(),actual.dev(),actual.ino(),Instant::now()+Duration::from_secs(4),0
                ))).is_none()));
            }
            let result=open(&root);
            if native {
                HIA_FRESH_SCAN.with(|slot|assert_eq!(slot.take().unwrap().4,1));
            }
            if notes {
                assert_eq!(result.err().unwrap().to_string(),"NAMESPACE_NOT_EMPTY");
                assert_eq!(std::fs::read(root.join("notes.txt")).unwrap(),b"ordinary private note");
                assert!(!root.join("initializing.json").exists() && !root.join("native.sqlite").exists());
                return None;
            }
            let owner=result.unwrap();
            let active=owner.read_active().unwrap();
            drop(owner);
            assert_eq!(open(&root).unwrap().read_active().unwrap(),active);
            assert!(root.join("native.sqlite").is_file() && !root.join("initializing.json").exists());
            Some(active)
        };
        assert_eq!(fixture(false,false),fixture(true,false));
        assert_eq!(fixture(false,true),fixture(true,true));
    }
}
