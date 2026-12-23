# Current system engineering audit — 2026-12-22

This record belongs to the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). It covers source provenance, functional integration, ordinary resource accounting, storage and performance evidence. It does not qualify a work primitive, assess cryptographic hardness or create an activation route.

## Fixed sources

| Surface | Source | Meaning |
| --- | --- | --- |
| Chain default main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | Last observed commit dated 2026-11-15 |
| Initial HIA candidate | `c665401745ec19099320f9181a305e8576b76edf` | Source of the reproduced V48 CI failure |
| V49 source baseline | `d077af73296b4e61f07aff93afbcd64073fa36ed` | Subsequent Worker qualification; reviewed storage sources and registry are unchanged from c665 |
| Published V49 continuation | `b47baee90831869c0d00a3d9cb31dd8638bf10b1` | Reviewed source/CI repairs on d077; later Chain changes are outside this source interval |
| Later fixed Chain observation | `745ff985e0e3fd6205407ddb09856693f99a9492` | Two later Worker audit-selection/display commits; read-only delta review |
| Hepta main | `326c3296e9e77ead4b75a3ec6f214370e65bc1df` | Integration source; 379 reviewed subtree blobs match actual local bytes |
| Subsequent Hepta observation | `781e41f8f1dcfaf425004649ea9c114b1a8fdeca` | One later commit adds four research records; reviewed runtime subtrees are unchanged |
| Later fixed Hepta observation | `a23a44a890f1155a6b02c235680a94cb7d0513b0` | Read-only delta; the three reviewed runtime subtree identities remain unchanged |
| Parallel storage branch | `22221d7b09148d8a1a145f853d28135c086acbc7` | Separate implementation and evidence, not integrated into d077 |

The [fixed Chain delta](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/d077af73296b4e61f07aff93afbcd64073fa36ed...745ff985e0e3fd6205407ddb09856693f99a9492)
changes Worker audit selection/display, native boundary bindings, clock source
bindings and their qualification records. Its two commits remain outside b47
and the separate Worker checkout follow-up; they need their own source review
and execution interval.

At fixed Hepta a23a, tree comparison preserves the reviewed hepta-neuron,
hepta-agentd and hepta-learning-artifacts subtrees (379 blobs). The production
change in hepta-plasticity adds an
[inverted-bound rejection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a23a44a890f1155a6b02c235680a94cb7d0513b0/codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs#L162)
and two tests. This is a source-delta observation; no latest-source test rerun
or completed learning-loop acceptance follows from the unchanged subtrees.

The GitHub inventory contained 233 branches. GitHub compare reports d077 ahead of main by 1,266 commits. The storage branch and d077 diverge at main: storage has 146 commits absent from d077, and d077 has 1,266 absent from storage. These are history counts, not completion percentages. Separate branch successes do not qualify their unexecuted combination.

The d077 tree contains 53,294 paths, including 35,236 under `evidence/`. Its workspace has 29 Cargo packages and retains all 26 original packages. There are eighteen M00–M17 technical specifications. The authoritative maturity registry has eighteen documented modules, eighteen native components and eighteen executable contracts, but zero accepted native product integrations, zero independent acceptances, and no ordinary product entry point among its 39 responsibilities. Native components exist; complete product acceptance remains open.

All nine whole-chain gates remain OPEN. `whole_chain_native`, `old_stack_can_be_removed`, `production_activation`, public-testnet readiness and release readiness remain false. Registration does not replace execution, network acceptance or a complete model product loop.

## Findings and concrete continuation

### V48 source admission blocks current native CI

At c665, GitHub run `51035314818`, job `157569506929`, fails in the source/refusal step. Its retained log has 28 V48 controls with one error: `hia/components.json` differs from the frozen V48 authority. The following 27 native profile jobs are skipped, not executed native failures or passes.

The initial V49 registry continuation preserves V48's authority and rejection. Across the 118 earlier pinned rows, only the registry changed: eight Cargo authority files, 41 retained authority files and the other 68 production sources keep their identities. The old registry's 742 entries remain equivalent as JSON values, with six explicit Worker entries added. This statement concerns those authority files; it does not say that the actual current workspace manifests are unchanged.

Complete validation then exposed a second independent blocker. The current Worker and task-state-boundary manifests add inactive candidate feature declarations outside the frozen V42 graph. The earlier graph correctly refuses the actual current manifests. Worker producer sources have also advanced beyond their retained donor. A current graph/input namespace and exact dependent Worker, Release and Witness source continuations are required; changing only the registry cannot close the complete route. Historical authorities retain their bytes and refusal behavior. Original feature axes, 31 contexts, 27 native jobs, commands, profiles, deadlines and refusal obligations remain required. Source admission remains distinct from actual native execution.

The engineering continuation supplies the V49 graph and inputs.v9 reader,
complete current profile routes, Worker V13, Release V7 and Witness V4. The
actual 31-document manifest/lock graph retains 29 workspace members and 162
registry packages. The two added Worker candidate declarations remain inactive
in default metadata; a false receipt cannot substitute for actual resolved
feature checks. Dynamic graph controls and the final join now select the actual
graph namespace rather than a retained V42 label.

Worker V13 uses an explicit reversible source migration and complete named
rosters of 407 default and 475 selected tests, preserving the historical
390/458 rosters and the existing native commands. The original donor source
getter executed with the exact f33d8da316de8fdf27b504371f1a5310997ff548 HIA
toolchain: 756 native-source inputs, 250 transform inputs and 838 distinct
retained inputs including the original manifest. This is a real source-getter
observation, not a native build or test execution. The old graph, Worker and
Release authorities retain their original acceptance boundaries.

The initial thirteen central/graph/Release/clock suites passed 363 source
controls; the two Worker suites passed 46 and 40 controls. Preparing actual
Cargo execution then exposed seven Worker document controls in the wrong test
class: the ordinary 77-test graph run omitted them, while metadata mode would
fail because that class lacked the required setup. Publication was held. The
seven unchanged test methods now belong to Documents; the corrected graph
suite actually passes all 84 controls and the scope suite passes 33. These are
targeted reruns, not a newly executed thirteen-suite batch. The twelve actual
metadata methods and all sixteen Cargo commands retain their original AST and
deadlines.

The subsequent complete run on b47 passes all 96 tests with zero failures or
errors, including all sixteen actual Cargo metadata commands: the default and
fifteen nonempty feature combinations. The original locked/offline arguments
and 60-second command deadlines remain intact; 3,016 materialized source files
match before and after. The [sole plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
records the exact run/result identities and remaining execution slots. This
source interval covers b47. The Worker checkout follow-up and fixed 745 remain
separate sources; native-consumer, public-qualification, complete-input-prepare
and research-execution flags remain false.

The separate ordinary Rust data-availability run on b47 completed with
1,003 library tests, 47 integration tests and 17 compile-fail doctests: 1,067
passed, with zero failures, ignored or filtered cases. Job
`1a29e535495-d253-b313` exited 0 in 257.902447 seconds, using the fixed
Rust 1.95.0 release package command, locked/offline dependencies and one
test thread. All 3,024 materialized source files and the toolchain remained
unchanged. The first attempt failed to compile because its sparse checkout
omitted eight include fixtures; that preparation failure is retained.

The complete stdout is 121,344 bytes with SHA-256
`725d2c9d361f2ffcaf4c2d7f1a50f8a443a8ad63f35acc22239b665eaba6aaf8`;
the 113,239-byte live test roster has SHA-256
`5f0eda4919c17913829deb4fde2c3faf327cc1436dba7a8a250ba2f39f10a634`.
The complete private archive `trnm-b47-da-functional-raw-evidence-v1.tar.xz`
is 2,056,872 bytes, SHA-256
`1dc0fd2d8c0fde6183be92bdf85ff7066992b024c349495d1b5063447299e8d0`.
These results cover the ordinary package at b47; they do not execute the
complete CI workflow, the Worker/Release HIA profiles, public-network
acceptance or consensus research.

Independent review rechecked all 25 adapter source relations, 464 unchanged
source files during that interval, the exact 31-document Worker pair and its
missing-file and inconsistent-lock refusals, and the unchanged workflow event
definitions. The separate Worker decision/clock native qualifier remains an
additional execution obligation. None of these source results qualifies native
execution or promotes a historical result to current product acceptance.

See the [current source contract](../../../../scripts/ci/README-hia-current-execution-v49.md)
and the [Worker migration](../../../../hia/platform/worker_ingress_current_graph_v13/README.md).

### Ordinary Hepta integration remains incomplete

Current Agentd has an optional real terminal-cell freeze/train/publish/load/predict owner. `CellUpdatePortV1` produces immutable candidates. `LearningIterationCoordinatorV1` records seven stages without independently executing training or granting publication authority. These are implemented components.

PN3 still requires three cycles from an actually installed predecessor through authorized training, strong controls and evaluation, original TaskFlow and chain observation, complete release retrieval, loader/resource/FinalUse, a new CURRENT generation and the next ordinary task. A legitimate NoUpdate qualifies its mechanical behavior, not a beneficial upgrade.

`NEXT_HEPTA_OWNER_BINDINGS_V1.md` separates current native observation v3 from a future schema-4 paired contract. A version-label edit or unconditional interpretation of optional accepted-task data cannot close that boundary. Current joins correctly retain HOLD/false for training, installation, settlement, FinalUse and activation. Local use, withdrawal and external effects must retain their independent history through a chain reorganization.

### Complete version storage exists; open-network service is not accepted

TCV1, the TMR1/TCD1/TCM1 closure, full CAS readback, BEP52 release sessions, parallel fetching, typed tensors, resident version selection and TCA3 reference-protected retention exist. The BEP5 lookup is a bounded IPv4 client, without a persistent routing/announce service. The declared closure cannot discover a dependency omitted from both the manifest and the expected view.

Providers may jointly hold one fixed version. Loading it additionally requires compatible encoder/router, tensor layout, dtype/quantization, tokenizer, runtime and dependencies, followed by the original use authorization. The generic 64 GiB Cell format, 16 GiB complete-release profile and at most 32 MiB aggregate local staging (eight peers × one raw chunk of at most 4 MiB) describe different limits; they do not demonstrate model residency of those sizes.

Original storage acceptance still requires at least three independently administered failure domains and at least 72 hours. Several owned machines or processes do not satisfy that independence condition. The original service deadline and separate pressure profile remain distinct.

### Throughput has several different denominators

M17 is an executor microbenchmark. Confirmed transactions, useful adopted updates, verified weight goodput, required-closure latency, next-task latency and cost per useful improvement need separate reporting.

The historical 2026-12-18 complete-release observer contains six cases and twelve phases on loopback, with synthetic affine F32 computation. `complete_readback_ns` includes acquisition, and `admission_and_compute_ns` includes admission. Adding all four values double-counts time. The new independent reader preserves source identity, the full roster, bytes, original shared deadlines, failures and wire counters, and derives exclusive intervals. It reads historical normalized observations; it creates no new native, WAN or TPS qualification. See [reader evidence](../../../../evidence/cell-exclusive-timing-readback-20261222-c48d/README.md).

The last 16 MiB case has cold wall time 48.001017336 seconds and warm wall time 68.218408418 seconds. Warm zero-network reuse still performs readback, admission and computation. Exclusive warm intervals are 17.837549633 seconds acquisition, 11.791678336 subsequent readback, 9.765955028 admission, 28.821821580 subsequent computation and 0.001403841 other observer work.

The separate storage branch records twelve groups with lower candidate median wall-goodput despite lower source CPU. This audit retrieved the exact 182,460-byte, 197-member archive and independently reconstructed all 36+36 observations. All twelve groups and 48 min/max endpoints match the retained readout. Median goodput declines 20.386854% to 74.573623%; source CPU declines 12.145085% to 22.120188%. Its 32 MiB parallel-two off arm is 47.251229 to 20.998268 MiB/s; its on arm is 47.173412 to 19.979102 MiB/s. Both peers share one physical host and executions are sequential. Raw proxy direction counters were not separately retained; only the recorded native assertion covers that third side. These observations do not establish portable acceleration or the cause of the slowdown. See the [independent archive readback](../../../../evidence/cell-matched-io-readback-20261222-c48d/README.md). Historical arithmetic and a fresh native experiment remain separate evidence kinds.

### M08 specification now matches its native planner

The specification is corrected to match SQLite `steps` in `store.rs`: the implementation walks parents and persists detach/attach steps inside the transaction. The old in-memory-list description is stale. One complete State copy still exists, so full-State and long-run recovery cost remain open. This correction changes no recovery or consensus code.

### Cryptographic implementation inventory

The candidate has canonical in-process FIPS 204 pure ML-DSA-65 verification, RustCrypto `ml-dsa` 0.1.1, optional OpenSSL 0.10.81 bindings and SHA-2 components. Its explicit PQ TLS profile configures TLS 1.3, `X25519MLKEM768`, `mldsa65` and `TLS_AES_256_GCM_SHA384`, refusing unsupported group names. Configuration and its single-configured-group inference do not replace actual provider/runtime interoperability evidence. Classical Ed25519 remains in actual legacy and Hepta authorization paths, including FinalUse, selection and registry owners. Standard algorithm selection alone does not establish full-system migration or deployment. Follow-up engineering needs exact active-authority inventory, standardized functional/interoperability checks and explicit migration namespaces while preserving one-use and revocation behavior. No mathematical attack or hardness assessment is performed here.

## Next executable milestones

The architectural priority is to join existing authorities and separate large
immutable data propagation from compact ordering records, model evaluation and
ordinary next-task use. A downloaded version, accepted task observation and
locally installed generation are different facts. Real NoUpdate is a valid
outcome; it must not be counted as an adopted beneficial update. Public operation
also requires independently administered parties, not merely distinct process
or actor identifiers. Incentive evaluation needs actual training, evaluation,
bandwidth, retention and repair costs tied to adopted task outcomes.

The current-source breakages also expose an engineering-maintenance cost:
registry, graph, input and profile sources evolve independently but their
manually duplicated bindings form one admission dependency graph. A subsequent
consolidation should generate the current manifests and route catalog from one
explicit reviewed source contract while keeping historical readers and receipts
immutable. This is a maintainability recommendation, not permission to weaken
exact source checks or to relabel historical native observations.

1. Admit the exact current source and execute the retained native obligations on that candidate; preserve V48 failure and every skipped result.
2. Review and integrate the independent noncryptographic storage/HIA changes by dependency closure, then qualify their actual combination on the existing integration candidate.
3. Freeze one real Chain/Hepta source pair and connect the existing owners. Execute the three PN3 cycles, retaining NoUpdate and negative quality outcomes.
4. Split client-fetch elapsed time into source preparation, socket/proxy waiting, polling, receiver SQLite/durability and scheduling. Compare fixed-total and fixed-per-peer budgets separately.
5. Keep immutable weights in the P2P data path and compact version/task/adoption records in the ordering path. Evaluation and next-task use retain separate acceptance. This is an architectural recommendation, not measured acceleration.
6. Complete ordinary version loading and independently administered long-lived retrieval/repair under original service contracts.

Public consensus, sustained useful model improvement, global data availability, all native targets and retirement retain their original open acceptance gates.

## Evening execution and explicit source domains

The independent continuation published `87707f07279df37ac628a6e26463d0a15650e7ba`
with 193 actual source controls, two genuine source checkouts, a complete
committed-tree Markdown stage and the separate 96-test/16-command metadata
run. Those observations belong to 87707, not to a later documentation or
source revision. The subsequent `f4a7f19c0fe3eab148d354886053b6a859b33e2b`
changes only `CELL_LEARNING_ITERATION_JOIN_V2.md`: it documents the actual
HEPLCP02/HEPLCP03 reader boundary and the independent trainer-NoUpdate/root
profile requirement. It does not add a model iteration or runtime pass.

On 87707, genuine inputs.v9 preparation and the specified compiler fixed
points passed. The complete Worker V13 execution then failed. All 407 library
and two five-test integration rosters in the reference phase passed, with
unfiltered tests, workspace formatting and strict Worker Clippy. Candidate
compilation exited 101 at the source-identity guard; its 475 library and two
five-test integration rosters never started. The complete 902-test obligation
is therefore not accepted. Job `1a2a051640b-d253-dc3d` exited 1 after
406.281783 seconds, before its unchanged 9,000-second deadline.

The observed candidate source list correctly contained current producer
identities. Four of the seven original Worker paths had changed relative to
the genuine frozen donor, but the derived build guard still required the
historical tuple in that current list. Donor source bytes themselves matched
the retained originals. The new V14 domain binds frozen donor originals and
current inverse originals in separately named exact maps, with no alternative
identity accepted for one current source path. Both the initial membership
check and the later overwritten-source overlap use their explicit roles.
The retained V9/V10/V13 files, migration source and original test obligations
remain unchanged; fresh complete execution is still required.

Before integrating V14, an actual read-only path control found that two
candidate-admission expressions appended an extra slash to an already
slash-terminated artifact prefix. The unchanged canonical-path reader
correctly refused both resulting names. The first 16 Python and six Rust
controls had not covered those actual call expressions. The initial proposal
and that refusal remain recorded; the reviewed correction removes the two
extra separators and adds a regression bound to the real expressions. Its
complete source and native gates still require the new combined commit.

The complete failed Worker evidence was archived separately: 3,446 members,
163,198,143 compressed bytes, SHA-256
`c1816b6077333e566e3c64c11104fdb6c645150baf132f817562fbe71cc8ca70`.
It contains command streams, rosters, results and native artifacts; rebuildable
source/cache copies are excluded. Transfer and destination file identity were
independently read back. Saving a failure is not a new successful execution.

The unchanged Release V7 driver also failed on 87707. Job
`1a2a0633a27-d253-de81` exited 1 in 1.943142 seconds during source admission,
with zero completed stages and no native or Cargo tests. Exactly two of its
23 legacy helpers differed between the current checkout and donor:
`test_worker_audit_active_scope.py` (5,519 versus 5,053 bytes) and
`test_worker_commitment_hash.py` (25,987 versus 25,491 bytes). The latter must
also remain equal to the genuine original reference bytes. Replacing a single
pin would not repair both execution domains.

The additive Release V8 policy retains all 23 genuine historical helpers,
separately binds those two current helpers, and executes the old generator,
builder and observer from the actual historical checkout. A fresh historical
Python process performs reference observation without current HIA imports;
the parent retains and rechecks its raw source and command interval. Current
crate execution has its own source owner. Two explicitly new current-only
stages check package formatting (60 seconds) and strict no-default-features
Clippy (360 seconds). Existing native/test rosters and original deadlines
remain intact. These definitions and synthetic controls do not establish a
completed Release execution.

The V50 routing boundary is additive. The old V49 catalog, adapters, loader,
V42 workflow generator/YAML and retained controls remain unchanged. In
particular, V13 controls still inspect their actual V13 job bodies. The new
route independently binds three profile definitions and five native jobs,
then uses the unchanged V49 input/graph checks as a parameterized source
sub-check. New source files are captured before and after admission. This
neither changes imported old module globals nor claims old native jobs ran.
The five jobs retain their separate preparers, native obligations, evidence,
archive steps and deadlines. One local invocation cannot satisfy all five.

See the [V50 route](../../../../scripts/ci/hia_current_profile_v50.py),
[Worker V14 source roles](../../../../hia/platform/worker_ingress_current_graph_v14/source_roles.py),
and [Release V8 contract](../../../../hia/platform/release_unsigned_current_graph_v8/README.md).
The independent source/native controls must pass on the actual committed
combination before any new qualification is reported.

## Later development and 2026 research readback

The later development observation fixes Chain
`5da4c687f9b75f55820425a6e9caae4fc772e91f` and Hepta
`f3f73e2a24371ddea2d72e50733649bb4c50d298`. Chain adds real Worker audit
consumers and their recorded qualification. Its current registry still has
zero accepted product integrations and zero independent acceptances among
eighteen modules, zero retirements among 26 packages and nine open whole-chain
gates. The newer HIA source count does not measure completed model evolution.
Those upstream execution reports were read, not rerun in this source interval.

The Hepta comparison exceeded the GitHub compare file limit, so complete root
and research trees were compared. The endpoint change comprises 477 added,
two modified and zero removed files, all in research. All non-research root
entries retain their type, mode and Git identity; the production codex-rs tree
remains `d4e233afa39108ad5d1eda775af9a4526e718ab6`. This is an endpoint source
comparison, not a claim that no intermediate commit ever changed runtime code.
The documented research edit/restore transactions still do not constitute
three installed-predecessor-to-next-task PN3 cycles.

Three 2026 published systems papers add useful training-layer reference
points. [Factored Gossip DiLoCo, ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)
splits synchronization into overlapping mixing and blocking worker-agreement
steps. [DES-LOC, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/46a64917ae77556266a5fb4cbc99a201-Abstract-Conference.html)
separates parameter and optimizer-momentum synchronization periods.
[MuLoCo, ICML 2026](https://proceedings.mlr.press/v306/therien26a.html)
studies the inner optimizer used to form DiLoCo updates. These primary
proceedings abstracts were read; their complete proofs and experiments were
not reproduced here. They motivate measuring communication overlap, optimizer
state, worker count, token budget and model quality together. Their reported
improvements are not Trillionnium or Hepta throughput measurements, and their
training synchronization does not supply chain authority, version publication
or next-use authorization.

## Complete-current journal and original native observations

The exact 1994 combined commit passed 97 new and 193 retained source controls,
the separate 96-test/16-command locked Cargo metadata run, and the complete
committed-tree Markdown phase. These observations did not reveal the stale
selected journal. The subsequent full Worker V14 run
`1a2a0b36833-d253-e6d3` failed at the actual candidate test-name guard.
The current 1994 Rust reference passed all 407 Worker unit tests and both
five-test integration suites, formatting and strict Clippy. Candidate build,
link inspection and test listing succeeded, but the genuine generated commit
`504caacbe86340007a89bbb53a4cab0408a05d5d` listed 472 of the required 475
Worker tests. Candidate unit/integration execution and its final format/Clippy
stages had not begun. The required roster was correct and is preserved.

The three omitted names are the existing
`worker_journal::task_identity_directory_sync_tests` regressions for a later
identity completing during a prior directory sync, propagation of the prior
sync error, and a rename error preserving the target and releasing the guard.
The compiled native-ingress route selected the 11,429-byte historical journal,
although the 17,316-byte current journal was present in the checkout. Thus both
the current task-ID implementation and its three tests were missing from the
selected module. Counting declared tests or checking a payload identity alone
was insufficient to preserve the complete current implementation.

This successor corrects the unpublished V14 source migration and adds
`bind_current_journal` to both production migration and inverse paths. The
whole selected file must equal the actual current journal with exactly the
retained Serialize-import, encode and replace cfg transformations. Reversing
these three edits recovers the complete current bytes. The resulting selected
journal is 17,487 bytes, SHA-256
`7072310dd0e8dfabf3326b5c270787b5605d038bb9b44b9403b57ad2e67c48d3`.
All task-ID functions and original directory-sync tests are byte-identical to
current source. The seven original-role identities, other 22 selected files,
full 902-test obligation and original deadlines remain unchanged. Three
current V50 component identities are updated with the actual changed files.

All prior 66 V14 test-method ASTs remain unchanged. Five new source controls
check the complete-current relation, actual module route and original test
names, missing helpers/tests, both branches reverting to the old write,
lock retention during directory sync, stale source and a rebound payload
identity. The isolated proposal actually passed all 14 migration controls,
the genuine donor subprocess transform, complete seven-current-original
inverse and Rust 1.95 rustfmt. Independent review recomputed the complete
selected file from the real current file and checked the exact three-file
diff. This is source-generation evidence; complete native execution on the
successor is required. Its full source gate expects 102 new controls
(11 + 71 + 20) and the unchanged 193 retained controls. The 1994 receipts retain
their original 97/193 counts.

The 1994 Worker failure has a complete 482,763,291-byte original archive,
SHA-256 `1a96ca2dc2f29afcf3e34d069c77231cc3bbfb5c74a5277a209a34e54e81da0f`,
with successful after checks and an independently verified second copy.
The failed run is not converted to a pass by the source correction.

Separately, the 1994 V50 Release V4 job `1a2a0befbb4-d253-e88b` completed
successfully. Its original fresh-input phase took 1221.063707 seconds and the
complete V8 native phase took 260.351517 seconds; source-after and archive
stages passed within the original 240-minute job limit. Its original workflow
receipt is 12,505 bytes, SHA-256
`72bf42031260042b9474dec2f36c9072b25e95e157167ee325fab02836f19925`.
The full archive is 272,102,606 bytes, SHA-256
`79032df822904f7b1841c34f53be688bc64573aa950d42a37c8fc4aee9f4f362`.
This is one actual local Release obligation on 1994. Its
`full_cold_qualification` and activation remain false. It does not qualify the
other Release routes, the successor commit, public operation or useful model
evolution. The separate original preparation timeouts remain failures.

## Engineering limits of the newer training results

Follow-up reading covers the official Factored Gossip DiLoCo PDF, the official
MuLoCo PDF, and the available proceedings/OpenReview DES-LOC text, including
relevant engineering appendices. No training experiment or full convergence
proof was reproduced. The earlier abstract-only observation remains its own
historical reading scope.

Factored Gossip DiLoCo overlaps one parameter-mixing operation with local work
and blocks on the delta agreement operation; the overlapped work must finish
before the outer update. Its low-bandwidth utilization and failure-rate
comparisons include a simulator. They do not establish measured public-WAN
throughput or Hepta Cell compatibility. DES-LOC separates parameter and
optimizer-state periods; its 170-fold figure is a communication-volume ratio.
The restricted-bandwidth DDP timing is projected, and its analytical timing
model omits overlap. MuLoCo combines Muon and AdamW inner parameter groups
with a DiLoCo outer update. Its 3.1B experiment reports comparable step time
while improving quality; fitted sequential-FLOP savings are not universal
cluster wall-time speedups. See the three primary proceedings links above.

For Hepta, these findings motivate one typed training checkpoint contract
covering optimizer state, step/schedule, data/RNG state, fixed predecessor and
parameter layout, separate from the immutable inference release. Compare
identical total compute and time to frozen quality, actual bytes, recovery and
ordinary next-task use. Synchronization, chain ordering, release publication
and actual adoption retain distinct owners and acceptance conditions.


## Final-comparison and selected-build failures retained

The exact 601f source subsequently passed its 102 current/193 retained source controls, 96 metadata tests, 16 actual metadata commands and complete Markdown phase. Its V42 Worker then actually passed all 902 original-roster test executions, including the three current task-ID directory-sync regressions. Candidate strict Clippy still exited 101: the complete-current selected journal retained an unused atomic_write helper in its non-test build. Final comparison also failed because RETAINED_LOG_TESTS was not exported into the V14 global namespace. A test-only pass is not a complete native qualification; the original failed archive is 493874651 bytes, SHA-256 f55960a61be179759233defd6b15330526ed7d4dde1003a89155e7f638664e6a.

The minimal successor resolves the constant through the actual retained V9/V8 namespace and gives atomic_write the exact cfg of its only caller replace, including test builds. The current journal and all function bodies are preserved, with four exact reversible cfg edits. The original required roster remains 407+5+5 and 475+5+5; strict -D warnings remains. Four additional source controls execute the final comparator and verify that a failed phase cannot be hidden by passing suites, while missing/duplicated/replaced roster entries and missing retained Log tests are refused. The isolated 21-control proposal and a replay of the actual failed phase JSON passed as source checks: the replay correctly remains unaccepted. This does not establish new native qualification. New exact-source gates expect 106+193 controls, with the separate 96/16 metadata and original native obligations still required.

The other 601f Worker route failed its original 900-second Rust installation deadline at 900.1106702100951 seconds, before compiler/native. The three 601f Release routes remained source-ready but unstarted. Their original states are preserved; no deadline is refreshed to conceal a failure.

## New ABBA attempt stopped on the original baseline failure

A predeclared single-block baseline/candidate/candidate/baseline study retained the original two source commits, all 36 observations per invocation, 5-second request limits, 500-second per-payload operation deadline and 10-second source CPU budget. Independent builds passed, but the first baseline invocation produced 32 passing and four failed observations; it exited 1 after 156.935533220 seconds. Its original source-after verification also timed out at 150 seconds. The remaining three invocations were not started. This study has no complete ABBA comparison and supplies no new candidate throughput benefit.

All four failures were 32 MiB repeat-2 observations. One had no client error but retained a source deadline and proxy error, so it still failed the complete observation conditions. Three returned pinned chunks unavailable, meaning the fetch ended with an incomplete missing set, not a diagnosis of physical object loss. The exact session implementation uses the same original-deadline error text for the overall limit and shorter request limit; the text alone cannot identify which check fired. This approximately 157-second process does not support an exhausted 500-second operation-budget claim. Leaf cgroup I/O full-pressure time rose by 28.084876 seconds, while its throttle counters did not rise; ancestor limits and per-frame blocking paths were not observed. These data do not identify one exclusive cause.

The 166-member original failure archive is 4280486 bytes, SHA-256 224ffcb294b2669672f58f7cbba5e6545c23ea7b4e154f2d8e5ea908d641e11e, independently copied and verified. It contains actual plans, setup/build evidence, failed native and after-source logs, cgroup samples, binaries and explicitly selected source files; it is not the full Git history. Archiving does not close the failed source interval. The next performance work must separate synchronous CAS/WAL blocking from socket service and retain bounded memory, original deadlines, cancellation ownership and complete durable-chunk admission. No such pipeline improvement is claimed implemented or faster here.
