# Complete ordinary Worker provenance projection

This component projects the three provenance text fields used by the ordinary
Worker audit exporter: provider request ID, agent protocol, and compliance
profile. Its reference is the actual functions in
`trillionnium/crates/trnm-worker-agent/src/main.rs`, including their exact
Unicode trim and invisible-filler helpers. The existing fixture-oriented
`audit_metadata_normalize.hepta` and its tests remain unchanged.

## Native interface

The component entry is `f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`.
The ordinary archive publishes it as
`trnm_worker_audit_provenance_hia_v1`.

| Input bytes | Meaning |
| --- | --- |
| 0..4 | ASCII `WPP1` |
| 4 | Field: 0 provider request ID, 1 agent protocol, 2 compliance profile |
| 5 | Presence: 0 None, 1 Some |
| 6..end | Complete original UTF-8 bytes |

A None frame must have no payload. A present empty string is valid input.
There is no additional raw-string length cap. The entire frame and UTF-8
payload are validated before field classification or output-capacity checks.
Malformed framing, unsupported kind/presence, and invalid UTF-8 return
`0xffffffff`. Insufficient output capacity returns `0xfffffffe`.

A successful None result is the single byte 0 and returns 1. A successful
canonical value is byte 1 followed by its nonempty ASCII bytes. The returned
length includes the tag. The maximum successful lengths are 129, 4, and 65
for the three kinds respectively. Even a None result needs one output byte.
Scratch is unused and may be empty. Input and the entire scratch span are
unchanged; successful output leaves the unused suffix unchanged. Every
refusal leaves the entire output unchanged.

These are transport errors, not alternative normalization outcomes.
Semantically invalid text produces a successful tagged None result.
Invalid UTF-8 takes precedence over semantic rejection and short output.

## Original behavior retained

All three fields first use the original Unicode whitespace trim and
None/empty handling. Provider IDs then apply the original boundary filler,
whitespace, and control trimming. Their ASCII case is retained; the original
128-byte bound, accepted characters, and endpoint rules are preserved.

Protocol input retains its original 128-byte limit after initial trim and
before filtering. Control characters, invisible fillers, and non-ASCII
characters are rejected. ASCII lowercasing, alphanumeric filtering, removal
of trailing digits, and the complete original alias table are preserved.
The actual Rust function has 176 MCP and 204 A2A aliases. After applying the
same trailing-digit transformation there are 300 reachable lookup keys.
The native lookup packs these exact ASCII bytes into six little-endian words
and uses exact equality. The 41 first-word groups are a code-generation
partition; they do not change accepted aliases or impose a new input bound.

Compliance profiles preserve their original 64-byte bound, character rules,
separator conversion, endpoint requirements, and adjacent-separator refusal.
Trimming and internal character checks occur in the original order; an
internal control character is not converted into an accepted separator.

The includes reuse the existing UTF-8 validator, Unicode character/trim
helpers, little-endian reader, ASCII normalization helper, and printable
character helper. The 21-codepoint invisible-filler set is copied exactly
from the actual main module. The original fingerprint computation and
cryptographic library are outside this component and are unchanged.

## Consumer ordering

The typed boundary encodes the original optional string and decodes the
tagged native result. It performs no host trim, alias decision, fallback, or
fixture-length restriction. The ordinary selected converter invokes protocol
and profile projection inside its existing v2 short circuit. Provider request
projection stays at its original record-field position. Fingerprint inputs,
fingerprint construction, and reputation ordering remain in their existing
positions.

## Qualification scope

`hia/tests/test_worker_audit_provenance.py` adds three tests. They compile an
oracle containing the six byte-exact actual main functions with the pinned
Rust compiler and compare Direct and Selfhost native results with it.
The tested vectors include all 380 original aliases, 21 fillers, 25 whitespace
codepoints, 363 Unicode edge codepoints, option/empty distinctions, raw and
normalized boundary lengths, ASCII case and punctuation, and deterministic
mixed inputs. The complete typed run contains 10,245 vectors per backend.
Transport coverage includes 354 cases per backend: 117 invalid frames,
201 short-capacity refusals, and 36 successful guarded calls. These three
tests made 21,198 native calls. The two pre-existing metadata tests also pass
unchanged.

The separate actual Rust ABI harness exercises the same Selfhost object on
the full typed domain, including inputs above 17 MiB for all three fields and
a frame above 64 MiB. These are actual native calls; the existing Python
Direct fixture cap is unchanged. The bridge verifies whole input/scratch
immutability, output guard/tail integrity, refusal atomicity, and error
precedence. Native .text bytes were checked against the actual R-X PT_LOAD
mapping.

Native and source-guard qualification is distinct from the ordinary Worker
build, CLI qualification, and publication. Those remain the integrating
qualifier's responsibility.

## Retained attempts

The first monolithic alias-matcher candidate passed Core but the pinned
Selfhost compiler refused emission. The complete failed attempt remains in
the external evidence. Partitioning the exact lookup into smaller functions
produced the frozen native objects; this does not establish the compiler's
undocumented reason for its earlier refusal.

The first new Python test run also failed an incorrect assumption that
Direct exposes only f0. Its actual scalar-helper export inventory is now
checked exactly, separately from Selfhost's f0-only inventory. The failed
test source and logs are preserved. An RPC timeout during the second run's
initial launch was reconciled using the identical original request and key;
the terminal canonical job and the controller observations are retained.
