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

The finite Cargo change adds the Executor `hia-profile-native = []` and Worker
`worker-proc-children-candidate = []` declarations. It introduces no default
activation or dependency declaration.
The four selected roles are compared with the complete current default graph
with the explicit consumer and Executor feature selection applied; package,
dependency, target, and other metadata changes are refused. The two existing Executor target sources and Worker `build.rs` change, but no
Cargo target is added or removed.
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

The supplemental source policy is explicit. It retains the V62 inputs and C1
additions, and binds the integrated Profile construction inputs, packed Bench
builder, current CI history adapters, new Witness and Release readers, and their
workflows. Added, changed, and unchanged classifications are checked against
genuine C1 source bytes. Retained remote qualification records are source
evidence; reading them does not execute or qualify their native programs.

The graph reader's import closure excludes the calling process's `__main__`.
Its fixed runners and complete source maps still bind the declared entrypoints.
Named graph dependencies remain subject to the finite source roster and fresh
Git-verified loading. This makes a prepared graph descriptor independent of
whether the input preparation, Witness, or Release entrypoint consumes it.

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

A generation capture is permitted only after the integrated source roster is
frozen. A committed qualification additionally requires the genuine generated
authority, normalized archive, exact Git bindings, and fresh actual commands.
Preparation artifacts alone supply neither committed nor native qualification.

## Publication dependency direction

The current native publishers bind the frozen source transition, their actual production inputs,
and the generated machine bytes. They do not consume the later V63 authority, its normalized
archive, or the checkout permission consumer. After publication, V63 verifies the actual
current source and Cargo graphs. Independently, the versioned checkout permission consumer
verifies its complete Git-bound implementation and the actual published authority before
restoring the fixed eighteen source modes. These two consumers have separate qualification
results; neither may become an upstream native production input.

The explicit supplemental roster contains 317 paths, including the Profile, Worker, ARM,
Node, child source-epoch, migration, and downstream qualification sources. The M05 and Proc identity manifests are changed
current publications; their C1 bytes remain historical inputs. Final capture reads every source
from the actual frozen checkout and enforces each added, changed, or unchanged policy.
Every classification is checked against real C1 and the current publication source head before
clearing the finite-source draft flag. That comparison does not grant committed graph qualification.
The added ARM native-components helper is bound as a current source. The exact SQLite
crate cwd addition reclassifies its retained Host runner as changed; all other Host runner
statements and the complete original ordinary qualifier remain unchanged.

The following six downstream checkout-consumer paths are explicitly prohibited in V63
supplemental and runner source domains. Both graph capture and committed verification apply
the check before reading or accepting those domains; the ordinary source/import guards remain
in force for all other project code.

- `scripts/ci/checkout_source_permissions_v2.py`
- `config/hia/checkout-source-modes-v2.json`
- `scripts/ci/verify_checked_checkout_publications_v2.py`
- `scripts/ci/tests/test_checkout_source_permissions_v2.py`
- `scripts/ci/tests/test_verify_checked_checkout_publications_v2.py`
- `.github/workflows/hia-checked-checkout-modes-v2.yml`

The finite refusal controls exercise every path in both source domains and each of the three
production entrypoints. These exclusions do not waive source verification: the permission
consumer separately binds its executing source, manifest, original current and C1 reader
closures, real Git objects, and actual physical input interval. Its unfrozen candidate cannot
qualify current publications or apply fixture authority to the production checkout.


## Worker source successor

The frozen V56 dispatcher remains byte-for-byte unchanged. The independent
hia-current-cargo-graph-v63-worker-source.yml dispatcher covers the six exact
Worker consumer source paths absent from its trigger list and its own path.
The same repository, PR 949, draft, same-repository head, branch, read-only
permissions, concurrency behavior, and V63 reusable entrypoint are preserved.
The V63 reader checks both dispatcher byte contracts and their complete trigger
union. Both checkout roles add the Worker consumer directory.

The C1-to-current transition admits exactly the Executor Profile feature and
worker-proc-children-candidate = []. Workspace all-features activates both;
default and the four selected Profile/Bench roles keep the Worker addition
inactive. Fuzz remains complete and byte-equivalent, without either package.
No dependency, default route, package roster, Cargo target or role is added.

Changed target sources are Executor src/lib.rs, Executor build.rs, and
Worker build.rs; all 483 unique target paths remain. Twelve supplemental
paths bind ten new Worker callers and two child native carriers. Existing
command_runtime_exec.rs becomes explicitly changed. These Worker additions form part of the final explicit 317-path source policy. All original 18 method names remain, with finite Worker assertions
and refusal controls appended to the corresponding methods.

Earlier Worker metadata observations retain their actual source commits and candidate scope.
They do not freeze this authority. Final qualification requires twelve real commands against
the final integrated commit and genuine C1 baseline.

## Current source epoch and migration inputs

The source policy declares the exact new source epoch, downstream Profile consumer, and
migration sidecar/helper/test files. The finite existing migration checker and additions
registry changes remain explicit. All 317 policies bind their actual C1 presence and current
bytes. The source-scope flag can close only after that comparison; the separate authority
remains unfrozen until all twelve actual metadata commands succeed. Earlier graph refusal
controls retain their original source scope and do not replace final committed qualification.


## Separate Worker/Profile hosted domain

The retained PR949 / feature/chain-hia-native to main workflows and their Python
binding remain unchanged. The separate dispatcher targets the exact Z branch
feature/chain-hia-worker-profile-integration-6e614e15bc40 into the existing
feature/chain-hia-native integration candidate. Its new hosted-worker-profile
mode validates both repository identities, open draft state, exact branch
pair, actual event/head/base/merge identities, hosted runner architecture and
the two genuine synthetic merge commit parents. It never rewrites a GitHub
event or temporarily changes a retained checker.

The PR number remained explicitly unbound until GitHub returned the real new draft PR.
The original preview used false workflow guards; the actual PR 1121 binding below now activates the versioned event guard. Source admission and the new hosted
binding reject the unbound number. Source installation and fixture controls alone are not a
hosted result or native qualification. The new dispatcher
retains the complete union of original and additional source triggers.

The original eighteen graph methods remain unchanged. Twelve additional pure
domain/namespace controls are separate from those eighteen methods. Full Node qualification uses an explicit two-file consumer successor and retains all original
Node boundary and lifecycle gates. The separate 44-command Worker qualification executes the
Worker child path. These scopes do not introduce or claim a Node-to-Worker call dependency.


### Separate full Worker native PR entrypoint

The manual ordinary Worker workflow remains byte-for-byte unchanged. A separate
worker-proc-children-profile-pr-v1 workflow admits the same actual versioned
Z-to-integration-candidate draft PR as V63. It binds the real head checkout,
actual event base/head/merge and ordered Git parents; every imported local
binding helper and the new workflow itself is checked against the actual head.
The complete manual six shell stages, four checkouts, action pins, full extended
native qualification, budgets and always-upload evidence remain present.
Only the head variable is adapted from a manual SHA to the actual PR head.
The added event-admission stage does not claim metadata or native qualification.
The versioned PR entrypoints bind the actual same-repository draft PR 1121. Their source declarations do not substitute for the generated graph authority.
The original eighteen graph methods and twelve domain controls are unchanged;
four additional workflow controls check this full-native entrypoint.

### Actual PR 1121 binding

The separately created draft targets feature/chain-hia-native from feature/chain-hia-worker-profile-integration-6e614e15bc40 in the same repository. The creation receipt records head 4b48d48bdddbfcc8632ac79fc146394f23afca57 and an unknown mergeability state. Both event locations must carry the exact integer 1121. Base, head and synthetic merge object remain bound to each actual hosted event; no historical base SHA or fabricated merge is admitted. PR 949 and the original V56/manual entrypoints remain unchanged. The qualification records, rather than this source declaration, determine graph, hosted, and full native results.
