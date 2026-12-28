// Included in descendant_owner::proc_selection_tests; exercise the real selector.
use super::*;
use std::{
    io::Write,
    os::unix::process::CommandExt,
    process::{Child, Command, Stdio},
};

fn fixture(pid: &str, parent: &str, group: &str, start: &str, separator: &str) -> Vec<u8> {
    let mut fields = vec!["Z", parent, group];
    fields.extend(std::iter::repeat_n("0", 16));
    fields.push(start);
    format!(
        "{} (owned ) process){}{}",
        pid,
        separator,
        fields.join(separator)
    )
    .into_bytes()
}

fn calls() -> usize {
    #[cfg(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia))]
    {
        super::super::super::native_proc_identity::call_count()
    }
    #[cfg(not(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia)))]
    {
        0
    }
}

fn called_since(before: usize) {
    #[cfg(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia))]
    assert!(
        calls() > before,
        "the selected ordinary owner must call HIA"
    );
    #[cfg(not(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia)))]
    assert_eq!(before, 0);
}

fn equivalent(raw: &[u8]) {
    let expected = parse_identity(raw);
    let before = calls();
    let actual = selected_identity(raw);
    called_since(before);
    match (actual, expected) {
        (Ok(actual), Ok(expected)) => assert_eq!(actual, expected),
        (Err(actual), Err(expected)) => {
            assert_eq!(actual.to_string(), expected.to_string());
            assert_eq!(
                actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
                expected
                    .chain()
                    .map(ToString::to_string)
                    .collect::<Vec<_>>()
            );
            assert_eq!(
                actual
                    .downcast_ref::<std::str::Utf8Error>()
                    .map(|error| (error.valid_up_to(), error.error_len())),
                expected
                    .downcast_ref::<std::str::Utf8Error>()
                    .map(|error| (error.valid_up_to(), error.error_len()))
            );
            assert_eq!(
                actual
                    .downcast_ref::<std::num::ParseIntError>()
                    .map(|error| error.kind()),
                expected
                    .downcast_ref::<std::num::ParseIntError>()
                    .map(|error| error.kind())
            );
            assert_eq!(
                actual.downcast_ref::<&'static str>(),
                expected.downcast_ref::<&'static str>()
            );
        }
        (actual, expected) => {
            panic!("ordinary proc selector differs: actual={actual:?}, expected={expected:?}")
        }
    }
}

#[test]
fn selected_proc_parser_preserves_fields_and_error_precedence() {
    let ordinary = fixture("29", "17", "29", "987654321", " ");
    let mut cases = vec![
        ordinary.clone(),
        fixture("0", "0", "0", "0", " "),
        fixture(
            "4294967295",
            "4294967295",
            "4294967295",
            "18446744073709551615",
            " ",
        ),
        fixture("+29", "+17", "+29", "+987654321", " "),
        b"".to_vec(),
        b"29 (missing".to_vec(),
        b"29) Z".to_vec(),
        b" (comm) Z".to_vec(),
        b"x (comm) Z".to_vec(),
        b"29 (comm) Z invalid 29".to_vec(),
        fixture("29", "bad", "4294967296", "bad", " "),
        fixture("29", "4294967296", "bad", "bad", " "),
        fixture("29", "17", "bad", "18446744073709551616", " "),
    ];
    for number in [
        "",
        "+",
        "-1",
        "bad",
        "4294967296",
        "18446744073709551616",
        "0000000000001",
    ] {
        cases.extend([
            fixture(number, "17", "29", "1", " "),
            fixture("29", number, "29", "1", " "),
            fixture("29", "17", number, "1", " "),
            fixture("29", "17", "29", number, " "),
        ]);
    }
    let mut invalid_after_shape = b"x)".to_vec();
    invalid_after_shape.push(0xff);
    cases.push(invalid_after_shape);
    let mut invalid_after_integer = fixture("29", "17", "29", "bad", " ");
    invalid_after_integer.push(0xff);
    cases.push(invalid_after_integer);
    cases.push([ordinary.as_slice(), b" ignored trailing fields\0"].concat());
    for raw in cases {
        equivalent(&raw);
    }
}

#[test]
fn selected_proc_parser_preserves_unicode_space_and_last_parenthesis() {
    for separator in [
        " ", "\t", "\n", "\r\n", "\u{85}", "\u{a0}", "\u{1680}", "\u{2000}", "\u{200a}",
        "\u{2028}", "\u{2029}", "\u{202f}", "\u{205f}", "\u{3000}", "\u{1c}", "\u{180e}",
        "\u{200b}", "\u{feff}",
    ] {
        equivalent(&fixture("29", "17", "29", "987654321", separator));
    }
    let raw = fixture("29", "17", "29", "987654321", " ");
    assert_eq!(
        selected_identity(&raw).unwrap(),
        Identity {
            pid: 29,
            parent: 17,
            group: 29,
            starttime: 987654321
        }
    );
    equivalent(&[raw.as_slice(), b")"].concat());
}

#[test]
fn selected_proc_integer_error_retries_one_complete_scan() {
    let invalid = fixture("29", "17", "29", "torn", " ");
    let valid = fixture("29", "17", "29", "19", " ");
    let mut scans = 0;
    let before = calls();
    retry_malformed_proc_numbers(Instant::now() + Duration::from_secs(2), || {
        scans += 1;
        let raw = if scans == 1 { &invalid } else { &valid };
        selected_identity(raw).context("original complete proc scan")?;
        Ok(())
    })
    .unwrap();
    assert_eq!(
        scans, 2,
        "native integer refusal must retry a complete scan"
    );
    called_since(before);

    let mut scans = 0;
    let returned = retry_malformed_proc_numbers(Instant::now(), || {
        scans += 1;
        selected_identity(&invalid).context("original expired proc scan")?;
        Ok(())
    })
    .unwrap_err();
    assert_eq!(
        scans, 1,
        "the original expired deadline must not be extended"
    );
    assert_eq!(returned.to_string(), "original expired proc scan");
    assert_eq!(
        returned
            .downcast_ref::<std::num::ParseIntError>()
            .unwrap()
            .kind(),
        &std::num::IntErrorKind::InvalidDigit
    );
    assert_eq!(returned.chain().count(), 2);
}

#[test]
fn selected_proc_utf8_and_shape_errors_are_not_retryable() {
    for raw in [vec![0xff], b"29 (missing".to_vec()] {
        let expected = parse_identity(&raw).unwrap_err();
        let mut scans = 0;
        let returned =
            retry_malformed_proc_numbers(Instant::now() + Duration::from_secs(2), || {
                scans += 1;
                assert_eq!(scans, 1, "non-numeric identity errors cannot retry");
                selected_identity(&raw).context("original failed proc scan")?;
                Ok(())
            })
            .unwrap_err();
        assert_eq!(scans, 1);
        assert_eq!(returned.to_string(), "original failed proc scan");
        assert_eq!(
            returned.chain().nth(1).unwrap().to_string(),
            expected.to_string()
        );
        assert_eq!(
            returned.downcast_ref::<std::str::Utf8Error>().is_some(),
            expected.downcast_ref::<std::str::Utf8Error>().is_some()
        );
    }
}

#[test]
fn selected_proc_identity_reads_the_actual_owned_process() {
    let pid = getpid().as_raw_nonzero().get() as u32;
    let bytes = read_bounded(Path::new(&format!("/proc/{pid}/stat"))).unwrap();
    let expected = parse_identity(&bytes).unwrap();
    let before = calls();
    let actual = identity(pid).unwrap().unwrap();
    called_since(before);
    assert_eq!(actual, expected);
    assert_eq!(actual.pid, pid);
}

struct ChildOwner(Child);

impl Drop for ChildOwner {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn selected_proc_owned_child_and_unreaped_zombie_keep_exact_identity() {
    let mut child = ChildOwner(
        Command::new("python3")
            .args(["-c", "import time; time.sleep(0.1)"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .process_group(0)
            .spawn()
            .unwrap(),
    );
    let group = Pid::from_child(&child.0);
    let pid = group.as_raw_nonzero().get() as u32;
    let before = calls();
    let leader = identity(pid).unwrap().unwrap();
    assert_eq!(leader.pid, pid);
    assert_eq!(leader.parent, getpid().as_raw_nonzero().get() as u32);
    assert_eq!(leader.group, pid);
    let deadline = Instant::now() + Duration::from_secs(3);
    while !super::super::observe_leader(group).unwrap() {
        assert!(
            Instant::now() < deadline,
            "owned child did not reach its real zombie state"
        );
        thread::sleep(Duration::from_millis(1));
    }
    assert_eq!(identity(pid).unwrap(), Some(leader));
    called_since(before);
    assert!(child.0.wait().unwrap().success());
    assert!(identity(pid)
        .unwrap()
        .is_none_or(|current| current.starttime != leader.starttime));
}

#[test]
fn selected_proc_invalid_utf8_owned_comm_keeps_standard_error_details() {
    let code = r#"import ctypes,time
libc=ctypes.CDLL(None,use_errno=True)
name=ctypes.create_string_buffer(b'owned-\xff')
if libc.prctl(15,ctypes.cast(name,ctypes.c_void_p),0,0,0)!=0:
 raise OSError(ctypes.get_errno(),'prctl')
time.sleep(5)
"#;
    let child = ChildOwner(
        Command::new("python3")
            .args(["-c", code])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .process_group(0)
            .spawn()
            .unwrap(),
    );
    let pid = child.0.id();
    let path = format!("/proc/{pid}/stat");
    let deadline = Instant::now() + Duration::from_secs(3);
    let expected = loop {
        let raw = read_bounded(Path::new(&path)).unwrap();
        if let Err(error) = std::str::from_utf8(&raw) {
            break error;
        }
        assert!(
            Instant::now() < deadline,
            "owned invalid-UTF8 proc record did not appear"
        );
        thread::sleep(Duration::from_millis(1));
    };
    let before = calls();
    let error = identity(pid).unwrap_err();
    called_since(before);
    let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
    assert_eq!(actual.valid_up_to(), expected.valid_up_to());
    assert_eq!(actual.error_len(), expected.error_len());
}

#[test]
fn original_proc_reader_bound_precedes_selected_parser_admission() {
    let mut file = tempfile::NamedTempFile::new().unwrap();
    file.write_all(&vec![0xff; MAX_PROC_BYTES as usize + 1])
        .unwrap();
    let error = read_bounded(file.path()).unwrap_err();
    assert_eq!(error.to_string(), "worker proc input limit");
    assert!(error.downcast_ref::<std::str::Utf8Error>().is_none());
}
