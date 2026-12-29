// Included in descendant_owner; verify the actual ordinary child-list selector.
use super::*;
use std::{
    io::Write,
    os::unix::process::CommandExt,
    process::{Child, Command, Stdio},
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
    assert!(
        selected_file(b"x \xff")
            .unwrap_err()
            .downcast_ref::<std::str::Utf8Error>()
            .is_some()
    );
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
