use super::*;

#[test]
fn bounded_reader_matches_original_bytes_limit_and_typed_errors() {
    use std::io::Write;
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("bounded");
    for length in [0, 1, 31, 32, 33, 8191, 8192, 8193, 1048575, 1048576] {
        let bytes: Vec<u8> = (0..length).map(|offset| (offset % 251) as u8).collect();
        std::fs::write(&path, &bytes).unwrap();
        assert_eq!(read_bounded(&path).unwrap(), bytes);
    }
    let mut file = std::fs::File::create(&path).unwrap();
    file.write_all(&vec![b'x'; 1048577]).unwrap();
    drop(file);
    let oversized = read_bounded(&path).unwrap_err();
    assert_eq!(oversized.to_string(), "worker proc input limit");
    assert!(oversized.downcast_ref::<std::io::Error>().is_none());
    let missing = read_bounded(&directory.path().join("missing")).unwrap_err();
    assert_eq!(
        missing.downcast_ref::<std::io::Error>().unwrap().kind(),
        std::io::ErrorKind::NotFound
    );
    let invalid = read_bounded(directory.path()).unwrap_err();
    assert_eq!(
        invalid
            .downcast_ref::<std::io::Error>()
            .unwrap()
            .raw_os_error(),
        Some(21)
    );
}

#[test]
fn bounded_reader_closes_owned_descriptors_and_reads_live_proc() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join("owned");
    std::fs::write(&path, b"owned reader bytes").unwrap();
    let own_descriptors = || {
        std::fs::read_dir("/proc/self/fd")
            .unwrap()
            .filter_map(|entry| {
                let entry = entry.ok()?;
                (std::fs::read_link(entry.path()).ok()? == path).then_some(entry.file_name())
            })
            .count()
    };
    assert_eq!(own_descriptors(), 0);
    for _ in 0..32 {
        assert_eq!(read_bounded(&path).unwrap(), b"owned reader bytes");
        assert_eq!(own_descriptors(), 0);
    }
    let own = getpid().as_raw_nonzero().get() as u32;
    let value = identity(own).unwrap().unwrap();
    assert_eq!(value.pid, own);
    let task = std::fs::read("/proc/thread-self/children").unwrap();
    let observed = read_bounded(Path::new("/proc/thread-self/children")).unwrap();
    assert_eq!(observed, task);
}
