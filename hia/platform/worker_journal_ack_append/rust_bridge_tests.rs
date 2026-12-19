//! Compiled beside the complete unchanged original, not into Worker.
use super::*;
use std::fs;
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::PermissionsExt;

fn directory(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("TRNM_ACK_BRIDGE_TEST_ROOT").unwrap());
    let directory = root.join(name);
    fs::create_dir_all(&directory).unwrap();
    directory
}

fn clock(mode: u64, errno: i32) {
    // SAFETY: the qualification fixture changes only the actual clock ABI.
    unsafe { trnm_clock_fixture_set(mode, 1700000000, 123456789, errno) };
}

fn call(path: &Path, native: bool) -> Result<()> {
    clock(1, 0);
    if native {
        native_ack_append::append_ack(
            path,
            u64::MAX,
            "accepted",
            None,
            Some(String::new()),
            None,
            None,
        )
    } else {
        append_ack(
            path,
            u64::MAX,
            "accepted",
            None,
            Some(String::new()),
            None,
            None,
        )
    }
}

#[test]
fn ordinary_io_errors_keep_original_type_errno_and_text() {
    let root = directory("io-errors");
    let mut invalid = root.as_os_str().as_encoded_bytes().to_vec();
    invalid.extend_from_slice(b"/nul\0tail");
    let nul = PathBuf::from(std::ffi::OsString::from_vec(invalid));
    let dir = root.join("directory");
    fs::create_dir(&dir).unwrap();
    let shared = root.join("other-writable");
    fs::write(&shared, b"retained\n").unwrap();
    fs::set_permissions(&shared, fs::Permissions::from_mode(0o666)).unwrap();
    for path in [&nul, &dir, &shared] {
        let original = call(path, false).unwrap_err();
        let native = call(path, true).unwrap_err();
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        let io = |e: &anyhow::Error| {
            e.downcast_ref::<std::io::Error>()
                .map(|x| (x.kind(), x.raw_os_error()))
        };
        assert_eq!(io(&native), io(&original));
        let errno = |e: &anyhow::Error| {
            e.downcast_ref::<rustix::io::Errno>()
                .map(|x| x.raw_os_error())
        };
        assert_eq!(errno(&native), errno(&original));
    }
    assert_eq!(fs::read(shared).unwrap(), b"retained\n");
}

#[test]
fn reader_utf8_errors_keep_the_original_standard_error_type() {
    let root = directory("utf8-errors");
    for (index, raw) in [
        b"\xff\n".as_slice(),
        b"abcd\xe1\x80x\n",
        b"abc\xf1\x80\x80x\n",
    ]
    .iter()
    .enumerate()
    {
        let path = root.join(index.to_string());
        fs::write(&path, raw).unwrap();
        let original = call(&path, false).unwrap_err();
        let native = call(&path, true).unwrap_err();
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        let a = original.downcast_ref::<std::str::Utf8Error>().unwrap();
        let b = native.downcast_ref::<std::str::Utf8Error>().unwrap();
        assert_eq!(a, b);
        assert_eq!(fs::read(path).unwrap(), *raw);
    }
}

#[test]
fn json_errors_keep_original_serde_type_fields_and_context() {
    let root = directory("json-errors");
    let cases: &[&[u8]] = &[
        b"{\n",
        b"x\n",
        b"\"\\ud800\"\n",
        b"[1,]\n",
        b"{\"a\":0 \"b\":1}\n",
    ];
    for (index, raw) in cases.iter().enumerate() {
        let path = root.join(index.to_string());
        fs::write(&path, raw).unwrap();
        let original = call(&path, false).unwrap_err();
        let native = call(&path, true).unwrap_err();
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        assert_eq!(
            native.chain().map(ToString::to_string).collect::<Vec<_>>(),
            original
                .chain()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
        );
        let a = original.downcast_ref::<serde_json::Error>().unwrap();
        let b = native.downcast_ref::<serde_json::Error>().unwrap();
        assert_eq!(
            (a.line(), a.column(), a.classify()),
            (b.line(), b.column(), b.classify())
        );
        assert_eq!(a.to_string(), b.to_string());
        assert_eq!(fs::read(path).unwrap(), *raw);
    }
}

fn panic_payload(value: Box<dyn std::any::Any + Send>) -> String {
    value
        .downcast::<String>()
        .map(|text| *text)
        .unwrap_or_else(|_| panic!("original clock panic must retain its String payload"))
}

#[test]
fn real_clock_failures_preserve_panic_payload_and_unwind_original_lock() {
    let root = directory("clock-unwind");
    for errno in [5, 13, 22] {
        let mut payloads = Vec::new();
        for native in [false, true] {
            let path = root.join(format!("{errno}-{native}.jsonl"));
            let guard = try_acquire_task_lock(&path, 19).unwrap().unwrap();
            let duplicate = guard._file.try_clone().unwrap();
            assert!(try_acquire_task_lock(&path, 19).unwrap().is_none());
            clock(2, errno);
            let observed = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
                let _guard = guard;
                if native {
                    native_ack_append::append_ack(&path, 19, "accepted", None, None, None, None)
                } else {
                    append_ack(&path, 19, "accepted", None, None, None, None)
                }
            }));
            // SAFETY: scalar read of the qualification-only clock counter.
            assert_eq!(unsafe { trnm_clock_fixture_calls() }, 1);
            payloads.push(panic_payload(observed.unwrap_err()));
            let path = root.join(format!("{errno}-{native}.jsonl"));
            assert!(!path.exists());
            assert!(try_acquire_task_lock(&path, 19).unwrap().is_some());
            drop(duplicate);
            call(&path, native).unwrap();
        }
        assert_eq!(payloads[0], payloads[1]);
        assert_eq!(
            fs::read(root.join(format!("{errno}-false.jsonl"))).unwrap(),
            fs::read(root.join(format!("{errno}-true.jsonl"))).unwrap()
        );
    }
}

#[test]
fn invalid_clock_nanoseconds_preserve_the_original_panic_payload() {
    let root = directory("clock-invalid-nanoseconds");
    for nanos in [-1, 1_000_000_000] {
        let mut payloads = Vec::new();
        for native in [false, true] {
            let path = root.join(format!("{nanos}-{native}.jsonl"));
            // SAFETY: the observer alone supplies invalid clock results. It
            // performs no timestamp conversion and is never a runtime input.
            unsafe { trnm_clock_fixture_set(1, 1_700_000_000, nanos, 0) };
            let observed = std::panic::catch_unwind(|| {
                if native {
                    native_ack_append::append_ack(&path, 1, "accepted", None, None, None, None)
                } else {
                    append_ack(&path, 1, "accepted", None, None, None, None)
                }
            });
            payloads.push(panic_payload(observed.unwrap_err()));
            assert!(!path.exists());
        }
        assert_eq!(payloads[0], payloads[1]);
    }
}
