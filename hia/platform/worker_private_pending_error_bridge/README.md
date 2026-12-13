# Genuine errors from a live automatic Pending

This package is a separately selected qualification prerequisite. It does not
select any ordinary Worker entry or alter the retained Rust implementation,
Cargo graph, old native owner, or frozen Serde factory.

## Sealed input and owned output

The only public factory is:

~~~rust
pub fn map_pending_failure(
    failure: &crate::private_automatic_continuation::BorrowedPendingFailure<'_>,
) -> Result<anyhow::Error, RefusedPending>
~~~

The continuation module privately constructs that view from its actual live
Pending. The view retains a borrow of the Pending, including its non-Send,
non-Sync resource ownership. No public record, address, copied status, history
slice, or caller journal path can replace that provenance.

The factory is called in RequestError or FailureHeld. Request admission and
parent creation occur at their original pre-custodian phase. In FailureHeld,
the actual native context, optional File and one real Rust MutexGuard remain
owned by the Pending through error construction. The factory neither consumes
nor releases that owner, samples a clock, resumes an operation, or reads a
journal from the filesystem.

| Actual category | Construction and retained meaning |
| --- | --- |
| Domain/9 | Validate the same-invocation WARDS002 envelope, WJSUBD01 fields, decoder extent and decoded string, and invoke the unchanged genuine Serde factory with the original Anyhow context. |
| Domain/7 | Use std::str::from_utf8 on the actual retained history and compare its genuine Utf8Error fields with the same native invocation's diagnostics. No synthetic position buffer is allocated. |
| StandardIo | Preserve the true standard I/O representation, including the separate standard-library static representations for WriteZero, UnexpectedEof and NUL path validation. |
| RustixIo | Preserve the actual rustix::io::Errno concrete type. |
| Automatic literal domains 1–6, 8, 10–14 | Preserve each original literal and its genuine Anyhow &'static str payload. |
| Unknown, clock, allocation, ABI or composition categories | Return an explicit RefusedPending; no fallback or substituted business error is provided. |

The resulting Anyhow error owns its error values. It borrows neither the
history mapping nor the decoded token. Actual diagnostic None and
Some("") remain distinct.

## Actual qualification

~~~sh
python3 -B -m hia.platform.worker_private_pending_error_bridge.qualify \
  --output /absolute/fresh/evidence \
  --target-dir /absolute/task-owned/target
~~~

Use the existing pinned HIA and Rust toolchains and an isolated Cargo cache.
Outputs and temporary compiler/runtime files belong outside the checkout.
The gate uses the original per-command time limits and existing source gates.

The gate builds the genuine versioned continuation from its captured inputs.
It preserves the complete original business declarations in a separate
qualification project with the exact locked registry graph and features.
The unchanged raw source checks still run against their genuine Git history.

Its selected roster contains seven new mapper tests, six frozen genuine
Serde tests and eight unchanged safe-owner tests. The default project has no
selected tests or native dependency. The selected project links one actual
combined continuation shared object, with the exact ordinary Rust runtime
dependencies. That object's eleven complete HIA text bodies, File image,
single context/cache and declared runtime imports are inspected before and
after execution. Shared-library transport is explicitly reported; this is
not a static ordinary Worker dispatch claim.

The new tests require all 24,750 named original JSON corpus rows to be
accounted for, with 17,298 actual whole-function JSON pairs and 7,452 explicit
scope exclusions. Additional complete original/native comparisons cover
650 actual UTF-8 histories, 16 automatic I/O fixtures and 28 automatic
literal-domain fixtures. The original functions execute on real journals;
the error factory is never used as an original oracle.

For each admitted error, observations compare complete Anyhow formatting,
chains, root errors, concrete types and real owned downcasts. The native
phase, Rust lock, optional File and actual history/diagnostic bytes are
observed before and after the mapper call while Pending is live. Owned
errors remain usable after the actual destructor. Three live decoded-token
histories retain NUL/Unicode, empty-string and absent-string distinctions
while the journal pathname is absent, then verify actual mapping release
and reuse of the same owner.

Twenty-eight copied diagnostic refusals and sixteen copied I/O-status
refusals are separate controls. They do not create a forged live view or
execute a modified native record. Three standard constructor controls do
not claim execution of the native zero-write or truncated-tail syscall
branches. Five actual Rust compile refusals cover borrowed release, Send,
Sync, Clone and construction of private view fields.

Raw streams, source maps, exact native and Rust images, corpus rows and
failure records remain in the requested evidence directory. A failed
command is retained as a failure.

## Remaining obligations

This prerequisite does not establish allocation-failure or allocation-time
equivalence. Native request packing, history and diagnostic allocation still
have their own costs. The genuine Serde position factory retains its
O(column) reconstruction work. UTF-8 now uses actual retained bytes without
the earlier synthetic buffer, but the real UTF-8 scan still has a cost; that
does not prove complete diagnostic-time equivalence.

Backtrace and panic source positions, the automatic continuation's complete
clock/panic/poisoning histories, release-failure semantics, raw and typed
continuation integration, ordinary Worker selection, static dispatch and
the full Worker gate remain separate obligations. The native path-replacement
literal branches 13 and 14 and the post-encoding capacity branch are not
claimed as executed by this mapper matrix. No ptrace operation is invoked.
