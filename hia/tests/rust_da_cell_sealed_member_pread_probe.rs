fn observe_hia_physical_pread(bundle: &CellSealedLoaderBundleV1<'_>) {
    for (stock, var) in [("direct", "TRNM_TEST_M09_PREAD_DIRECT"),
                         ("selfhost", "TRNM_TEST_M09_PREAD_SELFHOST")] {
        let Some(image) = std::env::var_os(var) else { continue };
        let mut borrowed = bundle.file("base/model.safetensors", CellFileRoleV1::Base).unwrap();
        let owned = File::from(borrowed.as_fd().try_clone_to_owned().unwrap());
        let extent = borrowed.payload_bytes();
        assert!((CHUNK_BYTES as u64 + 13..=65_536).contains(&extent));
        let observe = || (
            rustix::fs::seek(&owned, rustix::fs::SeekFrom::Current(0)).unwrap(),
            fcntl_get_seals(&owned).unwrap().bits(),
            owned.metadata().unwrap(),
        );
        let (offset, seals, metadata) = observe();
        assert_eq!(offset, 0);
        let mut expected = Vec::with_capacity(72);
        for (position, count) in [(CHUNK_BYTES as u64 - 3, 16), (extent-3, 3), (extent, 0)] {
            assert_eq!(borrowed.seek(SeekFrom::Start(position)).unwrap(), position);
            let mut raw = [0xa5; 16];
            let read = borrowed.read(&mut raw).unwrap();
            assert_eq!(read, count);
            assert!(raw[count..].iter().all(|b| *b==0xa5));
            assert_eq!(borrowed.stream_position().unwrap(), position+read as u64);
            assert_eq!(observe().0, offset);
            expected.extend_from_slice(&(read as u64).to_le_bytes());
            expected.extend_from_slice(&raw);
        }
        let input = owned.try_clone().unwrap();
        let child = Command::new(image).env_clear().stdin(Stdio::from(input)).output().unwrap();
        assert!(child.status.success() && child.stderr.is_empty());
        assert_eq!(child.stdout, expected);
        let (after, after_seals, after_metadata) = observe();
        assert_eq!((after, after_seals), (offset, seals));
        assert_eq!((after_metadata.dev(), after_metadata.ino(), after_metadata.mode(), after_metadata.len()),
                   (metadata.dev(), metadata.ino(), metadata.mode(), metadata.len()));
        let result: String = child.stdout.iter().map(|b| format!("{b:02x}")).collect();
        println!("HIA_M09_PREAD {stock} {extent} {offset} {after} {result}");
    }
}
