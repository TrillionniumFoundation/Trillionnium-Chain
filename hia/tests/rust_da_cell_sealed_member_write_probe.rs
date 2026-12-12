#[cfg(test)]
fn hia_write_actual_copy_block(file: &File, block: &[u8], written: u64)
    -> CellResultV1<bool>
{
    use std::os::unix::fs::MetadataExt;
    use std::process::{Command, Stdio};
    let Some(image) = std::env::var_os("TRNM_TEST_SEALED_WRITE_IMAGE") else {
        return Ok(false);
    };
    let n = block.len() as u64;
    require(n != 0 && n <= 65536 && n <= 1048576u64.saturating_sub(written),
            "test bounded original copy block")?;
    let original = file.metadata()?;
    require(original.len() == written && (&*file).stream_position()? == written,
            "test original copy cursor before native write")?;
    let mut child = Command::new(image)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::from(file.try_clone()?))
        .stderr(Stdio::piped())
        .spawn()?;
    let sent = child.stdin.take().ok_or(CellErrorV1::Invalid("test native copy stdin"))
        .and_then(|mut pipe| -> CellResultV1<()> {
            pipe.write_all(b"CSW1\0\0\0\0")?;
            for word in [written, n, original.dev(), original.ino()] {
                pipe.write_all(&word.to_le_bytes())?;
            }
            pipe.write_all(block)?;
            Ok(())
        });
    let result = child.wait_with_output()?;
    sent?;
    require(result.status.success() && result.stdout.is_empty() && result.stderr.is_empty(),
            "test native sealed copy write refused")?;
    let final_meta = file.metadata()?;
    require((final_meta.dev(), final_meta.ino(), final_meta.mode(), final_meta.nlink())
            == (original.dev(), original.ino(), original.mode(), original.nlink())
        && final_meta.len() == written + n && (&*file).stream_position()? == written + n,
        "test native write did not advance exact original copy description")?;
    println!("HIA_SEALED_WRITE {} {} {}", written, n, written + n);
    Ok(true)
}
