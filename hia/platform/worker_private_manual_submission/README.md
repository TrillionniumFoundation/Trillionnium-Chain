# Complete typed private manual submission

This foundation implements the complete active
[`main.rs::append_submission`](../../../trillionnium/crates/trnm-worker-agent/src/main.rs)
boundary on GNU/Linux x86-64. It composes separately compiled genuine HIA
values with the unchanged private manual file owner. The final image exports
typed manual, raw manual and automatic submission operations plus their one
shared context getter. It creates no second mutex or file metadata cache.

## Original operation order and value domain

The task identifier is the nonce. Both complete workflow templates are
constructed before the actual clock call. The complete `SubmissionRecord`,
with `Some(task_id)` and the full `u128` millisecond timestamp, is serialized
before the unchanged raw manual append begins. The original private file
checks, opaque history, trailing newline check, retained inode comparison,
64 MiB capacity, file synchronization, parent synchronization and cleanup
remain owned by that same raw append implementation.

The manual typed API accepts all valid UTF-8 strings accepted by its original
Rust signature. Empty strings, NUL, CR/LF, arbitrary Unicode, non-hexadecimal
hashes, workers longer than 4096 bytes and fields longer than 64 KiB retain
their original values. JSON escaping turns literal CR/LF inside those strings
into a complete JSON line before raw append. Automatic-submission validation
does not run on this path. Existing manual history remains opaque: it is not
decoded as JSON and has no 100000-record limit.

## Native composition

| Source | Responsibility |
| --- | --- |
| [prepare.hepta](prepare.hepta) | Exact typed frame, UTF-8 admission and two complete template frames |
| [record.hepta](record.hepta) | Full submission DTO, `Some(task_id)`, complete timestamp and six strings |
| [workflow_templates.hepta](../../src/worker_agent/workflow_templates.hepta) | Original shell-token quoting and both template values |
| [journal_log_record_encode.hepta](../../src/worker_agent/journal_log_record_encode.hepta) | Complete original JSON serialization |
| [adapter_linux_x64.S](adapter_linux_x64.S) | Platform ABI, checked allocation, ordered calls and cleanup |
| [build.py](build.py) | Fresh genuine compilation, exact object linking and final image inspection |

The HIA constructor emits the reviewed platform object. Its object literals
are explicitly platform ISA, not a claim that embedded machine code is HIA
business semantics. `contract.py` verifies the genuine HIA text in the final
linked product, allowing only the proved allocator relocations. It also
requires the exact original File image, one owner context, one statx cache,
the fixed import/export surface, GNU RELRO and the existing ELF profile.

## Public ABI

Use [worker_private_manual_submission.h](worker_private_manual_submission.h).
The caller obtains the singleton context from this same final image, supplies
valid disjoint allocations and keeps the path and request borrowed for the
whole call. Both inputs remain immutable.

`WPMREQ01` consists of its eight-byte tag, task identifier, four `u64` lengths
for worker/commit/result/salt, then the four exact UTF-8 spans. There is no
padding or trailing data. The 256-byte result contains the versioned typed
status, phase and exact template/JSON lengths, followed by the complete
64-byte clock result and the complete 128-byte raw manual result. Original
I/O and domain errors retain their category, detail and primary error order.
The result records actual raw close and durability outcomes even where the
original ignores a failed close.

Allocation failures and clock OS refusals remain explicit errors. Clock
refusal is not converted to a successful zero timestamp. Allocator failure,
Rust panic/poison/unwind parity and cross-target ABI behavior are separate
requirements; this foundation does not claim them closed.

## Qualification

Run the complete source-owned gate with the admitted genuine HIA compiler,
its pinned toolchain and real Rust 1.95 binaries on `PATH`:

```sh
bash scripts/project-preflight.sh
python -m unittest hia.tests.test_worker_private_manual_submission -v
```

`TRNM_PRIVATE_MANUAL_SUBMISSION_EVIDENCE` may select a new evidence directory.
The default gate always performs a fresh build and fresh complete original
Rust comparison. Existing output is not silently reused. The original
capture includes the unchanged full function body, both unchanged private
operations, the shared `LOCAL_OWNER`, original DTO, templates and `now_ms`.
Only observational ABI transport and the original module-name bridge are
added. Exact locked dependencies, features, source bytes and real compiler
identities are captured before and after compilation.

The gate executes 234 complete original/native process pairs, two genuine HIA
value kernels under Direct and Selfhost, five observed cross-API mutex
interleavings, and four ordinary C11/C++17 clients at O0/O2. Each persistent
client performs 24 mixed calls through the same loaded image, including
error recovery and raw/automatic/typed history interactions. Immutable input
pages, surrounding canaries, complete error strings, descriptor lifetimes,
actual clock calls and full before/after file bytes are observed. The two
large typed cases serialize more than 64 MiB before checking the unchanged
raw owner's late capacity and privacy precedence. No original limit or
60-second child deadline is increased.

The qualification-only clock fixture supplies timespecs at the actual C ABI
used by both products; it does not replace the original `now_ms` body and is
never linked into the runtime owner. Explicit native clock failure has its
own observation and does not claim ordinary Rust `Result` parity for the
original panic boundary. Concurrency observes only owned test processes and
files, including the real inode flock wait and shared mutex futex wait.

Complete file contents are retained with metadata and verified on readback.
Large live fixture files are removed only after their full capture. Failed
observations remain available. Python and Rust are qualification/oracle tools,
not runtime business proxies. The retained Worker Rust package, whole Worker
owner composition, package retirement, whole-chain native status and
production activation remain governed by the
[sole development plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
