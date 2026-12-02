#[cfg(test)]
fn hia_rewind_original_copy(file: &File, extent: u64) -> CellResultV1<bool> {
    use std::os::unix::fs::MetadataExt;
    use std::process::{Command, Stdio};
    let Some(image) = std::env::var_os("TRNM_TEST_SEALED_REWIND_IMAGE") else {
        return Ok(false);
    };
    let original = file.metadata()?;
    require((1..=1048576).contains(&extent) && original.len() == extent
        && (&*file).stream_position()? == extent,
        "test bounded original held rewind extent")?;
    let mut child = Command::new(image)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::from(file.try_clone()?))
        .stderr(Stdio::piped())
        .spawn()?;
    let sent = child.stdin.take().ok_or(CellErrorV1::Invalid("test native rewind stdin"))
        .and_then(|mut pipe| -> CellResultV1<()> {
            pipe.write_all(b"CSR1\0\0\0\0")?;
            for word in [original.dev(), original.ino(), extent] {
                pipe.write_all(&word.to_le_bytes())?;
            }
            Ok(())
        });
    let result = child.wait_with_output()?;
    sent?;
    require(result.stdout.is_empty() && result.stderr.is_empty(),
            "test native held rewind unexpected output")?;
    match result.status.code() {
        Some(0) => (),
        Some(errno @ 129..=255) => return Err(io::Error::from_raw_os_error(errno - 128).into()),
        _ => return Err(CellErrorV1::Invalid("test native held rewind refused")),
    }
    let after = file.metadata()?;
    require(
        (after.dev(), after.ino(), after.nlink(), after.len(), after.mode())
            == (original.dev(), original.ino(), original.nlink(), extent, 0o100400)
            && (&*file).stream_position()? == 0
            && fcntl_get_seals(file).map_err(io::Error::from)? == required_seals(),
        "test native rewind did not retain original sealed description",
    )?;
    println!("HIA_SEALED_REWIND {} {} {} 0", original.dev(), original.ino(), extent);
    Ok(true)
}
