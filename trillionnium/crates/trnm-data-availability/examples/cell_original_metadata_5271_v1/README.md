# Original trial metadata supplement V1

This example distributes three exact original trial JSON files as a separate
TCD1 Configuration closure associated with an existing fifteen-member model
release. It preserves the original model release and trial inputs/state.

The [entry point](../cell_original_metadata_5271_v1.rs) uses [driver](driver.rs),
[plan](plan.rs), [operations](run.rs), [storage](storage.rs), [tests](tests.rs)
and a fixed [context](context_v1.json).

## Data and operation contract

The new members are `original/experiment-freeze.json` (783 B),
`original/experiment-plan.json` (12,024 B), and `original/target-contract.json`
(56,809 B), totaling 69,616 B. Exact pins are in the context, which also binds
the old control, fifteen manifests, composition, artifact descriptor, wrapped
adapter and original experiment. This is a supplemental TCD1 closure, not a
replacement TCV/TCC2 model version. The old 272,150,925 B model is not read or
retransferred. Trial state remains `reserved`, `spent=2`, `maximum=4`, and
`statistical_acceptance=false`.

| Mode | Behavior |
|---|---|
| `prepare` | Pins original inputs; creates context, plan, closure and owned CAS. |
| `serve` | Revalidates all members before listener binding; serves with one cumulative owner. |
| `fetch` | Creates an empty CAS; checks pinned endpoints; acquires, materializes and parses all three members under one owner. |
| `reopen` | Reads the receiver CAS in a new operation and materializes to a new directory with zero network connections. |

The CLI accepts each mode's exact option set and explicit private/loopback IPv4
addresses. There is no public discovery. The operator supplies the plan pin.
Rust checks original bytes and fields without rederiving the Python experiment
ID or model contract. Publisher authentication, model execution, ordinary Hepta
owner admission, FinalUse and runtime wheels remain separate gates.

The operation namespace is `original-trial-metadata-supplement-v1`.
`original-trial-metadata-supplement-materialization-phase-v2` is durable phase
evidence only: it and provisional `result.json` assert whole-operation success
false because tail I/O/deadline/stdout can still fail. Acceptance requires the
same PID/profile/plan's final event and authoritative native exit zero. An
external controller binds the original durable job and reaped PID and observes
source termination before offline reopen. This example records
`prepared_token_api_used=false`; other prepared-partial qualifications do not apply.

## Fixed cumulative limits

| Resource | Limit |
|---|---:|
| Native deadline, including source preflight | 120 s |
| Connections per source/receiver owner | 3 total |
| Request timeout / window | 10 s / 4 |
| Wire bytes per direction / messages | 1 MiB / 1,000 |
| CAS database / logical bytes | 1 MiB / 512 KiB |
| Chunk / manifest rows | 3 / 3 |
| Content readback | 6 reads / 70,873 B |
| Additional materialized semantic pass | 3 reads / 69,616 B + 3 EOF probes |
| Source loads / reserved read / reserved hash | 12 / 100,663,296 B / 402,653,184 B |
| Source cooperative CPU | 5 s |

Readback bytes equal 69,616 payload + three 417 B TCM2 encodings + six EOF
charges. Semantic rereads share the original deadline and are separately counted.
Preflight precedes listeners and has a separate measured ledger; it is outside
the internal CPU/read/hash work ledger but inside the same 120 s deadline.
No per-member owner/deadline is recreated. Reservations are not actual wire bytes.

## Recorded qualification and limits of evidence

The exact tested source is base `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`
plus seven new example files, unchanged kernel/Cargo.lock, Rust 1.95.0.
Compiled source ZIP: 21,305 B / SHA-256
`1d745d9ef5d013807c0418adcf5002bbb2e8f702a2168a18abf933d30aa6b4f1`.
Release ELF: 4,007,032 B / SHA-256
`329059c9180d03c83d4faba6a5f8c40ad5ee30684b7c370e4709124e9bfdcf5e`.
Publication on a later review branch does not change this compiled identity.

One original qualification job completed 18 commands / 36 streams: formatting,
strict scoped Clippy, release builds and nine single-thread example tests with
zero ignored/filtered. The 50,087 B synthetic controls cover context/options,
missing members, endpoint roster, preflight costs/missing chunks, budget refusal,
cancellation/zero work, loopback/offline readback and phase-tail semantics.

Later actual-material qualification used two physical private-network hosts under
one operator: exactly one prepare, source, cold fetch and independent reopen,
four original zero exits, all PIDs reaped, no native retries. All six materialized
files were fully read back against original bytes. The source exited before
reopen; reopen made zero connections. The receiver did not execute a model.

| Operation | Native seconds | Supervisor-to-reap seconds |
|---|---:|---:|
| Prepare | 0.111896183 | 0.317657607 |
| Source, including waiting | 22.763305974 | 22.818394547 |
| Cold fetch, including validation/materialization | 0.090417463 | 0.111994401 |
| Independent reopen | 0.007811525 | 0.059574722 |

Actual wire bytes reconcile: 70,682 B delivered / 519 B returned, three
connections. Message scopes are not asserted equal. Preflight cost 0.000526755 s;
internal source work charged 1,483,180 ns CPU, six loads, 50,331,648 reserved
read bytes and 50,680,240 reserved hash bytes. Complete process costs are separate.

Code-only bootstrap separately transferred 1,874,058 B, excluding original JSON
bodies. One exit-1 unknown-mode startup control was expected. Seven staging writes
included one transport timeout resolved by exact read-only identity without
replay. An early summary's incorrect 19-command assertion was corrected to 18
without rerunning Rust. All observations are retained in the separate evidence
archive `chain-original-metadata-supplement-evidence-a053-v1.zip` (403,350 B,
SHA-256 `4c70e22fafb0ddfb9e8faf4940b87ab554e784594e464bdf60237c6e66796762`).

Source/fetch overlap; their times are not summed as end-to-end latency. There is
no single cross-host monotonic workflow measurement, isolated throughput
benchmark or repeated sampling. No public discovery, independent operators,
long-term availability, arbitrary Cell subgraph execution, ordinary-owner
adoption, model gains, production activation, inventory/publication gate pass,
or complete project closure is established by this example.
