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
    let observed = verify_sealed_member(&file, declared, deadline(), &AtomicBool::new(false)).unwrap();
    assert_eq!(offset(),0);
    assert_eq!(creator_description(&file),before);
    let credentials = creator_principal();
    let r = credentials.iter().map(u32::to_string).collect::<Vec<_>>().join(",");
    println!("HIA_CREATOR_VERIFY {} {} {}", creator_hex(&before),r,creator_hex(&observed));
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
        let executable = File::open(std::env::current_exe().unwrap()).unwrap();
        let target = executable.metadata().unwrap();
        assert!(target.is_file() && target.mode() & 0o6000 == 0);
        let before = creator_principal();
        let out = Command::new(path).env_clear().stdin(Stdio::from(file.try_clone().unwrap()))
            .stderr(Stdio::from(executable)).output().unwrap();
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
        assert_eq!(creator_principal(),before);
        assert_eq!(original_offset(),0);
        assert_eq!(creator_description(&file),original);
        println!("HIA_CREATOR_CASE {stock} {} {}",source.payload_bytes(),creator_hex(&source.payload_sha512()));
    }
}
