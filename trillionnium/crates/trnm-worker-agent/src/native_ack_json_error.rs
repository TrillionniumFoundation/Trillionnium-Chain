//! Reconstruct genuine diagnostics through the locked serde_json public APIs.
//!
//! Only fixed diagnostic fragments and synthetic whitespace are parsed. No
//! journal, path, Ack field, or original JSON input enters this module. Serde's
//! error code and position are private; `Error::custom` would change Syntax/Eof
//! into Data. A synthetic prefix therefore costs O(line + column) reads. The
//! prefix uses constant storage, but Serde still allocates its ordinary error
//! and bounded fragment storage. Allocator and diagnostic-time equivalence are
//! not claimed.

use serde::ser::SerializeMap;
use serde::{Serialize, Serializer};
use std::collections::BTreeMap;
use std::io::{self, Read};
use trnm_worker_task_state_boundary::ack_append::{JsonCategory, JsonError};

// This is the retained worker_journal::MAX_LOG_BYTES bound. The existing ABI
// does not publish the offending history line's exact extent. Do not substitute
// the newly encoded Ack's length for that unrelated history length.
const MAX_LOG_BYTES: u64 = 64 * 1024 * 1024;
const NESTED_ARRAYS: [u8; 128] = [b'['; 128];

/// Admit only diagnostics reachable from complete Ack append's Value history.
#[cold]
pub(super) fn original_json_error(
    diagnostic: &JsonError,
) -> Result<serde_json::Error, &'static str> {
    // append_ack serializes canonical typed fields before append. Its only
    // admitted JSON failure is a history record, parsed independently by
    // str::lines(); blank lines were already skipped. read_locked also required
    // a final LF, so the offending line is strictly shorter than the file cap.
    if !diagnostic.history
        || diagnostic.line != 1
        || diagnostic.column == 0
        || diagnostic.column >= MAX_LOG_BYTES
        || matches!(diagnostic.reason, 10 | 14 | 17 | 18)
    {
        // Numeric map-key errors (10/17), invalid UTF-8 inside a JSON string
        // (14), and non-finite serialized keys (18) are outside this original
        // Value + prevalidated UTF-8 domain. They are not normalized away.
        return Err("native Worker Ack JSON diagnostic is outside the original history domain");
    }
    genuine_error(diagnostic)
}

struct Fragment {
    bytes: &'static [u8],
    column: u64,
    numeric_key: bool,
}

fn fragment(reason: u32) -> Result<Fragment, &'static str> {
    // Reachable history fragments end at their failure position. The generic
    // invalid UTF-8 fragment needs its closing quote to produce Syntax, and the
    // full synthetic extent is checked separately below.
    let (bytes, column, numeric_key): (&[u8], u64, bool) = match reason {
        1 => (b"[", 1, false),
        2 => (b"{", 1, false),
        3 => (b"\"", 1, false),
        4 => (b"", 0, false),
        5 => (b"{\"\"0", 4, false),
        6 => (b"[0x", 3, false),
        7 => (b"{\"\":0x", 6, false),
        8 => (b"nx", 2, false),
        9 => (b"x", 1, false),
        10 => (b"{\"1x", 4, true),
        11 => (b"\"\\x", 3, false),
        12 => (b"01", 2, false),
        13 => (b"1e999", 5, false),
        // The streaming reader reports the invalid byte before the closing quote.
        14 => (b"\"\xff\"", 2, false),
        15 => (b"\"\x01", 2, false),
        16 => (b"{1", 2, false),
        17 => (b"{\"", 2, true),
        19 => (b"\"\\udc00", 7, false),
        20 => (b"[0,]", 4, false),
        21 => (b"0x", 2, false),
        22 => (b"\"\\ud800x", 8, false),
        23 => (&NESTED_ARRAYS, 128, false),
        _ => return Err("invalid native Worker Ack JSON reason"),
    };
    Ok(Fragment {
        bytes,
        column,
        numeric_key,
    })
}

/// Constant storage for an arbitrarily long admitted whitespace prefix.
struct DiagnosticInput {
    newlines: usize,
    spaces: usize,
    fragment: &'static [u8],
}

impl Read for DiagnosticInput {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
        // Short reads are valid. Serve one region per call, so the ordinary
        // line-one path does not build or iterate a region array per byte.
        if self.newlines != 0 {
            let count = self.newlines.min(output.len());
            output[..count].fill(b'\n');
            self.newlines -= count;
            return Ok(count);
        }
        if self.spaces != 0 {
            let count = self.spaces.min(output.len());
            output[..count].fill(b' ');
            self.spaces -= count;
            return Ok(count);
        }
        let count = self.fragment.len().min(output.len());
        output[..count].copy_from_slice(&self.fragment[..count]);
        self.fragment = &self.fragment[count..];
        Ok(count)
    }
}

struct NonFiniteKey;

impl Serialize for NonFiniteKey {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut map = serializer.serialize_map(Some(1))?;
        map.serialize_entry(&f64::NAN, &0u8)?;
        map.end()
    }
}

/// All 23 ABI reasons have genuine public constructions. Reason 18 is a
/// serializer-only Syntax error at (0, 0); it cannot be assigned a fake parser
/// position. The ordinary Ack entry above refuses that unreachable reason.
#[cold]
fn genuine_error(diagnostic: &JsonError) -> Result<serde_json::Error, &'static str> {
    let expected_category = match diagnostic.reason {
        1..=4 => JsonCategory::Eof,
        5..=23 => JsonCategory::Syntax,
        _ => return Err("invalid native Worker Ack JSON reason"),
    };
    if diagnostic.category != expected_category {
        return Err("native Worker Ack JSON reason/category mismatch");
    }
    let observed = if diagnostic.reason == 18 {
        if diagnostic.line != 0 || diagnostic.column != 0 {
            return Err("non-finite JSON map key has no parser position");
        }
        serde_json::to_writer(io::sink(), &NonFiniteKey).err()
    } else {
        let fragment = fragment(diagnostic.reason)?;
        if diagnostic.line == 0 || diagnostic.column < fragment.column {
            return Err("native Worker Ack JSON position precedes its required syntax");
        }
        let newlines = diagnostic.line - 1;
        let spaces = diagnostic.column - fragment.column;
        if newlines
            .checked_add(spaces)
            .and_then(|bytes| bytes.checked_add(fragment.bytes.len() as u64))
            .is_none_or(|bytes| bytes > MAX_LOG_BYTES)
        {
            return Err("native Worker Ack JSON diagnostic exceeds the original byte bound");
        }
        let mut input = DiagnosticInput {
            newlines: usize::try_from(newlines)
                .map_err(|_| "native Worker Ack JSON line exceeds host size")?,
            spaces: usize::try_from(spaces)
                .map_err(|_| "native Worker Ack JSON column exceeds host size")?,
            fragment: fragment.bytes,
        };
        if fragment.numeric_key {
            serde_json::from_reader::<_, BTreeMap<u64, u8>>(&mut input).err()
        } else {
            serde_json::from_reader::<_, serde_json::Value>(&mut input).err()
        }
    };
    let error = observed.ok_or("fixed Worker Ack diagnostic unexpectedly parsed successfully")?;
    let category = match expected_category {
        JsonCategory::Syntax => serde_json::error::Category::Syntax,
        JsonCategory::Eof => serde_json::error::Category::Eof,
    };
    if error.classify() != category
        || error.line() as u64 != diagnostic.line
        || error.column() as u64 != diagnostic.column
    {
        return Err("fixed Worker Ack diagnostic category or position differs");
    }
    let rendered = error.to_string();
    let message = if diagnostic.line == 0 {
        rendered.as_str()
    } else {
        rendered
            .rsplit_once(" at line ")
            .ok_or("fixed Worker Ack diagnostic lost its position")?
            .0
    };
    if message != diagnostic.message() {
        return Err("fixed Worker Ack diagnostic reason differs");
    }
    Ok(error)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn diagnostic(reason: u32, error: &serde_json::Error) -> JsonError {
        JsonError {
            reason,
            line: error.line() as u64,
            column: error.column() as u64,
            category: match error.classify() {
                serde_json::error::Category::Syntax => JsonCategory::Syntax,
                serde_json::error::Category::Eof => JsonCategory::Eof,
                other => panic!("unexpected original diagnostic category: {other:?}"),
            },
            history: true,
        }
    }

    fn same_error(original: serde_json::Error, rebuilt: serde_json::Error) {
        assert_eq!(rebuilt.to_string(), original.to_string());
        assert_eq!(format!("{rebuilt:?}"), format!("{original:?}"));
        assert_eq!(rebuilt.classify(), original.classify());
        assert_eq!(rebuilt.line(), original.line());
        assert_eq!(rebuilt.column(), original.column());
        assert_eq!(rebuilt.io_error_kind(), original.io_error_kind());
        let expected = anyhow::Error::new(original).context("invalid worker journal record");
        let actual = anyhow::Error::new(rebuilt).context("invalid worker journal record");
        assert_eq!(format!("{actual:#}"), format!("{expected:#}"));
        assert_eq!(
            actual.chain().map(ToString::to_string).collect::<Vec<_>>(),
            expected
                .chain()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
        );
        let actual = actual.downcast_ref::<serde_json::Error>().unwrap();
        let expected = expected.downcast_ref::<serde_json::Error>().unwrap();
        assert_eq!(actual.classify(), expected.classify());
        assert_eq!(
            (actual.line(), actual.column()),
            (expected.line(), expected.column())
        );
    }

    fn history_samples() -> Vec<(u32, String)> {
        let mut values: Vec<_> = [
            (1, "  [true, 0"),
            (2, " \t{\"a\":1"),
            (3, "  \"unfinished"),
            (4, "  fal"),
            (5, r#"{"different" false}"#),
            (6, r#"["α", 0 true]"#),
            (7, r#"{"a":null "b":false}"#),
            (8, " \tnulX"),
            (9, r#"{"a": ?}"#),
            (11, r#" ["p\x"]"#),
            (12, "  -01"),
            (13, "[2,1e999]"),
            (15, " [\"x\t\"]"),
            (16, r#"{"valid":0, false:0}"#),
            (19, r#""p\udc00""#),
            (20, r#"["a",0,]"#),
            (21, r#" {"ok":true}x"#),
            (22, r#""p\ud800!""#),
        ]
        .into_iter()
        .map(|(reason, input)| (reason, input.to_string()))
        .collect();
        values.push((
            23,
            format!(" {{\"a\":{}0{}}}", "[".repeat(128), "]".repeat(128)),
        ));
        values
    }

    #[test]
    fn all_reachable_history_reasons_preserve_original_serde_and_anyhow_errors() {
        let samples = history_samples();
        assert_eq!(samples.len(), 19);
        for (reason, input) in samples {
            let original = serde_json::from_str::<serde_json::Value>(&input).unwrap_err();
            let observed = diagnostic(reason, &original);
            let rebuilt = original_json_error(&observed).unwrap();
            same_error(original, rebuilt);
        }
    }

    #[test]
    fn generic_public_factory_covers_the_other_four_reasons_without_admitting_them_to_ack() {
        let other = [
            (
                10,
                serde_json::from_str::<BTreeMap<u64, u8>>(r#"{"18x":0}"#).unwrap_err(),
            ),
            (
                14,
                serde_json::from_slice::<serde_json::Value>(b"[\"\xff\"]").unwrap_err(),
            ),
            (
                17,
                serde_json::from_str::<BTreeMap<u64, u8>>(r#"{"word":0}"#).unwrap_err(),
            ),
            (18, serde_json::to_value(NonFiniteKey).unwrap_err()),
        ];
        for (reason, original) in other {
            let observed = diagnostic(reason, &original);
            assert!(original_json_error(&observed).is_err());
            let rebuilt = genuine_error(&observed).unwrap();
            same_error(original, rebuilt);
        }
    }

    #[test]
    fn invalid_unicode_fragment_preserves_public_reader_positions() {
        for prefix in [b"".as_slice(), b" ".as_slice(), b"\n\n    ".as_slice()] {
            for fragment in [
                b"\"\xff\"".as_slice(),
                b"[\"\xff\"]".as_slice(),
                b"{\"key\":\"\xff\"}".as_slice(),
                b"\"\xc3\xa9\xff\"".as_slice(),
            ] {
                let input = [prefix, fragment].concat();
                let original = serde_json::from_slice::<serde_json::Value>(&input).unwrap_err();
                let observed = diagnostic(14, &original);
                assert!(original_json_error(&observed).is_err());
                same_error(original, genuine_error(&observed).unwrap());
            }
        }
        // The terminator is still part of the bounded synthetic input, even
        // though it follows the reported error column.
        assert!(genuine_error(&JsonError {
            reason: 14,
            category: JsonCategory::Syntax,
            line: 1,
            column: MAX_LOG_BYTES,
            history: true,
        })
        .is_err());
    }

    #[test]
    fn virtual_prefix_preserves_real_positions_including_multibyte_input_columns() {
        for (reason, input) in history_samples() {
            let input = format!("\n\n                                {input}");
            let original = serde_json::from_str::<serde_json::Value>(&input).unwrap_err();
            assert_eq!(original.line(), 3);
            let observed = diagnostic(reason, &original);
            assert!(original_json_error(&observed).is_err());
            same_error(original, genuine_error(&observed).unwrap());
        }
        for (reason, input) in [(10, r#"{"18x":0}"#), (17, r#"{"word":0}"#)] {
            let input = format!("\n\n                                {input}");
            let original = serde_json::from_str::<BTreeMap<u64, u8>>(&input).unwrap_err();
            let observed = diagnostic(reason, &original);
            same_error(original, genuine_error(&observed).unwrap());
        }
    }

    #[test]
    fn invalid_reasons_categories_phases_and_positions_refuse_before_prefix_reads() {
        let original = serde_json::from_str::<serde_json::Value>("x").unwrap_err();
        let valid = diagnostic(9, &original);
        for invalid in [
            JsonError { reason: 0, ..valid },
            JsonError {
                reason: 24,
                ..valid
            },
            JsonError {
                category: JsonCategory::Eof,
                ..valid
            },
            JsonError {
                history: false,
                ..valid
            },
            JsonError { line: 0, ..valid },
            JsonError { line: 2, ..valid },
            JsonError {
                line: u64::MAX,
                ..valid
            },
            JsonError { column: 0, ..valid },
            JsonError {
                column: MAX_LOG_BYTES,
                ..valid
            },
            JsonError {
                column: u64::MAX,
                ..valid
            },
            JsonError {
                reason: 23,
                column: 127,
                ..valid
            },
        ] {
            assert!(original_json_error(&invalid).is_err(), "{invalid:?}");
        }
        assert!(genuine_error(&JsonError {
            line: u64::MAX,
            ..valid
        })
        .is_err());
        assert!(genuine_error(&JsonError {
            column: u64::MAX,
            ..valid
        })
        .is_err());
        assert!(genuine_error(&JsonError {
            line: MAX_LOG_BYTES,
            column: 2,
            ..valid
        })
        .is_err());
        assert!(genuine_error(&JsonError {
            reason: 18,
            line: 1,
            column: 1,
            ..valid
        })
        .is_err());
    }

    #[test]
    fn final_possible_history_column_uses_constant_prefix_storage_with_linear_work() {
        assert!(std::mem::size_of::<DiagnosticInput>() <= 64);
        let diagnostic = JsonError {
            reason: 9,
            category: JsonCategory::Syntax,
            line: 1,
            column: MAX_LOG_BYTES - 1,
            history: true,
        };
        let started = std::time::Instant::now();
        let error = original_json_error(&diagnostic).unwrap();
        assert_eq!(error.classify(), serde_json::error::Category::Syntax);
        assert_eq!(
            (error.line(), error.column()),
            (1, MAX_LOG_BYTES as usize - 1)
        );
        eprintln!(
            "synthetic diagnostic bytes={} elapsed_us={} (linear work; no prefix allocation)",
            diagnostic.column,
            started.elapsed().as_micros()
        );
    }
}
