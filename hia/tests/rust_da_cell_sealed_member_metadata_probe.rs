#[cfg(test)]
fn observe_hia_sealed_metadata(file: &File, declared: &CellClosureFileV1, sealed: bool) {
    use std::{os::unix::fs::MetadataExt, process::{Command, Stdio}};
    let capture = || {
        let meta = file.metadata().unwrap();
        let seals = fcntl_get_seals(file).unwrap().bits();
        let offset = rustix::fs::seek(file, rustix::fs::SeekFrom::Current(0)).unwrap();
        let mut bytes = Vec::with_capacity(32);
        bytes.extend_from_slice(&meta.dev().to_le_bytes());
        bytes.extend_from_slice(&meta.ino().to_le_bytes());
        bytes.extend_from_slice(&meta.len().to_le_bytes());
        bytes.extend_from_slice(&meta.mode().to_le_bytes());
        bytes.extend_from_slice(&seals.to_le_bytes());
        (bytes, offset)
    };
    for (label, name) in [("direct", "TRNM_TEST_M09_METADATA_DIRECT"),
                          ("selfhost", "TRNM_TEST_M09_METADATA_SELFHOST")] {
        let Some(path) = std::env::var_os(name) else { continue };
        let before = capture();
        assert_eq!(before.1, declared.payload_bytes);
        let original = file.as_fd().try_clone_to_owned().unwrap();
        let child = Command::new(path).env_clear().stdin(Stdio::from(original)).output().unwrap();
        assert!(child.status.success() && child.stderr.is_empty());
        assert_eq!(child.stdout, before.0);
        assert_eq!(capture(), before);
        let bytes: String = child.stdout.iter().map(|b| format!("{b:02x}")).collect();
        println!("HIA_MEMFD_META {label} {} {} {} {bytes}",
                 u8::from(sealed), declared.payload_bytes, before.1);
    }
}
