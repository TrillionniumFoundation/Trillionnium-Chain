# Automatic continuation with a real Rust clock boundary

This versioned, unselected component retains the actual File, native context,
read history, decoder diagnostic and one real Rust mutex guard across automatic
submission suspension and resumption. Its reviewed platform code derives from
the frozen complete v2 owner. Admission, replay, commitment, record construction
and capacity decisions continue to execute the same separately bound HIA text.
No business algorithm is replaced by an assembly implementation.

`prepare_automatic` runs genuine request admission and parent creation before
initializing the Rust custodian. `NeedsResources` is a consuming transition into
the same private Rust `CUSTODIAN` used by the retained resource prerequisite;
native context/File acquisition happens after its actual guard is held. Failed
open/flock/metadata calls retain that guard and whatever native resources exist.
The retained-record branch returns `SuccessHeld` with zero clock calls. A new
record completes replay and commitment before returning `AwaitClock`.

`sample_and_resume` consumes its `Pending` and calls the supplied original Rust
clock primitive once. Its full `u128` value is transported without narrowing;
the sample representation is explicitly a Rust millisecond value, not fabricated
POSIX seconds/nanoseconds. The actual native continuation then constructs and
appends the record, syncs the same File and performs the original named-inode and
parent-sync steps. It does not reopen the journal, reacquire the native context,
or call a frozen complete owner recursively.

`BorrowedPendingFailure` has a private reference to the live `Pending`. It is
neither a caller-created DTO nor a detached native status. Its actual history and
same-invocation diagnostic mappings remain immutable and alive while the genuine
Rust error factory constructs an owned error. The private reference inherits
the real token/guard's thread affinity and prevents release while borrowed.
The native release consumes its token before cleanup, including failed final
unmapping, then closes native resources before the ordinary Rust guard's field
destructor runs. A real unwind consequently poisons the actual mutex without
setting or clearing a synthetic poison bit.

The qualifier captures the complete byte-exact original Rust functions and calls
them directly under `catch_unwind` inside Rust. It compares ordinary complete
automatic results, error/downcast chains, clock counts and retained filesystem
bytes; it observes File/flock/guard state in real panic hooks and before/after
live error construction. Its fresh-process flock and File-metadata errno
controls restrict only that observer using seccomp; no ptrace operation, target
process, privilege grant or system setting is involved. The original clock
fixture itself is unchanged. C11/C++17 controls exercise prepare/refusal/release
without pretending that C alone supplies Rust mutex poisoning.

These are scoped component observations, not acceptance of a complete Worker.
The frozen v1/v2 entries still bypass the Rust custodian. Raw/typed poisoned
followups exercise the retained resource prerequisite and do not implement new
complete raw/typed v3 operations. Arbitrary allocation/abort/unwind timing,
cleanup failures, shared legacy activation, original named-inode ptrace controls,
all remaining complete-owner capacities and ordinary Worker selection remain
separate obligations. Earlier clock/poison non-equivalence and the complete
Worker lock-deadline failure remain retained and are not relabeled by this gate.

Run the source-bound qualifier with the pinned compiler, HIA toolchain and Rust
family:

```sh
python3 -m hia.platform.worker_private_automatic_continuation_v3.qualify --output /absolute/task-owned/new-output
```

This package is not selected by ordinary `main.rs` or any Cargo manifest. The
shared Rust module is generated from the unchanged resource-custody source plus
one appended child declaration; the original bytes are hash-pinned by
`compose.parent_source`. Never link a second private-owner image into that process.
