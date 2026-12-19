//! Actual original/native Log error and supplied-timestamp observations.
use super::*;
use std::fs;
use std::os::unix::fs::PermissionsExt;

fn directory(name: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var_os("TRNM_LOG_BRIDGE_TEST_ROOT").unwrap());
    let path = root.join(name);
    fs::create_dir_all(&path).unwrap();
    path
}

fn event(timestamp: u128) -> WorkerEvent {
    WorkerEvent {
        ts_unix_ms: timestamp,
        run_id: "run\"\\\n汉\0".into(),
        event_type: "event🙂".into(),
        task_id: u64::MAX,
        status: "".into(),
        reason_code: "\u{0001}\u{2028}\r\t".into(),
        commit_rc: i32::MIN,
        reveal_rc: i32::MAX,
    }
}

fn progress(timestamp: u128) -> ProgressRecord {
    ProgressRecord {
        ts_unix_ms: timestamp,
        run_id: "run\"\\\n汉\0".into(),
        task_id: u64::MAX,
        state: "".into(),
        note: "note🙂\u{0001}\u{2028}\r\t".into(),
    }
}

fn call(path: &Path, native: bool, kind: u8) -> Result<()> {
    match (native, kind) {
        (false, 1) => append_event(path, &event(u128::MAX)),
        (true, 1) => native_log_append::append_event(path, &event(u128::MAX)),
        (false, 2) => append_progress(path, &progress(u128::MAX)),
        (true, 2) => native_log_append::append_progress(path, &progress(u128::MAX)),
        _ => unreachable!("fixed two-record test domain"),
    }
}

#[test]
fn typed_records_keep_all_timestamp_scalar_and_string_bytes() {
    let root = directory("typed-records");
    for (index, timestamp) in [0, 1u128 << 64, u128::MAX].into_iter().enumerate() {
        for mask in 0..16 {
            let mut value = event(timestamp);
            for (bit, text) in [
                &mut value.run_id,
                &mut value.event_type,
                &mut value.status,
                &mut value.reason_code,
            ]
            .into_iter()
            .enumerate()
            {
                if mask & (1 << bit) != 0 {
                    text.clear();
                }
            }
            let original = root.join(format!("event-{index}-{mask}-original"));
            let native = root.join(format!("event-{index}-{mask}-native"));
            append_event(&original, &value).unwrap();
            native_log_append::append_event(&native, &value).unwrap();
            let mut expected = serde_json::to_vec(&value).unwrap();
            expected.push(b'\n');
            assert_eq!(fs::read(original).unwrap(), expected);
            assert_eq!(fs::read(native).unwrap(), expected);
        }
        for mask in 0..8 {
            let mut value = progress(timestamp);
            for (bit, text) in [&mut value.run_id, &mut value.state, &mut value.note]
                .into_iter()
                .enumerate()
            {
                if mask & (1 << bit) != 0 {
                    text.clear();
                }
            }
            let original = root.join(format!("progress-{index}-{mask}-original"));
            let native = root.join(format!("progress-{index}-{mask}-native"));
            append_progress(&original, &value).unwrap();
            native_log_append::append_progress(&native, &value).unwrap();
            let mut expected = serde_json::to_vec(&value).unwrap();
            expected.push(b'\n');
            assert_eq!(fs::read(original).unwrap(), expected);
            assert_eq!(fs::read(native).unwrap(), expected);
        }
    }
}

struct ClockReset;
impl Drop for ClockReset {
    fn drop(&mut self) {
        // SAFETY: restore this test thread's qualification-only clock fixture.
        unsafe { trnm_clock_fixture_set(0, 0, 0, 0) };
    }
}

#[test]
fn supplied_timestamp_operations_do_not_read_realtime_clock() {
    let root = directory("no-clock-read");
    let _reset = ClockReset;
    for kind in [1, 2] {
        for native in [false, true] {
            // CLOCK_REALTIME would fail and increment this counter. Journal
            // lock deadlines retain the real monotonic clock.
            unsafe { trnm_clock_fixture_set(2, 0, 0, 5) };
            call(&root.join(format!("{kind}-{native}")), native, kind).unwrap();
            // SAFETY: scalar read of this thread's qualification counter.
            assert_eq!(unsafe { trnm_clock_fixture_calls() }, 0);
        }
        assert_eq!(
            fs::read(root.join(format!("{kind}-false"))).unwrap(),
            fs::read(root.join(format!("{kind}-true"))).unwrap()
        );
    }
}

#[test]
fn ordinary_io_errors_keep_original_type_errno_and_text() {
    let root = directory("io-errors");
    let dir = root.join("directory");
    fs::create_dir(&dir).unwrap();
    let shared = root.join("other-writable");
    fs::write(&shared, b"retained\n").unwrap();
    fs::set_permissions(&shared, fs::Permissions::from_mode(0o666)).unwrap();
    for kind in [1, 2] {
        for path in [&dir, &shared] {
            let original = call(path, false, kind).unwrap_err();
            let native = call(path, true, kind).unwrap_err();
            assert_eq!(format!("{native:#}"), format!("{original:#}"));
            let io = |error: &anyhow::Error| {
                error
                    .downcast_ref::<std::io::Error>()
                    .map(|value| (value.kind(), value.raw_os_error(), format!("{value:?}")))
            };
            assert_eq!(io(&native), io(&original));
            let errno = |error: &anyhow::Error| {
                error
                    .downcast_ref::<rustix::io::Errno>()
                    .map(|value| value.raw_os_error())
            };
            assert_eq!(errno(&native), errno(&original));
        }
    }
    assert_eq!(fs::read(shared).unwrap(), b"retained\n");
}

#[test]
fn nul_path_keeps_all_standard_error_observations() {
    for kind in [1, 2] {
        let original = call(Path::new("\0"), false, kind).unwrap_err();
        let native = call(Path::new("\0"), true, kind).unwrap_err();
        assert_eq!(format!("{native:#}"), format!("{original:#}"));
        let mut a = original.downcast::<std::io::Error>().unwrap();
        let mut b = native.downcast::<std::io::Error>().unwrap();
        assert_eq!(a.kind(), b.kind());
        assert_eq!(a.raw_os_error(), b.raw_os_error());
        assert_eq!(format!("{a:?}"), format!("{b:?}"));
        assert!(a.get_ref().is_none() && b.get_ref().is_none());
        assert!(a.get_mut().is_none() && b.get_mut().is_none());
        assert!(std::error::Error::source(&a).is_none());
        assert!(std::error::Error::source(&b).is_none());
        assert!(a.into_inner().is_none() && b.into_inner().is_none());
    }
}

#[test]
fn reader_utf8_errors_keep_original_standard_error_type() {
    let root = directory("utf8-errors");
    for kind in [1, 2] {
        for (index, raw) in [
            b"\xff\n".as_slice(),
            b"abcd\xe1\x80x\n",
            b"abc\xf1\x80\x80x\n",
        ]
        .into_iter()
        .enumerate()
        {
            let path = root.join(format!("{kind}-{index}"));
            fs::write(&path, raw).unwrap();
            let original = call(&path, false, kind).unwrap_err();
            let native = call(&path, true, kind).unwrap_err();
            assert_eq!(format!("{native:#}"), format!("{original:#}"));
            assert_eq!(
                original.downcast_ref::<std::str::Utf8Error>().unwrap(),
                native.downcast_ref::<std::str::Utf8Error>().unwrap()
            );
            assert_eq!(fs::read(path).unwrap(), raw);
        }
    }
}

#[test]
fn json_errors_keep_original_serde_type_fields_and_context() {
    let root = directory("json-errors");
    let samples: &[&[u8]] = &[
        b"{\n",
        b"x\n",
        b"\"\\ud800\"\n",
        b"[1,]\n",
        b"{\"a\":0 \"b\":1}\n",
    ];
    for kind in [1, 2] {
        for (index, raw) in samples.iter().enumerate() {
            let path = root.join(format!("{kind}-{index}"));
            fs::write(&path, raw).unwrap();
            let original = call(&path, false, kind).unwrap_err();
            let native = call(&path, true, kind).unwrap_err();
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
}
