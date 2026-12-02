// Only included in the frozen private sealed-loader test overlay.
#[cfg(test)]
fn hia_test_sealed_member_index(
    files: &[crate::cell::CellClosureFileV1],
    path: &str,
    role: CellFileRoleV1,
) -> CellResultV1<usize> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let env = |k| std::env::var_os(k).expect("missing exact private roster guest pin");
    assert!((1..=256).contains(&files.len()) && path.len() <= 255);
    let mut frame = Vec::with_capacity(259 + 257 * files.len());
    frame.extend_from_slice(&(files.len() as u16).to_le_bytes());
    frame.push(role as u8);
    frame.push(path.len() as u8);
    frame.extend_from_slice(path.as_bytes());
    frame.resize(259, 0);
    for row in files {
        assert!((1..=255).contains(&row.path.len()));
        frame.push(row.path.len() as u8);
        frame.push(row.role as u8);
        frame.extend_from_slice(row.path.as_bytes());
        frame.resize(frame.len() + 255 - row.path.len(), 0);
    }
    let mut child = Command::new(env("TRNM_TEST_CSRL_PYTHON"))
        .env_clear().args(["-I", "-S", "-B"])
        .arg(env("TRNM_TEST_CSRL_WORKER")).arg(env("TRNM_TEST_CSRL_IMAGE"))
        .arg(env("TRNM_TEST_CSRL_SHA")).stdin(Stdio::piped())
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    child.stdin.take().unwrap().write_all(&frame).unwrap();
    let result = child.wait_with_output().unwrap();
    assert!(result.status.success() && result.stderr.is_empty(), "{result:?}");
    let code = u16::from_le_bytes(result.stdout.as_slice().try_into().unwrap());
    println!("HIA_CSRL {} {code}", hex::encode(path.as_bytes()));
    match code {
        256 => Err(CellErrorV1::Invalid("sealed loader undeclared path")),
        257 => Err(CellErrorV1::Invalid("sealed loader declared role")),
        n if usize::from(n) < files.len() => Ok(usize::from(n)),
        _ => panic!("unsupported private roster shape"),
    }
}
