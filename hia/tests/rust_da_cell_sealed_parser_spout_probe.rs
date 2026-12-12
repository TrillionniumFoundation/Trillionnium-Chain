struct HiaSpoutCursor<'a> {
    inner: io::Cursor<&'a [u8]>,
    bytes_read: usize,
    eof: usize,
}

impl<'a> HiaSpoutCursor<'a> {
    fn new(bytes: &'a [u8]) -> Self {
        Self { inner: io::Cursor::new(bytes), bytes_read: 0, eof: 0 }
    }
}

impl Read for HiaSpoutCursor<'_> {
    fn read(&mut self, dst: &mut [u8]) -> io::Result<usize> {
        let n = self.inner.read(dst)?;
        self.bytes_read += n;
        if n == 0 && !dst.is_empty() { self.eof += 1; }
        Ok(n)
    }
}

impl Seek for HiaSpoutCursor<'_> {
    fn seek(&mut self, pos: SeekFrom) -> io::Result<u64> {
        self.inner.seek(pos)
    }
}

fn observe_hia_sealed_parser_spout(
    bundle: &CellSealedLoaderBundleV1<'_>,
    root: &CellModelReleaseRootV1,
    contract: &CellTensorContractV1,
    index: usize,
    old: &CellTensorReadbackV1,
    original_payload: &[u8],
) {
    let declared = &root.closure().files()[index];
    for (stock, var) in [("direct", "TRNM_TEST_M09_PARSER_DIRECT"),
                         ("selfhost", "TRNM_TEST_M09_PARSER_SELFHOST")] {
        let Some(image) = std::env::var_os(var) else { continue };
        let original = bundle.file(&declared.path, declared.role).unwrap();
        let own = File::from(original.as_fd().try_clone_to_owned().unwrap());
        let witness = || {
            let stat = own.metadata().unwrap();
            (stat.dev(), stat.ino(), stat.mode(), stat.len(), fcntl_get_seals(&own).unwrap().bits(),
             rustix::fs::seek(&own, rustix::fs::SeekFrom::Current(0)).unwrap())
        };
        let before = witness();
        assert_eq!(before.3, declared.payload_bytes);
        assert_eq!(before.5, 0);
        let child = Command::new(image).env_clear().stdin(Stdio::from(own.try_clone().unwrap()))
            .output().unwrap();
        assert!(child.status.success() && child.stderr.is_empty());
        assert_eq!(witness(), before);
        assert_eq!(child.stdout, original_payload);
        // The new reader's only source is stdout returned by the sealed positional reader.
        let mut accepted = HiaSpoutCursor::new(&child.stdout);
        let got = contract.verify_reader(root, contract.id(), index as u16, &mut accepted, deadline()).unwrap();
        assert_eq!(&got, old);
        assert_eq!((accepted.bytes_read, accepted.eof), (original_payload.len(), 1));
        let mut other = contract.files().to_vec();
        other[index].tensors[0].shape[0] += 1;
        let reject = CellTensorContractV1::new(root.id(), other).unwrap();
        let mut old_reader = bundle.file(&declared.path, declared.role).unwrap();
        let old_err = reject.verify_reader(root, reject.id(), index as u16, &mut old_reader, deadline()).unwrap_err();
        let mut refused = HiaSpoutCursor::new(&child.stdout);
        let new_err = reject.verify_reader(root, reject.id(), index as u16, &mut refused, deadline()).unwrap_err();
        assert!(matches!((old_err, new_err), (CellErrorV1::Invalid("tensor roster metadata"),
                                             CellErrorV1::Invalid("tensor roster metadata"))));
        assert!(refused.bytes_read > 8 && refused.bytes_read < original_payload.len());
        assert_eq!(refused.eof, 0);
        assert_eq!(witness(), before);
        let digest: String = got.payload_sha256.iter().map(|b| format!("{b:02x}")).collect();
        println!("HIA_M09_SPOUT {stock} {index} {} {} {} {} {digest}",
                 before.3, before.5, accepted.bytes_read, refused.bytes_read);
    }
}
