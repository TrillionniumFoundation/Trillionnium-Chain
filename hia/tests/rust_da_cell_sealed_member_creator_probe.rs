fn creator_description(file: &File) -> Vec<u8> {
    let m = file.metadata().unwrap();
    let seals = fcntl_get_seals(file).unwrap().bits();
    let mut b = Vec::with_capacity(40);
    b.extend_from_slice(&m.dev().to_le_bytes());
    b.extend_from_slice(&m.ino().to_le_bytes());
    b.extend_from_slice(&m.len().to_le_bytes());
    b.extend_from_slice(&m.mode().to_le_bytes());
    b.extend_from_slice(&seals.to_le_bytes());
    b.extend_from_slice(&m.uid().to_le_bytes());
    b.extend_from_slice(&m.gid().to_le_bytes());
    b
}

fn creator_principal() -> [u32; 4] {
    use rustix::process::{getuid, geteuid, getgid, getegid};
    [getuid().as_raw(),geteuid().as_raw(),getgid().as_raw(),getegid().as_raw()]
}

fn creator_hex(raw: &[u8]) -> String {
    raw.iter().map(|b| format!("{b:02x}")).collect()
}

fn creator_parser_contracts(closure: &CellReleaseClosureV1)
    -> (CellModelReleaseRootV1, CellTensorContractV1, CellTensorContractV1)
{
    let root = CellModelReleaseRootV1::new(closure.clone(), vec![]).unwrap();
    let good = CellTensorContractV1::new(root.id(), [(0, 3), (1, ELEMENTS)].into_iter()
        .map(|(file_index, count)| CellTensorFileV1 {
            file_index, tensors: vec![CellTensorSpecV1 {
                name: "weights".into(), dtype: CellTensorDTypeV1::F32, shape: vec![count as u64],
            }],
        }).collect()).unwrap();
    let mut bad_files = good.files().to_vec();
    bad_files[1].tensors[0].shape[0] += 1;
    let bad = CellTensorContractV1::new(root.id(), bad_files).unwrap();
    (root, good, bad)
}

fn creator_parser_check<R: Read + Seek>(
    root: &CellModelReleaseRootV1, good: &CellTensorContractV1, bad: &CellTensorContractV1,
    accepted: &mut R, rejected: &mut R,
) -> (CellTensorReadbackV1, u64) {
    let readback = good.verify_reader(root, good.id(), 1, accepted, deadline()).unwrap();
    assert!(matches!(bad.verify_reader(root, bad.id(), 1, rejected, deadline()),
                     Err(CellErrorV1::Invalid("tensor roster metadata"))));
    (readback, rejected.stream_position().unwrap())
}

fn creator_parser_record(accepted: CellTensorReadbackV1, rejected: u64) -> String {
    format!("{} {} {} {} {} {} {}",
            creator_hex(&accepted.contract_id), creator_hex(&accepted.model_root),
            accepted.file_index, accepted.tensor_count, accepted.payload_bytes,
            creator_hex(&accepted.payload_sha256), rejected)
}

#[test]
fn hia_creator_original_verifier() {
    // fd0 is the open description passed by the native child across exec.
    // Use a private borrowed duplicate with normal CLOEXEC; never reopen.
    let input = io::stdin();
    assert!(!fcntl_getfd(input.as_fd()).unwrap().contains(FdFlags::CLOEXEC));
    let file = File::from(input.as_fd().try_clone_to_owned().unwrap());
    assert!(fcntl_getfd(&file).unwrap().contains(FdFlags::CLOEXEC));
    let before = creator_description(&file);
    let offset = || rustix::fs::seek(&file, rustix::fs::SeekFrom::Current(0)).unwrap();
    assert_eq!(offset(),0);
    assert_eq!(fcntl_get_seals(&file).unwrap(),required_seals());
    assert_eq!(file.metadata().unwrap().mode(),0o100400);
    let fixture = Fixture::new();
    let declared = &fixture.closure.files()[1];
    assert_eq!(declared.payload_bytes,32847);
    let outcome = verify_sealed_member(&file, declared, deadline(), &AtomicBool::new(false));
    let credentials = creator_principal();
    let r = credentials.iter().map(u32::to_string).collect::<Vec<_>>().join(",");
    let observed = match outcome {
        Ok(digest) => digest,
        Err(CellErrorV1::Invalid("sealed loader complete payload digest")) => {
            assert_eq!(offset(), 0);
            assert_eq!(creator_description(&file), before);
            println!("HIA_CREATOR_REJECT {} {} sealed loader complete payload digest",
                     creator_hex(&before), r);
            // Exact original rejection. The stock parser is strictly below this return.
            return;
        }
        Err(other) => panic!("unexpected original verifier error: {other}"),
    };
    assert_eq!(offset(),0);
    assert_eq!(creator_description(&file),before);
    println!("HIA_CREATOR_VERIFY {} {} {}", creator_hex(&before),r,creator_hex(&observed));
    let (root, good, bad) = creator_parser_contracts(&fixture.closure);
    for (stock, image) in [
        ("direct", env!("TRNM_TEST_M09_CREATOR_READER_DIRECT")),
        ("selfhost", env!("TRNM_TEST_M09_CREATOR_READER_SELFHOST")),
    ] {
        let loan = || HiaDemandReader {
            image: std::ffi::OsStr::new(image), file: &file, extent: declared.payload_bytes,
            position: 0, reads: Vec::new(),
        };
        let mut accepted = loan();
        let mut rejected = loan();
        let (readback, refusal_position) = creator_parser_check(
            &root, &good, &bad, &mut accepted, &mut rejected);
        let mut expected = vec![(0,8,8,8), (8,67,67,67)];
        let mut remaining = 32847usize - 75;
        while remaining > 0 {
            let result = remaining.min(4096);
            expected.push(((32847-remaining) as u64, remaining, result, result));
            remaining -= result;
        }
        expected.push((32847,1,1,0));
        assert_eq!(accepted.reads, expected);
        assert_eq!(rejected.reads, expected[..2]);
        assert_eq!(refusal_position,75);
        assert_eq!(offset(),0);
        assert_eq!(creator_description(&file),before);
        assert_eq!(creator_principal(),credentials);
        println!("HIA_CREATOR_TENSOR {stock} {}", creator_parser_record(readback, refusal_position));
    }
}

fn creator_control_file(byte_source: &File, extent: u64, mode: Mode, seals: SealFlags,
                        mismatch: bool) -> File {
    let test_file = File::from(memfd_create("trnm-cell-creator-refusal-fixture",
        MemfdFlags::CLOEXEC | MemfdFlags::ALLOW_SEALING | MemfdFlags::NOEXEC_SEAL).unwrap());
    test_file.set_len(extent).unwrap();
    if mismatch {
        // The frozen original pre-seal test changes this one same byte.
        let mut buffer = [0u8; 4096];
        let mut offset = 0;
        while offset < extent {
            let n = (extent-offset).min(buffer.len() as u64) as usize;
            byte_source.read_exact_at(&mut buffer[..n],offset).unwrap();
            if offset == 0 {
                assert_ne!(buffer[0],b'!');
                buffer[0]=b'!';
            }
            test_file.write_all_at(&buffer[..n],offset).unwrap();
            offset += n as u64;
        }
    }
    fchmod(&test_file,mode).unwrap();
    fcntl_add_seals(&test_file,seals).unwrap();
    test_file
}

fn creator_run_image(image: &std::ffi::OsStr, source: &File) -> std::process::Output {
    let executable = File::open(std::env::current_exe().unwrap()).unwrap();
    let target = executable.metadata().unwrap();
    assert!(target.is_file() && target.mode() & 0o6000 == 0);
    Command::new(image).env_clear().stdin(Stdio::from(source.try_clone().unwrap()))
        .stderr(Stdio::from(executable)).output().unwrap()
}

fn creator_refusal_controls(image: &std::ffi::OsStr, source: &File, principal: &str) {
    let bad_bytes = creator_control_file(source, 32847, Mode::RUSR, required_seals(), true);
    let source_meta = creator_description(&bad_bytes);
    let source_offset = || rustix::fs::seek(&bad_bytes,rustix::fs::SeekFrom::Current(0)).unwrap();
    assert_eq!(source_offset(),0);
    let failed = creator_run_image(image,&bad_bytes);
    assert!(failed.status.success() && failed.stderr.is_empty());
    let (native, receipt) = failed.stdout.split_at(40);
    assert_ne!(&native[..16],&source_meta[..16]);
    assert_eq!(&native[16..],&source_meta[16..]);
    let text = std::str::from_utf8(receipt).unwrap();
    assert!(text.contains("1 passed; 0 failed"));
    let [line] = text.lines().filter_map(|x| x.split_once("HIA_CREATOR_REJECT ").map(|(_,body)| body))
        .collect::<Vec<_>>().try_into().unwrap();
    assert_eq!(line,format!("{} {} sealed loader complete payload digest",creator_hex(native),principal));
    assert!(!text.contains("HIA_CREATOR_VERIFY ") && !text.contains("HIA_CREATOR_TENSOR "));
    assert_eq!(source_offset(),0);
    assert_eq!(creator_description(&bad_bytes),source_meta);
    for (extent,mode,seals) in [
        (32846,Mode::RUSR,required_seals()),
        (32847,Mode::RUSR | Mode::WUSR,required_seals()),
        (32847,Mode::RUSR,required_seals() & !SealFlags::SEAL),
    ] {
        let invalid = creator_control_file(source,extent,mode,seals,false);
        let before = creator_description(&invalid);
        let refuse = creator_run_image(image,&invalid);
        assert_eq!(refuse.status.code(),Some(74));
        assert!(refuse.stdout.is_empty() && refuse.stderr.is_empty());
        assert_eq!(creator_description(&invalid),before);
        assert_eq!(rustix::fs::seek(&invalid,rustix::fs::SeekFrom::Current(0)).unwrap(),0);
    }
}

fn observe_hia_memfd_creator(bundle: &CellSealedLoaderBundleV1<'_>) {
    for (stock,var) in [("direct","TRNM_TEST_M09_CREATOR_DIRECT"),
                        ("selfhost","TRNM_TEST_M09_CREATOR_SELFHOST")] {
        let Some(path) = std::env::var_os(var) else { continue };
        let source = bundle.file("base/model.safetensors", CellFileRoleV1::Base).unwrap();
        let file = File::from(source.as_fd().try_clone_to_owned().unwrap());
        let original = creator_description(&file);
        let original_offset = || rustix::fs::seek(&file, rustix::fs::SeekFrom::Current(0)).unwrap();
        assert_eq!(original_offset(),0);
        let (tensor_root, good, bad) = creator_parser_contracts(bundle.closure());
        let mut accepted = bundle.file("base/model.safetensors", CellFileRoleV1::Base).unwrap();
        let mut rejected = bundle.file("base/model.safetensors", CellFileRoleV1::Base).unwrap();
        let (readback, refusal_position) = creator_parser_check(
            &tensor_root, &good, &bad, &mut accepted, &mut rejected);
        let expected_tensor = creator_parser_record(readback, refusal_position);
        let before = creator_principal();
        let out = creator_run_image(&path,&file);
        assert!(out.status.success() && out.stderr.is_empty(),
                "creator failed {:?} {:?}",out.status,String::from_utf8_lossy(&out.stdout));
        let (receipt,raw) = out.stdout.split_at(40);
        assert_ne!(&receipt[..16],&original[..16]);
        assert_eq!(&receipt[16..],&original[16..]);
        let text = std::str::from_utf8(raw).unwrap();
        assert!(text.contains("1 passed; 0 failed"));
        let [line] = text.lines().filter_map(|x| x.split_once("HIA_CREATOR_VERIFY ").map(|(_, body)| body))
            .collect::<Vec<_>>().try_into().unwrap();
        let principal = before.iter().map(u32::to_string).collect::<Vec<_>>().join(",");
        assert_eq!(line,format!("{} {} {}",creator_hex(receipt),principal,creator_hex(&source.payload_sha512())));
        let tensor_rows = text.lines()
            .filter_map(|x| x.split_once("HIA_CREATOR_TENSOR ").map(|(_, body)| body))
            .collect::<Vec<_>>();
        assert_eq!(tensor_rows, [format!("direct {expected_tensor}"), format!("selfhost {expected_tensor}")]);
        creator_refusal_controls(&path,&file,&principal);
        assert_eq!(creator_principal(),before);
        assert_eq!(original_offset(),0);
        assert_eq!(creator_description(&file),original);
        println!("HIA_CREATOR_REFUSALS {stock} digest mode seals extent");
        println!("HIA_CREATOR_CASE {stock} {} {}",source.payload_bytes(),creator_hex(&source.payload_sha512()));
        println!("HIA_CREATOR_TENSOR_CASE {stock} {expected_tensor}");
    }
}
