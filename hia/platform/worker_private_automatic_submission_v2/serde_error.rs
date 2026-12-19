//! Genuine serde_json diagnostics for the retained automatic-submission parser.
//!
//! No original row, path, file descriptor, or business parser enters this
//! module. Syntax/Eof errors come from fixed diagnostic fragments. Data errors
//! use the same public serde::de::Error methods as the original derive, inside
//! a DeserializeSeed over synthetic whitespace and one numeric marker. The
//! real JSON deserializer supplies the position through its ordinary error
//! path. No private Error layout or custom error text is manufactured.
//!
//! Position reconstruction costs O(column) byte reads with constant prefix
//! storage. Unexpected strings and the final error message retain their real
//! allocation costs. Diagnostic-time, allocator, and panic equivalence are not
//! claimed. The caller must validate the complete native DTO, including its
//! category, reserved words, live string extent, and owner lifetime.

use serde::de::{self, DeserializeSeed, Unexpected, Visitor};
use serde::Deserializer;
use std::fmt;
use std::io::{self, Read};

const MAX_LOG_BYTES: usize = 64 * 1024 * 1024;
const NO_FIELD: u64 = u64::MAX;
const FIELDS: [&str; 9] = [
    "ts_unix_ms",
    "task_id",
    "worker",
    "nonce",
    "commit_hash",
    "result_hash",
    "salt_hex",
    "commit_cmd",
    "reveal_cmd",
];

/// Classified data retained by the same failing native decoder invocation.
///
/// unexpected_str is the decoded UTF-8 string in native scratch, copied into
/// the v2 owner result before scratch release. It is never parsed again.
/// For kind 6, bits is the decoded byte length; for numeric kinds it contains
/// the original full numeric representation. Other kinds follow WJSUBD01.
#[derive(Clone, Copy, Debug)]
pub struct SubmissionDiagnostic<'a> {
    pub line: usize,
    pub column: usize,
    pub code: u64,
    pub kind: u64,
    pub bits: u64,
    pub field: u64,
    pub sequence_len: usize,
    pub unexpected_str: Option<&'a str>,
}

/// Recover the genuine original Serde error for one automatic journal row.
#[cold]
pub fn original_submission_error(
    diagnostic: &SubmissionDiagnostic<'_>,
) -> Result<serde_json::Error, &'static str> {
    // The original validates UTF-8 once, requires final LF, iterates str::lines
    // and rejects an empty row before invoking from_str::<SubmissionRecord>.
    if diagnostic.line != 1 || diagnostic.column == 0 || diagnostic.column >= MAX_LOG_BYTES {
        return Err("submission diagnostic position is outside the original journal domain");
    }
    let error = match diagnostic.code {
        1..=19 => {
            if diagnostic.code == 13 {
                // Invalid raw UTF-8 cannot reach the original from_str. Bad
                // hex escapes are InvalidEscape; surrogate failures have
                // separate codes 16 and 19.
                return Err("invalid-Unicode diagnostic is outside the original UTF-8 row domain");
            }
            if diagnostic.kind != 0
                || diagnostic.bits != 0
                || diagnostic.field != NO_FIELD
                || diagnostic.sequence_len != 0
                || diagnostic.unexpected_str.is_some()
            {
                return Err("submission syntax diagnostic carries unrelated typed payload");
            }
            syntax_error(diagnostic)?
        }
        40..=46 => {
            let message = data_message(diagnostic)?;
            let input = DiagnosticInput {
                spaces: diagnostic.column - 1,
                fragment: b"0",
            };
            let mut deserializer = serde_json::Deserializer::from_reader(input);
            DataSeed(message)
                .deserialize(&mut deserializer)
                .err()
                .ok_or("submission Data marker unexpectedly succeeded")?
        }
        _ => return Err("unknown native SubmissionRecord diagnostic code"),
    };
    let expected = match diagnostic.code {
        1..=4 => serde_json::error::Category::Eof,
        5..=19 => serde_json::error::Category::Syntax,
        40..=46 => serde_json::error::Category::Data,
        _ => return Err("unknown native SubmissionRecord diagnostic category"),
    };
    if error.classify() != expected
        || error.line() != diagnostic.line
        || error.column() != diagnostic.column
        || error.io_error_kind().is_some()
    {
        return Err("reconstructed SubmissionRecord category or position differs");
    }
    Ok(error)
}

struct DiagnosticInput {
    spaces: usize,
    fragment: &'static [u8],
}

impl Read for DiagnosticInput {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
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

#[cold]
fn syntax_error(diagnostic: &SubmissionDiagnostic<'_>) -> Result<serde_json::Error, &'static str> {
    let (fragment, column): (&[u8], usize) = match diagnostic.code {
        1 => (b"[", 1),
        2 => (b"{", 1),
        3 => (b"\"", 1),
        4 => (b"", 0),
        5 => (b"{\"\"0", 4),
        6 => (b"[0x", 3),
        7 => (b"{\"\":0x", 6),
        8 => (b"nx", 2),
        9 => (b"x", 1),
        10 => (b"\"\\x", 3),
        11 => (b"01", 2),
        // u128 rejects the first '-' as NumberOutOfRange. The Value fragment
        // 1e999 would wrongly impose a five-column minimum here.
        12 => (b"-", 1),
        14 => (b"\"\x01", 2),
        15 => (b"{1", 2),
        16 => (b"\"\\udc00", 7),
        17 => (b"[0,]", 4),
        18 => (b"0x", 2),
        19 => (b"\"\\ud800x", 8),
        _ => return Err("unsupported SubmissionRecord syntax diagnostic"),
    };
    let spaces = diagnostic
        .column
        .checked_sub(column)
        .ok_or("submission position precedes its required diagnostic syntax")?;
    let input = DiagnosticInput { spaces, fragment };
    let error = if diagnostic.code == 12 {
        serde_json::from_reader::<_, u128>(input).err()
    } else {
        serde_json::from_reader::<_, serde_json::Value>(input).err()
    };
    error.ok_or("fixed SubmissionRecord diagnostic unexpectedly parsed successfully")
}

enum Message<'a> {
    Missing(&'static str),
    Duplicate(&'static str),
    Length(usize),
    Type(Unexpected<'a>, &'static str),
    Value(Unexpected<'a>),
}

impl Message<'_> {
    fn error<E: de::Error>(self) -> E {
        match self {
            Self::Missing(field) => E::missing_field(field),
            Self::Duplicate(field) => E::duplicate_field(field),
            Self::Length(length) => {
                E::invalid_length(length, &"struct SubmissionRecord with 9 elements")
            }
            Self::Type(unexpected, expected) => E::invalid_type(unexpected, &expected),
            Self::Value(unexpected) => E::invalid_value(unexpected, &"u64"),
        }
    }
}

fn data_message<'a>(diagnostic: &SubmissionDiagnostic<'a>) -> Result<Message<'a>, &'static str> {
    if matches!(diagnostic.code, 40..=42) {
        if diagnostic.kind != 0 || diagnostic.bits != 0 || diagnostic.unexpected_str.is_some() {
            return Err("submission field/length error carries an unexpected token");
        }
        if diagnostic.code == 42 {
            if diagnostic.field != NO_FIELD || diagnostic.sequence_len >= FIELDS.len() {
                return Err("submission sequence length diagnostic is outside the original domain");
            }
            return Ok(Message::Length(diagnostic.sequence_len));
        }
        if diagnostic.sequence_len != 0 {
            return Err("submission named field error carries a sequence length");
        }
        let field = usize::try_from(diagnostic.field)
            .ok()
            .and_then(|index| FIELDS.get(index))
            .copied()
            .ok_or("unknown SubmissionRecord error field")?;
        return match diagnostic.code {
            40 if diagnostic.field != 3 => Ok(Message::Missing(field)),
            41 => Ok(Message::Duplicate(field)),
            _ => Err("optional nonce cannot cause an original missing-field error"),
        };
    }
    if diagnostic.field != NO_FIELD || diagnostic.sequence_len != 0 {
        return Err("submission type error carries unrelated field/length data");
    }
    let allowed = match diagnostic.code {
        43 => matches!(diagnostic.kind, 1..=6),
        44 => matches!(diagnostic.kind, 1 | 2 | 5..=8),
        45 => diagnostic.kind == 4,
        46 => matches!(diagnostic.kind, 1..=5 | 7 | 8),
        _ => false,
    };
    if !allowed {
        return Err("submission unexpected-token kind is impossible for this original error");
    }
    if diagnostic.kind != 6 && diagnostic.unexpected_str.is_some() {
        return Err("non-string submission diagnostic carries a string");
    }
    let unexpected = match diagnostic.kind {
        1 if diagnostic.bits == 0 => Unexpected::Unit,
        2 if diagnostic.bits <= 1 => Unexpected::Bool(diagnostic.bits != 0),
        3 => Unexpected::Unsigned(diagnostic.bits),
        4 if (diagnostic.bits as i64) < 0 => Unexpected::Signed(diagnostic.bits as i64),
        5 if f64::from_bits(diagnostic.bits).is_finite() => {
            Unexpected::Float(f64::from_bits(diagnostic.bits))
        }
        6 => {
            let value = diagnostic
                .unexpected_str
                .ok_or("submission string diagnostic lost its decoded token")?;
            if diagnostic.bits != value.len() as u64 {
                return Err("submission string diagnostic length differs from the decoded token");
            }
            if value
                .len()
                .checked_add(2)
                .is_none_or(|minimum| minimum > diagnostic.column)
            {
                return Err("submission decoded string exceeds its original token extent");
            }
            Unexpected::Str(value)
        }
        7 if diagnostic.bits == 0 => Unexpected::Seq,
        8 if diagnostic.bits == 0 => Unexpected::Map,
        _ => return Err("submission unexpected-token payload is outside the original domain"),
    };
    Ok(match diagnostic.code {
        43 => Message::Type(unexpected, "struct SubmissionRecord"),
        44 => Message::Type(unexpected, "u64"),
        45 => Message::Value(unexpected),
        46 => Message::Type(unexpected, "a string"),
        _ => return Err("unknown SubmissionRecord typed diagnostic"),
    })
}

struct DataSeed<'a>(Message<'a>);

impl<'de> DeserializeSeed<'de> for DataSeed<'_> {
    type Value = ();

    fn deserialize<D: Deserializer<'de>>(self, deserializer: D) -> Result<(), D::Error> {
        deserializer.deserialize_u64(self)
    }
}

impl<'de> Visitor<'de> for DataSeed<'_> {
    type Value = ();

    fn expecting(&self, formatter: &mut fmt::Formatter) -> fmt::Result {
        formatter.write_str("the fixed numeric diagnostic marker")
    }

    fn visit_u64<E: de::Error>(self, _marker: u64) -> Result<(), E> {
        Err(self.0.error())
    }
}

#[cfg(test)]
#[path = "serde_error_tests.rs"]
mod tests;
