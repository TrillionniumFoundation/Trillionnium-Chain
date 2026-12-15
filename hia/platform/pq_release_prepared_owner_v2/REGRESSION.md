# Automated prepared-owner v2 normal regression

`qualify.py` invokes the existing v2 build and normal observation scripts on both
Selfhost and Direct. `hia/tests/test_pq_release_prepared_owner_v2.py` calls it once
in `setUpClass`; its four tests inspect that same completed native interval.
The gate neither accepts prior build receipts as a substitute for execution nor
uses archived native programs. Missing tools, historical objects, inputs, or a
failed native phase raise an error; there is no skip or success fallback.

## Inputs and compiler

The gate runs the exact v1 retainer from commit
`19e2d770576b0cd4fe9d9060b4a6493c88f92667`. That retainer reads the two fixed
normal-input archives at `d7624f818394c5d365f5d610dbd125396aa3cf7d` with
`git cat-file`; the archives need not be expanded into the checkout. The two
archive SHA256 values and the three extracted JSON SHA256 values are also
checked by this gate. Only fixed normal signed inputs and retained original
Rust observations are taken from the archives.

The existing CI environment must supply the pinned `HIA_TOOLCHAIN_ROOT`,
`HIA_NATIVE_COMPILER`, and `HIA_NATIVE_COMPILER_SHA256`. The compiler digest is
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
The original builders retain their source checks, phase limits, real emission
and independent GNU assembler comparisons. None of those runtime files changes
for this regression entry.

## Running the normal gate

With the existing compiler environment available:

```sh
python3 -B -m unittest hia.tests.test_pq_release_prepared_owner_v2
```

The test prints its retained absolute evidence path. An explicit
`HIA_PQ_RELEASE_PREPARED_OWNER_V2_EVIDENCE` selects an absolute, nonexistent
directory. Otherwise, an existing `RUNNER_TEMP` selects its
`hia-observations/pq-prepared-owner-v2` child for the existing CI uploader.
Local runs without either setting retain a fresh directory under `TMPDIR`.
The standalone equivalent is:

```sh
python3 -B hia/platform/pq_release_prepared_owner_v2/qualify.py \
  --output /absolute/fresh/pq-prepared-owner-v2
```

The evidence contains every command's original stdout, stderr, exit status and
elapsed time, the retained input receipt, both complete build receipts and
artifacts, both normal receipts, and a final cross-backend `result.json`.
Timeouts retain partial subprocess output and a failing result. Success is
written only after both real native runs, cleanup, object comparisons and the
complete source/artifact interval checks finish.

## Existing CI wiring

Unittest discovery selects all four methods in the new module. The unchanged
partitioner assigns `test_pq_release_prepared_owner_v2` to `general-b` by its
existing default rule. The existing general-b job supplies the real pinned
compiler, complete archive history and the same retained observations directory.
All historical plans and their fixed method rosters remain unchanged.

The test selects a fresh child under `RUNNER_TEMP/hia-observations/`
automatically, and the existing uploader retains it. Its complete actual native
execution is recorded separately from a full hosted shard result.

The original 489,946-byte workflow remains byte-for-byte unchanged. Adding an
environment line initially exceeded its unchanged 490,000-byte source limit by
56 bytes. The original staged check rejected that attempt, whose raw records
remain in the owner-carrier evidence. Selecting the existing runner directory
inside this new test needs no additional workflow bytes.

Do not reuse the old initial owner's evidence root, whose gate independently
requires a fresh directory. The current full-history checkout supplies the
frozen source and archive objects. The full general-b partition and its original
20-minute job budget require their own actual execution result.

## Evidence scope

Each backend executes five same-call accepts, two ordinary accepts, one root
rotation and the existing eight-event recovery; the unchanged observer compares
ten public states, seven release return projections and one root return with the fixed
original observations. The gate additionally compares the two backends' complete
normal rows, public cache snapshots, real shared references `3 -> 2 -> 1`, and
both actual HIA-emitted ISA objects.

The original Rust results remain retained comparisons: no fresh original Rust
execution, complete original gate, complete error or concurrent-lifetime
qualification, capacity budget, constant-time result, production activation or
retirement claim is added. This entry adds no HIA source or runtime object.
