// A disposable replacement of only the original expected-marker encoder.
thread_local! {
    static ENCODE_INIT_MARKER: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub(super) fn private_marker_native_expected(
    schema: &[u8; 32], settings: &Settings, original: Vec<u8>,
) -> Vec<u8> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    if !ENCODE_INIT_MARKER.with(std::cell::Cell::get) {
        return original;
    }
    let get = |key| std::env::var_os(key).unwrap();
    let mut child = Command::new(get("TRNM_TEST_INIT_ENCODE_PYTHON"))
        .env_clear().args(["-I", "-S", "-B"])
        .arg(get("TRNM_TEST_INIT_ENCODE_WORKER")).arg(get("TRNM_TEST_INIT_ENCODE_IMAGE"))
        .arg(get("TRNM_TEST_INIT_ENCODE_SHA")).stdin(Stdio::piped())
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut feed = child.stdin.take().unwrap();
    feed.write_all(settings.genesis().as_slice()).unwrap();
    feed.write_all(settings.parameters().as_slice()).unwrap();
    feed.write_all(schema).unwrap();
    drop(feed);
    let result = child.wait_with_output().unwrap();
    assert!(result.status.success() && result.stderr.is_empty(), "{result:?}");
    assert_eq!(result.stdout.len(), 234);
    assert_eq!(result.stdout, original);
    println!("HIA_INIT_ENCODE_SOURCE {}", hex::encode(schema));
    result.stdout
}

#[test]
fn private_native_original_init_marker_bytes_drive_original_fresh_and_cold() {
    let mut context = Vec::new();
    for authenticated in [false, true] {
        let settings = Settings::development(Some(1)).unwrap();
        let open = |root: &std::path::Path, hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root, settings.clone(), 1, hook)
            } else {
                Node::open_with_fault(root, settings.clone(), 1, hook)
            }
        };
        let capture = |root: &std::path::Path| {
            let mut cut = |point: &str| {
                if point == "init-intent" { Err(Error::from("TEST_MARKER_ENCODE_INTENT")) } else { Ok(()) }
            };
            assert_eq!(open(root, Some(&mut cut)).err().unwrap().to_string(), "TEST_MARKER_ENCODE_INTENT");
            assert!(!root.join("native.sqlite").exists());
            let marker = std::fs::read(root.join("initializing.json")).unwrap();
            assert_eq!(marker.len(), 234);
            marker
        };
        let original_root = tempfile::tempdir().unwrap();
        let expected = capture(original_root.path());
        let active = open(original_root.path(), None).unwrap().read_active().unwrap();
        assert!(!original_root.path().join("initializing.json").exists());

        let native_root = tempfile::tempdir().unwrap();
        ENCODE_INIT_MARKER.with(|armed| {
            assert!(!armed.replace(true));
            assert_eq!(capture(native_root.path()), expected);
            let cold = open(native_root.path(), None).unwrap();
            assert_eq!(cold.read_active().unwrap(), active);
            assert!(!native_root.path().join("initializing.json").exists());
            assert!(armed.replace(false));
        });
        println!("HIA_INIT_ENCODE_PROFILE {}", if authenticated { "authenticated" } else { "legacy" });
        context.push(expected);
    }
    assert_eq!(context.len(), 2);
    assert_ne!(context[0], context[1]);
}
