// Exact original Node fixtures call the additional isolated native lock.
#[test]
fn private_native_owner_lock_mutual_exclusion_and_release() {
    use std::io::{Read, Write};
    use std::process::{Command, Stdio};
    let path = tempfile::tempdir().unwrap();
    let image = std::env::var_os("TRNM_TEST_NODE_FIXED_LOCK_IMAGE").unwrap();
    let settings = Settings::development(Some(1)).unwrap();
    let node = Node::open(path.path(), settings.clone(), 2).unwrap();
    let active = node.read_active().unwrap();
    let owner = node.owner.metadata().unwrap();
    let control = || {
        let mut cmd = Command::new(&image);
        cmd.current_dir(path.path()).env_clear()
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        cmd
    };
    let refused = control().output().unwrap();
    assert_eq!(refused.status.code(), Some(73));
    assert!(refused.stdout.is_empty() && refused.stderr.is_empty());
    assert_eq!(node.read_active().unwrap(), active);
    node.namespace().unwrap();
    drop(node);
    let mut child = control().spawn().unwrap();
    let mut start = [0;4];
    child.stdout.as_mut().unwrap().read_exact(&mut start).unwrap();
    assert_eq!(&start, b"OLK1");
    let denied = Node::open(path.path(), settings.clone(), 2).err().unwrap();
    assert_eq!(denied.to_string(), "WRITER_BUSY");
    // A second isolated contender must also never receive an OLK1 marker.
    let competing = control().output().unwrap();
    assert_eq!(competing.status.code(), Some(73));
    assert!(competing.stdout.is_empty() && competing.stderr.is_empty());
    child.stdin.take().unwrap().write_all(b"R").unwrap();
    let released = child.wait_with_output().unwrap();
    assert_eq!(released.status.code(), Some(0));
    assert_eq!((&released.stdout[..], &released.stderr[..]), (&b"REL1"[..], &b""[..]));
    let cold = Node::open(path.path(), settings, 2).unwrap();
    assert_eq!(cold.read_active().unwrap(), active);
    cold.namespace().unwrap();
    let new = cold.owner.metadata().unwrap();
    use std::os::unix::fs::MetadataExt;
    assert_eq!((owner.dev(), owner.ino(), owner.nlink()), (new.dev(), new.ino(), 1));
    assert_eq!(std::fs::metadata(path.path().join("owner.lock")).unwrap().len(), 0);
    println!("HIA_FIXED_NODE_LOCK original-held-native-refuses native-held-original-refuses native-held-native-refuses original-cold-reacquires");
}
