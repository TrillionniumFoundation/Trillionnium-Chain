#[rustfmt::skip]
mod original {
fn is_invisible_filler(c: char) -> bool {
    matches!(
        c,
        '\u{FEFF}' // ZERO WIDTH NO-BREAK SPACE / BOM
            | '\u{200B}' // ZERO WIDTH SPACE
            | '\u{200C}' // ZERO WIDTH NON-JOINER
            | '\u{200D}' // ZERO WIDTH JOINER
            | '\u{200E}' // LEFT-TO-RIGHT MARK
            | '\u{200F}' // RIGHT-TO-LEFT MARK
            | '\u{061C}' // ARABIC LETTER MARK (bidi/invisible)
            | '\u{2060}' // WORD JOINER
            | '\u{2061}' // FUNCTION APPLICATION (invisible operator)
            | '\u{2062}' // INVISIBLE TIMES
            | '\u{2063}' // INVISIBLE SEPARATOR
            | '\u{2064}' // INVISIBLE PLUS
            | '\u{2066}' // LEFT-TO-RIGHT ISOLATE
            | '\u{2067}' // RIGHT-TO-LEFT ISOLATE
            | '\u{2068}' // FIRST STRONG ISOLATE
            | '\u{2069}' // POP DIRECTIONAL ISOLATE
            | '\u{00AD}' // SOFT HYPHEN
            | '\u{034F}' // COMBINING GRAPHEME JOINER (non-rendering)
            | '\u{180E}' // MONGOLIAN VOWEL SEPARATOR (historically zero-width)
            | '\u{FE0E}' // VARIATION SELECTOR-15 (text presentation)
            | '\u{FE0F}' // VARIATION SELECTOR-16 (emoji presentation)
    )
}

pub(crate) fn normalized_optional_field(value: Option<&str>) -> Option<String> {
    value
        .map(str::trim)
        .filter(|v| !v.is_empty())
        .map(ToOwned::to_owned)
}

pub(crate) fn trim_boundary_audit_fillers(value: &str) -> &str {
    value.trim_matches(|c: char| c.is_whitespace() || c.is_control() || is_invisible_filler(c))
}

pub(crate) fn normalized_provenance_label(value: Option<&str>, max_len: usize) -> Option<String> {
    let normalized = normalized_optional_field(value)?;
    let has_disallowed_chars = normalized
        .chars()
        .any(|c| c.is_control() || is_invisible_filler(c) || !c.is_ascii() || c.is_ascii_control());
    if !has_disallowed_chars && normalized.len() <= max_len {
        Some(normalized)
    } else {
        None
    }
}

pub(crate) fn normalize_provenance_fingerprint_lookup(value: &str) -> Option<String> {
    let mut normalized =
        trim_boundary_audit_fillers(normalized_optional_field(Some(value))?.as_str()).to_string();

    for _ in 0..16 {
        let bytes = normalized.as_bytes();
        let mut peeled = false;

        if bytes.len() >= 2
            && ((bytes[0] == b'\'' && bytes[bytes.len() - 1] == b'\'')
                || (bytes[0] == b'"' && bytes[bytes.len() - 1] == b'"')
                || (bytes[0] == b'`' && bytes[bytes.len() - 1] == b'`'))
        {
            normalized = normalized[1..normalized.len() - 1].trim().to_string();
            peeled = true;
        } else if bytes.len() >= 4
            && bytes[0] == b'\\'
            && bytes[bytes.len() - 2] == b'\\'
            && ((bytes[1] == b'\'' && bytes[bytes.len() - 1] == b'\'')
                || (bytes[1] == b'"' && bytes[bytes.len() - 1] == b'"')
                || (bytes[1] == b'`' && bytes[bytes.len() - 1] == b'`'))
        {
            normalized = normalized[2..normalized.len() - 2].trim().to_string();
            peeled = true;
        }

        if peeled {
            normalized = trim_boundary_audit_fillers(normalized.as_str()).to_string();
            if normalized.is_empty() {
                return None;
            }
            continue;
        }

        break;
    }
    normalized_provenance_label(Some(normalized.as_str()), 128).map(|v| v.to_ascii_lowercase())
}
}

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_lookup.rs"]
mod audit_lookup;

use audit_lookup::normalize;

unsafe extern "C" {
    fn trnm_worker_audit_lookup_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

const GUARD: usize = 19;
const FILL: u8 = 0xa5;
const INVALID: u32 = 0xffff_ffff;
const CAPACITY: u32 = 0xffff_fffe;

fn compare(value: &str) -> Option<String> {
    let expected = original::normalize_provenance_fingerprint_lookup(value);
    let observed = normalize(value).expect("real native typed lookup");
    assert_eq!(
        observed,
        expected,
        "original input has {} bytes",
        value.len()
    );
    observed
}

fn frame(value: &str) -> Vec<u8> {
    let mut result = Vec::with_capacity(4 + value.len());
    result.extend_from_slice(b"WFL1");
    result.extend_from_slice(value.as_bytes());
    result
}

fn raw_call(input: &[u8], capacity: usize, scratch_len: usize) -> (u32, Vec<u8>) {
    let mut original_input = vec![0x6b; GUARD];
    original_input.extend_from_slice(input);
    original_input.resize(GUARD + input.len() + GUARD, 0x6b);
    let mut admitted_input = original_input.clone();
    let mut output = vec![FILL; GUARD + capacity + GUARD];
    let mut scratch = vec![0x9c; GUARD + scratch_len + GUARD];
    let result = unsafe {
        trnm_worker_audit_lookup_hia_v1(
            admitted_input[GUARD..].as_mut_ptr().cast_const(),
            input.len(),
            output[GUARD..].as_mut_ptr(),
            capacity,
            scratch[GUARD..].as_mut_ptr(),
            scratch_len,
        )
    };
    assert_eq!(
        admitted_input, original_input,
        "native mutated input/guards"
    );
    assert!(scratch.iter().all(|&byte| byte == 0x9c));
    assert!(output[..GUARD].iter().all(|&byte| byte == FILL));
    assert!(output[GUARD + capacity..].iter().all(|&byte| byte == FILL));
    let admitted = &output[GUARD..GUARD + capacity];
    if matches!(result, INVALID | CAPACITY) {
        assert!(admitted.iter().all(|&byte| byte == FILL));
    } else {
        assert!(
            (1..=129).contains(&result),
            "unexpected native result {result}"
        );
        assert!(result as usize <= capacity);
        assert!(admitted[result as usize..].iter().all(|&byte| byte == FILL));
    }
    (result, admitted.to_vec())
}

fn expected_wire(value: Option<&str>) -> Vec<u8> {
    match value {
        None => vec![0],
        Some(text) => {
            let mut bytes = vec![1];
            bytes.extend_from_slice(text.as_bytes());
            bytes
        }
    }
}

fn whitespace() -> Vec<char> {
    (9..=13)
        .chain([32, 133, 160, 5760])
        .chain(8192..=8202)
        .chain([8232, 8233, 8239, 8287, 12288])
        .map(|value| char::from_u32(value).unwrap())
        .collect()
}

fn fillers() -> Vec<char> {
    [
        0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c, 0x2060, 0x2061, 0x2062, 0x2063,
        0x2064, 0x2066, 0x2067, 0x2068, 0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f,
    ]
    .into_iter()
    .map(|value| char::from_u32(value).unwrap())
    .collect()
}

#[test]
fn typed_lookup_matches_original_option_punctuation_and_all_ascii() {
    for value in [
        "",
        " \t\r\n ",
        "ABC",
        "***",
        "A  B",
        "'ABC\"",
        "\\",
        "\\'",
        "'",
        "\"",
        "\u{60}",
        "Opaque: Provider/Model-X_2",
        "A\u{e9}B",
        "A\0B",
        "\u{212a}",
    ] {
        compare(value);
    }
    for byte in 0..=127u8 {
        compare(&format!("A{}B", char::from(byte)));
    }
    assert_eq!(compare("***").as_deref(), Some("***"));
}

#[test]
fn typed_lookup_preserves_original_whitespace_fillers_and_control_boundaries() {
    let whitespace = whitespace();
    let fillers = fillers();
    assert_eq!(whitespace.len(), 25);
    assert_eq!(fillers.len(), 21);
    for code in whitespace.into_iter().chain(fillers).chain(
        (0..=31)
            .chain(127..=159)
            .map(|n| char::from_u32(n).unwrap()),
    ) {
        assert_eq!(compare(&format!("{code}ABC{code}")).as_deref(), Some("abc"));
        compare(&format!("A{code}B"));
        assert_eq!(
            compare(&format!("'{code}ABC{code}'")).as_deref(),
            Some("abc")
        );
    }
    for code in [
        0x202a, 0x202b, 0x202c, 0x202d, 0x202e, 0x2065, 0x206a, 0x206f,
    ] {
        let code = char::from_u32(code).unwrap();
        assert_eq!(compare(&format!("{code}ABC{code}")), None);
    }
}

#[test]
fn typed_lookup_preserves_six_quote_forms_and_sixteen_iteration_limit() {
    for quote in ['\'', '"', '\u{60}'] {
        for escaped in [false, true] {
            let token = if escaped {
                format!("\\{quote}")
            } else {
                quote.to_string()
            };
            for depth in [0, 1, 2, 15, 16, 17, 31, 32, 33, 63, 64, 65, 78, 79] {
                compare(&format!(
                    "{}ABC{}",
                    token.repeat(depth),
                    token.repeat(depth)
                ));
                compare(&token.repeat(depth * 2));
            }
        }
    }
}

#[test]
fn typed_lookup_keeps_two_independent_invocations_including_second_none() {
    for quote in ['\'', '"', '\u{60}'] {
        for depth in [16usize, 17, 32, 33] {
            let token = quote.to_string();
            let source = format!("{}ABC{}", token.repeat(depth), token.repeat(depth));
            let first = compare(&source).unwrap();
            let remaining = depth.saturating_sub(16);
            assert_eq!(
                first,
                format!("{}abc{}", token.repeat(remaining), token.repeat(remaining))
            );
            let second = compare(&first).unwrap();
            let remaining = remaining.saturating_sub(16);
            assert_eq!(
                second,
                format!("{}abc{}", token.repeat(remaining), token.repeat(remaining))
            );
        }
        let first = compare(&quote.to_string().repeat(34)).unwrap();
        assert_eq!(first, quote.to_string().repeat(2));
        assert_eq!(compare(&first), None);
    }
}

#[test]
fn typed_lookup_checks_final_128_bytes_after_first_invocation() {
    for length in [0, 1, 126, 127, 128, 129, 255] {
        let raw = "A".repeat(length);
        let expected = if (1..=128).contains(&length) {
            Some("a".repeat(length))
        } else {
            None
        };
        assert_eq!(compare(&raw), expected);
        let wrapped = format!("{}{}{}", "'".repeat(17), raw, "'".repeat(17));
        compare(&wrapped);
    }
    assert_eq!(
        compare(&format!(
            "{}{}{}",
            "'".repeat(17),
            "A".repeat(126),
            "'".repeat(17)
        ))
        .as_ref()
        .map(String::len),
        Some(128)
    );
    assert_eq!(
        compare(&format!(
            "{}{}{}",
            "'".repeat(17),
            "A".repeat(127),
            "'".repeat(17)
        )),
        None
    );
}

#[test]
fn typed_lookup_has_no_17mib_raw_admission_limit() {
    for character in ['\u{200b}', '\u{3000}'] {
        let mut raw = character.to_string().repeat(6 * 1024 * 1024);
        raw.push_str("ABC");
        assert!(raw.len() > 17 * 1024 * 1024);
        assert_eq!(compare(&raw).as_deref(), Some("abc"));
    }
    assert_eq!(compare(&"A".repeat(18 * 1024 * 1024)), None);
}

#[test]
fn typed_lookup_accepts_input_above_64mib_before_native_admission() {
    let mut raw = "\u{200b}".repeat((64 * 1024 * 1024) / 3 + 1);
    raw.push_str("ABC");
    assert!(raw.len() > 64 * 1024 * 1024);
    assert_eq!(compare(&raw).as_deref(), Some("abc"));
}

#[test]
fn raw_lookup_valid_frames_have_atomic_short_outputs_and_preserved_spans() {
    for raw in [
        "".to_owned(),
        "A".to_owned(),
        "***".to_owned(),
        "Z".repeat(128),
        "Z".repeat(129),
    ] {
        let normalized = original::normalize_provenance_fingerprint_lookup(&raw);
        let expected = expected_wire(normalized.as_deref());
        let input = frame(&raw);
        for capacity in 0..expected.len() {
            assert_eq!(raw_call(&input, capacity, 0).0, CAPACITY);
        }
        for capacity in [expected.len(), expected.len() + 7, 160] {
            let (result, output) = raw_call(&input, capacity, 31);
            assert_eq!(result as usize, expected.len());
            assert_eq!(&output[..expected.len()], expected);
        }
    }
}

#[test]
fn raw_lookup_rejects_header_and_utf8_before_zero_capacity() {
    let mut bad = vec![
        vec![],
        b"W".to_vec(),
        b"WF".to_vec(),
        b"WFL".to_vec(),
        b"WFL0ABC".to_vec(),
    ];
    for bytes in [
        vec![0x80],
        vec![0xc0, 0xaf],
        vec![0xc2],
        vec![0xe0, 0x80, 0x80],
        vec![0xed, 0xa0, 0x80],
        vec![0xf4, 0x90, 0x80, 0x80],
        vec![0xf5, 0x80, 0x80, 0x80],
        vec![0xe2, 0x82],
        vec![b'A', 0xff, b'B'],
    ] {
        let mut input = b"WFL1".to_vec();
        input.extend(bytes);
        bad.push(input);
    }
    for input in bad {
        for capacity in [0, 1, 129] {
            assert_eq!(raw_call(&input, capacity, 31).0, INVALID);
        }
    }
}

#[test]
fn raw_lookup_valid_empty_requires_one_output_byte() {
    for raw in ["", " \t\r\n", "\0", "\u{200b}", "''", "\\'\\'"] {
        let input = frame(raw);
        assert_eq!(raw_call(&input, 0, 0).0, CAPACITY);
        let (result, output) = raw_call(&input, 1, 31);
        assert_eq!(result, 1);
        assert_eq!(output, [0]);
    }
}

#[test]
fn raw_lookup_late_invalid_utf8_remains_malformed_and_atomic() {
    let mut input = frame(&"A".repeat(18 * 1024 * 1024));
    input.push(0x80);
    for capacity in [0, 129] {
        assert_eq!(raw_call(&input, capacity, 31).0, INVALID);
    }
}

#[test]
fn typed_lookup_is_stable_for_deterministic_valid_unicode_cases() {
    let alphabet = [
        'A',
        'z',
        ' ',
        '\t',
        '\0',
        '\u{85}',
        '\u{200b}',
        '\u{3000}',
        '\u{2065}',
        '\u{1f9fe}',
        '\'',
        '"',
        '\u{60}',
        '\\',
        '*',
        ':',
    ];
    let mut state = 0x913b_2026_1222u64;
    for case in 0..1024usize {
        let mut text = String::new();
        for _ in 0..case % 257 {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
            text.push(alphabet[((state >> 32) as usize) % alphabet.len()]);
        }
        compare(&text);
    }
}
