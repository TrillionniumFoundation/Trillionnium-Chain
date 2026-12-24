//! Explicit bounded UTF-8 lexical value path. Transition and owner remain Rust.
#![deny(unsafe_op_in_unsafe_fn)]
use super::{RequestStateError, RequestStatus};

pub(super) const MAX_BODY: usize = 4096;
const GUARD: usize = 16;
const MARK: u8 = 0xa5;
const HEADER: usize = 64;
const UNKNOWN_PREFIX: &str = "unknown request state: ";
const UNKNOWN_CODE: &str = "RequestStateUnknown";

unsafe extern "C" {
    fn trnm_request_status_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
}

#[cfg(test)]
thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn word(output: &[u8], index: usize) -> u64 {
    let start = 8 + index * 8;
    u64::from_le_bytes(
        output[start..start + 8]
            .try_into()
            .expect("RQS native word"),
    )
}

fn state(tag: u64) -> RequestStatus {
    match tag {
        0 => RequestStatus::Open,
        1 => RequestStatus::Assigned,
        2 => RequestStatus::CommitQueued,
        3 => RequestStatus::RevealSubmitted,
        4 => RequestStatus::Rejected,
        5 => RequestStatus::FailedAdapter,
        6 => RequestStatus::FailedSubmission,
        _ => panic!("RQS native state tag outside contract"),
    }
}

fn decode(input: &str, output: &[u8]) -> Result<RequestStatus, RequestStateError> {
    assert!(output.len() >= HEADER, "RQS native header extent");
    assert_eq!(&output[..8], b"RQSR0001", "RQS native header identity");
    let kind = word(output, 0);
    let from = word(output, 1);
    let to = word(output, 2);
    let flags = word(output, 3);
    let extent = |i| usize::try_from(word(output, i)).expect("RQS native output extent");
    let display_len = extent(4);
    let detail_len = extent(5);
    let code_len = extent(6);
    let display_end = HEADER.checked_add(display_len).expect("RQS display extent");
    let detail_end = display_end
        .checked_add(detail_len)
        .expect("RQS detail extent");
    let code_end = detail_end.checked_add(code_len).expect("RQS code extent");
    assert!(code_end <= output.len(), "RQS native result extent");
    assert!(
        output[code_end..].iter().all(|b| *b == MARK),
        "RQS native output suffix"
    );
    let display =
        std::str::from_utf8(&output[HEADER..display_end]).expect("RQS native display UTF-8");
    let detail =
        std::str::from_utf8(&output[display_end..detail_end]).expect("RQS native detail UTF-8");
    let code = std::str::from_utf8(&output[detail_end..code_end]).expect("RQS native code UTF-8");
    match kind {
        0 => {
            assert_eq!(from, to, "RQS parse identity");
            let value = state(to);
            // Numeric flags are checked against the unchanged typed value
            // predicates. They do not supply a transition/owner authority.
            let terminal = u64::from(value.is_terminal());
            assert_eq!(flags, terminal | 2 | (terminal << 2), "RQS parse flags");
            assert_eq!(display, value.as_str(), "RQS parse display");
            assert!(detail.is_empty() && code.is_empty(), "RQS positive payload");
            Ok(value)
        }
        1 => {
            assert_eq!((from, to, flags), (255, 255, 0), "RQS unknown header");
            assert_eq!(detail, input.trim(), "RQS exact unknown detail");
            assert_eq!(code, UNKNOWN_CODE, "RQS unknown code");
            assert_eq!(
                display.strip_prefix(UNKNOWN_PREFIX),
                Some(detail),
                "RQS unknown display"
            );
            Err(RequestStateError::UnknownState {
                input: detail.to_owned(),
            })
        }
        _ => panic!("RQS native parse result kind outside contract"),
    }
}

pub(super) fn parse(input: &str) -> Result<RequestStatus, RequestStateError> {
    assert!(input.len() <= MAX_BODY, "RQS selected input geometry");
    let input_len = 16 + input.len();
    // Every unknown result carries the trimmed bytes twice (detail/display)
    // plus the exact fixed prefix/code; positive results fit this as well.
    let capacity = HEADER + 2 * input.len() + UNKNOWN_PREFIX.len() + UNKNOWN_CODE.len();
    let mut i = vec![MARK; input_len + 2 * GUARD];
    let frame = &mut i[GUARD..GUARD + input_len];
    frame[..16].fill(0);
    frame[..4].copy_from_slice(b"RQS1");
    frame[8..16].copy_from_slice(&(input.len() as u64).to_le_bytes());
    frame[16..].copy_from_slice(input.as_bytes());
    let original = i.clone();
    let mut o = vec![MARK; capacity + 2 * GUARD];
    let mut s = [MARK; 19 + 2 * GUARD];
    #[cfg(test)]
    CALLS.with(|x| x.set(x.get() + 1));
    // SAFETY: exact pinned synchronous byte ABI; three disjoint live extents,
    // no C strings, owner pointers, queue, transition mutation or retained spans.
    let status = unsafe {
        trnm_request_status_step_hia_v1(
            i[GUARD..].as_ptr(),
            input_len,
            o[GUARD..].as_mut_ptr(),
            capacity,
            s[GUARD..].as_mut_ptr(),
            19,
        )
    };
    assert_eq!(i, original, "RQS native input changed");
    assert_eq!(s, [MARK; 19 + 2 * GUARD], "RQS native scratch changed");
    assert_eq!(o[..GUARD], [MARK; GUARD], "RQS native output prefix");
    assert_eq!(
        o[GUARD + capacity..],
        [MARK; GUARD],
        "RQS native output outer suffix"
    );
    if status != 0 {
        assert!(o.iter().all(|b| *b == MARK), "RQS native refusal published");
        panic!("RQS native parse contract failure: {status}");
    }
    decode(input, &o[GUARD..GUARD + capacity])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordinary_bounded_parse_matches_exact_original_lexical_values() {
        let states = [
            "OPEN",
            "ASSIGNED",
            "COMMIT_QUEUED",
            "REVEAL_SUBMITTED",
            "REJECTED",
            "FAILED_ADAPTER",
            "FAILED_SUBMISSION",
        ];
        let whitespace: Vec<char> = (0..=0x10ffff)
            .filter_map(char::from_u32)
            .filter(|x| x.is_whitespace())
            .collect();
        assert_eq!(whitespace.len(), 25);
        let before = CALLS.with(|x| x.get());
        let mut count = 0usize;
        for state in states {
            let names = [
                state.to_owned(),
                state.to_ascii_lowercase(),
                state.to_ascii_lowercase().replace('_', "-"),
                state.to_ascii_lowercase().replace('_', " "),
            ];
            for name in names {
                for left in &whitespace {
                    for right in &whitespace {
                        let text = format!("{left}{name}{right}");
                        assert_eq!(
                            RequestStatus::parse(&text),
                            RequestStatus::parse_original(&text)
                        );
                        count += 1;
                    }
                }
            }
        }
        for text in [
            "",
            "pending-ish",
            "  unknown-state\0链  ",
            "aſſigned",
            "REJECTEK",
            "\u{feff}OPEN",
            "COMMIT\tQUEUED",
            "COMMIT--QUEUED",
            "\u{1c}OPEN",
            "链/交易",
        ] {
            let original = RequestStatus::parse_original(text);
            let actual = RequestStatus::parse(text);
            assert_eq!(actual, original);
            if let Err(error) = actual {
                let old = original.unwrap_err();
                assert_eq!(error.to_string(), old.to_string());
                assert_eq!(error.stable_code(), old.stable_code());
            }
            count += 1;
        }
        assert_eq!(CALLS.with(|x| x.get()) - before, count);
    }

    #[test]
    fn exact_bounded_domain_and_no_new_unbounded_limit() {
        let inside = format!("{}OPEN", " ".repeat(MAX_BODY - 4));
        let outside = format!("{}OPEN", " ".repeat(MAX_BODY - 3));
        let unknown_inside = "链".repeat(MAX_BODY / 3) + "x";
        let unknown_outside = "链".repeat(MAX_BODY / 3 + 1);
        let before = CALLS.with(|x| x.get());
        assert_eq!(inside.len(), MAX_BODY);
        assert_eq!(unknown_inside.len(), MAX_BODY);
        assert_eq!(
            RequestStatus::parse(&inside),
            RequestStatus::parse_original(&inside)
        );
        assert_eq!(
            RequestStatus::parse(&unknown_inside),
            RequestStatus::parse_original(&unknown_inside)
        );
        assert_eq!(CALLS.with(|x| x.get()) - before, 2);
        for text in [outside, unknown_outside, " ".repeat(150_000) + "OPEN"] {
            assert!(text.len() > MAX_BODY);
            assert_eq!(
                RequestStatus::parse(&text),
                RequestStatus::parse_original(&text)
            );
        }
        assert_eq!(CALLS.with(|x| x.get()) - before, 2);
    }

    #[test]
    fn bad_native_records_fail_closed_without_lexical_fallback() {
        let mut valid = vec![MARK; 100];
        valid[..8].copy_from_slice(b"RQSR0001");
        for (i, value) in [0u64, 0, 0, 2, 4, 0, 0].iter().enumerate() {
            valid[8 + 8 * i..16 + 8 * i].copy_from_slice(&value.to_le_bytes());
        }
        valid[HEADER..HEADER + 4].copy_from_slice(b"OPEN");
        assert_eq!(decode("OPEN", &valid), Ok(RequestStatus::Open));
        for offset in [0, 8, 16, 24, 32, 40, 48, 56, 64, 68] {
            let mut corrupt = valid.clone();
            corrupt[offset] ^= 0x80;
            assert!(std::panic::catch_unwind(|| decode("OPEN", &corrupt)).is_err());
        }
    }
}
