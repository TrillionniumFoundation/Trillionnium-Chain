# Ordinary Worker clock selection

The explicit `TRNM_WORKER_DECISIONS_PROFILE=selfhost` profile, together with
`worker-decisions-candidate`, selects the complete existing clock owner at the
ordinary Worker's crate-root `now_ms` function. Its live callers include
submission and acknowledgement timestamps, flush run identifiers and the
timestamp on an automatic-submission record. The clock returns a full `u128`.
No new workspace package, journal schema or cryptographic operation is added.

The platform object performs one `clock_gettime(CLOCK_REALTIME)` acquisition.
The unchanged genuine HIA `clock_millis` object converts signed seconds and
normalized nanoseconds to epoch milliseconds. Negative epochs retain the
original zero result. Successful seconds use the full signed 64-bit domain and
the complete 128-bit output, including values beyond `u64::MAX`.

## Selection and failure behavior

The clock is a separate source-bound static archive with the existing public
`trnm_worker_now_ms_v1` ABI. The pure decisions archive still forbids every
undefined import and relocation. The clock's adapter has exactly three call
relocations: `clock_gettime`, the genuine `wnow_millis_hia` entry, and
`__errno_location`. The clock conversion itself remains import-free and has no
relocations.

The boundary build script validates both clock source and archive identities
before either archive is staged for this selection. The ordinary Worker also
requires the boundary's verified clock metadata. Feature-only builds keep the
default Rust path. An absent, modified, unsupported or mismatched native
publication is a build failure; it cannot select a Rust runtime fallback.

The safe Rust carrier checks the full 64-byte result header, phase, returned and
framed statuses, normalized nanoseconds, conversion status and 17 trailing
canary bytes. An OS refusal is raised after the native call returns, using the
pinned original `SystemTime` failure's `Result::unwrap()` panic payload. It is
never treated as a successful zero timestamp, and no second clock read occurs.
An invalid ABI response panics. No Rust unwind crosses the native C boundary.
Panic source locations and backtraces are not claimed to match the standard
library's implementation location.

## Original source and instruction binding

The retained original `now_ms` declaration keeps SHA-256
`51e3cd4aa82c750f98dee2f37147a0fc847fcd5adc76c26a2f4cbfd419883805`.
The new outer source projection removes only the exact clock dispatch,
conditional import header and test-module declaration. It must recover the
complete 76,007-byte main with SHA-256
`285748d9e78721ce93c5111d8419dd37c6d7b894fe3c1aa64eb22f637de27ea9`.
The existing diagnostic and retry projections then independently recover their
previous full-file pins, ending at the original 70,819-byte main with SHA-256
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.
Unrelated bytes, duplicate declarations, changes to retained callers and
trailing bytes remain grounds for refusal.

The static builder uses the previously qualified adapter and conversion object
bytes. The final ordinary Worker and unit-test ELFs must contain the complete
conversion text and every adapter byte other than the three declared relocation
fields. Each relocated call is independently resolved to the actual conversion
entry or the named libc PLT/GOT relocation. Both complete text regions must be
inside read-only executable load segments; neither private static entry may be
dynamically exported.

## Qualification

Build output and test evidence must use new directories outside the source tree.
The new clock publication is create-only:

```sh
python3 -m hia.platform.worker_clock.static_build --output /absolute/new-clock-native --install
python3 -m hia.platform.worker_decisions.static_build --output /absolute/new-decisions-native
```

The current decisions publication also needs its updated caller/source binding.
The integration publisher verifies the preceding seven object bytes and archive
before replacing those generated publication files. `static_build.install`
continues to refuse overwriting an existing publication.

Run the original clock tests and the new source/static controls with the pinned
Hepta source, compiler and Rust 1.95.0 environment:

```sh
python3 -m unittest hia.tests.test_worker_clock_main_original hia.tests.test_worker_retry_main_original hia.tests.test_worker_error_truncate_main_original -v
python3 -m unittest hia.tests.test_worker_clock hia.tests.test_worker_clock_static -v
python3 -m hia.platform.worker_decisions.qualify --output /absolute/new-clock-qualification --target-dir /absolute/default-target --selected-target /absolute/selected-target --native /absolute/new-decisions-native --clock-native /absolute/new-clock-native
```

The ordinary qualifier executes all retained default and selected Worker suites,
strict Clippy, workspace formatting and locked offline Cargo metadata. It keeps
the exact nine selected-only tests and the retry, truncation and terminal tests
in both profiles. One new shared Worker test observes the actual crate-root
clock call. The qualifier runs that test in each actual unit ELF with 52 fixed
timespec/errno cases, comparing full values and panic payloads and requiring
exactly one realtime clock acquisition for every case. The provider is a
qualification-only DSO; it supplies no epoch/millisecond business result and is
never linked into a product archive.

The build-script qualification reuses the actual Cargo-produced boundary
executable. Its ten cases include the previous seven selections/refusals plus
clock source, manifest and archive drift. The selected case must stage and
select exactly both archives; invalid clock inputs must fail before staging.

The consumer and build-profile evidence use fresh schemas
`trnm.worker-decisions-clock-consumer-qualification.v1` and
`trnm.worker-decisions-clock-build-profiles.v1`. Raw streams, exit codes, actual
ELFs and source/publication snapshots before and after are retained. A source
check or successful emission alone is not a successful ordinary Worker
qualification. Failed intervals remain observations, and the final report must
be produced by actual execution.
