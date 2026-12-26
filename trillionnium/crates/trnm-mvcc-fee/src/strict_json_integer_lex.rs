// serde_json's arbitrary_precision feature represents non-i64/u64 numbers as
// a private map in deserialize_any. Inspect the original numeric token bytes
// before the visitor can confuse that representation with a real JSON object.
// The Serde parser still owns all JSON syntax and UTF-8 validation.
use std::io;

#[derive(Default)]
pub(super) enum JsonLex {
    #[default]
    Plain,
    String,
    Escape,
    Number {
        negative: bool,
        magnitude: u64,
    },
}
impl JsonLex {
    pub(super) fn admit(&mut self, b: u8) -> io::Result<()> {
        match self {
            Self::String => {
                match b {
                    b'\\' => *self = Self::Escape,
                    b'"' => *self = Self::Plain,
                    _ => (),
                }
                return Ok(());
            }
            Self::Escape => {
                *self = Self::String;
                return Ok(());
            }
            Self::Number {
                negative,
                magnitude,
            } => {
                if b.is_ascii_digit() {
                    let digit = u64::from(b - b'0');
                    // -0 was a float in the non-arbitrary-precision visitor.
                    if *negative && *magnitude == 0 && digit == 0 {
                        return Err(io::Error::other("JSON_FLOAT"));
                    }
                    *magnitude = magnitude
                        .checked_mul(10)
                        .and_then(|v| v.checked_add(digit))
                        .filter(|v| !*negative || *v <= (1u64 << 63))
                        .ok_or_else(|| io::Error::other("JSON_FLOAT"))?;
                    return Ok(());
                }
                if matches!(b, b'.' | b'e' | b'E') {
                    return Err(io::Error::other("JSON_FLOAT"));
                }
                *self = Self::Plain;
            }
            Self::Plain => (),
        }
        match b {
            b'"' => *self = Self::String,
            b'-' => {
                *self = Self::Number {
                    negative: true,
                    magnitude: 0,
                };
            }
            b'0'..=b'9' => {
                *self = Self::Number {
                    negative: false,
                    magnitude: u64::from(b - b'0'),
                };
            }
            _ => (),
        }
        Ok(())
    }
}
