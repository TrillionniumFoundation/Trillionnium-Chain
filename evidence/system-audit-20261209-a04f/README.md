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
