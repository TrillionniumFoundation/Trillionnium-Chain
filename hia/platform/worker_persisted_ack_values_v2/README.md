# Dynamic persisted Ack values in HIA

These independent candidate kernels implement persisted transaction-hash
normalization and reverse Ack selection in genuine HIA. They do not replace
the worker's current Rust functions or modify the earlier bounded components.

The generator checks four frozen source donors byte for byte. It preserves the
144 ordered receipt prefixes, five ordered representations, Unicode character
classes, escaped wrapper peeling, raw token fallback and lowercase ASCII hash
rules. Dynamic scalar storage replaces the old 8192-byte receipt assumption.
The final candidate path includes the original Unicode whitespace trim.

Opaque strings are retained as complete borrowed input spans. Their byte lengths
are unsigned 64-bit values. Only recognized ASCII hexadecimal hashes use the
original 8–128-byte bound. There is no new truncation limit on opaque values,
input strings or encoded typed views.

## Ownership and retained source boundaries

These programs belong to **M10 / `trnm-worker-agent`**, whose original package
path remains `trillionnium/crates/trnm-worker-agent` in the
[portability inventory](../../../config/portability-inventory-v1.json).
The [additive migration inventory](../../../config/hia-migration-additions-v2.json)
accounts for all three programs under `worker-agent/persisted-ack-values-v2`.
Its node-integration and retirement fields remain false.

All three programs are complete, self-contained HIA modules with no external
component includes or runtime imports. The existing
[component include manifest](../../components.json) remains byte for byte
unchanged: the retained private owner binds its original identity, and the
[composer](../../tools/toolchain.py) treats an unlisted module as having an
empty include list. Registering these sources does not require changing that
frozen input. The earlier
[bounded span](../../src/worker_agent/persisted_ack_span.hepta) and
[bounded slots](../../src/worker_agent/persisted_ack_slots.hepta) components keep
their existing declarations and scopes.

## Components

| Source | Operation |
| --- | --- |
| [persisted_ack_normalize_v2.hepta](../../src/worker_agent/persisted_ack_normalize_v2.hepta) | Normalize one present UTF-8 string |
| [persisted_ack_select_v2.hepta](../../src/worker_agent/persisted_ack_select_v2.hepta) | Select both values from a complete typed Ack vector |
| [persisted_ack_measure_v2.hepta](../../src/worker_agent/persisted_ack_measure_v2.hepta) | Validate the same complete view and measure exact query workspace |

Each module exports the pinned compiler's ordinary private six-scalar buffer
entry, corresponding to
`f0(readbuf input, mutbuf output, mutbuf workspace) -> u32`.
All three spans must be live, caller-owned and disjoint. Native ABI status and
the business return code are separate. Retain the input owner until every
borrowed descriptor has been consumed.

### Value descriptor

A descriptor contains 160 bytes. Its first four little-endian unsigned 64-bit
words are tag, input offset, value byte length and reserved zero. The remaining
128 bytes contain an optional normalized ASCII value.

| Tag | Meaning |
| --- | --- |
| 0 | No value; all descriptor bytes are zero |
| 1 | Lowercase ASCII hexadecimal value in bytes 32 onward; offset is zero; unused bytes are zero |
| 2 | Complete UTF-8 span in the borrowed input at offset and length; inline area is zero |

Offsets refer to the full input span passed to that kernel. Materializing an
owned string is a caller lifetime operation; the caller does not decide which
record or hash wins, or perform normalization.

### Normalization

The input is the full UTF-8 content of one `Some(String)`. Output needs 160
bytes. A missing optional field is handled by the selector's presence mask.
A present empty string and a string that the original normalizer reduces to
empty produce tag zero.

Workspace needs `2440 + 4 * input_bytes` bytes. HIA checks arithmetic and caller
capacity before writes, validates UTF-8, peels the original wrappers, executes
the receipt parser and final candidate normalizer, and publishes one descriptor.
Preserved opaque spans retain the original byte content after its specified
outer trim and wrapper removal.

### Reverse Ack selection

Input is an immutable successful Ack-kind `WJTRD01` typed-read view containing
complete `WJACKR01` decoder packets. HIA validates the complete view, every
index and packet, all five string spans and their UTF-8 before changing either
writable span. Success diagnostics, reserved words, absent option spans,
nonoverlapping complete arena coverage and the typed owner's exact allocation
formula are checked. Read-call count and filesystem metadata length remain
observational fields; they do not select or normalize hashes. The preceding
JSON decode and filesystem admission remain the typed reader's separate
responsibility.

Output needs 336 bytes. The caller writes the query task ID as a little-endian
unsigned 64-bit integer in bytes 0–7. Success preserves it, places `WJPAK02`
plus a zero byte at bytes 8–15, and publishes commit and reveal descriptors at
offsets 16 and 176.

The selector traverses matching-task records in reverse, filling each still
empty slot independently. It applies no status filter. Missing and normalized
empty fields allow earlier matching records to contribute. It stops selecting
once both slots contain values, after complete typed-view admission.

Workspace needs `2440 + 4 * M` bytes, where `M` is the maximum present commit or
reveal UTF-8 byte length among records with the requested task ID, or zero if
there are none. This caller allocation bound covers every potentially visited
value. The original raw journal bounds remain 64 MiB and 100000 records. The
encoded immutable view can exceed 64 MiB.

The first 320 workspace bytes stage two descriptors; the next 2120 bytes hold
the original receipt prefix table; four-byte scalar storage follows. Runtime
allocation, hosted parsing, hosted string normalization and host business
callbacks do not occur inside these HIA kernels.

### Exact workspace measurement

The measurement entry admits the same complete Ack-kind typed view as the
selector. It reads the query task ID from output bytes 0–7 and requires at least
32 output bytes. Success preserves the query and writes `WJPAM02` plus a zero
byte at bytes 8–15, the maximum matching commit/reveal UTF-8 **byte** length `M`
at bytes 16–23, and `2440 + 4 * M` at bytes 24–31. No matching present values
means `M = 0`. Status, reason, run ID and other-task strings do not inflate this
allocation bound.

Measurement uses no workspace bytes and leaves that entire span unchanged.
Output suffix bytes and input remain unchanged. Output-capacity or view
admission refusal preserves output. The caller retains the same immutable
input owner and query, allocates the reported workspace, then invokes selection;
the selector independently admits the complete view again. Measurement does
not choose a winning value or perform hash normalization, and the caller does
not replace it with a Rust scan or maximum calculation.

### Returns and publication

| Business return | Meaning |
| --- | --- |
| 0 | Complete descriptor or pair published |
| `0xfffffffe` | Output too short |
| `0xfffffffb` | Workspace too short |
| `0xffffffff` | Invalid UTF-8/private typed representation or unrepresentable workspace arithmetic |
| `0xfffffffa` | Original error behavior remains outside the qualified equivalence range |

All refusals preserve output. Capacity and input admission failures also
preserve workspace. The final unqualified-error return can follow internal
workspace staging. Successful calls preserve output and workspace suffixes
beyond their defined working regions.

Original panic, allocator failure and unwind equivalence are not claimed.
The implementation explicitly refuses the statically identified unsupported
error boundary. The qualification suite does not construct or run that boundary.

## Build and ordinary qualification

Use the repository's pinned toolchain and explicit native compiler identity.

~~~~sh
bash scripts/project-preflight.sh --dev
python3 -m hia.tools.generate_worker_persisted_ack_values_v2 --check
python3 -m hia.platform.worker_persisted_ack_values_v2.build --output /absolute/fresh/build
TRNM_HIA_PERSISTED_VALUES_V2_EVIDENCE=/absolute/fresh/evidence \
  python3 -m unittest -v hia.tests.test_worker_persisted_ack_values_v2
~~~~

The build keeps the emitted object, ordinary shared link and provenance for each
kernel. It does not turn successful construction into an execution claim.
The tests build both Direct and Selfhost kernels and the actual complete Ack
decoder, then run native-only observers with owned spans.

The Rust observer inserts seven complete original function declarations without
editing their bodies. It uses the exact original source and pinned Rust standard
library. Typed fixtures replace only the preceding journal read. Thus it
compares the original normalization and reverse selection functions, without
claiming to exercise the original filesystem reader in this suite.

The intended observations include all prefix spellings, Unicode normalization,
independent slot ordering, unsigned task IDs, strings beyond 8192 and 65535
bytes, exact 64 MiB values, 100000 typed records and an exact 64 MiB raw journal
whose encoded view is larger. The repeated-record case makes four actual
decoder calls and reuses those complete immutable packets for 100000 entries;
the evidence records both counts separately.

The dedicated large-data observer has its own explicit process resource budget.
It does not widen the shared native test helper's small mutable-span limits.
Native artifacts are captured unchanged in sealed descriptors. No dynamic ELF
mutation or historical loader experiment is part of this qualification.
Private-container invariants are reviewed statically and exercised using genuine
successful decoder packets; malformed private payloads are not executed.

These candidates leave worker integration, failure and panic equivalence,
independent historical loader holds, full-chain ownership, Rust retirement and
production activation open.

## Recorded ordinary evidence and pending Worker integration

The retained `differential01/summary.json` observation has status `PASS` and
`original_rust_differential = true`. Its before/after source inventories are
identical. The [Rust observer](reference.rs) inserts seven unchanged declarations
from original `main.rs` with SHA-256
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.
The [qualification tests](../../tests/test_worker_persisted_ack_values_v2.py)
retain the actual commands, inputs, emitted artifacts and outputs. The observed
scope is normalization and reverse selection over genuine decoder-produced
fixtures; the preceding filesystem journal read is replaced only in this
observer. No original Rust measurement function is claimed.

| Observation | Direct | Exact pinned Selfhost |
| --- | --- | --- |
| Ordinary normalization | 398 cases, zero differences | 398 cases, zero differences |
| Reverse selection | 31 groups, 159 queries, 362 actual decoder calls; zero differences | Same counts; zero differences |
| Normal capacity checks | 17 | 17 |
| Additional long values | 3 cases, maximum 131089 bytes | 3 cases, maximum 1048593 bytes |
| Original record limit | Not this observation | 100000 records, four queries; four actual decoder calls followed by reuse of their complete packets |
| Complete value and raw-journal limits | Not this observation | 67108864-byte value, then a 67108864-byte raw journal with a 67109170-byte typed view; zero differences |

Each selection in that run first calls HIA measurement, checks its `M` and exact
workspace result, and uses that result for allocation before selection. The
independent `measurement_smoke/summary.json` observation records 80 measurement
calls, 40 selections using measured capacity and 34 normal capacity checks
across Direct and Selfhost, with guards and unused workspace preserved. Its
largest typed view is 197407 bytes; that independent observation does not claim
the full 64 MiB domain or an original Rust differential.

These observations bind normalize source
`c3d0455fc9b952209610b12107ac9d8da434dc9651889838309650116547fa71`,
select source
`e8764d3363e64b6c15b53590c411d83b48a91c7cf14f16f8974a9bd04f32182e`,
and measure source
`350ecdee9c0493dd7bd4ef4943a9e2fbee25a000b618580cc2b083c496d2b203`.
Source presence, inventory checks and this recorded component differential do
not accept the ordinary Worker v9 integration. That integration still needs
its fresh complete source-pair, Cargo graph/lockfile, formatting, strict Clippy,
unchanged native-image inspection and full original-plus-added test rosters.
Whole-reader requalification, panic/allocator/unwind equivalence, service
budgets, full-chain ownership, Rust package retirement and production activation
remain open.
