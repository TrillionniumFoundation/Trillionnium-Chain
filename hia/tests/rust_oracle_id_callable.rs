//! Compare the real HIA callable with the retained Rust ID function bodies.
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_oracle::{OracleError, OracleSourceId};

#[path = "../platform/oracle_id_callable_v1/binding.rs"]
mod binding;
use binding::IdDecision;

// The driver extracts these complete bodies from the retained crate, verifies
// their fixed digest, and records the generated input.
include!(env!("TRNM_ORACLE_ID_ORIGINAL_DECLARATIONS"));

static NATIVE_CALLS: AtomicU64 = AtomicU64::new(0);

fn source_decision(raw: &str, value: Result<String, OracleError>) -> IdDecision {
    match value {
        Ok(canonical) => IdDecision::Canonical(canonical),
        Err(OracleError::EmptySourceId) => IdDecision::Empty,
        Err(OracleError::NonCanonicalSourceId {
            raw: rejected,
            canonical,
        }) => {
            assert_eq!(rejected, raw);
            IdDecision::NonCanonical(canonical)
        }
        Err(error) => panic!("unexpected source ID error: {error:?}"),
    }
}

fn feed_decision(raw: &str) -> IdDecision {
    match validate_canonical_feed_id(raw) {
        Ok(canonical) => IdDecision::Canonical(canonical),
        Err(OracleError::EmptyFeedId) => IdDecision::Empty,
        Err(OracleError::NonCanonicalFeedId {
            raw: rejected,
            canonical,
        }) => {
            assert_eq!(rejected, raw);
            IdDecision::NonCanonical(canonical)
        }
        Err(error) => panic!("unexpected feed ID error: {error:?}"),
    }
}

fn compare(raw: &str) {
    let actual = binding::classify(raw).expect("real HIA callable frame");
    NATIVE_CALLS.fetch_add(1, Ordering::Relaxed);
    assert_eq!(
        actual,
        source_decision(raw, validate_canonical_source_id(raw)),
        "retained source function"
    );
    assert_eq!(actual, feed_decision(raw), "retained feed function");
    assert_eq!(
        actual,
        source_decision(
            raw,
            OracleSourceId::parse(raw).map(|source| source.as_str().to_owned())
        ),
        "ordinary retained public source parser"
    );
}

#[test]
fn typed_source_and_feed_outcomes() {
    let values = [
        "",
        "venue.main-9",
        " ALPHA ",
        "\t\r\n ",
        "\u{2003}ALPHA\u{a0}",
        "\u{85}",
        "\u{c4}",
        "a\u{200b}b",
        "\u{feff}",
        "a\u{2003}b",
        "ab\u{7f}cd",
        "\u{1}Ab\u{2}",
        "a\0b",
        "x\u{10ffff}y",
        "e\u{301}",
        "\u{3000}BTC/USD\u{202f}",
        "\u{180e}",
        "\u{2060}",
    ];
    for raw in values {
        compare(raw);
    }
    println!("Oracle ID typed cases: {} real native calls", values.len());
}

#[test]
fn every_unicode_scalar_at_boundary_and_inside_id() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    let mut count = 0_u64;
    let mut raw = String::with_capacity(6);
    for value in 0..=0x10ffff {
        let Some(character) = char::from_u32(value) else {
            continue;
        };
        raw.clear();
        raw.push(character);
        compare(&raw);
        raw.clear();
        raw.push('x');
        raw.push(character);
        raw.push('y');
        compare(&raw);
        count += 1;
    }
    assert_eq!(count, 1_112_064);
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 2 * count);
    println!(
        "Oracle ID Unicode scalars: {count}; real native calls: {}",
        2 * count
    );
}

#[test]
fn deterministic_mixed_strings() {
    let alphabet = [
        'a',
        'Z',
        '-',
        '.',
        '0',
        ' ',
        '\t',
        '\0',
        '\u{7f}',
        '\u{85}',
        '\u{a0}',
        '\u{2003}',
        '\u{2028}',
        '\u{202f}',
        '\u{3000}',
        '\u{200b}',
        '\u{feff}',
        '\u{301}',
        '\u{c4}',
        '\u{4e2d}',
        '\u{1f642}',
    ];
    let mut state = 0x1950_0abc_1234_5678_u64;
    for index in 0..4096 {
        let mut raw = String::new();
        for _ in 0..index % 97 {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            raw.push(alphabet[state as usize % alphabet.len()]);
        }
        compare(&raw);
    }
    println!("Oracle ID mixed strings: 4096 real native calls");
}

#[test]
fn strings_larger_than_one_mebibyte_have_no_new_input_cap() {
    let raw = "v".repeat((1 << 20) + 73);
    compare(&raw);
    compare(&format!("V{raw}V"));
    compare(&format!("\u{2003}{raw}\u{3000}"));
    compare(&format!("{raw}\0"));
    println!("Oracle ID large strings: 4 real native calls");
}

#[test]
fn simultaneous_callers_share_no_workspace() {
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    std::thread::scope(|scope| {
        for worker in 0..6 {
            scope.spawn(move || {
                for index in 0..500 {
                    compare(&format!(" Worker-{worker}-{index} "));
                }
            });
        }
    });
    assert_eq!(NATIVE_CALLS.load(Ordering::Relaxed) - before, 3000);
    println!("Oracle ID parallel callers: 3000 real native calls");
}
