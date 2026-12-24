//! Genuine owned Serde errors from a sealed live ingress diagnostic loan.
//!
//! The original journal or its path never enters this module. Data errors use
//! the same public serde::de::Error methods as the unchanged derive. The real
//! serde_json deserializer supplies line/column through its ordinary error
//! path over synthetic whitespace and a fixed marker. Syntax errors use fixed
//! diagnostic fragments. No original record is decoded again, and no private
//! Error layout or display-only replacement is constructed.
//!
//! Position reconstruction reads O(column) bytes with constant prefix storage.
//! Error text has its ordinary allocation cost. Allocation timing, failures,
//! backtrace/source locations and original execution time remain unqualified.

use anyhow::Context as _;
use serde::de::{self, DeserializeSeed, Unexpected, Visitor};
use serde::Deserializer;
use std::fmt;
use std::io::{self, Read};

use super::rust_boundary::BorrowedDiagnostic;

const MAX_RAW: u64 = 64 * 1024 * 1024;
const NO_FIELD: u64 = u64::MAX;
const FIELDS: [&str; 22] = [
    "request_id",
    "task_id",
    "channel",
    "user_id",
    "session_id",
    "text",
    "idempotency_key",
    "status",
    "created_at_unix_ms",
    "assigned_worker",
    "assigned_at_unix_ms",
    "model_output",
    "provider_request_id",
    "provenance_schema_version",
    "llm_provenance",
    "result_hash",
    "verifier_status",
    "resolution_code",
    "commit_tx_hash",
    "reveal_tx_hash",
    "adapter_error",
    "reputation_delta",
];
const PROVENANCE: [&str; 5] = [
    "provider",
    "model",
    "adapter",
    "agent_protocol",
    "compliance_profile",
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct RefusedDiagnostic(&'static str);

impl fmt::Display for RefusedDiagnostic {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.0)
    }
}
impl std::error::Error for RefusedDiagnostic {}

fn require(value: bool, reason: &'static str) -> Result<(), RefusedDiagnostic> {
    if value {
        Ok(())
    } else {
        Err(RefusedDiagnostic(reason))
    }
}

fn word(raw: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(raw[offset..offset + 8].try_into().expect("admitted header"))
}

// Private validated values never serve as a public substitute for a live loan.
struct Diagnostic<'a> {
    column: usize,
    code: u64,
    kind: u64,
    bits: u64,
    field: u64,
    sequence_len: usize,
    record: u64,
    string: Option<&'a str>,
}

fn checked<'a>(loan: &BorrowedDiagnostic<'a>) -> Result<Diagnostic<'a>, RefusedDiagnostic> {
    let raw = loan
        .bytes()
        .map_err(|_| RefusedDiagnostic("actual ingress diagnostic view refused"))?;
    let context = loan
        .context()
        .map_err(|_| RefusedDiagnostic("actual ingress diagnostic context refused"))?;
    let outer = loan.error();
    require(
        raw.len() >= 288 && &raw[..8] == b"WJIDG002" && word(raw, 8) == raw.len() as u64,
        "owned ingress diagnostic envelope differs",
    )?;
    let present = word(raw, 16);
    let payload = word(raw, 24);
    require(
        present <= 1
            && payload.checked_add(288) == Some(raw.len() as u64)
            && (present != 0 || payload == 0),
        "owned ingress string envelope differs",
    )?;
    require(
        context.raw_bytes > 0
            && context.raw_bytes <= MAX_RAW
            && context.raw_length > 0
            && context
                .raw_offset
                .checked_add(context.raw_length)
                .is_some_and(|end| end < context.raw_bytes)
            && context.physical_line > 0
            && context.physical_line <= context.raw_offset.saturating_add(1)
            && ((context.raw_offset == 0) == (context.physical_line == 1))
            && outer.phase() == 2
            && outer.physical_line() == context.physical_line
            && outer.raw_offset() == context.raw_offset
            && outer.raw_length() == context.raw_length,
        "same-invocation ingress physical context differs",
    )?;
    let header = &raw[32..288];
    require(
        &header[..8] == b"WJINGD01"
            && word(header, 8) == 256
            && header[96..120].iter().all(|byte| *byte == 0)
            && header[128..].iter().all(|byte| *byte == 0),
        "owned ingress decoder header differs",
    )?;
    require(
        header
            .chunks_exact(8)
            .zip(outer.decoder_words())
            .all(|(bytes, expected)| u64::from_le_bytes(bytes.try_into().unwrap()) == *expected),
        "owned diagnostic differs from its same-invocation error output",
    )?;
    let code = word(header, 40);
    let category = match code {
        1..=4 => 3,
        5..=19 => 1,
        40..=49 => 2,
        _ => return Err(RefusedDiagnostic("unknown ingress decoder diagnostic code")),
    };
    let column = word(header, 24);
    require(
        word(header, 32) == category
            && loan.status() == (9u64 << 32 | code)
            && word(header, 16) == 1
            && column > 0
            && column <= context.raw_length,
        "ingress status/category/position differs",
    )?;
    let kind = word(header, 48);
    let bits = word(header, 56);
    let begin = word(header, 64);
    let end = word(header, 72);
    require(
        begin <= end && end <= context.raw_length,
        "ingress unexpected-token interval exceeds its row",
    )?;
    if code < 43 {
        require(
            (kind, bits, begin, end, present, payload) == (0, 0, 0, 0, 0, 0),
            "ingress non-token error carries an unexpected token",
        )?;
    }
    let string = if kind == 6 {
        require(
            matches!(code, 43 | 44 | 47 | 48)
                && present == 1
                && bits == payload
                && end - begin >= 2
                && payload <= end - begin - 2,
            "ingress decoded string differs from its token",
        )?;
        Some(
            std::str::from_utf8(&raw[288..])
                .map_err(|_| RefusedDiagnostic("retained decoded string is not UTF-8"))?,
        )
    } else {
        require(
            present == 0 && payload == 0,
            "ingress non-string diagnostic carries decoded bytes",
        )?;
        None
    };
    Ok(Diagnostic {
        column: usize::try_from(column)
            .map_err(|_| RefusedDiagnostic("ingress column exceeds host size"))?,
        code,
        kind,
        bits,
        field: word(header, 80),
        sequence_len: usize::try_from(word(header, 88))
            .map_err(|_| RefusedDiagnostic("ingress sequence length exceeds host size"))?,
        record: word(header, 120),
        string,
    })
}

/// Construct the concrete owned serde_json::Error while its authentic source
/// diagnostic remains borrowed. The result retains no mapping or path loan.
#[cold]
pub fn original_ingress_error(
    loan: &BorrowedDiagnostic<'_>,
) -> Result<serde_json::Error, RefusedDiagnostic> {
    let diagnostic = checked(loan)?;
    let error = match diagnostic.code {
        1..=19 => {
            require(
                diagnostic.code != 13
                    && diagnostic.field == NO_FIELD
                    && diagnostic.sequence_len == 0
                    && diagnostic.record == 0,
                "ingress syntax diagnostic is outside the original UTF-8 row domain",
            )?;
            syntax_error(&diagnostic)?
        }
        40..=49 => {
            let message = data_message(&diagnostic)?;
            let mut deserializer = serde_json::Deserializer::from_reader(DiagnosticInput {
                spaces: diagnostic.column - 1,
                fragment: b"0",
            });
            DataSeed(message)
                .deserialize(&mut deserializer)
                .err()
                .ok_or(RefusedDiagnostic(
                    "ingress Data marker unexpectedly succeeded",
                ))?
        }
        _ => return Err(RefusedDiagnostic("unknown ingress diagnostic code")),
    };
    let expected = match diagnostic.code {
        1..=4 => serde_json::error::Category::Eof,
        5..=19 => serde_json::error::Category::Syntax,
        40..=49 => serde_json::error::Category::Data,
        _ => return Err(RefusedDiagnostic("unknown ingress error category")),
    };
    require(
        error.classify() == expected
            && error.line() == 1
            && error.column() == diagnostic.column
            && error.io_error_kind().is_none(),
        "genuine ingress error category or position differs",
    )?;
    Ok(error)
}

/// Keep the concrete Serde error inside Result::context exactly as decode<T>
/// does. Erasing it into Anyhow first changes chain[0]'s Debug representation.
pub fn original_journal_error(
    loan: &BorrowedDiagnostic<'_>,
) -> Result<anyhow::Error, RefusedDiagnostic> {
    Err::<(), serde_json::Error>(original_ingress_error(loan)?)
        .context("invalid worker journal record")
        .err()
        .ok_or(RefusedDiagnostic("ingress failure unexpectedly succeeded"))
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
fn syntax_error(diagnostic: &Diagnostic<'_>) -> Result<serde_json::Error, RefusedDiagnostic> {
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
        // The original u128 path rejects '-' before consuming any digits.
        12 => (b"-", 1),
        14 => (b"\"\x01", 2),
        15 => (b"{1", 2),
        16 => (b"\"\\udc00", 7),
        17 => (b"[0,]", 4),
        18 => (b"0x", 2),
        19 => (b"\"\\ud800x", 8),
        _ => return Err(RefusedDiagnostic("unsupported ingress syntax diagnostic")),
    };
    let spaces = diagnostic
        .column
        .checked_sub(column)
        .ok_or(RefusedDiagnostic(
            "ingress position precedes its required syntax",
        ))?;
    let input = DiagnosticInput { spaces, fragment };
    let error = if diagnostic.code == 12 {
        serde_json::from_reader::<_, u128>(input).err()
    } else {
        serde_json::from_reader::<_, serde_json::Value>(input).err()
    };
    error.ok_or(RefusedDiagnostic(
        "fixed ingress diagnostic unexpectedly parsed",
    ))
}

enum Message<'a> {
    Missing(&'static str),
    Duplicate(&'static str),
    Length(usize, &'static str),
    Type(Unexpected<'a>, &'static str),
    Value(Unexpected<'a>, &'static str),
}

impl Message<'_> {
    fn error<E: de::Error>(self) -> E {
        match self {
            Self::Missing(field) => E::missing_field(field),
            Self::Duplicate(field) => E::duplicate_field(field),
            Self::Length(length, expected) => E::invalid_length(length, &expected),
            Self::Type(unexpected, expected) => E::invalid_type(unexpected, &expected),
            Self::Value(unexpected, expected) => E::invalid_value(unexpected, &expected),
        }
    }
}

fn data_message<'a>(diagnostic: &Diagnostic<'a>) -> Result<Message<'a>, RefusedDiagnostic> {
    if diagnostic.code == 42 {
        require(
            diagnostic.field == NO_FIELD,
            "ingress sequence error carries a field",
        )?;
        return match (diagnostic.record, diagnostic.sequence_len) {
            (0, 0..=8) => Ok(Message::Length(
                diagnostic.sequence_len,
                "struct MessageIngressRecord with 22 elements",
            )),
            (1, 0..=2) => Ok(Message::Length(
                diagnostic.sequence_len,
                "struct LlmProvenanceRecord with 5 elements",
            )),
            _ => Err(RefusedDiagnostic(
                "ingress sequence length is outside original defaults",
            )),
        };
    }
    require(
        diagnostic.sequence_len == 0 && diagnostic.record == 0,
        "ingress non-sequence diagnostic carries sequence data",
    )?;
    if matches!(diagnostic.code, 40 | 41) {
        let field = match diagnostic.field {
            0..=21 => FIELDS[diagnostic.field as usize],
            32..=36 if diagnostic.code == 41 => PROVENANCE[(diagnostic.field - 32) as usize],
            _ => return Err(RefusedDiagnostic("unknown ingress missing/duplicate field")),
        };
        return match diagnostic.code {
            40 if diagnostic.field < 9 => Ok(Message::Missing(field)),
            41 => Ok(Message::Duplicate(field)),
            _ => Err(RefusedDiagnostic(
                "optional ingress field cannot cause a missing error",
            )),
        };
    }
    require(
        diagnostic.field == NO_FIELD,
        "ingress type/value error carries a named field",
    )?;
    let allowed = match diagnostic.code {
        43 => matches!(diagnostic.kind, 1..=6),
        44 => matches!(diagnostic.kind, 1 | 2 | 5..=8),
        45 => diagnostic.kind == 4,
        46 => matches!(diagnostic.kind, 1..=5 | 7 | 8),
        47 => matches!(diagnostic.kind, 2..=6),
        48 => matches!(diagnostic.kind, 2 | 5..=8),
        49 => matches!(diagnostic.kind, 3 | 4),
        _ => false,
    };
    require(
        allowed,
        "ingress unexpected kind is impossible for its original branch",
    )?;
    let unexpected = match diagnostic.kind {
        1 if diagnostic.bits == 0 => Unexpected::Unit,
        2 if diagnostic.bits <= 1 => Unexpected::Bool(diagnostic.bits != 0),
        3 => Unexpected::Unsigned(diagnostic.bits),
        4 if (diagnostic.bits as i64) < 0 => Unexpected::Signed(diagnostic.bits as i64),
        5 if f64::from_bits(diagnostic.bits).is_finite() => {
            Unexpected::Float(f64::from_bits(diagnostic.bits))
        }
        6 => Unexpected::Str(
            diagnostic
                .string
                .ok_or(RefusedDiagnostic("lost ingress string"))?,
        ),
        7 if diagnostic.bits == 0 => Unexpected::Seq,
        8 if diagnostic.bits == 0 => Unexpected::Map,
        _ => return Err(RefusedDiagnostic("ingress unexpected payload differs")),
    };
    Ok(match diagnostic.code {
        43 => Message::Type(unexpected, "struct MessageIngressRecord"),
        44 => Message::Type(unexpected, "u64"),
        45 => Message::Value(unexpected, "u64"),
        46 => Message::Type(unexpected, "a string"),
        47 => Message::Type(unexpected, "struct LlmProvenanceRecord"),
        48 => Message::Type(unexpected, "i32"),
        49 => {
            require(
                (diagnostic.kind == 3 && diagnostic.bits > i32::MAX as u64)
                    || (diagnostic.kind == 4 && (diagnostic.bits as i64) < i64::from(i32::MIN)),
                "ingress i32 value diagnostic carries an admitted integer",
            )?;
            Message::Value(unexpected, "i32")
        }
        _ => return Err(RefusedDiagnostic("unknown ingress typed diagnostic")),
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
