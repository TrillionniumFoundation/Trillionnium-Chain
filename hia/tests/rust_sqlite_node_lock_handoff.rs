// Disposable test-only instrumentation of original Node::open.
use std::os::fd::AsRawFd as HandoffFd;
use std::os::unix::fs::MetadataExt as HandoffMetadata;

fn inherited_flock(file: &std::fs::File) -> bool {
    let info = std::fs::read_to_string(format!("/proc/self/fdinfo/{}", file.as_raw_fd())).unwrap();
    let records: Vec<_> = info.lines().filter(|line| line.starts_with("lock:")).collect();
    if records.is_empty() {
        return false;
    }
    assert_eq!(records.len(), 1);
    let fields: Vec<_> = records[0].split_whitespace().collect();
    assert_eq!(&fields[2..5], &["FLOCK", "ADVISORY", "WRITE"]);
    true
}

#[derive(Clone, Copy)]
enum TestLockReceipt { Exact, Missing, Other }
thread_local! {
    static TEST_LOCK_RECEIPT: std::cell::Cell<TestLockReceipt> =
        const { std::cell::Cell::new(TestLockReceipt::Exact) };
}

pub(super) fn compare_inherited_node_lock(file: &std::fs::File, directory: &std::path::Path) -> Result<()> {
    let Some(image) = std::env::var_os("TRNM_TEST_NODE_INHERITED_LOCK_IMAGE") else {
        return Ok(());
    };
    use std::process::{Command, Stdio};
    // This is the original file description immediately after open and
    // before the original lock call: owned once, never reopened for HIA.
    assert!(!inherited_flock(file));
    let clone = file.try_clone().unwrap();
    let result = Command::new(image).current_dir(directory).env_clear()
        .stdin(Stdio::from(clone)).output().unwrap();
    if result.status.code() == Some(73) {
        assert!(result.stdout.is_empty() && result.stderr.is_empty());
        assert!(!inherited_flock(file));
        println!("HIA_INHERITED_OWNER native-busy");
        return Err(Error::from("WRITER_BUSY"));
    }
    assert!(result.status.success() && result.stderr.is_empty(), "{result:?}");
    assert_eq!(result.stdout, b"OLF1");
    // The child already terminated. Only the original retained open file
    // description keeps the HIA-acquired lock alive.
    assert!(inherited_flock(file));
    let unrelated = std::fs::File::open(directory.join("owner.lock")).unwrap();
    assert!(unrelated.try_lock_exclusive().is_err());
    let observed = TEST_LOCK_RECEIPT.with(|mode| match mode.get() {
        TestLockReceipt::Exact => result.stdout.as_slice(),
        TestLockReceipt::Missing => &[],
        TestLockReceipt::Other => b"OLF0",
    });
    if observed != b"OLF1" {
        println!("HIA_INHERITED_OWNER refused-receipt-with-real-held-lock");
        return Err(Error::from("PRIVATE_NATIVE_OWNER_RECEIPT"));
    }
    println!("HIA_INHERITED_OWNER held-before-original-flock");
    Ok(())
}

#[test]
fn private_original_node_lock_uses_retained_hia_open_description() {
    let root = tempfile::tempdir().unwrap();
    let settings = Settings::development(Some(1)).unwrap();
    let warm = Node::open(root.path(), settings.clone(), 2).unwrap();
    let active = warm.read_active().unwrap();
    let identity = warm.owner.metadata().unwrap();
    assert!(inherited_flock(&warm.owner));
    let refused = Node::open(root.path(), settings.clone(), 2).err().unwrap();
    assert_eq!(refused.to_string(), "WRITER_BUSY");
    assert_eq!(warm.read_active().unwrap(), active);
    let db_identity = warm.database_id;
    drop(warm);
    let lock_path = root.path().join("owner.lock");
    let db_path = root.path().join("native.sqlite");
    let closed = std::fs::read(&db_path).unwrap();
    assert!(!closed.is_empty());
    for control in [TestLockReceipt::Missing, TestLockReceipt::Other] {
        TEST_LOCK_RECEIPT.with(|mode| mode.set(control));
        let error = Node::open(root.path(), settings.clone(), 2).err().unwrap();
        TEST_LOCK_RECEIPT.with(|mode| mode.set(TestLockReceipt::Exact));
        assert_eq!(error.to_string(), "PRIVATE_NATIVE_OWNER_RECEIPT");
        let fresh = std::fs::File::open(&lock_path).unwrap();
        assert!(!inherited_flock(&fresh));
        // This is a different open description. It must be able to obtain
        // the lock now, after the old Rust open failed before its own flock.
        fresh.try_lock_exclusive().unwrap();
        drop(fresh);
        assert_eq!(std::fs::read(&db_path).unwrap(), closed);
        println!("HIA_INHERITED_OWNER refused-open-released-last-description");
    }
    let cold = Node::open(root.path(), settings, 2).unwrap();
    assert_eq!(cold.read_active().unwrap(), active);
    assert_eq!(cold.database_id, db_identity);
    assert!(inherited_flock(&cold.owner));
    let after = cold.owner.metadata().unwrap();
    assert_eq!((identity.dev(), identity.ino(), identity.nlink()),
               (after.dev(), after.ino(), after.nlink()));
    drop(cold);
    let alone = std::fs::File::open(root.path().join("owner.lock")).unwrap();
    assert!(!inherited_flock(&alone));
    alone.try_lock_exclusive().unwrap();
}
