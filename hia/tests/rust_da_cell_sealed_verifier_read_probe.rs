#[cfg(test)]
fn hia_read_one_original_verifier_block(
    file: &File, target: &mut [u8], offset: u64, extent: u64,
) -> io::Result<()> {
    use std::os::unix::fs::MetadataExt;
    use std::process::{Command, Stdio};
    let Some(image) = std::env::var_os("TRNM_TEST_VERIFIER_READ_IMAGE") else {
        return file.read_exact_at(target, offset);
    };
    let invalid = || io::Error::other("test native original verifier exact read");
    if !(1..=196608).contains(&extent) || offset >= extent || offset % 65536 != 0
        || target.len() as u64 != (extent-offset).min(65536) {
        return Err(invalid());
    }
    let witness = || -> io::Result<_> {
        let v = file.metadata()?;
        Ok((v.dev(),v.ino(),v.mode(),v.len(),v.nlink(),
            fcntl_get_seals(file).map_err(io::Error::from)?,
            (&*file).stream_position()?))
    };
    let old = witness()?;
    let mut frame = [0u8; 56];
    frame[..8].copy_from_slice(b"CSV1\0\0\0\0");
    for (dst, val) in frame[8..].chunks_exact_mut(8)
        .zip([old.0,old.1,extent,old.6,offset,target.len() as u64]) {
        dst.copy_from_slice(&val.to_le_bytes());
    }
    let (reader, mut writer) = io::pipe()?;
    writer.write_all(&frame)?;
    drop(writer);
    let result = Command::new(image).env_clear().stdin(Stdio::from(file.try_clone()?))
        .stderr(Stdio::from(reader)).output()?;
    if !result.stderr.is_empty() || witness()? != old {
        return Err(invalid());
    }
    match result.status.code() {
        Some(0) if result.stdout.len() == target.len() => (),
        Some(75) if result.stdout.is_empty() => return Err(io::ErrorKind::UnexpectedEof.into()),
        Some(errno @ 129..=255) if result.stdout.is_empty() =>
            return Err(io::Error::from_raw_os_error(errno - 128)),
        _ => return Err(invalid()),
    }
    target.copy_from_slice(&result.stdout);
    println!("HIA_SEALED_VERIFIER_READ {} {} {} {} {} {}",
             old.0,old.1,extent,old.6,offset,target.len());
    Ok(())
}
