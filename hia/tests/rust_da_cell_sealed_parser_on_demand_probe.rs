fn demand_request(pos: u64, len: usize) -> [u8; 16] {
    let mut raw = [0; 16];
    raw[..8].copy_from_slice(&pos.to_le_bytes());
    raw[8..].copy_from_slice(&(len as u64).to_le_bytes());
    raw
}

fn demand_child(image: &std::ffi::OsStr, file: &File, request: &[u8]) -> io::Result<std::process::Output> {
    assert!(request.len() <= 17);
    let (reader, mut writer) = io::pipe()?;
    writer.write_all(request)?;
    drop(writer);
    Command::new(image).env_clear().stdin(Stdio::from(file.try_clone()?))
        .stderr(Stdio::from(reader)).output()
}

struct HiaDemandReader<'a> {
    image: &'a std::ffi::OsStr,
    file: &'a File,
    extent: u64,
    position: u64,
    reads: Vec<(u64, usize, usize, usize)>,
}

impl Read for HiaDemandReader<'_> {
    fn read(&mut self, dst: &mut [u8]) -> io::Result<usize> {
        if dst.is_empty() || self.position > self.extent { return Ok(0); }
        if self.reads.len() == 24 { return Err(io::Error::other("sealed request budget")); }
        let count = (self.extent-self.position).min(dst.len() as u64).min(4096) as usize;
        let sent = count.max(1);
        let result = demand_child(self.image, self.file, &demand_request(self.position, sent))?;
        if !result.status.success() || !result.stderr.is_empty() || result.stdout.len() != count {
            return Err(io::Error::other("sealed native positional read"));
        }
        dst[..count].copy_from_slice(&result.stdout);
        self.reads.push((self.position, dst.len(), sent, count));
        self.position += count as u64;
        Ok(count)
    }
}

impl Seek for HiaDemandReader<'_> {
    fn seek(&mut self, pos: SeekFrom) -> io::Result<u64> {
        let n = match pos {
            SeekFrom::Start(x) => i128::from(x),
            SeekFrom::Current(x) => i128::from(self.position)+i128::from(x),
            SeekFrom::End(x) => i128::from(self.extent)+i128::from(x),
        };
        self.position = u64::try_from(n).map_err(|_| io::Error::from(io::ErrorKind::InvalidInput))?;
        Ok(self.position)
    }
}

fn observe_hia_sealed_parser_demand(
    bundle: &CellSealedLoaderBundleV1<'_>, root: &CellModelReleaseRootV1,
    contract: &CellTensorContractV1, index: usize, old: &CellTensorReadbackV1,
) {
    let declared = &root.closure().files()[index];
    for (stock, var) in [("direct", "TRNM_TEST_M09_DEMAND_DIRECT"),
                         ("selfhost", "TRNM_TEST_M09_DEMAND_SELFHOST")] {
        let Some(image) = std::env::var_os(var) else { continue };
        let original = bundle.file(&declared.path, declared.role).unwrap();
        let file = File::from(original.as_fd().try_clone_to_owned().unwrap());
        let observe = || {
            let m = file.metadata().unwrap();
            (m.dev(), m.ino(), m.mode(), m.len(), fcntl_get_seals(&file).unwrap().bits(),
             rustix::fs::seek(&file, rustix::fs::SeekFrom::Current(0)).unwrap())
        };
        let before = observe();
        assert_eq!((before.3, before.5), (declared.payload_bytes,0));
        let fresh = || HiaDemandReader { image: &image, file: &file, extent: before.3,
                                         position: 0, reads: Vec::new() };
        let mut accepted = fresh();
        let got = contract.verify_reader(root, contract.id(), index as u16, &mut accepted, deadline()).unwrap();
        assert_eq!(&got,old);
        assert_eq!(observe(),before);
        assert_eq!(*accepted.reads.last().unwrap(),(before.3,1,1,0));
        assert_eq!(accepted.reads.iter().map(|x| x.3 as u64).sum::<u64>(),before.3);
        let mut files = contract.files().to_vec();
        files[index].tensors[0].shape[0] += 1;
        let mismatched = CellTensorContractV1::new(root.id(),files).unwrap();
        let mut baseline = bundle.file(&declared.path,declared.role).unwrap();
        let old_error = mismatched.verify_reader(root,mismatched.id(),index as u16,&mut baseline,deadline()).unwrap_err();
        let mut rejected = fresh();
        let new_error = mismatched.verify_reader(root,mismatched.id(),index as u16,&mut rejected,deadline()).unwrap_err();
        assert!(matches!((old_error,new_error),(CellErrorV1::Invalid("tensor roster metadata"),
                                               CellErrorV1::Invalid("tensor roster metadata"))));
        assert_eq!(rejected.reads,accepted.reads[..2]);
        assert_eq!(rejected.position,baseline.stream_position().unwrap());
        let valid = demand_request(0,8);
        let mut trailing = valid.to_vec();
        trailing.push(0);
        for request in [&valid[..15], &trailing[..], &demand_request(0,4097),
                        &demand_request(before.3+1,1), &demand_request(before.3,2),
                        &demand_request(before.3-1,2), &demand_request(0,0)] {
            let fail = demand_child(&image,&file,request).unwrap();
            assert_eq!(fail.status.code(),Some(74));
            assert!(fail.stdout.is_empty() && fail.stderr.is_empty());
        }
        assert_eq!(observe(),before);
        let rows = |r: &HiaDemandReader<'_>| r.reads.iter().map(|&(a,b,c,d)| format!("{a}:{b}:{c}:{d}"))
            .collect::<Vec<_>>().join(",");
        println!("HIA_M09_DEMAND {stock} {index} {} {} {} {}",before.3,before.5,
                 rows(&accepted),rows(&rejected));
    }
}
