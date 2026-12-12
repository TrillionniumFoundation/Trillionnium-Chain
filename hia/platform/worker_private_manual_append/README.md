# Private manual submission owner

This candidate component implements the active complete
`commit_salt.rs::append_private_manual_submission` operation. It remains a
candidate native component; whole Worker activation and allocator/panic/unwind
parity require separate qualification.

The exact retained source SHA-256 is `843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08`.

The new UTF-8 line is rejected only for literal CR or LF. Empty strings and
non-JSON strings remain accepted. Old journal bytes are opaque; only the final
byte must be LF. There is no record-count limit or history decoder.

One process-local opaque owner context serializes every manual call. Later
automatic composition must use the same context and native owner
image, including its shared metadata availability cache. It must not instantiate
an independent mutex. The inode flock coordinates separate processes.

The complete operation order is line admission, create parent, shared owner
mutex, `openat` with 0600/NOFOLLOW, inode flock, actual metadata privacy, checked
late 64MiB capacity, nonempty-history last-byte check, complete line and LF writes,
file fsync, named inode equality, optional parent fsync, descriptor cleanup,
then mutex release. `Path::parent` preserves both its Some flag and raw prefix,
including `Some("")`; no substitution of `.` is permitted.

Genuine HIA code owns line admission, metadata privacy, checked size decisions,
last-byte admission and named inode comparison. Reviewed x86-64 ISA owns kernel
calls, the shared mutex, platform metadata conversion and allocation/lifetime.
Emitting object literals is not a claim of HIA business semantics. No runtime
Rust or Python proxy is allowed.

## Public ABI and shared owner

The public [C/C++ header](worker_private_manual_append.h) exports one context
getter and one complete manual operation. The context cannot be created,
destroyed or mutated by a caller. Its lifetime is the loaded owner image. The
[internal linkage contract](INTERNAL_ABI.md) lets a future automatic adapter
acquire this same mutex and use this same file metadata cache while retaining
one inode flock. Hidden linkage is not an additional public dynamic API.

Input spans and the 128-byte result are live caller-owned allocations. The
caller keeps the spans immutable for the complete call. The result retains the
primary outcome, reached stage, actual original size, actual bytes appended,
full device/inode identity, both actual close returns and completed sync stages.
An unopened descriptor's close slot is `INT64_MIN`. A denied close can leave a
descriptor open: the primary operation result is preserved and the actual
negative close status is recorded. No successful cleanup is fabricated.

Outcome categories are success, standard I/O errno, rustix errno, domain error,
ABI admission and allocation error. The integer return is
`(category << 32) | detail`. The complete error texts of the unchanged original
are independently compared by the qualification caller; this formatting is
observation code and is not a runtime business proxy.

The owner preserves several consequential distinctions:

- A bare relative filename has `Some("")` as parent. The original appends and
  syncs its data, then fails to open that empty parent. The candidate preserves
  that late failure and all preceding filesystem effects.
- Existing history is never decoded as UTF-8 or JSON and is not counted. A
  nonempty history only needs its final byte to be LF.
- New-line admission precedes directory creation. Privacy admission precedes
  capacity. Capacity precedes the tail seek/read. A complete line write can
  succeed before its LF, file sync, named check or parent sync fails.
- The pinned rustix 1.1.6 Linux backend adds `O_LARGEFILE`, making the actual
  manual `openat` flags `0xa8442`. The original call's exact flag value is
  covered by owned syscall-failure controls.

## Native provenance

`policy.hepta` contains the actual HIA UTF-8/CR/LF scan, metadata privacy
predicate, checked full-width size arithmetic, tail decision and named-inode
equality. The final owner contains that compiler-produced text byte for byte.
The capacity decision itself selects whether a tail read is necessary.

`adapter_linux_x64.S` and `owner_context.S` are the explicit Linux x86-64
platform boundary. Directory helpers retain the qualified original instructions
with layout directives alone removed. The journal file image retains its exact
existing hash, shared statx cache and checked-close entry. The HIA constructor
emits the reviewed ISA object; its object literals are never counted as HIA
business logic. All actual HIA compilation uses the repository-pinned native
compiler, with no host-language fallback.

## Complete qualification

Run the seven-method module with the repository-pinned HIA environment and the
actual Rust 1.95 compiler binaries selected in `PATH`:

```sh
python3 -B -m unittest -v hia.tests.test_worker_private_manual_append
```

`TRNM_PRIVATE_MANUAL_APPEND_EVIDENCE` selects a new retained output directory.
Qualification is successful only after every comparison below has executed on
the same frozen source. It does not replace large cases with reduced limits.

- 33 actual native HIA policy checks include UTF-8 boundaries, metadata fields,
  checked `u64` overflow and full-width device/inode identity.
- 37 ordinary original/native pairs include opaque history, empty/non-JSON
  lines, more than 100000 records, path semantics and metadata privacy.
- 36 exact I/O failure pairs cover actual error text, operation order, partial
  writes, LF failure, sync/name/parent failure and ignored close errors. Extra
  caller-owned descriptors change the real FD layout; controls derive the
  selected File and parent descriptors rather than assuming descriptor numbers.
- Nine real capacity pairs use new lines and existing files at 64MiB minus
  one, exactly 64MiB and 64MiB plus one, plus ordering controls.
- Three named-inode interleavings distinguish early privacy admission from
  the later named-path check. Two observe the owned child's actual metadata
  and successful file fsync exits before replacing or unlinking the name.
  The observer never changes child registers, memory or syscall results.
  They retain and compare the complete appended inode and filesystem effects.
  A separate unlink while the child still waits in flock proves that nlink=0
  refuses at the original metadata privacy check, before any write or sync.
- The shared-mutex case holds one journal's flock in an owned process. A second
  thread creates another path's parents and then waits on the same process
  mutex, without opening its journal. Complete files are captured before,
  while blocked and after release in both implementations.
- C11 and C++17 clients at O0 and O2 each run 13 calls through one loaded owner,
  including recovery after domain and open errors. Input buffers are ordinary
  caller-owned allocations; the direct-call fixture makes them read-only.

Every original/native file comparison checks all bytes using lossless retained
captures, plus deterministic permissions, owner/group, link counts and object
types. Actual inode identifiers and timestamps are retained separately; values
from independent executions are not falsely required to have the same timestamp
or inode number. Complete stdout/stderr, compiler inputs, original declaration
bytes, native objects and source intervals remain reviewable. Child execution
budgets remain 60 seconds; the five-second wait-observation budget belongs only
to qualification synchronization, not the operation's locking semantics.

## Explicit limits

Automatic submission, whole Worker activation, allocator failure, panic,
poisoning, unwinding and latency parity remain unqualified. This component does
not sample the automatic-submission clock, decode automatic replay history or
claim a production entry-point replacement. The separate automatic adapter must
reuse the common context under its own complete original comparison.


## Retained evidence contract v2

The business HIA sources, public C ABI, 7-method original qualification, 85
original/native comparison pairs and existing deadlines are unchanged. The
policy and reusable-client expected sequences now have one pure source-owned
roster in [case_roster.py](case_roster.py); the policy roster is the same ordered
33 cases and exact input bytes.

New runs publish `trnm.worker-private-manual-qualification.v2`,
`trnm.worker-private-manual-append-build.v2` and
`trnm.worker-private-manual-policy-cases.v2`. The independent reader publishes
`trnm.worker-private-manual-readback.v1`; it refuses the old qualification
envelope. Prior v1 evidence and its reader remain associated with their original
Git source and are not relabeled, rewritten, or promoted by this change.

[readback.py](readback.py) checks required schemas, statuses and literal scope
values; current and captured source intervals; nested original/native receipts;
both retained audit preflights; actual dependency/build command receipts; the
unchanged original fixture; the policy Core/wire/source/compiler/artifact
associations; the complete policy roster and decoded native observations; and
typed command outcomes throughout the ordinary, reusable-client and shared-mutex
records. Integer zero, literal false and null are distinct. It then retains the
existing full filesystem and binary-reply checks. Hosted reconstruction of
source/Core/wire is not native execution by readback or an execution proof.

The source map includes the actually read journal Rust driver and source,
the transitive imported libc/profile and proc-identity modules, the reused
journal evidence reader and observer, and the new pure reader controls. Missing
source inputs are errors. The actual Rust dependency projection remains the
unchanged anyhow/rustix graph: 17 registry package records in the reviewed
original and updated full workspace locks. There is no Serde migration in this
component, and no policy or advisory exemption is added.

The new source/field controls are
`hia.tests.test_worker_private_manual_readback`. Their synthetic unit values test
only the new field validators; they are never published as native evidence.
The original full module remains `hia.tests.test_worker_private_manual_append`.
Current combined-source native qualification is required after this candidate
is independently reviewed and frozen. Source-only controls grant no native,
automatic-submission, whole-Worker, performance, production or network authority.
