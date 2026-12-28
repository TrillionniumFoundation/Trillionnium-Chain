# System integration source audit — 2026-12-27

This dated source audit is a navigation and evidence record. The
[development plan](../../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
remains the sole plan; the [generated implementation view](../../architecture/CURRENT_IMPLEMENTATION.md)
remains derived from the module registry. Historical executions retain their
original sources and scope.

## Source selection

| Surface | Exact observed source | Meaning |
|---|---|---|
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | Default branch; production and public-testnet acceptance remain false. |
| Existing Chain candidate, PR #1118 | `66585be5b018df47fcc005ea9cb9ef544dd3e88d` | Base examined by this audit; candidate code is not automatically main or independently qualified. |
| Hepta main | `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` | Paired source used to check the actual compiled Agentd entrypoint. |

The workspace contains 26 packages and 39 registered procedures. All 18 module
records declare native components and executable contracts. All 18 still declare
`native_product_integrated=false` and `independent_accepted=false`. These fields
describe acceptance boundaries, not an arithmetic estimate of product completion.

## Findings that determine product readiness

| Finding | Source observation | Required distinction |
|---|---|---|
| Ordinary Hepta entrypoint | The compiled `automation_effect_host.rs` constructs `HttpProviderEffectAdapter` and uses `HttpAuthorizedEffectDriver`. | A historical PoN adapter is not current ordinary product integration. |
| Crash recovery material | Current Hepta attempt records retain provider identity and payload digest; the HTTP identity migration deliberately excludes request bodies. | A bounded, explicitly selected PoN recovery representation needs a new migration and an atomic write in the existing owner. General HTTP bodies must not be silently persisted. |
| Observer compatibility | Current Chain exact-packet observations use v3; historical Hepta adapters accepted v2. | Restoring an old adapter without updating the compiled caller and its typed reader does not close the path. |
| Confirmation authority | Native confirmations return `finalized=false` and `execution_authority=false`. | Inclusion and local depth do not authorize a model installation or an external effect. |
| Confirmation cost | Each batch validates actual active State and the complete ancestor path. | Work includes O(state) and O(history); an ancestor jump index alone cannot replace these checks. |
| Reorganization cost | A staging copy preserves the old visible state; each detach/attach step also reads complete staging and active State. | Removing the initial copy alone does not remove the O(reorg steps × state size) row-reading component or establish equivalent recovery. |
| Weight distribution | Cell transports, BEP52 mappings, release closure, retention and recovery are present. | Content identity, discovery, durable availability, model quality and authority to use are separate properties. |
| Cross-host evidence | Historical transfer failure is retained. A new fixed-source LAN cohort transferred all 65,762 bytes / 8 chunks / 4 members from an empty receiver cache, then passed independent local readback after the source service exited. | This finite positive result does not establish DHT discovery, WAN capacity, independent operators, model semantics or FinalUse. |
| PQ adoption | Candidate Cargo pins `ml-dsa=0.1.3`; main pins `0.1.1`. Selected native/provider and TLS profiles exist; legacy and Hepta Ed25519 paths remain. | Selected standard-library adoption is not whole-system PQ acceptance or module validation. |
| Hosted checks | Check `160980047685` reports 39 new critical-severity alerts. Complete Rust analysis `2493150424` on candidate `66585be5b018df47fcc005ea9cb9ef544dd3e88d`, ref `refs/pull/1118/head`, contains 890 results: 17 ordinary-source, 858 test-only, 3 example, 11 historical-reference and 1 independent research target. The five protected-main checks are not all successful on this exact source. | The 17 ordinary-source locations are 14 parsers and 3 output-buffer initializers. This does not establish 39 verified exploits or dismiss any alert. Owner/resource review remains open; static triage and selected local suites do not replace exact required gates. |

The [Hepta handoff](../../protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md)
and [M09 specification](../../modules/M09_DATA_AVAILABILITY_TECHNICAL_SPEC_V1.md)
provide the corresponding ownership and transport details.
The [algorithm adoption inventory](algorithm-adoption.md) records the actual
hash, signature, local state-integrity and transport suite bindings across both
pinned sources, including optional entrypoints and remaining qualification gaps.

## Evidence interpretation

The [complete Rust analysis summary](codeql-2493150424-summary.md) binds the
890-result inventory to analysis `2493150424`, ref `refs/pull/1118/head` and
source `66585be5b018df47fcc005ea9cb9ef544dd3e88d` (CodeQL `2.27.7`,
build-mode `none`). Its 49 deserialization, 6 logging and 835 hard-coded-value
results map to 107 primary-location files and 873 distinct rule/file/line
intervals; these are scanner records, not independent vulnerability counts.
Cargo targets, `cfg(test)` and module routes determine the recorded scope.
Static reachability does not certify a native build, every feature combination,
or production exposure.

The 14 ordinary-source parsers have existing framing and context checks, while
parse-time allocation/depth/CPU/deadline evidence and downstream `Value`/`Page`
owner boundaries remain under review. The other 3 ordinary-source reports
locate output buffers populated before return, so their initial values require
rule-model review rather than an unsupported production-secret conclusion.
No alert was dismissed or changed, and no new runtime exploit was verified by
this source review. Existing false acceptance fields remain unchanged.

Selected functional checks cover SQLite initialization and effect ordering,
loaded-artifact identity, complete dependency closure, and strict observation
accounting. Reader fixtures are synthetic data contracts; passing them does not
measure node throughput or resource cost. Native observations must retain their
source, complete command, nonzero test count, failed attempts and raw output.

Recovery of this audit's local workspace required a fresh sparse checkout. An
initial rerun omitted tracked `evidence/pon-v1/artifacts/model.json` and failed
five setup calls. This was an execution-input failure, not a protocol failure.
Retain that run with the subsequent execution using the exact tracked fixture.

The native Cell observer requires an existing `DATA_ROOT`. The audit prepared
the missing task-owned directory while source checkout was still in progress,
recording input preparation separately. Process launch and preparation do not
establish native success.

## Selected native validation and incremental fixes

The [functional observation record](native-functional-observations.json) binds
the selected commands to base `66585be5` and the exact two edited Rust source
digests. Rust 1.95.0 release builds used the retained lockfile and offline
dependencies. The selected tests comprise seven Cell fixture controls, two
ingress frame/deadline controls, six confirmation-batching controls, and four
development Submit ACK controls, plus one fixed-vector conformance test: 20
distinct Rust tests. The latter checks 210 pinned Wycheproof ML-DSA-65 vectors
(79 valid and 131 invalid) and the application context policy. It is one test
function, not 210 additional tests, and is not NIST ACVP or module validation.
Repeated execution on
another host does not create additional distinct tests. The 71 selected Python
checks comprise the 70 functional controls described above plus the existing
negative control that rejects changed source bytes even when Git status reports
a clean tree. This is not
a whole-workspace or protected-main check result.

The fixed-vector run used the retained corpus with SHA-256
`1ca235f61928421a173a171780beb00264ae9155dc33c52a11e1766cc7979034`
and `--no-default-features`. The local OpenSSL CLI reported 3.5.5; that readback
does not qualify the Rust program's linked provider, native interoperability,
TLS negotiation or the complete Chain/Hepta authorization path.

The confirmation caller now packs complete block groups, in their original
order, into at most 256 queries per batch. It retains the existing Node checks,
actual counters, identity/authority checks, and whole-round failure behavior.
For a workload of two groups of four queries, one call replaces two; this is a
call-count result, not a measured TPS improvement.

The legacy/protected development push CLI validates the existing four-field
Submit ACK before reporting success. The returned block must match the local
packet identity; `active` remains a valid digest and may differ from that block;
`generation` is u64 and `physical_execution` is false. A valid ACK does not
become confirmation or execution authority. Public, authenticated durable and
recovery paths keep their existing early branches. The first strict-Clippy run
reported `nonminimal_bool`; that failed observation is retained. Its equivalent
expression correction passed the original four tests, formatting and strict
Clippy. The batching and Cell fixture examples also passed strict Clippy.

The current loopback Cell observer produced 350 JSONL records: 16 successful
fetches, one expected refusal and zero unexpected errors. Eight cold fetches
verified 2 MiB of new data; eight warm fetches verified another 2 MiB by local
rematerialization. The observer's complete inner wall duration was 4.949965880 s,
with uncontrolled OS/device caches. Failed-client transport counters remain
unknown. These observations do not establish WAN throughput, model quality,
ordinary Hepta adoption, independent operators or production acceptance.

The [two-host observation](crosshost-source-offline-observation.json) records
one complete native TCP/BEP52 transfer and independent offline readback. All
four received members began with zero cached references; 16,384 synthetic F32
elements and all materialized/sealed file hashes matched. The source service
process exited before the separate receiver readback, which used no network
capability. The source host was not shut down or disconnected. Native stream
counts were 67,177 bytes in one direction and 692 in the other; these exclude
the independent control-file handoff and TCP/IP/link-layer overhead. DHT
attempts were zero. The first prepare cohort failed on its original deadline
and is retained; a single fresh retry succeeded with the same native budgets.
Preparation's 30-second deadline begins after opening source SQLite; serve,
fetch and the separate local readback retain their respective 360-second
deadlines. The record makes no throughput, real-model or production claim.

## Engineering direction

Preserve deterministic codecs, canonical artifact identities, single-owner
lifecycle journals, explicit no-authority observations, bounded transport
readers and recovery checks. Separate three responsibilities:

1. Ordering and recording current claims and decisions.
2. Executing and independently evaluating model work through Hepta's existing
   artifact, selection and TaskFlow owners.
3. Locating, transferring, retaining and materializing the complete compatible
   model and runtime dependency closure.

Ordinary-entry acceptance must start through Agentd's existing automation
control method, reach the candidate Chain process, retain the same operation
identity through a lost acknowledgement and restart, and reconcile without an
unqualified second effect. Local revocation and resource/FinalUse decisions
remain in their existing owners and must not rewind with chain reorganization.
Three signed versions do not establish three improving learned generations.

The first bounded performance change combines existing confirmation queries
without skipping active-state, ancestor, timestamp, genesis-anchor or generation
checks. Report actual calls and complete observation-round costs; fewer calls
alone are not a TPS result.

This record changes no consensus selection, activation, protected-main policy,
deployed service, or existing failure evidence.
