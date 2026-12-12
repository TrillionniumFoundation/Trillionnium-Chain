// Test-only substitution after exact original exclusive marker open.
thread_local! {
    static WRITE_INIT_MARKER: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub(super) fn private_write_original_init_marker(
    intent: &std::fs::File, expected: &[u8],
) -> Result<bool> {
    use std::io::{Seek, Write};
    use std::process::{Command, Stdio};
    if !WRITE_INIT_MARKER.with(std::cell::Cell::get) {
        return Ok(false);
    }
    assert_eq!(expected.len(), 234);
    let executable = std::env::var_os("TRNM_TEST_INIT_WRITE_IMAGE").unwrap();
    let identity = |m: std::fs::Metadata| (m.dev(), m.ino(), m.nlink(), m.mode(), m.len());
    composed_marker_inode(true,intent.metadata()?);
    let before = identity(intent.metadata()?);
    assert_eq!((before.2, before.3, before.4), (1, 0o100600, 0));
    let mut position = intent;
    assert_eq!(position.stream_position()?, 0);
    let mut cmd = Command::new(executable);
    cmd.env_clear().stdin(Stdio::piped()).stdout(Stdio::from(intent.try_clone()?))
        .stderr(Stdio::piped());
    let mut child = cmd.spawn()?;
    drop(cmd);
    let mut writer = child.stdin.take().unwrap();
    let sent = writer.write_all(expected);
    drop(writer);
    let report = child.wait_with_output()?;
    sent?;
    if !report.status.success() || !report.stdout.is_empty() || !report.stderr.is_empty() {
        return Err(Error::from("TEST_NATIVE_INIT_MARKER_WRITE"));
    }
    assert_eq!(position.stream_position()?, 234);
    assert_eq!(identity(intent.metadata()?), (before.0, before.1, before.2, before.3, 234));
    println!("HIA_INIT_WRITE_HELD_SYNCED");
    Ok(true)
}

#[test]
fn private_native_writer_advances_same_original_init_marker_description() {
    let settings = Settings::development(Some(1)).unwrap();
    let mut canon = Vec::new();
    for authenticated in [false, true] {
        let open = |root: &std::path::Path, hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root, settings.clone(), 1, hook)
            } else {
                Node::open_with_fault(root, settings.clone(), 1, hook)
            }
        };
        let run = |root: &std::path::Path| {
            let marker = root.join("initializing.json");
            let mut cut = |point: &str| {
                if point == "init-intent" { Err(Error::from("TEST_WRITE_INTENT")) } else { Ok(()) }
            };
            assert_eq!(open(root, Some(&mut cut)).err().unwrap().to_string(), "TEST_WRITE_INTENT");
            assert!(!root.join("native.sqlite").exists());
            let bytes = std::fs::read(&marker).unwrap();
            assert_eq!(bytes.len(), 234);
            let ready = open(root, None).unwrap();
            assert!(!marker.exists());
            (bytes, ready.read_active().unwrap())
        };
        let rust_root = tempfile::tempdir().unwrap();
        let original = run(rust_root.path());
        let hia_root = tempfile::tempdir().unwrap();
        let native = WRITE_INIT_MARKER.with(|armed| {
            assert!(!armed.replace(true));
            let result = run(hia_root.path());
            assert!(armed.replace(false));
            result
        });
        assert_eq!(original, native);
        canon.push(native.0);
        println!("HIA_INIT_WRITE_PROFILE {}", if authenticated { "authenticated" } else { "legacy" });
    }
    assert_eq!(canon.len(), 2);
    assert_ne!(canon[0], canon[1]);
}
