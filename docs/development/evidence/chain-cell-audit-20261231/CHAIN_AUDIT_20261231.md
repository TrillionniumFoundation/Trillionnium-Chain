# Chain contribution to decentralized Cell learning: source and execution audit

## Snapshot and limits

This review follows the complete proposed learning-to-useful-work path; it does not claim that every repository line was independently executed. Main was read at `660e56ddb933c9a30740599d86ea932d07dc6f5e`. The implementation and CI inspection initially fixed draft PR #1120 at `f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`, tree `6b477441670820c5623ecda432df8595e67f5286`.

While preparing publication, the same branch advanced through source checkpoint `e415a434daf35d42f0e1a63e5c94e6c169b36250` to metadata child `720d318ed183b0fd8cc5da7d19731a9f8021a954`, tree `4c7ba23413d7ea9c34ee8df42dfaf093e2744e4f`. That compatible-Q24 V30 work is preserved. The present changes use an explicit V31 successor; they do not overwrite or relabel V30. The existing branch is still distinct from main and from public deployment acceptance.

The checks here are source correspondence, deterministic statistical calculations, and existing reader tests. No new cryptographic attack, hardness experiment, model pretraining, user cohort, public-network acceptance, adoption, settlement or production activation is claimed.

## What is implemented

`config/consensus-mainline.json` on the inspected main explicitly keeps runtime implementation, work-profile qualification, production candidate, activation, public-testnet readiness and release readiness false. All eighteen M00–M17 rows of `config/pon/module-maturity-v1.json` have native components and executable contracts, while `native_product_integrated` and `independent_accepted` remain false. Those are repository declarations, not eighteen new executions in this review.

Storage and transfer are substantially more concrete than a roadmap. `CELL_BEP52_PEER_V1.md`, `CELL_RETENTION_V1.md` and `CELL_MODEL_STORAGE_V1.md` describe bounded TCP transfer with independently pinned content, aggregate retry budgets, physical retention effects and repair accounting, rooted garbage collection, dense tensor parsing, dependency closures and borrowed resident views. They also preserve the missing boundaries: no automatic independent global swarm, no proof of future availability, no general heterogeneous Expert ABI, no completed GPU/model executor, and no substitution of a retention ACK for current permission or FinalUse.

`CELL_LOCAL_DECISION_COMPLETED_USE_V1.md` separates work validity, learning outcome, local selection and payment. HEPLCP04 completed-use joins original inputs and pending-clear evidence; it does not authenticate arbitrary user behavior, prove physical installation or create independent benefit evidence. A commissioned service can be paid despite `NoGain`; payment must therefore not be displayed as model improvement.

There are real small experiments. `SMOLLM_CELL_REPLICA_RESEARCH_V1.md` records three CPU LoRA generations and a publisher-off replica readback, but the observed second and third generations both scored 16/32 with no changed actions. Parameter changes and successful transfer did not establish learning benefit. The public multilingual menu-graph branch `9b22925288319322929c75947a626235accadc17` reports learned eight-edge selection at 1028/2320, fixed eight-edge at 1020, ring at 993 and full twelve-edge at 1043. Its learned graph rescues 263 local errors while breaking 140 formerly correct actions. This is a useful tradeoff observation, not monotonic gain, a fresh blind cohort, measured WAN traffic or a new foundation model.

## Useful-work measurement

The retained `formal/pon-nakamoto-v1/evaluation.py::assess` reports an exploratory directional sign statistic, a positive sample macro mean and comparison correction. Its directional statistic must not be read as a population-mean guarantee. A bounded independent-cluster distribution with gain +0.001 with probability 0.9 and gain −1 with probability 0.1 has true mean −0.0991. Twenty positive clusters pass the retained gate, with exact probability `0.9^20 = 0.12157665459056928801`. The executed probe calls the original assessor; it is not a simulated replacement of its decision. This is a limitation of the interpretation, not an observed reward bypass.

The existing `scripts/dev_clustered_usefulness.py` V3 is a different mechanism and already addresses conditional-mean evidence. It uses prospective cluster intents, exact mixture capital, bounded cost intervals, candidate alpha allocation and a complete source/category intersection. Its actual SQLite implementation rejects the small-gain counterexample and the cost-erased gain, while crossing on the strong positive control. This audit found no mathematical defect in that core. Its ledger still cannot verify that declared groups are independent, that member IDs correspond to distinct real episodes, that costs are complete, or that an operator cannot restore a historical ledger on another host.

The new `scripts/dev_fixed_mean_benefit_v1.py` supplies a complementary fixed-window numeric lower bound. Its frozen plan binds parent/candidate identities, ordered comparison and cluster rosters, cost rule, utility cap, window size and a separate risk-allocation identity. It allocates alpha across candidate, look and comparison indices, uses exact rational log upper bounds and an upward-rounded square root, and reports a strict lower-bound gate. It preserves sign-tail statistics under their own interpretation. It does not consume a global risk budget or modify a signed historical policy.

For the declared independent/conditional bounded sampling model, the lower bound is valid for equal-weight complete-cluster mean net gain. It says nothing about an unrepresented future distribution. All interval enclosures must be valid; probabilistic input intervals need an additional coverage-error allocation. A cost cap must bound actual complete cost, rather than clip observed overspend. A unique cluster hash binds a declaration and does not prove underlying independence. These external conditions and all authority-false outputs are intentional.

## Independent source provenance

The separate provenance branch `b22cb9aaa56c6751dec5dd8dc10fb8cafd47a4d1` retains implementation `420a1b832f3697dad81bcb52b868064d17bf5d7d`: a complete frozen partition-set readback with declared roles, exact identities, bounded regular files, before/after metadata and cross-role source-group disjointness. Its saved evidence reports eighteen before/after controls and 168 tests. This addresses omitted-role readback and declared overlap. It does not establish the real origin, consent or semantic independence of arbitrary user traces. Branch evidence must be integrated and rerun on its actual candidate before it counts as mainline closure.

## Three CI failure classes, distinguished by original evidence

The frozen PR-head run set had sixteen successful runs, eleven failed runs and one queued run at inspection. A green component job is not a green integration candidate.

1. **Hepta closure**, run `52996836910`: scope and campaign-reader lanes passed. The proof-profile head job `164092942861` executed 42 tests and failed with 3 failures/26 errors. Its old reader skipped the frozen 12/26 intermediate mapping when validating the 12/31 continuation. The existing main reader already validates both edges. The repair now reads and verifies the exact intermediate pin, validates both edges, and retains it in the before/after observation set. Two negative tests reject a missing or changed intermediate. The workflow's explicit current descriptor pin is updated to the exact result of the unchanged descriptor algorithm and the already frozen latest mapping. The old descriptor remains a rejection case. All historical input pins, withdrawal semantics and qualification-false fields remain intact.

   The original failure was reproduced locally on the fixed input bytes. The repaired complete profile-binding suite passed 44 tests, upstream-withdrawal suite passed 16, and the exact-descriptor CLI returned the historical-profile-withdrawn HOLD state. The descriptor record independently reproduces the old and new digests and shows only `current_source_mapping_sha256` changed. This closes the observed reader/caller mismatch in the tested fixture; prospective-merge and live-CI publication remain separate checks.

2. **Owned process cleanup**, run `52996836623`: Linux x86 and arm cleanup passed in both lanes, as did both aggregate-owner jobs. The two macOS jobs were cancelled and exposed no steps or log. Their cause is not observable from the returned API data. No source failure or macOS success is inferred, and no test was disabled.

3. **Original confirmation process cost**, run `52996837075`: both enabled and disabled runs built and formatted successfully, all original five named Rust tests passed, host errors were empty, and cleanup completed. The saved campaign nevertheless correctly failed `CONFIRMATION_TARGET`. Baseline confirmed one signed business transaction in 1.8903 s / 2.7023 s. Under sixteen-worker pressure both runs confirmed zero inside the original four-second window; unconfirmed latency lower bounds were 3.9134 s / 3.9929 s and reached the original end. Both reported seven submit ACKs; successful history responses numbered three/five. The final independent replay failed with `PUBLIC_REQUEST_DEADLINE`. Thus submit success and a passing libtest do not close the independent business-confirmation target. The artifact ZIP SHA256 values were checked against the returned GitHub digests before reading them. The two runs were on different VMs and are not a causal instrumentation-overhead comparison.

No deadline or acceptance threshold is relaxed. Replay wall time minus caller CPU is not, by itself, a measurement of scheduler wait, I/O, avoidable cost or an optimization target. A further performance change needs the original fixed window, fixed resource owner and independently checked end state, with failed observations preserved.

## Remaining end-to-end blockers

| Boundary | Present evidence | Still required |
| --- | --- | --- |
| Trajectory origin | Declared partition/source binding and complete readback | Ordinary agent/MCP capture with explicit rights, stable outcome linkage, revocation and independent episode grouping |
| Useful learning | Conditional V3 evidence and the new frozen mean calculator | Authentic complete costs, fresh sampled clusters and a non-reusable global risk owner across retries/hosts |
| Safe adoption | Separate local decision, completed-use and lifecycle mechanisms | Ordinary-path load/use/rollback under current permission and retained compatibility; independent future and retention gates |
| Weight custody | Pinned bounded transfer, physical retention effects and tensor parsing | Multiple independent fault domains, future availability, funded renewal, discovery under failure and exact expert ABI compatibility |
| Neural Circuit | Small retrospective graph comparison with both rescues and regressions | Prospective downstream marginal value after routing/communication cost, robust source exit and bounded attribution without double reward |
| Foundation-model claim | Small routers, isolated edits/LoRA, public task fixtures | Evidence of transferable capability across held-out tasks and growing independent contributors; no theorem currently implies emergence from cell count |
| Service target | Native tests and descriptive original-window observations | Repeatable independent business confirmation in the unchanged pressure window; failure is retained |
| Publication | Exact source/review successor protocol | New committed-source execution, staged and push gates, CI head/merge results and explicit integration; none implies activation |

The model-evaluation document still contains a supervised softmax-gradient router baseline. Neither the storage protocol nor a neuron-like operator establishes that backpropagation can be replaced for arbitrary representation learning. Current editing and circuit evidence should be evaluated as task-local methods with retention, cost and compatibility limits. HIA may express typed, bounded execution and evidence contracts; the language itself does not supply independent utility, statistical power, trustworthy costs or emergent neural organization.

## Reproduction and publication discipline

Run the added unit suite from the repository's scripts directory or execute the file directly, then invoke `scripts/probe_mean_benefit_v1.py --root <repository> --output <fresh-external-json>`. The probe defaults to its actual repository root and retains the older `--repo-root` spelling as an alias. The output path must be new, so previous failures cannot be silently overwritten.

The existing preflight and successor constraints remain mandatory. A source checkpoint is a direct child of the frozen prior metadata commit with an exact delta path set. A separate metadata child changes exactly the new manifest and review ledger, with complete actual source-diff hashes and bounded evidence receipts. Source-only HEAD cannot be pushed. The executed guard must match the staged/committed guard; historical source and qualification flags remain fixed. This process binds reviewable source, not production readiness.
