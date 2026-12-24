# Worker Agent: audit Markdown

`audit_text.hepta` implements the cell-text formatter from
`trillionnium/crates/trnm-worker-agent/src/audit_render.rs`. Missing values
produce `-`; present empty text is empty. Each carriage return and line feed
becomes a space (CRLF becomes two spaces). Each pipe gains a preceding backslash.
All other bytes, including existing backslashes and UTF-8, are preserved.

The private, three-buffer self-host ABI receives a tagged value in buffer 0:
`00` alone for absent or `01 || UTF-8` for present. UTF-8 validity is a
caller contract matching the original `Option<&str>` boundary; the kernel
does not decode or validate text. Buffer 1 receives the result prefix, with
its tail untouched; buffer 2 is unused and stays untouched. A successful
return is the length in bytes. `0xffffffff` denotes invalid framing and
`0xfffffffe` insufficient capacity or unrepresentable length. Either refusal
leaves the entire output unchanged. Counting before emission preserves that
property even when many pipes expand.

After the repository preflight and pinned compiler bootstrap, run:

```sh
python3 -B -m unittest -v hia.tests.test_worker_audit_text
```

## Retained 11-column report

`audit_report.hepta` emits the retained 11-column report from the admitted record slice,
including the complete heading and separator even for zero records. Table
fields, order, spaces, final newlines, decimal `u64` task IDs and Unicode match
the original renderer. The cell and report implementations share the character
mapping for CR and LF.

This private fixture ABI uses the same three borrowed buffers and returns as
the cell ABI. Buffer 0 begins with ASCII `WAR1` and then zero or more records,
with no count or padding. Each record has a little-endian `u64` task ID
followed by ten length-prefixed cells in this order:

1. request ID
2. status
3. provider request ID
4. provenance schema version
5. provenance fingerprint
6. provider
7. model
8. adapter
9. agent protocol
10. compliance profile

Each cell starts with a little-endian `u32` byte length, followed immediately
by that many UTF-8 bytes; `0xffffffff` indicates absence with no payload.
Only the eight optional cells allow absence. Empty present fields are
distinct from absent fields. UTF-8 validity remains a caller contract.
The input frame must be at most 1 MiB. An output is at most
`244 + 2 * (input_bytes - 4)` bytes (2,097,388 bytes at the limit): the
header is 244 bytes, ≤63 report bytes per row are not supplied by cell
payloads, each row spends at least 48 wire bytes on framing, and escaping can
at most double cell payload bytes. The first pass validates the entire
frame and measures the exact output extent; the second writes only after all
framing and capacity checks pass. This keeps output and scratch unchanged even
when a malformed later record follows valid rows. Input and output must be
separate borrowed regions, as in the standard native invocation harness.
The current foreign-call qualification profile admits at most 1 MiB per
buffer. An otherwise valid frame whose report exceeds that output extent
returns insufficient capacity without publishing a partial report through
this profile. A CLI cutover must support these reports explicitly rather than
truncate them, weaken the bound, or silently fall back to Rust.
The pinned compiler requires the external borrowed entry name `f0`; it is
only a wrapper over `wa_audit_report`. The committed `.hepta` source is
compiled directly; no generator is part of the build.

```sh
python3 -B -m unittest -v hia.tests.test_worker_audit_report hia.tests.test_worker_audit_text
```

The differential tests use the unchanged retained Rust rendering module with
the pinned Rust compiler. The Rust fixture constructs typed records and adds
only framing, not formatting. Initial development Core rejected unsupported
`int.shl.wrap`; the final code uses the supported checked shift for bounded
byte positions.

The reports do not perform record selection, audit validation, authorization,
CLI dispatch, file/JSON handling or production publication. No fallback,
runtime integration or old-path retirement is implied.

The active [Worker Markdown CLI renderer](../../../trillionnium/crates/trnm-worker-agent/src/audit.rs)
has 18 columns: the original 11 plus reputation label, delta, tier, weight,
score, rank and gap. The [active scope test](../../tests/test_worker_audit_active_scope.py)
compiles the exact active rendering functions and the typed record body,
checking missing values and signed/unsigned decimal extremes. The 18-column
format and unbounded report materialization are separate cutover
requirements. Neither is covered by the WAR1 differential.

The [active composition test](../../tests/test_worker_audit_active_composition.py)
separately assembles the native table tokens, streaming text cell fragments
and six numeric reputation columns. Both machine-code backends match the
active Rust renderer byte-for-byte for missing and populated reputation,
and for a report over 2 MiB with a single cell crossing the borrowed-buffer
boundary. The fixture orders typed fields and joins returned prefixes; all
output bytes come from HIA. Production record selection, the assembler
caller, filesystem ordering and the CLI path remain unchanged and unqualified.

The [active table tokens](audit_active_table_tokens.md) provide the exact
18-column header and divider plus row delimiters and unsigned decimal task
IDs. This bounded building block does not take ownership of row composition,
output files, CLI dispatch or the Rust package.

The [output-format classifier](audit_path_format.md) matches the original
Worker's Markdown/JSONL selection from raw Unix path bytes on both pinned
native backends. The original CLI does not yet dispatch through it.

## Persisted acknowledgement spans

[`persisted_ack_span.hepta`](persisted_ack_span.hepta) chooses the exact
original trim and paired escaped quote span on valid UTF-8 up to 8,192
bytes. It trims only the outer whitespace, controls and known fillers,
then removes disjoint older escape/quote pairs without re-trimming.
Success writes a little-endian u16 start and u16 length; absence (1) and
refusal (2) write nothing. Returned spans reference unchanged input,
never reinterpret an opaque receipt, and cannot overlap when unwrapped.

Six unchanged original tests read actual journal rows before applying
both stock verdicts to disposable copies of the original consumer. They
retain original task filtering, reverse scan, slot selection, parser
priority, literal opaque fallback and filesystem/error semantics.
Oversized original text is kept intact. No production route or new
receipt acceptance rule is enabled.

### Reverse recovery slot latch

[`persisted_ack_slots.hepta`](persisted_ack_slots.hepta) receives three
bounded one-byte masks after the original matching-task gate: already-filled
slots, requested missing slots, and present normalized candidates. The two
bits represent commit and reveal in that order. It rejects a filled pair,
incorrect requested mask, or candidate in an already-filled slot. Success
writes accepted mask, next missing mask, and a 0/1 done bit. Statuses 1
(invalid) and 2 (short output) leave input, output and scratch untouched.

The disposable original reverse resolver consumes both stocks' decisions after
real file-backed rows: eight matching rows, fourteen original normalization
calls in their original order, no extra older/nonmatching work. The retained
owner still reads the whole journal under its existing errors and bounds,
owns selected strings and opaque fallbacks, and alone handles production
recovery. No new acceptance rule or file/receipt authority is introduced.

A separate joint differential in the same frozen test build invokes span
and latch on demand in each of the six fixed journal tests. The harness
responds to each actual bounded request with a fresh result from its
selected stock; the independent original trace only checks parity. Each
stock supplies twelve spans and eight latch decisions with fourteen
original normalization calls. An unchanged original invalid-file-kind
error issues no request. The earlier separate span and latch comparisons
also remain mandatory. There is no production transport or new route.

## Adapter retry decision

[`adapter_retry_policy.hepta`](adapter_retry_policy.hepta) ports the original
Worker's saturating exponential delay (transaction and LLM) and the LLM
loop's retry decision for a failed attempt. A zero base is always zero,
including for exponents at least 64; nonzero overflow saturates at
`u64::MAX`. A failure is retried only when marked retriable and the current
zero-based attempt is strictly below the configured limit.

The private borrowed-buffer ABI takes exactly 17 bytes: little-endian
`u64` base in milliseconds, `u32` attempt, `u32` retry limit, and
one byte (`0` or `1`) indicating a retriable failure. On success it
writes the candidate delay in eight little-endian bytes and the one-byte
LLM decision. A false decision means the delay is not used. For true LLM
retries the original invokes its sleeper even for zero delay; the
transaction caller independently skips a zero-duration sleep. The immutable
input, output tail and scratch remain unchanged. Returns `0` on success,
`1` for malformed input, or `2` for insufficient output capacity, with no
writes on refusal. Buffers must be disjoint. The test executes the original
Rust backoff functions and LLM retry loop with an injected operation and
sleeper, then compares both native backends.

This is a private policy kernel, not an adapter launcher. Runtime
configuration, exit-code classification, process execution, sleeping and the
production CLI still use the retained implementation.

### Transaction attempt transition

[`adapter_attempt_transition.hepta`](adapter_attempt_transition.hepta) ports the
transaction-only post-collection decision. Its private frame is exactly 23
bytes: Boolean success, current receipt present, prior receipt present
(one byte each), normalized original signed exit code (four little-endian
bytes), attempt and retry limit (four little-endian bytes each), and
base milliseconds (eight little-endian bytes). Success is not inferred
from the exit code. Attempts above the limit and non-Boolean tags refuse.

On success it writes ten bytes: action (success, deterministic rejection,
exhausted, continue; respectively 0–3), receipt source (none, prior,
current; 0–2), and eight little-endian bytes of actual requested sleep
milliseconds (zero if no sleep is requested). Terminal codes are 9, 10, 11.
Current receipt wins whenever present. The output tail and scratch are not
modified. Status 1 is an invalid frame; 2 is insufficient output. Neither
error writes output. The bounded decoder shares the existing Worker
little-endian load helper; the existing LLM retry ABI is unchanged.

Both stock emitters are matched against 1,620 actual executions of the
locked original loop with injected process outputs and its original
receipt parser and sleeper invocation. The same original test build is
used for the existing receipt comparison. The original execution-error
path returns without a decision or sleep. No child-runtime substitution,
process authority, real sleeping, or production route is enabled here.

[`adapter_retry_config.hepta`](adapter_retry_config.hepta) ports the
original numeric option resolution shared by transaction retry and LLM
retry/timeout settings. An eligible CLI value wins. Otherwise the
environment value is trimmed at both ends using the original Unicode
whitespace and invisible-filler set, then parsed as unsigned ASCII decimal
with at most one leading `+`. Internal fillers, overflow, and values below
the minimum resolve to the supplied default. The default is not normalized
or clamped. Non-UTF-8 environment values behave as absent, as with
`std::env::var(...).ok()`.

The private borrowed input is a byte width (`4` or `8`), a CLI presence
byte (`0` or `1`), three little-endian u64s (CLI, default, minimum), then
the environment bytes. A missing CLI must encode a zero slot. Each u64 slot
must fit the selected width. Missing environment and present empty
environment are equivalent for numeric resolution. The disjoint output
receives an 8-byte little-endian result on status `0`. Malformed ABI
headers return `1`; capacity below eight output bytes returns `2`. Both
refusals leave output and scratch unchanged. This kernel does not acquire
process environment variables, route adapter calls or change any setting.

## Audit provenance labels and compliance profiles

`audit_metadata_normalize.hepta` exposes one private typed `f0` for the
ordinary diagnostic value operations in the original Worker
`adapter_parse_normalization/{common,compliance}.rs`. Input is three bytes
`mode, option_tag, max_len` followed by at most 4096 UTF-8 bytes. Mode 0
is a case-preserving provenance label, with a maximum from 0 through 128
(the original in-tree 64/128 boundaries and smaller values). Mode 1 is a
compliance profile with a fixed maximum of 64. The tag is 0 for absent
(no payload) or 1 for present.

The original Rust Unicode whitespace repertoire is trimmed at both
boundaries. A nonempty label must contain only printable ASCII; profile
mode additionally enforces the original first/last and separator rules,
lowercases ASCII, and maps space and `_./\\` to hyphen. Invalid UTF-8
cannot yield a value. `f0` returns 0 for no value, a positive byte count
for a normalized byte prefix (without a terminator), 256 for malformed
framing, or 257 for insufficient output. Output is unchanged except for
a returned prefix; scratch is untouched. The single-file entry needs no
component includes. It makes no audit decision and grants no production
authority.

`hia.tests.test_worker_audit_metadata_normalize` compares both pinned
native backends against the unchanged, digest-pinned Worker Rust modules.

## Audit fingerprint filter key

`audit_fingerprint_key.hepta` is the private in-memory text projection used
before the legacy audit query's provenance fingerprint index lookup. It trims
exactly the Rust boundary union (Unicode whitespace, C0/C1 controls, and the
original listed invisible fillers), removes at most 16 matching ordinary or
backslash-escaped ASCII quote pairs, and trims boundaries again after each
pair. The retained value must be 1–128 printable ASCII bytes; output folds
ASCII uppercase only. A key is an audit index selector, not authentication
material. This unit does not read an index or records, mutate audit state, or
change the legacy query CLI.

`f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32` accepts at most
4,096 input bytes, independent of the 128-byte normalized-key bound. Return
values `1..128` indicate the exact bytes written; `0` means no valid key, `256`
rejects an over-extent input, and `257` means a valid key did not fit the
destination. The input and scratch spans never change, and the destination
remains untouched on refusal. Only `f0` is exported in either build.

The differential test compiles the original function byte-for-byte from
hash-bound `audit_query.rs` with its two original normalization helper
modules and pinned Rust. Matching native Direct and Selfhost calls are
exercised over quote depth, Unicode edges, invalid UTF-8, the key length
limit, and output capacity. Original Rust still owns all production paths.
