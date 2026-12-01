// Included only in the exact original Node libtest module, never production.
use std::os::unix::fs::MetadataExt as NodeMetadataExt;

fn node_meta_files(dir:&std::path::Path)->BTreeMap<std::ffi::OsString,(u64,u64,u32,u64,u64)> {
    std::fs::read_dir(dir).unwrap().map(|entry| {
        let entry=entry.unwrap();
        let m=std::fs::symlink_metadata(entry.path()).unwrap();
        (entry.file_name(),(m.dev(),m.ino(),m.mode(),m.nlink(),m.len()))
    }).collect()
}

fn node_meta_observe(node:&Node,image:Option<&std::ffi::OsStr>)->[u64;4] {
    node.namespace().unwrap();
    let active=node.read_active().unwrap();
    let tables=owner_publication_tables(&node.db);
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
    if let Some(image)=image {
        // Node owns the directory; the child is an observer with no inherited
        // Store capability. current_dir only selects this generated fixture.
        let descriptors=|| std::fs::read_dir("/proc/self/fd").unwrap().count();
        let before=descriptors();
        let result=std::process::Command::new(image).current_dir(&node.directory)
            .env_clear().stdin(std::process::Stdio::null()).output().unwrap();
        assert!(result.status.success() && result.stderr.is_empty(),"{result:?}");
        assert_eq!(result.stdout,fields.into_iter().flat_map(u64::to_le_bytes).collect::<Vec<_>>());
        assert_eq!(descriptors(),before);
    }
    assert_eq!(metadata(&held_dir.metadata().unwrap()),node.directory_id);
    assert_eq!(metadata(&held_db.metadata().unwrap()),node.database_id);
    assert_eq!(node_meta_files(&node.directory),meta_before);
    assert_eq!(owner_publication_tables(&node.db),tables);
    assert_eq!(node.read_active().unwrap(),active);
    node.namespace().unwrap();
    fields
}

#[test]
fn private_fixed_sqlite_node_metadata_live_and_cold() {
    let root=tempfile::tempdir().unwrap();
    let settings=Settings::development(Some(1)).unwrap();
    let image=std::env::var_os("TRNM_TEST_SQLITE_NODE_META_IMAGE");
    let node=Node::open(root.path(),settings.clone(),2).unwrap();
    let active=node.read_active().unwrap();
    // Fixture setup: flush the real schema/pages to the SQLite main leaf, so
    // success demonstrably does not depend on the old small-file fixture cap.
    let checkpoint=node.db.query_row("PRAGMA wal_checkpoint(PASSIVE)",[],|row|
       Ok((row.get::<_,i64>(0)?,row.get::<_,i64>(1)?,row.get::<_,i64>(2)?))).unwrap();
    assert_eq!(checkpoint.0,0);
    assert_eq!(checkpoint.1,checkpoint.2);
    let live=node_meta_observe(&node,image.as_deref());
    drop(node);
    let reopened=Node::open(root.path(),settings,2).unwrap();
    assert_eq!(reopened.read_active().unwrap(),active);
    let cold=node_meta_observe(&reopened,image.as_deref());
    assert_eq!(live,cold);
    println!("HIA_NODE_METADATA {}",if image.is_some() {"live+cold-paired"} else {"original-live+cold"});
}
