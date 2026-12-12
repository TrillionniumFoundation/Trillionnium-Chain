#[cfg(test)]
fn hia_sealed_digest_dispatch(file: &File, declared: &CellClosureFileV1, deadline: Instant,
                              cancelled: &AtomicBool) -> CellResultV1<[u8;64]> {
    if std::env::var_os("TRNM_TEST_SEALED_DIGEST_IMAGE").is_some()
        || std::env::var_os("TRNM_TEST_SEALED_STREAM_WORKER").is_some() {
        verify_sealed_member_native_test(file,declared,deadline,cancelled)
    } else {
        verify_sealed_member(file,declared,deadline,cancelled)
    }
}

#[cfg(test)]
fn hia_sealed_digest_block(
    raw: &[u8], declared: &CellClosureFileV1, offset: u64,
) -> CellResultV1<([u8;32],[u8;64])> {
    use std::process::{Command,Stdio};
    let image = std::env::var_os("TRNM_TEST_SEALED_DIGEST_IMAGE").unwrap();
    require(offset==0 && raw.len() as u64 == declared.payload_bytes &&
        (1..=65_536).contains(&raw.len()), "test bounded sealed digest extent")?;
    let python = std::env::var_os("TRNM_TEST_SEALED_DIGEST_PYTHON").unwrap();
    let worker = std::env::var_os("TRNM_TEST_SEALED_DIGEST_WORKER").unwrap();
    let sha = std::env::var_os("TRNM_TEST_SEALED_DIGEST_IMAGE_SHA").unwrap();
    let mut child = Command::new(python).env_clear().args(["-I","-S","-B"])
        .arg(worker).arg(image).arg(sha)
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
    let mut pipe = child.stdin.take().unwrap();
    let delivered = pipe.write_all(&declared.payload_bytes.to_le_bytes()).and_then(|()|pipe.write_all(raw));
    drop(pipe);
    let outcome = child.wait_with_output()?;
    delivered?;
    require(outcome.status.success() && outcome.stderr.is_empty() && outcome.stdout.len()==96,
            "test native sealed digest image response")?;
    let h256:[u8;32] = outcome.stdout[..32].try_into().unwrap();
    let h512:[u8;64] = outcome.stdout[32..].try_into().unwrap();
    println!("HIA_SEALED_DIGEST {} {}",declared.payload_bytes,u8::from(h256 == declared.payload_sha256));
    Ok((h256,h512))
}
