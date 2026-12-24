// Temporary original libtest include only; never a production integration.
thread_local! {
    static HIA_POSTOPEN_DB: std::cell::RefCell<Option<(std::path::PathBuf,usize)>> =
        const { std::cell::RefCell::new(None) };
}

pub(super) fn private_postopen_db_identity(
    directory: &std::path::Path, directory_meta: &std::fs::Metadata,
    path: &std::path::Path, original: &std::fs::Metadata,
    owner: &std::fs::File, db: &rusqlite::Connection, prior: Option<(u64,u64)>,
) -> Result<(u64,u64)> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let reference=(original.dev(),original.ino());
    if !HIA_POSTOPEN_DB.with(|slot|slot.borrow().as_ref().is_some_and(|s|s.0==directory)) {
        return Ok(reference);
    }
    assert_eq!(prior,Some(reference));  // armed only after real existing probe
    assert_eq!(path,directory.join("native.sqlite"));
    assert!(db.is_autocommit());
    assert_eq!(db.query_row("SELECT 1",[],|r|r.get::<_,u64>(0))?,1);
    let identity=|m:&std::fs::Metadata|(m.dev(),m.ino());
    let lock_named=||std::fs::symlink_metadata(directory.join("owner.lock")).unwrap();
    assert_eq!(identity(&owner.metadata()?),identity(&lock_named()));
    let still_held=|| {
        let other=std::fs::OpenOptions::new().read(true).custom_flags(libc::O_NOFOLLOW|libc::O_CLOEXEC)
            .open(directory.join("owner.lock")).unwrap();
        assert_eq!(fs2::FileExt::try_lock_exclusive(&other).unwrap_err().kind(),
                   std::io::ErrorKind::WouldBlock);
    };
    still_held();
    let count=||std::fs::read_dir("/proc/self/fd").unwrap().count();
    let before=count();
    let image=std::env::var_os("TRNM_TEST_POSTOPEN_DB_IMAGE").unwrap();
    let run=std::process::Command::new(image).current_dir(directory).env_clear()
        .stdin(std::process::Stdio::null()).output()?;
    if !run.status.success() || !run.stderr.is_empty() || run.stdout.len()!=32 {
        return Err(Error::from("TEST_NATIVE_POSTOPEN_METADATA"));
    }
    let word=|i:usize|u64::from_le_bytes(run.stdout[8*i..8*i+8].try_into().unwrap());
    assert_eq!((word(0),word(1)),identity(directory_meta));
    let checked=(word(2),word(3));
    assert_eq!(checked,reference); // independently computed actual original stat
    assert_eq!(checked,identity(&std::fs::metadata(path)?));
    assert_eq!(before,count());
    still_held();
    assert_eq!(db.query_row("SELECT 1",[],|r|r.get::<_,u64>(0))?,1);
    HIA_POSTOPEN_DB.with(|slot|slot.borrow_mut().as_mut().unwrap().1+=1);
    println!("HIA_POSTOPEN_DB existing-sqlite owner-held native-identity-consumed");
    Ok(checked)
}

#[test]
fn private_postopen_metadata_bound_to_original_live_sqlite() {
    let settings=Settings::development(Some(1)).unwrap();
    for authenticated in [false,true] {
        let open=|root:&std::path::Path| if authenticated {
            Node::open_with_authenticated_state_and_fault(root,settings.clone(),1,None)
        } else {
            Node::open_with_fault(root,settings.clone(),1,None)
        };
        let temp=tempfile::tempdir().unwrap();
        let dir=temp.path().canonicalize().unwrap();
        let node=open(&dir).unwrap();
        let initial=node.read_active().unwrap();
        let db_identity=node.database_id;
        drop(node);
        let baseline=open(&dir).unwrap();
        assert_eq!(baseline.database_id,db_identity);
        assert_eq!(baseline.read_active().unwrap(),initial);
        drop(baseline);
        HIA_POSTOPEN_DB.with(|slot|assert!(slot.replace(Some((dir.clone(),0))).is_none()));
        let native=open(&dir).unwrap();
        assert_eq!(native.database_id,db_identity);
        assert_eq!(native.read_active().unwrap(),initial);
        HIA_POSTOPEN_DB.with(|slot|assert_eq!(slot.take().unwrap().1,1));
        drop(native);
        assert_eq!(open(&dir).unwrap().read_active().unwrap(),initial);
        println!("HIA_POSTOPEN_DB {}",if authenticated {"authenticated"} else {"legacy"});
    }
}
