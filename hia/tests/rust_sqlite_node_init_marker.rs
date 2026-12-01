// Private observation of the exact original read, never a recovery verdict.
thread_local! {
    static OBSERVE_INIT_PREFIX: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub(super) fn observe_original_marker_prefix(file: &std::fs::File, expected_len: usize)
    -> Option<Vec<u8>>
{
    use std::io::Seek;
    use std::process::{Command, Stdio};
    if !OBSERVE_INIT_PREFIX.with(std::cell::Cell::get) {
        return None;
    }
    let image = std::env::var_os("TRNM_TEST_NODE_INIT_MARKER_IMAGE").unwrap();
    assert_eq!(expected_len, 234);
    let identity = |m: std::fs::Metadata| (m.dev(), m.ino(), m.nlink(), m.len());
    composed_marker_inode(false,file.metadata().unwrap());
    let before = identity(file.metadata().unwrap());
    let mut original = file;
    assert_eq!(original.stream_position().unwrap(), 0);
    let probe = Command::new(image).env_clear().stdin(Stdio::from(file.try_clone().unwrap()))
        .output().unwrap();
    assert!(probe.status.success() && probe.stderr.is_empty(), "{probe:?}");
    assert!(probe.stdout.len() >= 8 && probe.stdout.starts_with(b"IMK1"));
    let count = u32::from_le_bytes(probe.stdout[4..8].try_into().unwrap()) as usize;
    assert_eq!(count, probe.stdout.len() - 8);
    assert_eq!(count, usize::try_from(before.3).unwrap().min(expected_len + 1));
    assert_eq!(identity(file.metadata().unwrap()), before);
    assert_eq!(original.stream_position().unwrap(), 0);
    println!("HIA_INIT_MARKER_PREFIX {count}");
    Some(probe.stdout[8..].to_vec())
}

#[test]
fn private_native_original_init_marker_prefix_preserves_original_recovery() {
    let settings = Settings::development(Some(1)).unwrap();
    let mut canonical_markers = Vec::new();
    for authenticated in [false, true] {
        let root = tempfile::tempdir().unwrap();
        let path = root.path().join("initializing.json");
        let database = root.path().join("native.sqlite");
        let open = |hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root.path(), settings.clone(), 1, hook)
            } else {
                Node::open_with_fault(root.path(), settings.clone(), 1, hook)
            }
        };
        let mut cut = |point: &str| {
            if point == "init-intent" {
                Err(Error::from("TEST_CAPTURE_ORIGINAL_INIT_MARKER"))
            } else {
                Ok(())
            }
        };
        assert_eq!(open(Some(&mut cut)).err().unwrap().to_string(), "TEST_CAPTURE_ORIGINAL_INIT_MARKER");
        let canonical = std::fs::read(&path).unwrap();
        assert_eq!(canonical.len(), 234);
        assert!(!database.exists());
        canonical_markers.push(canonical.clone());

        let mut other = canonical.clone();
        // Same-extent distinct context only; valid JSON and hexadecimal bytes.
        let field = b"\"genesis\":\"";
        let pos = other.windows(field.len()).position(|p| p == field).unwrap() + field.len();
        other[pos] = if other[pos] == b'0' { b'1' } else { b'0' };
        let mut longer = canonical.clone();
        longer.extend(std::iter::repeat_n(b' ', 4096));
        let observed = [b"".as_slice(), &canonical[..233], &other, &longer];
        OBSERVE_INIT_PREFIX.with(|armed| {
            assert!(!armed.replace(true));
            for bad in observed {
                std::fs::write(&path, bad).unwrap();
                let error = open(None).err().expect("original must reject different bytes");
                assert_eq!(error.to_string(), "INITIALIZATION_CONTEXT");
                assert_eq!(std::fs::read(&path).unwrap(), bad);
                assert!(!database.exists());
            }
            std::fs::write(&path, &canonical).unwrap();
            let ready = open(None).unwrap();
            assert_eq!(ready.read_active().unwrap(), (settings.genesis(), 0, settings.initial.clone()));
            assert!(database.is_file());
            assert!(!path.exists());
            assert!(armed.replace(false));
        });
        println!("HIA_INIT_MARKER_PROFILE {}", if authenticated { "authenticated" } else { "legacy" });
    }
    let [legacy, authenticated]: [Vec<u8>; 2] = canonical_markers.try_into().unwrap();
    assert_ne!(legacy, authenticated);
}
