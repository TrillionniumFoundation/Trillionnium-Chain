# Worker journal Value admission

`journal_value_validate.hepta` admits the complete default `serde_json::Value`
input grammar needed by `worker_journal::append` and `decode::<Value>`.
The original dependency is `serde_json` 1.0.149, with its default `std` profile.
This is actual HIA code compiled to machine code. The numeric path calls the
existing HIA `jn_parse` and software binary64 implementation; it does not use
`IgnoredAny`, a task DTO, a syntax-only number recognizer, or a host parser.

## Call contract

The genuine Selfhost object exports `f0(readbuf, mutbuf, mutbuf) -> u32`.
The System V native call takes six arguments: input pointer and length,
result pointer and length, workspace pointer and length. The caller supplies
three disjoint, live allocations, with an immutable input. The result span
must contain at least 64 bytes and the private workspace at least 2048 bytes.
No initial workspace contents are trusted. Every parser frame is initialized
before it is read; numeric scratch and frames occupy separate regions.

Input is one complete JSON value, followed only by JSON whitespace. There is
no 2 MiB codec-frame limit and no 64 MiB journal limit in this entry. Native
lengths above `i64::MAX` are unsupported. Short result/workspace spans or an
unsupported length return 100 without changing the result or workspace.
For a supported call, return 0 means accepted; a JSON refusal returns its
reason ID. Result bytes after offset 63 and workspace bytes after offset
2047 are unchanged. The input is never modified.

The result contains eight little-endian `u64` words:

| Byte offset | Meaning |
| --- | --- |
| 0 | Magic `0x3130414948564a57` (`WJVHIA01`) |
| 8 | Exact input byte length |
| 16 | JSON reason ID, or 0 on success |
| 24 | Category: 0 success, 1 Syntax, 3 Eof |
| 32 | Error position as a consumed input prefix; input length on success |
| 40 | One-based line, or 0 on success |
| 48 | Byte column, or 0 on success |
| 56 | Reserved, always 0 |

The prefix position reproduces `SliceRead::position` or `peek_position` at
the corresponding error site. A line feed starts a new line at column zero;
Unicode characters still count as their UTF-8 byte lengths. This is the
same line/column convention as the pinned original parser.

## Semantic requirements

The parser accepts all JSON value kinds, duplicate object keys, and arbitrary
array/object width within the supplied extent. Every duplicate value is
checked in input order, including values later overwritten by another key.
It permits 127 nested containers and refuses entry into the 128th, matching
the default recursion budget. It stores only the parser state; it does not
construct a Value tree or provide a generic Deserialize/Serialize service.

Strings enforce valid UTF-8, JSON escapes, four-digit Unicode escapes, and
strict surrogate pairing. UTF-8 validation is deferred until the closing
quote, so an earlier escape/control/EOF error wins exactly as in SliceRead.
Checking the raw string interval after escape validation is equivalent to
checking the decoded bytes: a validated escape inserts either ASCII or a
complete UTF-8 scalar and cannot repair an incomplete raw UTF-8 sequence.

Numbers preserve default finite binary64 admission and integer-overflow
handling. The lexer separately preserves malformed-number and exponent-
overflow error positions. A huge positive exponent with a nonzero
significand refuses at the first exponent-overflow digit; a zero significand
or negative exponent consumes the remaining exponent digits as the original
does. The pre-existing HIA numeric conversion supplies the finite-value
check, including decimal mantissa truncation and binary64 rounding.

| ID | Pinned JSON reason |
| --- | --- |
| 1–4 | EOF while parsing list, object, string, or value |
| 5 | Expected colon |
| 6–7 | Expected list/object comma or end |
| 8 | Expected identifier |
| 9 | Expected value |
| 10 | Expected double quote; reserved in this Value profile |
| 11 | Invalid escape |
| 12 | Invalid number |
| 13 | Number out of range |
| 14 | Invalid Unicode code point |
| 15 | Control character in string |
| 16 | Key must be a string |
| 17–18 | Numeric-key reasons; reserved in this Value profile |
| 19 | Lone surrogate in hexadecimal escape |
| 20 | Trailing comma |
| 21 | Trailing characters |
| 22 | Unexpected end of hexadecimal escape |
| 23 | Recursion limit exceeded |

## Integration boundary

This module validates one supplied JSON slice. It is not a journal reader,
writer, lock owner, whole-file provenance proof, or worker/Node activation.
The append owner must first check CR/LF in the proposed line, call this
validator, and only then create/open the file. A valid line larger than
64 MiB must still reach those filesystem effects before the later journal
capacity refusal. History must pass the original byte/LF/UTF-8/count reader
contract, then every nonblank line must pass Value admission before append's
record and total-byte capacity checks. These operations are not supplied by
this standalone entry. Callers must retain the accepted bytes until their
use; a result does not authenticate a later changed buffer.

## Verification

Run `python3 -m unittest -v hia.tests.test_worker_journal_value_validate` with
the repository-pinned HIA compiler and Rust 1.95.0. The test compiles an actual
Rust oracle against the original Cargo.lock's serde_json 1.0.149. Each UTF-8
fixture also compares `from_slice::<Value>` with `from_str::<Value>`. The
reference's resolved registry packages are checked against the original lock.

Both Direct and Selfhost machine code are compared on grammar, strict
strings, Unicode/escape error ordering, number range and lexical precedence,
duplicates, nesting, byte positions, arbitrary private workspace contents,
short-buffer refusals and allocation tails. A separate ordinary caller uses
only the freshly built Selfhost product and live private buffers for six
single-call inputs above 64 MiB, including a complete string, a late bad
escape, whitespace, a long zero fraction and extreme signed exponents.
NativeModule's transport limits and the 60-second worker budget are unchanged.
No Python/host parser supplies native observations.

A fresh six-test run passed in 11.494 seconds with all 12 captured code inputs
unchanged. The retained initial source-binding assertion failure occurred
before native/oracle execution; it remains preserved separately. These are
functional admission observations, not a proof of all possible inputs or a
claim that allocation-failure behavior of a materialized Rust Value tree has
been implemented.
