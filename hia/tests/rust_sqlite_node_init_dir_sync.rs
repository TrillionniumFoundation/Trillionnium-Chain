// A fresh Node test may lend the exact original directory description.
type PrivateInitDir = (std::path::PathBuf, u64, u64, usize);
thread_local! {
    static SYNC_INIT_DIR: std::cell::RefCell<Option<PrivateInitDir>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn private_sync_original_init_dir(fd: &std::fs::File, path: &std::path::Path)
    -> Result<bool>
{
    use std::process::{Command, Stdio};
    let active = SYNC_INIT_DIR.with(|state| state.borrow().clone());
    let Some((expected, dev, ino, count)) = active else { return Ok(false) };
    assert_eq!(path, expected);
    assert!(count < 2);
    let m = fd.metadata()?;
    assert!(m.is_dir());
    assert_eq!((m.dev(),m.ino()),(dev,ino));
    let exe = std::env::var_os("TRNM_TEST_INIT_DIR_SYNC_IMAGE").unwrap();
    let result = Command::new(exe).env_clear().stdin(Stdio::from(fd.try_clone()?))
        .output()?;
    if !result.status.success() || !result.stdout.is_empty() || !result.stderr.is_empty() {
        return Err(Error::from("TEST_NATIVE_INIT_DIRECTORY_SYNC"));
    }
    let after = fd.metadata()?;
    assert_eq!((after.dev(),after.ino(),after.mode()),(m.dev(),m.ino(),m.mode()));
    let leaf = path.join("initializing.json");
    assert_eq!(leaf.exists(), count == 0);
    SYNC_INIT_DIR.with(|state| state.borrow_mut().as_mut().unwrap().3 += 1);
    println!("HIA_INIT_DIR_SYNC {} {}", count+1, u8::from(leaf.exists()));
    Ok(true)
}

#[test]
fn private_native_directory_sync_follows_original_intent_and_commit_order() {
    let settings = Settings::development(Some(1)).unwrap();
    let count = || SYNC_INIT_DIR.with(|state| state.borrow().as_ref().map(|x|x.3).unwrap_or(0));
    for authenticated in [false,true] {
        let open = |root: &std::path::Path, hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root,settings.clone(),1,hook)
            } else {
                Node::open_with_fault(root,settings.clone(),1,hook)
            }
        };
        let run = |root: &std::path::Path, native: bool| {
            let marker = root.join("initializing.json");
            let database = root.join("native.sqlite");
            let mut intent = |point: &str| {
                if point == "init-intent" {
                    assert!(marker.is_file());
                    assert_eq!(count(),usize::from(native));
                    Err(Error::from("TEST_DIRECTORY_SYNC_INTENT"))
                } else { Ok(()) }
            };
            assert_eq!(open(root,Some(&mut intent)).err().unwrap().to_string(),"TEST_DIRECTORY_SYNC_INTENT");
            assert!(!database.exists());
            let marker_bytes = std::fs::read(&marker).unwrap();
            assert_eq!(marker_bytes.len(),234);
            let mut visited=false;
            let mut committed = |point: &str| {
                if point == "init-committed" {
                    assert!(!visited);
                    visited=true;
                    assert!(marker.is_file());
                    assert_eq!(count(),usize::from(native));
                }
                Ok(())
            };
            let recovered=open(root,Some(&mut committed)).unwrap();
            assert!(visited);
            let active=recovered.read_active().unwrap();
            assert!(!marker.exists() && database.is_file());
            assert_eq!(count(),2*usize::from(native));
            drop(recovered);
            assert_eq!(open(root,None).unwrap().read_active().unwrap(),active);
            assert_eq!(count(),2*usize::from(native));
            (marker_bytes,active)
        };
        let rust_root=tempfile::tempdir().unwrap();
        let expected=run(rust_root.path(),false);
        let native_root=tempfile::tempdir().unwrap();
        let path=std::fs::canonicalize(native_root.path()).unwrap();
        let m=std::fs::metadata(&path).unwrap();
        SYNC_INIT_DIR.with(|state| assert!(state.replace(Some((path.clone(),m.dev(),m.ino(),0))).is_none()));
        let observed=run(&path,true);
        assert_eq!(observed,expected);
        let final_state=SYNC_INIT_DIR.with(|state|state.take().unwrap());
        let after=std::fs::metadata(&path).unwrap();
        assert_eq!((after.dev(),after.ino(),final_state.3),(m.dev(),m.ino(),2));
        println!("HIA_INIT_DIR_PROFILE {}",if authenticated { "authenticated" } else { "legacy" });
    }
}
