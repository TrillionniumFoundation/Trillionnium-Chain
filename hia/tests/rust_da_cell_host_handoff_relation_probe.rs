
#[cfg(test)]
fn hia_host_relation(
    descriptor: &CellHostHandoffDescriptorV1,
    phase: u8,
    borrowed: &[&[u8]],
) -> CellResultV1<bool> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let get = |name| std::env::var_os(name)
        .ok_or(CellErrorV1::Invalid("test original CHB1 relation tool binding"));
    let invalid = || CellErrorV1::Invalid("test original CHB1 relation response");
    let wire = descriptor.encode()?;
    let original = u16::try_from(wire.len()).map_err(|_| invalid())?;
    let mut child = Command::new(get("TRNM_TEST_CHB1_RELATION_PYTHON")?)
        .args(["-I","-S","-B"]).arg(get("TRNM_TEST_CHB1_RELATION_WORKER")?)
        .arg(get("TRNM_TEST_CHB1_RELATION_IMAGE")?).arg(get("TRNM_TEST_CHB1_RELATION_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
    let sent = child.stdin.take().ok_or_else(invalid).and_then(|mut stdin| -> CellResultV1<()> {
        stdin.write_all(&[phase])?;
        stdin.write_all(&original.to_be_bytes())?;
        stdin.write_all(&wire)?;
        for field in borrowed { stdin.write_all(field)?; }
        Ok(())
    });
    let result = child.wait_with_output()?;
    sent?;
    require(result.status.success() && result.stderr.is_empty(), "test CHB1 native relation tool failure")?;
    let allowed = match result.stdout.as_slice() {
        [0] => true,
        [1] => false,
        _ => return Err(invalid()),
    };
    println!("HIA_CHB1_RELATION {} {}",phase,u8::from(allowed));
    Ok(allowed)
}
