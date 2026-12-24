#[cfg(all(test, target_os = "linux"))]
fn hia_sealed_content_join(frame: &[u8]) -> CellResultV1<bool> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let get = |name| {
        std::env::var_os(name).ok_or(CellErrorV1::Invalid("native sealed join tool binding"))
    };
    let invalid = || CellErrorV1::Invalid("native sealed join tool response");
    let mut child = Command::new(get("TRNM_TEST_SEALED_JOIN_PYTHON")?)
        .args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_SEALED_JOIN_WORKER")?)
        .arg(get("TRNM_TEST_SEALED_JOIN_IMAGE")?)
        .arg(get("TRNM_TEST_SEALED_JOIN_SHA")?)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let sent = child.stdin.take().ok_or_else(invalid).and_then(|mut input| {
        input.write_all(frame).map_err(CellErrorV1::from)
    });
    let output = child.wait_with_output()?;
    sent?;
    if !output.status.success() || !output.stderr.is_empty() {
        return Err(invalid());
    }
    let same = match output.stdout.as_slice() {
        [0] => true,
        [1] => false,
        _ => return Err(invalid()),
    };
    println!("HIA_SEALED_JOIN {} {}", frame[0], u8::from(same));
    Ok(same)
}

#[cfg(all(test, target_os = "linux"))]
fn hia_sealed_content_join_member(
    left: (CellDigestV1, u64, CellContentDigestV2),
    right: (CellDigestV1, u64, CellContentDigestV2),
) -> CellResultV1<bool> {
    let mut frame = [0u8; 209];
    frame[0] = 1;
    for (offset, row) in [(1, left), (105, right)] {
        frame[offset..offset + 32].copy_from_slice(&row.0);
        frame[offset + 32..offset + 40].copy_from_slice(&row.1.to_le_bytes());
        frame[offset + 40..offset + 104].copy_from_slice(&row.2);
    }
    hia_sealed_content_join(&frame)
}

#[cfg(all(test, target_os = "linux"))]
fn hia_sealed_content_join_pair(model: CellSealedContentScopeV2, env: CellSealedContentScopeV2)
    -> CellResultV1<bool>
{
    let code = |scope| match scope {
        CellSealedContentScopeV2::Model => 1,
        CellSealedContentScopeV2::Environment => 2,
    };
    hia_sealed_content_join(&[2, code(model), code(env)])
}
