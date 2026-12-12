# Current-source audit and bounded storage integration, 2026-12-09

This candidate continues `97fac0fd3fc37bc971be6341bfebd8cd4b070847` and
composes the Unix setup work from `1461a5cb87070e791ec1ea979a3cafa946a56c14`
with the later choke controls already present in the base. It adds storage-V2
DHT discovery and repairs reviewed current-source maps. No consensus rule,
signed namespace, stored schema, Cargo graph or activation flag changes.

## What changed

- Explicit V2 query/iterative-lookup APIs use the full independently pinned
  swarm identity. V1 retains its public interface. UDP discovery and TCP fetch
  spend the same original connection, byte, transaction and deadline allowance.
- Unix connection/handshake/metadata cursors share service with already ready
  suppliers. The later initial-unchoke and last-piece choke fixes remain.
  Non-Unix retains bounded serial setup; storage/hash work remains synchronous.
- Positive baseline checks precede the lifetime and chain-claim refusal tests.
  The earlier stale Cell export pin allowed unrelated refusals to look like
  successful negative controls. Current Node-library pins are also refreshed
  after reviewing the exact 104-byte `process_cpu_ceiling` export addition.
- The normal embedded source inventory includes the three new Rust files.
  The current corpus correspondence checks 2,671 declared paths. Its original
  2,613-path frozen corpus and all four frozen reader/input identities remain.

## Executed validation

The native archive retains full stdout/stderr, exact argv, source identities,
exit codes and duration for every attempt. Linux x86_64, Rust 1.95.0, locked
offline dependencies, two build jobs and an isolated checkout/target were used.

| Command scope | Result | Counting boundary |
| --- | --- | --- |
| Storage-V2 DHT library group | 26 passed | Includes seven new controls; overlaps the complete library run |
| Combined window/parallel setup/choke group | 30 passed | Includes both retained repair families; overlaps the complete library run |
| DA package, default features, all targets | 1,062 passed | 993 library plus 69 integration/example tests; zero-test targets and child reinvocations are not extra tests |
| DA doctests | 17 passed | Separate command |
| Canonical native `pq_auth` group | 6 passed | Does not certify the whole cryptographic graph or OpenSSL feature |
| Optimized `pon_work_io` and Python native bridge | Build succeeded; 3 tests passed | Exact proof/product parity, bad statement/trace rejection and missing-binary refusal |
| Retained native V4 decomposition counterexample | 1 passed | Confirms the documented incentive limitation, not production PoN security |
| Current PQ/source controls | 303 passed | Includes 18 corpus controls; the preceding 285-test run is a subset |
| Joint-consensus qualification controls | 35 passed | All thirteen obligations remain open |
| Current corpus and chain-claim readers | Exit 0, HOLD | Byte correspondence only; no security qualification |
| Strict DA all-target Clippy / workspace formatting | Passed | `-D warnings`, Rust 1.95.0 |

The full DA run took 147.22 seconds including invocation/build overhead; its
library test runner reported 123.24 seconds. These are test durations, not
throughput measurements. The local source controls and native tests are authored
and operated within the same audit; they do not establish independent governance.

## Failures retained

The original current lifetime tests report 20 passes and five errors because the
positive source baseline is stale. Adding the baseline guard before repair
turns all 25 into errors, exposing the vacuity. The repaired maps then pass.
Earlier intermediate map/test-literal errors are kept in the audit bundle.

The first native test command selected the wrong crate and executed zero tests;
the second still selected a library target and also executed zero. Neither is
counted as a successful counterexample reproduction. The correct command is
`cargo +1.95.0 test --locked --offline --manifest-path trillionnium/Cargo.toml
-p trnm-pon-node --test model_composition_v4
same_full_bundle_admits_split_reward_redistribution_with_known_aliases -- --nocapture`.

The initial formatting attempt lacked the toolchain component. A subsequent
format check correctly refused the unformatted new sources. The final sources
were formatted, tested and checked. The first full all-target DA attempt also
failed compilation because the sparse audit checkout omitted two original
example JSON inputs. Materializing the original committed fixture directory
resolved that audit-environment error; no fixture or assertion was weakened.

## Evidence and limits

- [Native command records](phase2-verification-evidence.tar.gz)
- [Changed native-source identities](native-source-manifest.json)
- [Native incentive counterexample summary](reward-counterexample-summary.json)
- [Current corpus result](source-checks/phase2_corpus_reader.stdout)
- [Joint qualification tests](source-checks/phase2_joint_controls.stderr)

TCV2 SHA-512 integration with the V2 parallel path, complete model qualification,
default Hepta loading, public DHT availability,
durable global source admission, independent failure domains, hostile WAN service,
model efficacy, permissionless work hardness and end-to-end post-quantum authority
remain separate obligations. Source fingerprints do not establish those claims.
All production flags stay false and the joint consensus result stays HOLD_NO_GO.

## Phase 3: strong content on actual parallel member bytes

The explicit new API `fetch_cell_bep52_storage_parallel_with_content_v2`
checks the full pinned TCV2 manifest before cache/socket effects, validates
actual chunk bytes against the existing SHA-256/BEP52 binding and the separate
SHA-512 commitment before CAS, then scans the actual ordered complete payload
against both digests before marking the fetch complete. This is one member,
not a complete-release, default-loader, current-authority or whole-chain PQ gate.
Existing budgets and cooperative cancellation remain; native hash/SQLite work
is not claimed to become hard-real-time preemptible.

The [complete native record](phase3-native-results.tar.gz) has SHA-256
`1677ed6d303d99ed2ed82e91074975ce4110b69b331508fe03dd324ab8cbd0fd`.
The [exact changed-source manifest](phase3-native-source-manifest.json) and
[authoritative supervisor receipts](phase3-native-terminal-receipts.json) bind
this continuation. The native manifest includes the original formatted seven
files and the final retained test-fixture repair; Cargo.lock is unchanged.

| Actual check on the final native source | Result |
|---|---|
| Exact new strong-content module | 12 passed |
| Retained initial-choke regression | 1 passed |
| DA default-feature all-targets | 1,074 passed: 1,005 library and 69 other cases |
| DA default-feature doctests | 17 passed |
| DA default-feature all-target Clippy, warnings denied | passed |
| Workspace format check | passed |
| Locked/offline complete Cargo metadata | 26 workspace members, 183 dependency nodes |
| Current PQ/source controls | 303 passed |
| Joint source/qualification controls | 35 passed, thirteen obligations remain open |

The exact new module and the retained regression are subsets of the full DA
count. They must not be added to 1,074. Native source and lock bytes are unchanged
across the final pipeline. The generated source inventory and current-only
correspondences are separately checked on the committed candidate; they do not
transfer native component acceptance into whole-repository qualification.

Retained failures are part of this record. The first broad `strong_content`
selector ran 16 passing tests, including four existing tests; the wrapper's
expected-12 count gate failed. A precise module selector then ran 12 passing
cases. The additional all-features full-library attempt subsequently reported
1,004 pass / 1 fail: the retained initial-choke test could let its only good peer
finish while another peer was still in setup, then its helper send saw
BrokenPipe. This was not silently rerun to obtain green. The fixture now waits,
under its original request deadline, for real Interested/keepalive progress
before releasing the good response. Every original assertion and error remains;
production behavior was not relaxed. The final default-feature pipeline above
uses that distinct, recorded source.

The reviewed current corpus now has 2,672 declared paths (the original 2,613
plus 59 additions) and 78 reviewed replacements. The four frozen V1 inputs,
all false/null qualification fields, original API behavior and all thirteen
OPEN/HOLD consensus obligations remain unchanged. Exact reader outputs and
negative controls are in [phase3-source-checks](phase3-source-checks/).

## Phase 4: actual matched strong-content cost

The [full readback](phase4/READBACK_ZH.md) and
[reproduction instructions](phase4/REPRODUCE.md) retain a new native experiment
on exact `bf8121942397043195a1f82e295786f668668b0b`. Twelve rows compare old and
strong parallel member APIs at one/two peers with three paired repetitions,
32 MiB input, W64 and a same-host 20 ms delay proxy. The production workspace
and lock, source owners, original cumulative limits, raw rows and authoritative
terminal receipt are checked. Six negative reader controls refuse corrupted
evidence. The old API already verifies its actual chunks and full payload;
reported fully validated goodput adds an independent complete readback.

| API | One peer MiB/s | Two peers MiB/s | One peer complete CPU ms | Two peers complete CPU ms |
|---|---:|---:|---:|---:|
| Original parallel | 27.353 | 46.061 | 359.122 | 426.234 |
| TCV2 strong parallel | 24.999 | 39.843 | 478.454 | 551.733 |

These are medians of three observations. Median paired strong/original
goodput ratios are 0.91727 and 0.87375; complete CPU ratios are 1.33229 and
1.28218. Strong two/one-peer goodput is 1.58618x with 1.14309x CPU. Do not
substitute a ratio of medians for the paired statistic. The complete strong
entry includes repeated legacy hashing and is not a standalone SHA-512 test.
Staging is 4 MiB per peer and 8 MiB aggregate for the two-peer observation.
There is no WAN, p99, independent-provider, whole-model or SLA qualification.

The retained Matplotlib script writes
[this exact chart](phase4/strong_matched_tradeoff.png) and its
[vector form](phase4/strong_matched_tradeoff.svg). Whiskers are observed
minimum/maximum, not confidence intervals. The separate archived presentation
in the full readback is another view of the same raw data.

The [reviewed duplicate-hash conditions](phase4/DUPLICATE_HASH_OPTIMIZATION_PROPOSAL.md)
precede a distinct implementation and performance continuation. No expected
speedup is counted as measured; all existing public verification, cache
readback, original deadline, cancellation and budget contracts remain.

## Phase 4b: remove one same-borrow duplicate hash

The [reviewed implementation and complete readback](phase4b/READBACK_ZH.md)
retain one private checked-byte borrow constructed by the original storage
validator. The strong helper matches the full manifest and the same immutable
bytes. Only the identical legacy SHA-256 calculation is omitted; the public
dual verifier, current cache reads, final ordered payload checks and all
original limits remain. Four new controls include strong-valid/legacy-invalid
public verification, foreign binding rejection and mutable-cache corruption
after an earlier valid borrow.

The exact six changed files passed 1,078 DA all-target cases and 17 doctests,
strict Clippy, formatting and the 26-member/183-node locked graph. Targeted
selections overlap with these totals. The single twelve-row matched campaign
keeps the original observer, content, counters, read/hash credits and budgets.
No benchmark retry selected a more favorable observation.

| Strong path | Baseline fully validated MiB/s | Optimized fully validated MiB/s | Baseline client CPU ms | Optimized client CPU ms |
|---|---:|---:|---:|---:|
| One peer | 24.999 | 25.316 | 263.708 | 246.976 |
| Two peers | 39.843 | 41.125 | 263.278 | 243.076 |

The table contains medians. Median per-repeat cross-campaign goodput changes
are +1.39%/+3.08%, and client CPU changes are -6.54%/-6.97%. Separate time
windows and three observations per arm cannot establish causal or stable
performance. The original API control, all individual observations, six
negative reader controls, a retained plotting failure and the exact native
archive are included. This is a finite component optimization, without WAN,
full-model, service, consensus or post-quantum qualification.

## Phase 5: complete strong-content owner and exact combined validation

The explicit V3 component joins the complete model/environment transport plan
to an independently expected TCV2 content root. It retains one original peer
engine across members and retries, separate finite all-cache work admission,
one complete readback ledger and a private owner-instance identity. The full
scanner checks every actual chunk under the original and strong content
contracts and its original BEP52 mapping. On Linux the typed final pair borrows
the exact already-sealed model and environment objects. The supplied current
context is still an assertion by the caller; this component grants no live
selection, execution, withdrawal override or FinalUse authority.

The [exact combined native record](phase5/README.md) includes the phase-4b
optimization, V3 production code, fifteen new V3/scanner controls, generated
inventory and reviewed current-only correspondence. The first fourteen
targeted controls passed on their original isolated source. Independent
review then added one late-sealed-cancellation test, with two real progress
cut points and a positive baseline. That additional test passed in the single
combined full regression, without replacing or relabeling the earlier run.

| Check on the frozen combined inputs | Observed result |
|---|---|
| DA default-feature all-target tests | 1,093 passed: 1,024 library and 69 other cases |
| DA doctests | 17 passed |
| DA all-target Clippy with warnings denied | passed |
| Workspace format | passed |
| Locked/offline graph | 26 workspace members, 183 resolved nodes |
| Generated source inventory | passed |
| Node examples consuming the generated inventory | compiled successfully |
| Current source/PQ controls | 303 passed in a separate local run |
| Joint consensus source controls | 35 passed in a separate local run; thirteen obligations remain open |

The exact native process checked 1,886 workspace/configuration and changed
source inputs before and after its stages. A temporary host transport outage
interrupted observation, without restarting the original process. The same
durable identity later returned authoritative `succeeded / 0`; no additional
native launch or benchmark was used to obtain a favorable result. Targeted
tests are subsets of the corresponding full regression, not extra coverage.

The current corpus has 2,676 declared paths: 2,613 frozen paths plus 63 reviewed
additions, with 82 reviewed replacements. All four frozen proof inputs and
qualification values are unchanged. The nineteen-use hash semantics inventory
retains its original scope; new public API exports do not turn it into complete
callgraph coverage. Native test execution does not close independent-provider
availability, device/model use, service-wide durable budgets, consensus or PQ.

The separate [filelock candidate and provider records](dependencies/FILELOCK_PUBLICATION_STATUS_ZH.md)
retain six ordinary API controls and
source checks. Its first Kaggle compatibility request failed before any of
the nine intended model tests ran; the second request's submit status requires
reconciliation under its original identity. Neither provider state nor a
collector's completion is accepted as model compatibility evidence. These
remaining dependency tests and the withdrawn W1 proof-profile migration keep
their independent blockers.
