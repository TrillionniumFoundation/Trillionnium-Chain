# Generation prepare make core v10

This additive module moves the normal semantic core of
`NativeGenerationStoreV2::prepare` into real HIA. It uses the retained complete
journal fold, decides whether the requested record already exists, encodes the
complete original statement, computes its record identity, validates actual owner
observations, and produces an original Prepare Event or an exact Replay result.
Its continuation does not accept a host decision flag.

The module is a **make core**, not a complete replacement of the public store.
The normal qualifier keeps the actual SQLite write transaction, insert, old-head
CAS, commit and readback transport in Rust. The actual Node owns funding and its
durable task claim. Those parts remain dependencies and are not counted as HIA
migration. The core does not authorize a live v3 recovery checkpoint.

## Original source and retained boundaries

The original Rust tree is pinned at
`889c57071fff1c1a124d4aa51583f34b6496cf4d`, tree
`590c080d68b458b7cfc574ed368bb7bfc271a63c` under `trillionnium`.
`frozen-inputs.json` pins each retained HIA dependency and the exact v8 core,
row binding and component fragment. The event-root binding is only a program
name and entry-function rename of the original HIA event-root implementation.
No frozen runtime or original test is edited.

The original public method returns `Result<Hash>`; it has no public
Prepare/Replay enum. A fresh record observes the clock, observes actual Task
funding, completes deterministic local admission under the same write lock, then
claims the task. An existing identical record claims the task without consulting
clock or funding. The HIA core follows that sequence. The normal oracle derives
the original append/Replay outcome from the actual journal count transition.

The private continuation must be owned by one trusted carrier. Its three byte
ABI spans are disjoint. State starts as 327680 zero bytes, is retained unchanged
between stages, and is retired after completion or refusal. No serialized state
is an authorization capability.

## Actual HIA work

The core takes a typed statement, not an already encoded statement or supplied
record ID. It checks lane, each image word, original statement requirements and
deadline ordering, writes the original 569-byte Borsh statement, and invokes the
frozen SHA256 statement identity function. The full input is captured into an
HIA-owned buffer for each invocation.

The initial journal input includes exact metadata and every ordered raw row.
The retained v8 fold verifies metadata, sequence, every event hash and complete
original State::apply semantics. No proposed event manufactures a current state.
Existing IDs require all 569 statement bytes to match. Absent IDs retain the
original task/record roster and previous observed anchor.

After actual clock and funding responses, HIA selects and decodes each required
funding field, checks receipt output or reserved null, checks owner/provider,
whole obligation, native height and deadline, and calls frozen `grp_prepare`
for complete local pre-claim admission. A successful actual claim permits HIA
to construct the original event, enforce the journal count bound, and compute
the original next root. Replay retains the exact old head.

The qualifier also calls the real complete HIA history validator on the proposed
journal before physical insertion and again on the actual post-commit snapshot.
The qualifier invokes the exact v8 `f0` in a separate native image on each backend. Each image uses the original single-entry Selfhost byte ABI.

## Byte ABI

The make core uses the normal six machine arguments:

```c
uint64_t f0(const uint8_t *input, size_t input_n,
            uint8_t *private_state, size_t state_n,
            uint8_t *work, size_t work_n);
```

The high return word is the compiler byte-ABI status and must be zero. `f0`
requires exactly 327680 state bytes and at least 4096 work bytes. Its first input
is 932..1045240 bytes. All integer words below are little endian.

| Offset | Width | Initial request field |
|---:|---:|---|
| 0 | 4 | ASCII GP10 |
| 4 | 4 | Version 1 |
| 8 | 32 | Expected journal identity |
| 40 | 100 | Original Borsh configuration |
| 140 | 4 | Zero reserved word |
| 144 | 608 | Typed statement |
| 752 | 8 | Raw snapshot length |
| 760 | 172..1044480 | Complete raw historical snapshot |

The typed statement is lane as u64; eight hashes; eight image words widened to
u64; guest, verifier, execution source and clock-domain hashes; winner, deadline
and chain deadline as u64; provider namespace, operation and request hashes; and
four u64 resource caps. HIA performs narrowing and original wire encoding.

State words at 0, 8, 16 and 24 are phase, action, request length and published
length. Pending is return 198 with published length zero. The carrier obtains
request bytes at state offset 270336 and performs the selected real operation.

| Action / phase | Request | Successful response |
|---:|---|---|
| 1 | Empty clock request | Status u64 zero + original checkpoint40 |
| 2 | Original Borsh Task source33 | Status zero + anchor176 + source33 + present1 + length4 + typed Value |
| 3 | Original statement569 + journal32 | Status u64 zero |

An actual owner failure is an eight-byte nonzero status. The qualification
transport records the full original error separately and never fabricates success.

The typed Value representation is mechanical. A root object has tag5 and u32
field count. Each field has key byte length, UTF-8 key, value tag, payload length,
and payload. Tags are null0, bool1, Number textual value2, String UTF-8 value3,
array4 and nested object5. Nested values retain original serde_json bytes.
The transport interprets no business field. HIA traverses the complete bounded
root extent and independently recognizes status/output/owner/provider/
remaining/deadline, requires their types, decodes lowercase hashes and exact
unsigned decimal values, and checks their relationships. Unknown fields remain
in the captured input. This is a trusted-owner Value transport, not a claim of
arbitrary malformed JSON/error equivalence.

On terminal success, phase is 4, action and request length are zero, and the
make packet begins at state offset 274432:

| Offset | Width | GPM0 result field |
|---:|---:|---|
| 0 | 4 | ASCII GPM0 |
| 4 | 4 | Replay0 / Prepare1 |
| 8 | 32 | HIA-computed record ID |
| 40 | 32 | Journal identity |
| 72 | 8 | Old sequence |
| 80 | 32 | Old root |
| 112 | 8 | New sequence |
| 120 | 32 | New root |
| 152 | 4 | Event length, 0 or 866 |
| 156 | 0 or 866 | Exact original Prepare Event |

Only the carrier's successful actual commit and complete readback may turn this
make result into a successful public return.

Nonzero private statuses seal phase 15 and clear publication: 100 framing,
102 extent, 103 identity/hash, 104 allocation, 107 internal, 110 actual owner
failure, 111 statement, 112 clock, 113 funding, 114 statement Replay mismatch,
115 retained prepare admission and 116 journal count. Retained history status 101
is also possible. These are private diagnostics, not all original public error
variants or their complete precedence.

## Normal qualification

Run the original project preflight first, then:

```sh
python3 -m unittest hia.tests.test_settlement_generation_sqlite_prepare_v10
```

Supply the original pinned Hepta sources, actual E3 compiler and SHA256 through
the existing HIA environment. The gate builds unchanged `trnm-pon-node` with
actual Rust 1.95.0, locked offline Cargo, a fresh private target, one build job and
debug information disabled. The original two-package locked-target helper is
unchanged. Missing tools, dependencies or a failed process are failures.

The actual driver uses public Node APIs and development-signed operations only
in its disposable databases. Each HIA backend independently exercises:

1. Prepare a reserved task.
2. Replay the same prepared record.
3. Prepare a real receipt-backed task whose output is the original statement ID.
4. Prepare with wider normal image/resource values.
5. Replay after other records have been appended.
6. Replay after an ordinary public generation cancellation.
7. Replay after an actual native TaskCancel closed the funding source.
8. Replay a receipt-backed record through a cold-opened Node owner.

Every operation cold-opens the real Node and its derived durable task sidecar.
Clock observations use actual Linux CLOCK_MONOTONIC, with a domain bound to the
current boot. No simulated time is supplied to either side. Proof execution and
verifier methods explicitly refuse and must remain unused.

All candidate calls finish before the original public `prepare` oracle is
invoked. The oracle uses independently constructed actual Node and generation
databases and supplies no candidate selector or expected state. Comparisons
cover returned IDs, actual event counts, callback order and all non-clock
request/response bytes, all 569 statement bytes, and all nine original public
readback fields. Each event's clock bytes must equal its own actual checkpoint.
Different clock observations are not mislabeled byte-identical. The original
public loader separately admits the entire candidate journal.

The fixed normal roster requires 22 make calls and 16 complete history-validation
calls per backend, totaling 76 HIA invocations. These are gate assertions, not a
claim that an unexecuted draft passed. Durable result JSON records actual status.

Set `HIA_GENERATION_PREPARE_V10_EVIDENCE` to a fresh absolute directory for CI.
Otherwise a nonempty `RUNNER_TEMP` selects
`hia-observations/generation-sqlite-prepare-v10` under that directory, where the
existing native uploader collects the retained files. With neither environment
variable the entry creates a retained private temporary directory; it does not
delete qualification receipts on return.
The gate retains complete command stdout/stderr, raw native input/state/work
before and after, actual callbacks, locked and committed snapshots, original
readback bodies, executable/native image identities, and source identities
before/after. Only its private Cargo target is removed after linking; the actual
reference executable, full compiler events and artifact hashes remain.

No fault injection, pressure, fuzzing, live service activation, complete error
domain, recovery race, Node retirement or whole public store migration is
claimed by this normal core gate.
