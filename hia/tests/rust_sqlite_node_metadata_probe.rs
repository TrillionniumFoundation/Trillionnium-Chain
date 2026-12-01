// Included only in the exact original Node libtest module, never production.
use std::os::unix::fs::MetadataExt as NodeMetadataExt;
use std::os::fd::AsRawFd as NodeMetadataFd;

fn node_meta_files(dir:&std::path::Path)->BTreeMap<std::ffi::OsString,(u64,u64,u32,u64,u64)> {
    std::fs::read_dir(dir).unwrap().map(|entry| {
        let entry=entry.unwrap();
        let m=std::fs::symlink_metadata(entry.path()).unwrap();
        (entry.file_name(),(m.dev(),m.ino(),m.mode(),m.nlink(),m.len()))
    }).collect()
}

fn owner_flock_record(owner:&std::fs::File)->String {
    let info=std::fs::read_to_string(format!("/proc/self/fdinfo/{}",owner.as_raw_fd())).unwrap();
    let mut locks=info.lines().filter(|line|line.starts_with("lock:"));
    let only=locks.next().unwrap();
    assert!(locks.next().is_none());
    let fields=only.split_whitespace().collect::<Vec<_>>();
    assert_eq!(&fields[2..5],&["FLOCK","ADVISORY","WRITE"]);
    only.to_owned()
}

fn run_node_meta<const N:usize>(dir:&std::path::Path,image:&std::ffi::OsStr,words:[u64;N]) {
    let descriptors=|| std::fs::read_dir("/proc/self/fd").unwrap().count();
    let before=descriptors();
    let result=std::process::Command::new(image).current_dir(dir)
        .env_clear().stdin(std::process::Stdio::null()).output().unwrap();
    assert!(result.status.success() && result.stderr.is_empty(),"{result:?}");
    assert_eq!(result.stdout,words.into_iter().flat_map(u64::to_le_bytes).collect::<Vec<_>>());
    assert_eq!(descriptors(),before);
}

fn node_sidecars(dir:&std::path::Path,image:Option<&std::ffi::OsStr>,present:bool)->[u64;8] {
    let before=node_meta_files(dir);
    let d=std::fs::symlink_metadata(dir).unwrap();
    let mut words=[0;8];
    words[..2].copy_from_slice(&[d.dev(),d.ino()]);
    for (start,leaf) in [(2,"native.sqlite-wal"),(5,"native.sqlite-shm")] {
        let path=dir.join(leaf);
        plain(&path).unwrap(); // The original optional companion rule.
        match std::fs::symlink_metadata(path) {
            Ok(m)=>{
                assert!(present && m.is_file() && !m.file_type().is_symlink() && m.nlink()==1);
                words[start..start+3].copy_from_slice(&[1,m.dev(),m.ino()]);
            }
            Err(e)=>{
                assert!(!present && e.kind()==std::io::ErrorKind::NotFound);
            }
        }
    }
    if let Some(image)=image {run_node_meta(dir,image,words);}
    assert_eq!(node_meta_files(dir),before);
    words
}

fn node_full_namespace(
    dir:&std::path::Path,image:Option<&std::ffi::OsStr>,db:[u64;4],lock:[u64;4],sidecars:[u64;8],
) {
    assert_eq!(db[..2],lock[..2]);
    assert_eq!(db[..2],sidecars[..2]);
    let mut expected=[0;12];
    expected[..4].copy_from_slice(&db);
    expected[4..6].copy_from_slice(&lock[2..4]);
    expected[6..12].copy_from_slice(&sidecars[2..8]);
    let before=node_meta_files(dir);
    if let Some(image)=image {run_node_meta(dir,image,expected);}
    assert_eq!(node_meta_files(dir),before);
}

fn node_closed_fixed_leaf(dir:&std::path::Path,name:&str)->[u64;4] {
    let path=dir.join(name);
    plain(&path).unwrap();
    let leaf=std::fs::symlink_metadata(path).unwrap();
    let parent=std::fs::symlink_metadata(dir).unwrap();
    assert!(leaf.is_file() && leaf.nlink()==1);
    [parent.dev(),parent.ino(),leaf.dev(),leaf.ino()]
}

fn node_meta_observe(
    node:&Node,image:Option<&std::ffi::OsStr>,lock_image:Option<&std::ffi::OsStr>,
    sidecar_image:Option<&std::ffi::OsStr>,namespace_image:Option<&std::ffi::OsStr>
)->([u64;4],[u64;4]) {
    node.namespace().unwrap();
    let active=node.read_active().unwrap();
    let tables=owner_publication_tables(&node.db,false);
    let meta_before=node_meta_files(&node.directory);
    let held_dir=std::fs::File::open(&node.directory).unwrap();
    let named_dir=std::fs::symlink_metadata(&node.directory).unwrap();
    let path=node.directory.join("native.sqlite");
    let held_db=std::fs::File::open(&path).unwrap();
    let named_db=std::fs::symlink_metadata(&path).unwrap();
    let metadata=|m:&std::fs::Metadata| (m.dev(),m.ino());
    assert!(named_dir.is_dir() && named_db.is_file() && named_db.nlink()==1);
    assert!(named_db.len()>8193,"the distinct relay must observe an actual larger SQLite file");
    assert_eq!(metadata(&held_dir.metadata().unwrap()),metadata(&named_dir));
    assert_eq!(metadata(&held_db.metadata().unwrap()),metadata(&named_db));
    assert_eq!(node.directory_id,metadata(&named_dir));
    assert_eq!(node.database_id,metadata(&named_db));
    let fields=[named_dir.dev(),named_dir.ino(),named_db.dev(),named_db.ino()];
    let named_owner=std::fs::symlink_metadata(node.directory.join("owner.lock")).unwrap();
    let held_owner=node.owner.metadata().unwrap();
    assert!(named_owner.is_file() && named_owner.nlink()==1);
    assert_eq!(metadata(&named_owner),metadata(&held_owner));
    let lock_fields=[named_dir.dev(),named_dir.ino(),held_owner.dev(),held_owner.ino()];
    let flock=owner_flock_record(&node.owner);

    // Same exact Node-owned namespace but no borrowed descriptor or lock
    // acquisition in either child. Compare with Node's already held owner.
    for (candidate,expected) in [(image,fields),(lock_image,lock_fields)] {
        let Some(candidate)=candidate else {continue;};
        run_node_meta(&node.directory,candidate,expected);
        assert_eq!(owner_flock_record(&node.owner),flock);
    }
    let sidecars=node_sidecars(&node.directory,sidecar_image,true);
    node_full_namespace(&node.directory,namespace_image,fields,lock_fields,sidecars);
    assert_eq!(metadata(&node.owner.metadata().unwrap()),metadata(&held_owner));
    assert_eq!(owner_flock_record(&node.owner),flock);
    assert_eq!(metadata(&held_dir.metadata().unwrap()),node.directory_id);
    assert_eq!(metadata(&held_db.metadata().unwrap()),node.database_id);
    assert_eq!(node_meta_files(&node.directory),meta_before);
    assert_eq!(owner_publication_tables(&node.db,false),tables);
    assert_eq!(node.read_active().unwrap(),active);
    node.namespace().unwrap();
    (fields,lock_fields)
}

#[test]
fn private_fixed_sqlite_node_metadata_live_and_cold() {
    let root=tempfile::tempdir().unwrap();
    let settings=Settings::development(Some(1)).unwrap();
    let image=std::env::var_os("TRNM_TEST_SQLITE_NODE_META_IMAGE");
    let lock_image=std::env::var_os("TRNM_TEST_SQLITE_NODE_OWNER_IMAGE");
    let sidecar_image=std::env::var_os("TRNM_TEST_SQLITE_NODE_SIDECAR_IMAGE");
    assert_eq!(image.is_some(),lock_image.is_some());
    let namespace_image=std::env::var_os("TRNM_TEST_SQLITE_NODE_NAMESPACE_IMAGE");
    assert_eq!(image.is_some(),sidecar_image.is_some());
    assert_eq!(image.is_some(),namespace_image.is_some());
    let node=Node::open(root.path(),settings.clone(),2).unwrap();
    let active=node.read_active().unwrap();
    // Fixture setup: flush the real schema/pages to the SQLite main leaf, so
    // success demonstrably does not depend on the old small-file fixture cap.
    let checkpoint=node.db.query_row("PRAGMA wal_checkpoint(PASSIVE)",[],|row|
       Ok((row.get::<_,i64>(0)?,row.get::<_,i64>(1)?,row.get::<_,i64>(2)?))).unwrap();
    assert_eq!(checkpoint.0,0);
    assert_eq!(checkpoint.1,checkpoint.2);
    let live=node_meta_observe(&node,image.as_deref(),lock_image.as_deref(),sidecar_image.as_deref(),namespace_image.as_deref());
    let directory=node.directory.clone();
    drop(node);
    let sidecars=node_sidecars(&directory,sidecar_image.as_deref(),false);
    node_full_namespace(&directory,namespace_image.as_deref(),
        node_closed_fixed_leaf(&directory,"native.sqlite"),
        node_closed_fixed_leaf(&directory,"owner.lock"),sidecars);
    let reopened=Node::open(root.path(),settings,2).unwrap();
    assert_eq!(reopened.read_active().unwrap(),active);
    let cold=node_meta_observe(&reopened,image.as_deref(),lock_image.as_deref(),sidecar_image.as_deref(),namespace_image.as_deref());
    assert_eq!(live,cold);
    println!("HIA_NODE_METADATA {}",if image.is_some() {"live+closed+cold-paired-db+owner+sidecars+namespace"} else {"original-live+closed+cold-db+owner+sidecars+namespace"});
}
