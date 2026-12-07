# Conservative native Release Finality V2 raw-load witness

The retained public reader loads the separate bundle, committee and context
in that order before any semantic check. Each raw loan has an inclusive
2,097,152-byte limit. Never compare all three lengths first: an earlier
canonical refusal can precede a later size refusal. Likewise a canonical
but semantically wrong earlier item cannot prevent a later size refusal.

The private witness accepts three independent raw spans in the existing RLFR0001 envelope,
plus 8,192 bytes of
scratch. Status 0 only witnesses the three raw canonical loads; it does not
classify, verify, or clear any certificate. Status 1 is an actual per-loan
raw Size refusal; status 2 is a proven raw Canonical refusal; status 3 is
Unknown and stops without looking past that loan. Status 4 is malformed private framing. Input, output and scratch suffix
are untouched. No caller-supplied “canonical” bit is accepted.

The positive path reuses the shared HIA JSON parser and requires its canonical
marker and full consumption. Before using its marker, the witness bounds the
lexical subset to printable unescaped ASCII, unsigned integer runs no longer
than 18 digits, ordinary JSON structural tokens and literals. Decimal,
signed, exponent and longer numbers, string escapes, non-ASCII content,
parser rejects (including excessive nesting), and short scratch can yield
Unknown. Unknown never stands for Canonical or for a successful load.

An empty or whitespace-only input provably cannot parse. Leading or trailing
JSON whitespace makes exact round trip impossible. For inputs up to 65,536
bytes that refusal cannot be shadowed by a canonical serialization exceeding
2 MiB: ASCII string output growth is bounded by six bytes per input byte and
serde's finite binary64 JSON formatting is below 32 bytes per input numeric
byte. On a larger edge-whitespace loan, only all-whitespace is classified
directly; otherwise the witness returns Unknown without guessing whether
serialization could exceed the limit.

This is not the complete serde error taxonomy, not a real Node hook, and
not proof of representation parity outside the subset. The focused
differential calls the actual locked public Node verifier with raw files,
and compares both pinned native backends within their runnable byte ABI.
The Selfhost runner also supplies physically over-limit independent loans.
