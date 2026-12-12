#[cfg(test)]
impl CellSealedLoaderFileV1<'_> {
    fn observe_hia_record(&self, op: u8, before: u64, arg: i128, got: u64, status: u8, outcome: u64) {
        use std::os::unix::fs::MetadataExt;
        let metadata = self.file.metadata().unwrap();
        let shared_offset = rustix::fs::seek(self.file, rustix::fs::SeekFrom::Current(0)).unwrap();
        println!(
            "HIA_CURSOR {} {} {} {} {} {} {} {} {} {}",
            op, before, self.declared.payload_bytes, arg, got, status, outcome,
            metadata.dev(), metadata.ino(), shared_offset,
        );
    }

    fn observe_hia_read(&self, requested: usize, planned: usize, got: usize, before: u64) {
        self.observe_hia_record(3, before, requested as i128, 0, 0, planned as u64);
        self.observe_hia_record(4, before, requested as i128, got as u64, 0, self.position);
    }

    fn observe_hia_seek(&self, from: SeekFrom, result: Option<u64>) {
        let (op, arg) = match from {
            SeekFrom::Start(x) => (0, i128::from(x)),
            SeekFrom::Current(x) => (1, i128::from(x)),
            SeekFrom::End(x) => (2, i128::from(x)),
        };
        self.observe_hia_record(op, self.position, arg, 0, u8::from(result.is_none()), result.unwrap_or(0));
    }
}
