// Included in descendant_owner; verify the actual ordinary child-list selector.
use super::*;
use std::{
    io::Write,
    os::unix::process::CommandExt,
    process::{Child, Command, Stdio},
    sync::mpsc,
};

fn original_file(bytes: &[u8]) -> Result<Vec<u32>> {
    let mut children = BTreeSet::new();
    for value in std::str::from_utf8(bytes)?.split_whitespace() {
        children.insert(value.parse::<u32>()?);
    }
    Ok(children.into_iter().collect())
}

fn calls() -> usize {
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    {
        super::super::super::native_proc_children::call_count()
    }
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    {
        0
    }
}

fn selected_file(bytes: &[u8]) -> Result<Vec<u32>> {
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    {
        super::super::super::native_proc_children::parse(bytes)
    }
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    {
        original_file(bytes)
    }
}

fn same_file(bytes: &[u8]) {
    let expected = original_file(bytes);
    let before = calls();
    let actual = selected_file(bytes);
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    assert_eq!(
        calls(),
        before + 1,
        "one native invocation per complete file"
    );
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    assert_eq!(before, 0);
    match (actual, expected) {
        (Ok(actual), Ok(expected)) => assert_eq!(actual, expected),
        (Err(actual), Err(expected)) => {
            assert_eq!(actual.to_string(), expected.to_string());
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
                actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
                expected
                    .chain()
                    .map(ToString::to_string)
                    .collect::<Vec<_>>()
            );
        }
        pair => panic!("ordinary children selector differs: {pair:?}"),
    }
}

#[test]
fn selected_children_preserve_order_duplicates_zero_and_full_unsigned_range() {
    for bytes in [
        b"".as_slice(),
        b"  \t\r\n",
        b"0",
        b"+0 000 +000",
        b"19 2 19 0 4294967295 +2",
        b"10000 9999 10000 1 0 4294967295 9999",
        b"000000000000000000000001",
    ] {
        same_file(bytes);
    }
    assert_eq!(
        selected_file(b"19 2 19 0 4294967295 +2").unwrap(),
        vec![0, 2, 19, u32::MAX]
    );
}

#[test]
fn selected_children_preserve_every_rust_whitespace_and_non_whitespace() {
    let spaces = [
        '\u{9}', '\u{a}', '\u{b}', '\u{c}', '\u{d}', '\u{20}', '\u{85}', '\u{a0}', '\u{1680}',
        '\u{2000}', '\u{2001}', '\u{2002}', '\u{2003}', '\u{2004}', '\u{2005}', '\u{2006}',
        '\u{2007}', '\u{2008}', '\u{2009}', '\u{200a}', '\u{2028}', '\u{2029}', '\u{202f}',
        '\u{205f}', '\u{3000}',
    ];
    for space in spaces {
        assert!(space.is_whitespace());
        same_file(format!("{space}4294967295{space}+2{space}0{space}2{space}").as_bytes());
    }
    for other in ['\u{1c}', '\u{180e}', '\u{200b}', '\u{feff}', '\0'] {
        assert!(!other.is_whitespace());
        same_file(format!("1{other}2").as_bytes());
    }
}

#[test]
fn selected_children_keep_complete_utf8_then_original_integer_error_order() {
    for bytes in [
        b"+".as_slice(),
        b"-1",
        b"x",
        b"4294967296",
        b"4294967296 x",
        b"x 4294967296",
        b"1 2 x 3",
        b"1 4294967296 2",
        b"1 \xff",
        b"x \xff",
        b"4294967296 \xc0\x80",
        b"1 \xe2\x82",
        b"1 \xed\xa0\x80",
    ] {
        same_file(bytes);
    }
    assert!(selected_file(b"x \xff")
        .unwrap_err()
        .downcast_ref::<std::str::Utf8Error>()
        .is_some());
    assert_eq!(
        selected_file(b"4294967296 x")
            .unwrap_err()
            .downcast_ref::<std::num::ParseIntError>()
            .unwrap()
            .kind(),
        &std::num::IntErrorKind::PosOverflow
    );
    assert_eq!(
        selected_file(b"x 4294967296")
            .unwrap_err()
            .downcast_ref::<std::num::ParseIntError>()
            .unwrap()
            .kind(),
        &std::num::IntErrorKind::InvalidDigit
    );
}

#[test]
fn selected_children_integer_refusal_retries_a_complete_scan_without_partial_success() {
    let mut scans = 0;
    let before = calls();
    let mut committed = None;
    retry_malformed_proc_numbers(Instant::now() + Duration::from_secs(2), || {
        scans += 1;
        let mut all = BTreeSet::new();
        all.extend(selected_file(b"100 3 100").context("first original task")?);
        let second = if scans == 1 {
            b"4 torn 5".as_slice()
        } else {
            b"4 5 3"
        };
        all.extend(selected_file(second).context("second original task")?);
        committed = Some(all);
        Ok(())
    })
    .unwrap();
    assert_eq!(scans, 2);
    assert_eq!(committed.unwrap(), BTreeSet::from([3, 4, 5, 100]));
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    assert_eq!(calls(), before + 4);
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    assert_eq!(before, 0);
}

#[test]
fn selected_children_keep_expired_deadline_and_utf8_non_retryable() {
    for (bytes, expired) in [(b"1 torn".as_slice(), true), (b"1 \xff".as_slice(), false)] {
        let deadline = Instant::now()
            + if expired {
                Duration::ZERO
            } else {
                Duration::from_secs(2)
            };
        let mut scans = 0;
        let error = retry_malformed_proc_numbers(deadline, || {
            scans += 1;
            assert_eq!(scans, 1, "this failure must not retry");
            selected_file(bytes).context("original child scan")?;
            Ok(())
        })
        .unwrap_err();
        assert_eq!(scans, 1);
        assert_eq!(error.to_string(), "original child scan");
        assert_eq!(error.chain().count(), 2);
        if expired {
            assert!(error.downcast_ref::<std::num::ParseIntError>().is_some());
        } else {
            assert!(error.downcast_ref::<std::str::Utf8Error>().is_some());
        }
    }
}

#[test]
fn selected_children_match_original_at_the_complete_one_mib_reader_bound() {
    let bytes = b"9 ".repeat((MAX_PROC_BYTES / 2) as usize);
    assert_eq!(bytes.len(), MAX_PROC_BYTES as usize);
    same_file(&bytes);
    let mut file = tempfile::NamedTempFile::new().unwrap();
    file.write_all(&vec![0xff; MAX_PROC_BYTES as usize + 1])
        .unwrap();
    let before = calls();
    let error = read_bounded(file.path()).unwrap_err();
    assert_eq!(error.to_string(), "worker proc input limit");
    assert!(error.downcast_ref::<std::str::Utf8Error>().is_none());
    assert_eq!(
        calls(),
        before,
        "the original reader must refuse before native parsing"
    );
}

struct ChildOwner(Child);
impl Drop for ChildOwner {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn selected_children_real_ordinary_scan_observes_live_unreaped_and_reaped_child() {
    let mut child = ChildOwner(
        Command::new("python3")
            .args(["-c", "import sys; sys.stdin.buffer.read(1)"])
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .process_group(0)
            .spawn()
            .unwrap(),
    );
    let group = Pid::from_child(&child.0);
    let pid = child.0.id();
    let deadline = Instant::now() + Duration::from_secs(3);
    let before = calls();
    assert!(child_ids(deadline).unwrap().0.contains(&pid));
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    assert!(calls() > before, "ordinary child_ids must select HIA");
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    assert_eq!(before, 0);
    child.0.stdin.take().unwrap().write_all(b"x").unwrap();
    while !super::super::observe_leader(group).unwrap() {
        assert!(
            Instant::now() < deadline,
            "owned child did not reach unreaped state"
        );
        thread::sleep(Duration::from_millis(1));
    }
    assert!(child_ids(deadline).unwrap().0.contains(&pid));
    assert!(child.0.wait().unwrap().success());
    assert!(!child_ids(deadline).unwrap().0.contains(&pid));
}

// Retain the independent integration-base assertions alongside the Worker controls.
fn original(bytes: &[u8]) -> Result<Vec<u32>> {
    let mut children = BTreeSet::new();
    for value in std::str::from_utf8(bytes)?.split_whitespace() {
        children.insert(value.parse::<u32>()?);
    }
    Ok(children.into_iter().collect())
}

// Synthetic error inputs exercise the exact adapter used by child_ids. Actual
// proc observations below separately require that ordinary child_ids selects it.
fn selected(bytes: &[u8]) -> Result<Vec<u32>> {
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    {
        super::super::super::native_proc_children::parse(bytes)
    }
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    {
        original(bytes)
    }
}

fn called_since(before: usize) {
    #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]
    assert!(calls() > before, "ordinary child_ids must call HIA");
    #[cfg(not(all(feature = "worker-proc-children-candidate", worker_proc_children_hia)))]
    assert_eq!(before, 0);
}

fn equivalent(bytes: &[u8]) {
    let expected = original(bytes);
    let before = calls();
    let actual = selected(bytes);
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
        }
        (actual, expected) => {
            panic!("ordinary child-list adapter differs: actual={actual:?}, expected={expected:?}");
        }
    }
}

#[test]
fn selected_children_preserve_order_uniqueness_and_error_precedence() {
    for bytes in [
        b"".as_slice(),
        b" \t\r\n",
        b"3 0 +3 0000 1 2 1",
        b"4294967295 10000 9999 0 10000 +9999 1 4294967295",
        b"broken 0 \xff",
        b"4294967296 x",
        b"x 4294967296",
        b"1 2 3\0",
        b"+",
        b"-0",
        b"-1",
        b"++1",
        b"+000001",
        b"42949672960x",
        b"429496729x0",
        b"0 \xe2\x82",
        b"0 \xf4\x90\x80\x80",
        b"0 \xed\xa0\x80",
    ] {
        equivalent(bytes);
    }
    assert_eq!(
        selected(b"9 1 9 +0 4294967295 10000 9999").unwrap(),
        vec![0, 1, 9, 9999, 10000, u32::MAX]
    );
}

#[test]
fn selected_children_preserve_unicode_whitespace() {
    for separator in [
        " ", "\t", "\n", "\r\n", "\u{85}", "\u{a0}", "\u{1680}", "\u{2000}", "\u{200a}",
        "\u{2028}", "\u{2029}", "\u{202f}", "\u{205f}", "\u{3000}", "\u{1c}", "\u{180e}",
        "\u{200b}", "\u{feff}",
    ] {
        equivalent(
            format!("{separator}10000{separator}+9999{separator}0{separator}10000").as_bytes(),
        );
    }
}

#[test]
fn selected_children_accept_the_complete_original_mebibyte() {
    let mut bytes = b"0 ".repeat(MAX_PROC_BYTES as usize / 2);
    assert_eq!(bytes.len() as u64, MAX_PROC_BYTES);
    let before = calls();
    assert_eq!(selected(&bytes).unwrap(), vec![0]);
    called_since(before);
    bytes.fill(b'0');
    assert_eq!(selected(&bytes).unwrap(), vec![0]);
    let middle = bytes.len() / 2;
    bytes[middle] = 0xff;
    equivalent(&bytes);
}

#[test]
fn selected_children_numeric_error_restarts_the_complete_union() {
    let mut scans = 0;
    let mut accepted = None;
    let before = calls();
    retry_malformed_proc_numbers(Instant::now() + Duration::from_secs(2), || {
        scans += 1;
        let mut snapshot = BTreeSet::new();
        let first = if scans == 1 {
            b"13 99".as_slice()
        } else {
            b"7 17"
        };
        let second = if scans == 1 {
            b"torn".as_slice()
        } else {
            b"11 17"
        };
        snapshot.extend(selected(first)?);
        snapshot.extend(selected(second).context("original complete child-list scan")?);
        accepted = Some(snapshot);
        Ok(())
    })
    .unwrap();
    assert_eq!(scans, 2);
    assert_eq!(accepted.unwrap(), BTreeSet::from([7, 11, 17]));
    called_since(before);

    let mut scans = 0;
    let error = retry_malformed_proc_numbers(Instant::now(), || {
        scans += 1;
        selected(b"17 torn").context("original expired child-list scan")?;
        Ok(())
    })
    .unwrap_err();
    assert_eq!(scans, 1);
    assert_eq!(error.to_string(), "original expired child-list scan");
    assert_eq!(
        error
            .downcast_ref::<std::num::ParseIntError>()
            .unwrap()
            .kind(),
        &std::num::IntErrorKind::InvalidDigit
    );
    assert_eq!(error.chain().count(), 2);
}

#[test]
fn selected_children_utf8_error_is_not_retryable() {
    let bytes = b"torn 17 \xe2\x82";
    let expected = original(bytes).unwrap_err();
    let mut scans = 0;
    let returned = retry_malformed_proc_numbers(Instant::now() + Duration::from_secs(2), || {
        scans += 1;
        assert_eq!(scans, 1, "UTF-8 errors cannot retry the ownership scan");
        selected(bytes).context("original failed child-list scan")?;
        Ok(())
    })
    .unwrap_err();
    assert_eq!(scans, 1);
    assert_eq!(returned.to_string(), "original failed child-list scan");
    assert!(returned.downcast_ref::<std::num::ParseIntError>().is_none());
    let actual = returned.downcast_ref::<std::str::Utf8Error>().unwrap();
    let expected = expected.downcast_ref::<std::str::Utf8Error>().unwrap();
    assert_eq!(
        (actual.valid_up_to(), actual.error_len()),
        (expected.valid_up_to(), expected.error_len())
    );
}

fn waiting_child() -> ChildOwner {
    ChildOwner(
        Command::new("python3")
            .args(["-c", "import sys; sys.stdin.buffer.read(1)"])
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .process_group(0)
            .spawn()
            .unwrap(),
    )
}

#[test]
fn ordinary_children_scan_reads_live_unreaped_and_reaped_children() {
    let mut child = waiting_child();
    let pid = child.0.id();
    let before = calls();
    let (children, changed) = child_ids(Instant::now() + Duration::from_secs(3)).unwrap();
    assert!(children.contains(&pid));
    assert!(!changed);
    called_since(before);
    drop(child.0.stdin.take());
    let deadline = Instant::now() + Duration::from_secs(3);
    while !super::super::observe_leader(Pid::from_child(&child.0)).unwrap() {
        assert!(
            Instant::now() < deadline,
            "owned child did not become a zombie"
        );
        thread::sleep(Duration::from_millis(1));
    }
    assert!(child_ids(deadline).unwrap().0.contains(&pid));
    assert!(child.0.wait().unwrap().success());
    assert!(!child_ids(deadline).unwrap().0.contains(&pid));
}

#[test]
fn ordinary_children_scan_unions_children_from_distinct_tasks() {
    let child = waiting_child();
    let first = child.0.id();
    let (ready, receive) = mpsc::sync_channel(1);
    let (release, stop) = mpsc::sync_channel::<()>(1);
    thread::scope(|scope| {
        let owner = scope.spawn(move || {
            let child = waiting_child();
            ready.send(child.0.id()).unwrap();
            let _ = stop.recv_timeout(Duration::from_secs(5));
        });
        let second = receive.recv_timeout(Duration::from_secs(3)).unwrap();
        assert_ne!(first, second);
        let before = calls();
        let (children, changed) = child_ids(Instant::now() + Duration::from_secs(3)).unwrap();
        assert!(!changed);
        assert!(children.contains(&first) && children.contains(&second));
        called_since(before);
        drop(release);
        owner.join().unwrap();
    });
}

#[test]
fn original_children_reader_bound_and_not_found_precede_native_admission() {
    let mut file = tempfile::NamedTempFile::new().unwrap();
    file.write_all(&vec![0xff; MAX_PROC_BYTES as usize + 1])
        .unwrap();
    let before = calls();
    let error = read_bounded(file.path())
        .and_then(|bytes| selected(&bytes))
        .unwrap_err();
    assert_eq!(calls(), before);
    assert_eq!(error.to_string(), "worker proc input limit");
    assert!(error.downcast_ref::<std::str::Utf8Error>().is_none());
    let directory = tempfile::tempdir().unwrap();
    let error = read_bounded(&directory.path().join("vanished-children"))
        .and_then(|bytes| selected(&bytes))
        .unwrap_err();
    assert_eq!(calls(), before);
    assert_eq!(
        error.downcast_ref::<std::io::Error>().unwrap().kind(),
        ErrorKind::NotFound
    );
}

#[test]
fn ordinary_children_scan_keeps_the_original_expired_deadline() {
    let before = calls();
    let error = child_ids(Instant::now()).unwrap_err();
    assert_eq!(error.to_string(), "worker descendant cleanup deadline");
    assert_eq!(calls(), before);
}
