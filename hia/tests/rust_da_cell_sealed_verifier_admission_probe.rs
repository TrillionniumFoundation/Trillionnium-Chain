#[cfg(test)]
fn hia_admit_original_sealed_description(file: &File, extent: u64)
    -> CellResultV1<bool>
{
    use std::process::{Command, Stdio};
    let Some(image) = std::env::var_os("TRNM_TEST_VERIFIER_ADMISSION_IMAGE") else {
        return Ok(false);
    };
    require((1..=196608).contains(&extent), "test bounded native seal admission extent")?;
    let (reader, mut writer) = io::pipe()?;
    writer.write_all(b"CSA1\0\0\0\0")?;
    writer.write_all(&extent.to_le_bytes())?;
    drop(writer);
    let result = Command::new(image).env_clear().stdin(Stdio::from(file.try_clone()?))
        .stderr(Stdio::from(reader)).output()?;
    let bad = || CellErrorV1::Invalid("test native seal admission transport");
    require(result.stderr.is_empty(), "test native seal admission unexpected stderr")?;
    match result.status.code() {
        Some(0) if result.stdout.len() == 16 => (),
        Some(73) if result.stdout.is_empty() =>
            return Err(CellErrorV1::Invalid("sealed loader kernel seals/length")),
        Some(errno @ 129..=255) if result.stdout.is_empty() =>
            return Err(io::Error::from_raw_os_error(errno - 128).into()),
        _ => return Err(bad()),
    }
    let dev = u64::from_le_bytes(result.stdout[..8].try_into().unwrap());
    let ino = u64::from_le_bytes(result.stdout[8..].try_into().unwrap());
    println!("HIA_SEALED_ADMISSION {} {} {}", dev, ino, extent);
    Ok(true)
}

#[test]
fn hia_held_admission_original_precedence() {
    use std::os::unix::fs::MetadataExt;
    let bytes = b"fixed original admission check";
    let extent = bytes.len() as u64;
    let decl = |len| CellClosureFileV1 {
        path:"fixture.bin".into(), role:CellFileRoleV1::Base, manifest:[3;32],
        payload_sha256:Sha256::digest(bytes).into(), payload_bytes:len, dependencies:vec![],
    };
    let make = || -> File {
        let mut f = File::from(memfd_create("trnm-fixture-admission",MemfdFlags::CLOEXEC
            | MemfdFlags::ALLOW_SEALING | MemfdFlags::NOEXEC_SEAL).unwrap());
        f.write_all(bytes).unwrap();
        f
    };
    let correct = make();
    fchmod(&correct,Mode::RUSR).unwrap();
    fcntl_add_seals(&correct,required_seals()).unwrap();
    let extra = make();
    fchmod(&extra,Mode::RUSR).unwrap();
    // Exercise contains(required), not an accidental equality on the active physical ABI.
    fcntl_add_seals(&extra,required_seals() | SealFlags::FUTURE_WRITE).unwrap();
    assert_eq!(fcntl_get_seals(&extra).unwrap().bits(),63);
    let wrong_mode = make();
    fcntl_add_seals(&wrong_mode,required_seals()).unwrap();
    let wrong_seals = make();
    fchmod(&wrong_seals,Mode::RUSR).unwrap();
    let device = File::open("/dev/null").unwrap();
    let mut regular = tempfile::tempfile().unwrap();
    regular.write_all(bytes).unwrap();
    fchmod(&regular,Mode::RUSR).unwrap();
    let legality = |error: CellErrorV1| match error {
        CellErrorV1::Invalid("sealed loader kernel seals/length") => (false,None),
        CellErrorV1::Io(error) => (false,error.raw_os_error()),
        other => panic!("unexpected original error {other:?}"),
    };
    for (case,file,expected) in [
        ("regular", &correct,extent), ("additional-seal",&extra,extent),
        ("wrong-length",&correct,extent+1), ("wrong-mode",&wrong_mode,extent),
        ("absent-seals",&wrong_seals,extent), ("device",&device,extent),
        ("regular-nonsealable",&regular,extent),
    ] {
        let before = file.metadata().unwrap();
        let cursor = (&*file).stream_position().ok();
        let deadline = || Instant::now()+std::time::Duration::from_secs(10);
        let d = decl(expected);
        let cancelled = AtomicBool::new(false);
        let original = verify_sealed_member(file,&d,deadline(),&cancelled);
        let native = hia_sealed_digest_dispatch(file,&d,deadline(),&cancelled);
        match (original,native) {
            (Ok(a),Ok(b)) => {
                assert!(matches!(case,"regular"|"additional-seal"));
                assert_eq!(a,b);
                println!("HIA_ADMISSION_CASE {case} same-digest");
            },
            (Err(a),Err(b)) => {
                assert!(!matches!(case,"regular"|"additional-seal"));
                let events = legality(a);
                assert_eq!(events,legality(b));
                if case != "regular-nonsealable" { assert_eq!(events,(false,None)); }
                println!("HIA_ADMISSION_CASE {case} {}",events.1.unwrap_or(0));
            },
            other => panic!("native changed old guard result for {case}: {other:?}"),
        }
        let after = file.metadata().unwrap();
        assert_eq!((before.dev(),before.ino(),before.mode(),before.len(),cursor),
                   (after.dev(),after.ino(),after.mode(),after.len(),(&*file).stream_position().ok()));
    }
}
