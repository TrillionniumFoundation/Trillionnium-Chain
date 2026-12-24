# Ordinary initialization pathname metadata verdict

## Preparation scope

This candidate extracts the decision in the existing plain(path) helper into
a pure HIA entry. It is prepared against the exact marker source view identified
in the external preparation manifest. That view is not the accepted Node17 Git
parent. Final Node18 integration requires the actual accepted Node17 parent,
a new source-bound publication and a fresh qualification cohort.

The existing plain function remains the default oracle and remains available
to its other callers. Only the two construction precheck loops use the new
initialization_plain adapter, and only Legacy or AuthenticatedV1 initialization
with observation_only=false and existing_owner_only=false selects HIA. Other
routes invoke the unchanged plain helper. This version adds no filesystem
operation, database operation, error-code interpretation or ownership authority.

No compiler, native entry, Node process or Cargo target has executed for this
candidate. The source-only bridge requires a later seventh archive member;
the existing six-member publication is not relabelled as a complete build.

## Exact original function

```rust
fn plain(path: &Path) -> Result<()> {
    match fs::symlink_metadata(path) {
        Ok(m) => ensure(
            m.is_file() && !m.file_type().is_symlink() && m.nlink() == 1,
            "NAMESPACE",
        ),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(e) => Err(e.into()),
    }
}
```

The constructor performs one symlink_metadata call per visited path and returns
on its first error. A successful metadata result contributes the same is_file,
file_type().is_symlink and full u64 nlink observations. An I/O error contributes
the exact ErrorKind::NotFound observation and remains owned by Node. HIA cannot
inspect a Rust Metadata or io::Error representation.

Encoding ErrorKind::NotFound as one boolean is transport of the original Rust
API observation. Rust does not use that boolean to choose success or failure.
HIA owns the three-way verdict. On PropagateIo, Node moves the same retained
io::Error through the original .into() conversion. Namespace uses the original
ensure(false, "NAMESPACE") conversion. There is no error cloning, formatting,
raw-errno substitution, retry, path reopening or fallback after a native refusal.

## Input and output

The input is exactly 16 bytes, with little-endian multibyte words.

| Bytes | Meaning |
| --- | --- |
| 0..4 | ASCII NPV1 |
| 4 | Observation tag: 0 for metadata; 1 for an I/O error |
| 5 | Metadata is_file fact, encoded as 0 or 1 |
| 6 | Metadata is_symlink fact, encoded as 0 or 1 |
| 7 | ErrorKind::NotFound fact, encoded as 0 or 1 |
| 8..16 | Full u64 metadata nlink |

For a metadata observation, byte 7 must be zero. For an I/O error, bytes 5 and
6 and the nlink word must be zero. Unknown tags, noncanonical booleans, incorrect
magic, trailing bytes and inconsistent observation fields are protocol refusals.

A valid input produces one little-endian u64 action in the first eight output
bytes. The remaining output capacity and all scratch bytes are untouched.

| Observed result | HIA condition | Action | Original Node result |
| --- | --- | --- | --- |
| Metadata | is_file and not is_symlink and nlink == 1 | 0, Accepted | Ok(()) |
| Metadata | Every other combination | 1, Namespace | NAMESPACE through ensure |
| I/O error | ErrorKind::NotFound fact is true | 0, Accepted | Ok(()) |
| I/O error | ErrorKind::NotFound fact is false | 2, PropagateIo | Move the retained original error through .into() |

The safe bridge validates the observation/action envelope. Metadata can return
Accepted or Namespace; an I/O observation can return Accepted or PropagateIo.
The bridge does not recompute the boolean conjunction, compare nlink with one,
or decide whether the NotFound observation should be accepted.

The HIA return code is zero for every well-formed policy verdict, 0xffffffff
for a malformed frame and 0xfffffffe for insufficient output capacity.
Complete frame validation precedes the output-capacity check. Protocol
refusals leave every output and scratch byte unchanged. Native input/output/
scratch spans are disjoint, bounded and live for the complete call. HIA retains
no pointer or external resource.

## Preserved construction order

The first loop remains after namespace setup and recovery prerequisites and
before owner.lock is opened or locked:

1. native.sqlite
2. initializing.json
3. owner.lock
4. native.sqlite-wal
5. native.sqlite-shm

The second loop remains after the existing initialization/owner checks and
before choosing or opening the final SQLite connection:

1. native.sqlite
2. native.sqlite-wal
3. native.sqlite-shm

Each original plain(p)? call is replaced at the same position by
initialization_plain(p, ordinary_initialization_precheck)?. The route boolean
uses only the already selected backend and constructor-mode flags. It is
computed before the first loop and reused by the second. Directory creation,
owner open flags, lock acquisition, descriptor rechecks, marker read/close/
comparison, SQLite connection handling, initialization cuts and cleanup remain
in their original order.

The earlier marker descriptor gate is still authoritative after open. This
pathname check supplies no authority to bypass that gate and does not change
post-precheck substitution behavior.

## Original test mapping

The complete original init_marker_tests module is retained byte-for-byte:
17,519 bytes, SHA256
bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b.

| Original test | Relevant observation |
| --- | --- |
| initialization_marker_rejects_special_files_and_post_precheck_substitution | Runs the original bounded child in its private working directory and requires successful completion |
| initialization_marker_special_file_child, ignored except through its parent | Iterates both retained backends, fifo/directory/hardlink/symlink, and pre-existing versus in-startup substitution branches |
| initialization_marker_recovery_and_cold_reopen_preserve_state | Exercises the original four initialization cuts and preserves state across recovery and cold reopen |
| initialization_marker_preserves_exact_context_errors | Keeps context failures and persistent state unchanged |
| initialization_marker_read_is_bounded_and_propagates_io_errors | Retains the separate marker descriptor read bound and original transport errors |
| test_initialization_process_cuts_recover_only_the_owned_context | Retains the single approved process-cut integration target |

For a pre-existing special marker, the child requires NAMESPACE before owner
locking or SQLite creation. Its separate direct plain call remains the exact
old oracle. After replacing a previously regular marker, the original descriptor
gate still rejects the substitution; a symlink preserves its ELOOP transport
error. Restoring the retained regular marker allows ordinary recovery.

Those original tests are source evidence here. No old PASS is promoted to
acceptance of this new native entry. They do not by themselves prove every
u64 link value, malformed wire frame or non-NotFound metadata error.

## Bounded verification required before integration

A later standalone differential run must compare the real HIA entry with the
unchanged predicate over all boolean combinations and representative full-width
link values, including zero, one, two, 2^32, 2^63 and u64::MAX. I/O observations
must separately cover NotFound and non-NotFound without constructing substitute
error messages. Native malformed-frame and capacity checks must verify sentinel
preservation and rejection order. A typed-boundary run must preserve the exact
io::Error on the propagation branch.

Source checks must prove that undoing only the companion helper and two loop
changes restores the whole 398,188-byte marker store and that removing only
the module export restores the whole 3,043-byte boundary library. Original
plain, all original initialization test bytes and all unrelated call sites
must stay unchanged.

After the actual Node17 parent is accepted, publication must append the new
member while retaining all six predecessor members byte-for-byte. The final
source census must include this module, its HIA source, inverse, caller/build
inputs and the already restored unix_layout_witness.c. The original four active
units, ignored child through its parent, one integration target and eight CLI
invocations remain the product qualification scope. No extra Node suite is
authorized by this document.
