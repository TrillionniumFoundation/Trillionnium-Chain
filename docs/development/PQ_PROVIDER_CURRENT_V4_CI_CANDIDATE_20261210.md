# Current V4 source/provider CI and fixed V2 history

## Scope

This candidate gives the metadata workflow an explicit `current-provider-v4`
job. It preserves the original V2 reader, V2 map, V1 corpus and all seven inputs
protected by the V4 correspondence owner. The existing workflow filename is
retained; its displayed name and artifact namespace now state V4 and fixed V2
history. Earlier V2 failures against upgraded source remain valid observations.

This is source/metadata validation. It does not execute a target binary, qualify
native cryptography, establish a lifetime/QROM bound, activate production, or
grant FinalUse. All qualification fields remain false, with the actual lifetime
failure bound null.

The V4 source owner continues to read all 2,676 historical paths, the mandatory
supplemental protocol manifest, the complete native lock graph, the 26 workspace
members and all four direct consumers. It verifies the retained real Cargo
metadata and its original command/source receipts. No old metadata is relabelled
as a new execution.

## Source reviewed before this change

The workflow inputs were read from actual published commit
`b69e458d393a0b2ec132c3cb30f1ffab4b8e7695`. Their Git blob identities equal the
actual entries in the fixed `948770dc3cc30e242afe8981d6940780ee961784` tree:

| Input | Actual Git blob |
| --- | --- |
| `pq-corpus-current-source-v2.yml` | `961d39cf4d66cc0cc8a0d54ef9ce3013e3b020e2` |
| `pon-pq-system-continuation.yml` | `44b7631f543a9f90c29ef55fa369995acabc608a` |
| `run_pq_fixture_tmpfs_v1.py` | `17d3480727e424ba1856aaceb959ca07247872e4` |
| `pq-corpus-current-source-v2.json` | `c776634f7160dfdb9906492c6c8e3b7a53dadc01` |

All 2,676 V2 declared blob identities were independently compared with the actual
948 tree; there were zero differences. Its fixed tree is
`320ee2bc1aa9806e132313943be7848a879c8ce2`.

## Execution and report contract

The original 600-second job ceiling, 540-second operation deadline, 60-second
retention reserve, clock schema and two-worker 131-control owner are unchanged.
The current checkout is still bound to the event's actual head. The original
complete tracked-source verification runs before and after observation, and the
original generated inventory check still runs against current source.

Checkout now requests complete ancestry because both the fixed 948 baseline and
the original Cargo metadata execution commit must be available. The gate never
fetches a missing object implicitly. This additional checkout cost has not been
benchmarked and does not increase the original time budget. Original CI logs are
needed to assess checkout, platform setup and final upload costs.

The historical worktree is outside the current checkout and outside the retained
artifact directory. It is created from the actual fixed 948 commit. The unchanged
V2 reader checks its complete declared domain and original canonical 0.1.1
provider guard. The wrapper binds those declarations to the actual historical
Git tree and separately checks the actual tree's PQ coverage. The original V2
report still says `source_revision_bound: false`; a new enclosing observation
states the precise historical declared-path binding. It does not certify every
unrelated path in the historical worktree.

The current wrapper runs the unchanged V4 owner on the actual current HEAD. The
original metadata V2 workflow did not invoke the additional CPQ native profile
guard; this candidate does not conflate that separate guard with metadata
correspondence. The frozen profile's `RustCrypto/ml-dsa-0.1.1` label is retained
and explicitly distinguished from current `RustCrypto/ml-dsa-0.1.3`
correspondence. The old profile is not rewritten or declared to have approved the
new native provider. Its existing native callers and installed-policy guard
behavior remain unchanged.

The additional fixed named roster contains the existing 21 V4 controls and ten
ordinary CI/report controls. Every registered, started and successful ID must
match the roster exactly. Missing controls, duplicate IDs, skips, expected
failures and unsuccessful observations are rejected. The 131 historical controls
remain a separate required observation.

The final stage requires all ten actual stage outcomes, the original fixture
owner's successful cleanup, the same run/attempt/clock identity, identical current
source records, and both complete reports to equal fresh inspections. It writes
a new summary and preserves the original pre-upload clock observation. Failed
stages or a failed final reread cannot become PASS by reusing a preceding report.

## Native workflow migration remains a distinct change

This patch does not silently change the old native workflow contract. The
following active callers still select `cpq1_current_gate.py` and its V2 source
guard. They will continue to reject the upgraded current source until an explicit
successor of their complete contract is reviewed:

| Caller | Required successor work |
| --- | --- |
| `.github/workflows/cpq1-full-content.yml` | Version the source-gate and workflow-control entry while preserving every original native command, package selector, matrix and limit. |
| `.github/workflows/pon-pq-system-continuation.yml` | Use the new current-provider entry under the original exact-source recorder; preserve all native/interop/rollback commands and required test registries. |
| `.github/workflows/pon-throughput-evidence.yml` | Bind the new source entry to its actual recorded source without transferring old throughput or hardware qualification. |

`test_cpq1_current_gate.py` checks all three original command contracts literally.
Changing just one call would make that retained contract fail. Its historical
bytes and observations must remain available; a new version must specify every
reviewed command substitution and preserve the original guard test cases. This
candidate intentionally reports that remaining migration boundary. A PASS of the
new metadata lane is not a claim that all native workflows pass.

## Acceptance evidence

Required review evidence is the actual candidate commit/tree, the ordinary named
control report, the complete current and historical source observations, original
stdout/stderr and exit receipts, and the exact workflow diff. A local source check
does not stand in for a hosted Actions run. The full checkout, private tmpfs owner,
ten-minute budget, final stage and artifact upload must be observed under a real
new Actions invocation before hosted-CI completion is claimed.

The new displayed job/check name is intentional. This patch does not modify
repository protection settings or convert an older failed status into a new
success.
