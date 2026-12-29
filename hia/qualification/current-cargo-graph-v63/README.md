# V63: C1 source baseline and twelve Cargo metadata roles

This is a source and metadata qualification. It does not execute the native
Profile, Scheduler, Bench, Worker, ARM, Node, Witness, Release, or fuzz programs.

The independent baseline is the real C1 commit
`bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48`, tree
`7dcbaee45bb3e432ceb4c96816874d952a24fba4`. The baseline adapter checks
the complete retained V62 current source maps against that checkout: 34 Cargo
documents, 483 unique target sources, 24 Cargo readmes, and 89 supplemental
inputs. It also verifies all five C1 additions and the retained historical
evidence. Its four baseline graphs must match the retained V62 *current* graphs
in full. Reading those retained records is not execution of a metadata command.

The one historical-only V48 source is the real Git blob at
`56eb81595334cead1980e5efc7a1370cd2175728`, tree
`1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6`. The current V48.3 source cannot
stand in for that blob. No 56eb Cargo command is replayed by this successor.

## Actual metadata commands

The original eight roles retain their original command implementation and
normalizers. Each period runs workspace default, workspace all features,
fuzz default, and fuzz all features. The old period runs at C1; the current
period runs at the exact current checkout.

Four more commands use the actual crate manifest. Cargo's actual resolve root
and single workspace default member remain part of the normalized graph.

| Current role | Crate manifest | Feature argument |
| --- | --- | --- |
| executor-profile-only | trnm-executor/Cargo.toml | hia-profile-native |
| executor-native-both | trnm-executor/Cargo.toml | hia-profile-native,hia-schedule-native |
| bench-profile-only | trnm-bench/Cargo.toml | trnm-executor/hia-profile-native |
| bench-native-both | trnm-bench/Cargo.toml | trnm-executor/hia-profile-native,trnm-executor/hia-schedule-native |

All four manifests are under `trillionnium/crates/`. All twelve metadata
commands use `--locked --offline --format-version 1`. Two additional commands
record the actual Cargo and Rust versions. The capture retains and reads back
all 14 command records and 28 stdout/stderr streams, including exact arguments,
working directories, outcomes, tool identities, and before/after source and
registry archive bindings.

The finite Cargo change adds only the Executor `hia-profile-native = []`
declaration. It introduces no default activation or dependency declaration.
The four selected roles are compared with the complete current default graph
with the explicit consumer and Executor feature selection applied; package,
dependency, target, and other metadata changes are refused. The two existing
Executor target source files change, but no Cargo target is added or removed.
The complete graph comparisons are authoritative; counts alone never admit a
different graph.

## Sources and history

The V56 dispatcher calls the V63 reusable workflow with its original repository,
PR 949, draft, same-repository head, and branch guards. The genuine C1 dispatcher
is retained at `historical-v62-dispatcher.yml` and explicitly bound to the
original C1 Git path. The other seven retained V62 products remain unchanged.

Every declared current and baseline source is read from its actual checkout.
Committed verification binds its Git blob and execution class. Safe physical
0600/0644 and 0700/0755 forms retain the Git 100644/100755 distinction; unsafe
permissions or a changed execution class are refused. Native publishers'
precise physical permission requirements and the C1 checked permission
materializer remain separate gates.

The new native input reader uses schema
`trnm.hia-public-exact-ci-inputs.v9`. Its descriptor binds all twelve graph
identities and the entire current source authority. The original input
preparation commands still perform their actual default Cargo metadata command,
which must equal the complete current default graph. Old input receipts are
not relabelled. Descriptor revalidation loads verified source freshly rather
than accepting cached module or authority objects.

## Qualification sequence

A generation capture writes an external candidate authority and normalized
archive. It never claims committed qualification. The local `--candidate`
test mode may examine an explicitly frozen uncommitted source set and retains
that restriction in its report. Hosted CI uses no candidate option.

After a real commit, the formal 18-method suite executes all twelve actual
metadata commands before its refusal controls. The strict reader repeats
all twelve commands on that immutable head, requires the complete source tree
to be clean, and binds the current dispatcher, reader, tests, authority, and
archive to Git. The two hosted metadata runners are native Linux x86_64 and
aarch64; this is metadata-host coverage, not native product qualification.

This external preparation draft remains blocked by
`DRAFT_PENDING_FINAL_SCOPE = True` until the integrated source roster and
genuine generated authority are reviewed and frozen. No final V63 metadata or
committed qualification is claimed by the preparation artifacts.
