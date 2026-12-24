//! Standalone tests for the real stock Selfhost display object and typed bridge.
//!
//! Compile as a Rust test crate linked to the pinned native object's renamed
//! `trnm_worker_audit_display_labels_hia_v1` symbol. No fake entry, compiler
//! fallback, Cargo source splice or ordinary Worker qualification is supplied
//! here. The wide cases deliberately exceed the Direct wrapper's fixture cap.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_display.rs"]
mod audit_display;

use audit_display::{project, DisplayField};

const INVALID: u32 = 0xffff_ffff;
const INSUFFICIENT: u32 = 0xffff_fffe;
const GUARD_BYTES: usize = 17;
const FILL: u8 = 0xa5;
const INPUT_FILL: u8 = 0x6b;
const SCRATCH_FILL: u8 = 0x9c;

unsafe extern "C" {
    fn trnm_worker_audit_display_labels_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn frame(kind: u8, value: Option<&[u8]>) -> Vec<u8> {
    let mut bytes = b"WJP1".to_vec();
    bytes.extend_from_slice(&[kind, u8::from(value.is_some())]);
    bytes.extend_from_slice(value.unwrap_or(&[]));
    bytes
}

fn raw_call(wire: &[u8], capacity: usize) -> (u32, Vec<u8>) {
    let mut input = wire.to_vec();
    input.resize(wire.len() + GUARD_BYTES, INPUT_FILL);
    let input_before = input.clone();
    let mut output = vec![FILL; capacity + GUARD_BYTES];
    let mut scratch = [SCRATCH_FILL; 2 * GUARD_BYTES];
    // SAFETY: the standalone executable links the actual source-bound Selfhost
    // object with this exact ABI. These distinct live allocations include
    // guards outside every admitted span; zero capacities still have a live
    // guard pointer. No pointer or external authority escapes the call.
    let status = unsafe {
        trnm_worker_audit_display_labels_hia_v1(
            input.as_ptr(),
            wire.len(),
            output.as_mut_ptr(),
            capacity,
            scratch.as_mut_ptr(),
            GUARD_BYTES,
        )
    };
    assert_eq!(input, input_before);
    assert_eq!(scratch, [SCRATCH_FILL; 2 * GUARD_BYTES]);
    assert_eq!(output[capacity..], [FILL; GUARD_BYTES]);
    (status, output)
}

#[test]
fn typed_optional_aliases_and_labels_match_exact_expected_values() {
    use DisplayField::{Adapter, Model, Provider, SchemaVersion};

    for field in [SchemaVersion, Provider, Model, Adapter] {
        assert_eq!(project(field, None).unwrap(), None);
        assert_eq!(project(field, Some("")).unwrap(), None);
    }
    for (field, input, expected) in [
        (SchemaVersion, " LLM.v1 ", Some("llm.v1")),
        (SchemaVersion, "LLM2", Some("llm.v2")),
        (SchemaVersion, "l/鏈l_m\0v.2", Some("llm.v2")),
        (SchemaVersion, "LLM.v10", None),
        (SchemaVersion, "ＬＬＭ-v2", None),
        (SchemaVersion, "LLM.v3", None),
        (Provider, " \tKeep Case !\u{85}", Some("Keep Case !")),
        (Model, "a B  c!", Some("a B  c!")),
        (Adapter, "A\"\\B", Some("A\"\\B")),
        (Provider, "a\0b", None),
        (Model, "a\u{a0}b", None),
        (Adapter, "B\u{200b}", None),
        (Provider, "a\x7fb", None),
        (Model, "Model😀", None),
        (Adapter, "a\tb", None),
    ] {
        assert_eq!(
            project(field, Some(input)).unwrap().as_deref(),
            expected,
            "{field:?}: {input:?}"
        );
    }
}

#[test]
fn typed_all_original_unicode_whitespace_and_trimmed_length_edges() {
    use DisplayField::{Adapter, Model, Provider};

    let whitespace = [
        9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005,
        0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
    ];
    for code in whitespace {
        let space = char::from_u32(code).unwrap();
        for field in [Provider, Model, Adapter] {
            let text = format!("{space}Keep Case !{space}");
            assert_eq!(
                project(field, Some(&text)).unwrap().as_deref(),
                Some("Keep Case !")
            );
            assert_eq!(project(field, Some(&space.to_string())).unwrap(), None);
        }
    }
    for (field, maximum) in [(Provider, 64), (Model, 128), (Adapter, 64)] {
        for length in [maximum - 1, maximum, maximum + 1] {
            let label = "x".repeat(length);
            let source = format!("\u{3000}{label}\u{85}");
            let expected = (length <= maximum).then_some(label);
            assert_eq!(project(field, Some(&source)).unwrap(), expected);
        }
    }
}

#[test]
fn raw_abi_validates_the_complete_frame_before_capacity_or_output_mutation() {
    let malformed = [
        Vec::new(),
        b"WJP1\x01".to_vec(),
        b"WJP2\x01\x01A".to_vec(),
        b"WJP1\x04\x01A".to_vec(),
        b"WJP1\x02\x02A".to_vec(),
        b"WJP1\x01\x00A".to_vec(),
        frame(0, Some(b"LLM2\xff")),
        frame(0, Some(b"LLLLLL\xff")),
        frame(1, Some(b"\xc3")),
        frame(1, Some(b"\xc0\xa0A")),
        frame(2, Some(b"\xed\xa0\x80")),
        frame(3, Some(b"\xf4\x90\x80\x80")),
    ];
    for wire in malformed {
        for capacity in [0, 1, 129] {
            let (status, output) = raw_call(&wire, capacity);
            assert_eq!(status, INVALID, "{wire:?}");
            assert_eq!(output, vec![FILL; capacity + GUARD_BYTES]);
        }
    }
}

#[test]
fn raw_abi_short_outputs_refuse_atomically_and_all_success_tails_stay_untouched() {
    let provider = "p".repeat(64);
    let model = "m".repeat(128);
    let adapter = "a".repeat(64);
    let cases = [
        (frame(0, None), vec![0]),
        (frame(0, Some(b"unknown")), vec![0]),
        (frame(0, Some(b"LLM.v2")), b"\x01llm.v2".to_vec()),
        (
            frame(1, Some(provider.as_bytes())),
            [b"\x01".as_slice(), provider.as_bytes()].concat(),
        ),
        (
            frame(2, Some(model.as_bytes())),
            [b"\x01".as_slice(), model.as_bytes()].concat(),
        ),
        (
            frame(3, Some(adapter.as_bytes())),
            [b"\x01".as_slice(), adapter.as_bytes()].concat(),
        ),
    ];
    for (wire, wanted) in cases {
        for capacity in 0..wanted.len() {
            let (status, output) = raw_call(&wire, capacity);
            assert_eq!(status, INSUFFICIENT);
            assert_eq!(output, vec![FILL; capacity + GUARD_BYTES]);
        }
        for capacity in [wanted.len(), wanted.len() + 7] {
            let (status, output) = raw_call(&wire, capacity);
            assert_eq!(status as usize, wanted.len());
            assert_eq!(&output[..wanted.len()], wanted.as_slice());
            assert!(output[wanted.len()..].iter().all(|&byte| byte == FILL));
        }
    }
    for kind in 0..4 {
        assert_eq!(
            raw_call(&frame(kind, Some(b"")), 1),
            (1, [vec![0], vec![FILL; GUARD_BYTES]].concat())
        );
    }
}

#[test]
fn typed_wide_unicode_boundary_whitespace_preserves_valid_labels() {
    for bytes in [(1 << 20) + 1, (17 << 20) + 1] {
        let padding = "\u{3000}".repeat((bytes + 2) / 3);
        assert!(padding.len() >= bytes);
        for field in [
            DisplayField::Provider,
            DisplayField::Model,
            DisplayField::Adapter,
        ] {
            let value = format!("{padding}Keep Case !{padding}");
            assert_eq!(
                project(field, Some(&value)).unwrap().as_deref(),
                Some("Keep Case !")
            );
            assert_eq!(value.len(), 2 * padding.len() + "Keep Case !".len());
        }
    }
}

#[test]
fn typed_wide_schema_punctuation_keeps_valid_aliases() {
    for bytes in [(1 << 20) + 1, (17 << 20) + 1] {
        let mut value = "!🧾\0-_".repeat(bytes / 8 + 1);
        assert!(value.len() > bytes);
        value.push_str("L-L_M/v.2");
        assert_eq!(
            project(DisplayField::SchemaVersion, Some(&value))
                .unwrap()
                .as_deref(),
            Some("llm.v2")
        );
        value.push('X');
        assert_eq!(
            project(DisplayField::SchemaVersion, Some(&value)).unwrap(),
            None
        );
    }
}

#[test]
fn typed_near_journal_byte_limit_keeps_a_short_valid_label() {
    let bytes = (64 << 20) - 4096;
    let mut value = "\u{3000}".repeat((bytes - 1) / 3);
    value.push('P');
    value.push_str(&" ".repeat(bytes - value.len()));
    assert_eq!(value.len(), bytes);
    assert_eq!(
        project(DisplayField::Provider, Some(&value))
            .unwrap()
            .as_deref(),
        Some("P")
    );
    assert_eq!(value.len(), bytes);
}

#[test]
fn typed_wide_noncanonical_label_is_absent_without_transport_failure() {
    let value = "m".repeat((17 << 20) + 1);
    assert_eq!(project(DisplayField::Model, Some(&value)).unwrap(), None);
}
