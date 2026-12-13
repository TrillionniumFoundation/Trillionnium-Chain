# Automatic v5 live poison error factory

This is a separately qualified error factory for the versioned automatic
continuation. It accepts only the producer's sealed `BorrowedPoisonedOwner`.
The loan borrows the actual pending owner and its retained
`PoisonError<MutexGuard>`; the caller cannot supply a status, forge a record,
or substitute a string for that ownership.

The factory checks original lock-acquisition stage 3, an actually held Rust
guard, and its actual poisoned state. It then constructs the original
`anyhow!("submission owner lock poisoned")` static-literal error while the
guard remains held. The returned Anyhow error owns its representation and
carries no native mapping or guard borrow. The factory does not sample a
clock, read a journal, release resources, acquire a second lock, or clear
poisoning.

## Separate observed obligations

The complete v5 producer qualification compares the original and versioned
automatic clock-panic histories and observes the real error allocation while
the poisoned guard remains held. This package's broad gate checks the frozen
normal factory against the new sealed v5 types and independently checks the
new poison factory's owned result and actual guard-drop lifetime. These are
different observations; one is not used as a substitute for the other.

The normal factory source remains exactly the previously reviewed 12,847-byte
source with SHA-256
`d55def495ed8b034adf5afc10879c0cc0a4010d2aeb37500f5150a1e691d9c25`.
The original 43,220-byte test source is also unchanged in the repository.
`derive.py` copies that factory byte for byte and derives a separate test
artifact by replacing exactly one `.prepare_automatic(` call with
`.prepare_automatic_v5(`. It refuses a different source hash, another
occurrence count, or an existing v5 call. All seven normal test names and the
complete assertions remain. The frozen Serde factory and its six tests are
copied without changes. The gate records every generated project input.

The selected standalone project requires these 22 real Rust tests: seven
normal factory tests, six frozen Serde tests, eight original safe-owner
tests, and one new poison-factory test. The unselected project exposes no
native tests and does not link the continuation image.

The broad normal checks require 17,992 complete original/native error pairs:
17,298 JSON pairs from 24,750 named rows with 7,452 explicit exclusions,
650 UTF-8 pairs, 16 I/O pairs, and 28 literal-domain pairs. They retain the
original dependency graph and complete original function declarations,
same-invocation diagnostic bytes, actual retained history, genuine error
types, each error-chain level's Display and Debug, and errors observed after
actual resource release. Three additional mapping-lifetime histories,
28 copied diagnostic refusals, 16 copied status refusals, and three separate
standard-library constructor controls retain their original scope.

The poison test starts one fresh process containing the same selected test
image. It creates two real, independent primitive Rust guard-unwind histories:
one in the unchanged original owner, and one in the actual versioned pending
owner. It then compares three complete original automatic failures against
three actual v5 poisoned-owner loans on new paths. Each genuine error is
constructed while its real guard remains held, survives actual pending Drop,
retains the original static-literal downcast, and leaves the same filesystem
effects. The next poisoned acquisition must still observe the same real
poisoned owner. The child cannot poison the parent test process.

This primitive setup is not an original clock-error history and does not count
allocator events. The gate reports those two coverage claims as false.
The original complete clock histories and 72-byte poison-error allocation
observation belong to the independent v5 producer gate.

Ten compile-refusal cases cover both genuine failure and poison loans:
moving the pending owner while borrowed, Send, Sync, Clone, and private-field
construction. They are compiler controls, not native failure executions.
The gate also retains complete ordinary PIE/ELF inspections, all eleven HIA
text comparisons, the single context/cache and combined native dependency,
strict Clippy, formatting, original registry sources, and before/after source
and image identities.

## Run the retained standalone gate

```text
python3 -B -m hia.platform.worker_private_automatic_poison_error_bridge.qualify \
  --output /absolute/new-evidence-directory \
  --target-dir /absolute/task-owned-cargo-target
```

The unittest wrapper uses
`HIA_AUTOMATIC_V5_POISON_ERROR_EVIDENCE` when provided and otherwise creates
a retained temporary directory. Output and Cargo targets must stay outside
the source tree. A failed gate keeps its original commands, streams, source
maps, observations, compiler refusals, and actual binary images.

No ordinary Worker dispatcher, Cargo manifest, original business body, frozen
native owner, or source fence changes here. The old v1/v2 entry points still
bypass the Rust custodian. Static production binding, full allocation/panic
equivalence, diagnostic construction cost, complete backtrace positions,
path-replacement branches, and native zero-write/EOF execution remain separate
open obligations. Copied controls and standard constructors do not certify
unexecuted native branches.
