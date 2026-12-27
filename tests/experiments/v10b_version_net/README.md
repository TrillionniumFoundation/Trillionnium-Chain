# What a confirmed V5 model change can promise before use

No whole-model change here guarantees a positive gain on the 29 transfer files under the primary minimum-ID rule, even if both aggregate class totals are available. The confirmed first → second change adds one hit on its original 25 tasks. The versions disagree on only one of the 29 primary inputs. With two-class support the change on these files is between losing one hit and breaking even. The consumer's incremental cost, number of independent new tasks and value per hit are separate questions.

The [design](DESIGN.md) fixes the versions, populations, two output policies and four uncertainty sets. The later [sensitivity study](certificate.py) measures what those same decisions cost in predictions and how much incorrect support information would overturn their bounds. Nothing here submits a transaction, proposes a new protocol, changes E3, modifies a model or claims a new release.

## Which historical tasks change

[The first native history](../model_chain_replay/README.md) supplies exact first and second ILM3 artifacts. [The other history](../model_window_retention/README.md) supplies three distinct changes against old72 on another development network. Its two producer orders per change are repeats. The [replay](replay_net.py) reconstructs each original weight matrix from its fixed visit count, compares the artifact identity and checks parent, release and confirmation observations. The primary model vectors come directly from the pinned V5 bytes. Python oracle predictions agree with an independent integer matrix calculation including the expert mask and tie rule.

H uses the 25 historical minimum-ID rows, checked against the evaluation archive by file, ID, content identity, class and features. A and B are two controlled six-row windows. Each cell lists the parent's and child's correct counts, followed by corrections and losses on the very same rows.

| Change | H | A | B | Prior hits lost on H and A |
|---|---|---|---|---:|
| first → second | 24 → 25 (+1, −0) | 2 → 2 (+0, −0) | 2 → 2 (+0, −0) | 0 |
| old72 → new72 | 6 → 6 (+5, −5) | 6 → 0 (+0, −6) | 0 → 6 (+6, −0) | 11 |
| old72 → both72 | 6 → 7 (+5, −4) | 6 → 6 (+0, −0) | 0 → 6 (+6, −0) | 4 |
| old72 → all185 | 6 → 25 (+19, −0) | 6 → 6 (+0, −0) | 0 → 6 (+6, −0) | 0 |

For the first history only H drives release. Its A and B results are external readbacks. For the other history, old72 fits A, new72 fits B and both72 fits A+B for equal visits. All185 revisits all three panels with a higher budget after exposure. Each child receives native score 666,666 on B. The score cannot tell them apart on retention. Old tasks overlap fitting, and all are public. A product requiring preservation of every prior hit could exclude new72 and both72 immediately. A product pricing repeated tasks equally would instead assign new72 an old-task increment of zero on H and six fewer hits per A pass, alongside six more per B pass. Actual usage and importance weights are unavailable.

Both histories record release confirmation at heights 62 and 190 with depth six and observed and required work 12. In the first history, heights 63–190 cost 6,339,987 encoded packet bytes. They contain 128 fixed portions of 49,508 bytes, 12 length bytes and 2,951 signed bytes. The second candidate payload has 1,284 bytes and the model has 7,758. The local checkpoint differences in four runs span 27.750–39.460 seconds. In the other history each full two-release path uses 9,412,968 packet bytes through 190. Intervening blocks can host other traffic. The counts include the baseline history, and the timers include two stores and checks on the same host. Neither measures an incremental price for one model or the time to external adoption.

## Finite transfer bounds without individual target labels

The transfer [reader](../v10b_transfer_guard/replay_guard.py) excludes paths from the older archive plus duplicate historical IDs, content and input vectors. Only file, ID and the 257 features enter prediction. We keep the original 29 files and 390 rows. The one-ID view chooses the minimum task ID per file. The secondary view averages accuracy within each file, then over files. Each file has one class. These public files have been studied repeatedly. They provide no independent prospective sample, no new native window and no unexposed end-user evaluation.

For every action, file f and possible class c let p(f,c) be the fraction of predictions equal to c. Given this class, the gain d(f,c) over the parent is the difference of those fractions. Summing d over the three classes gives zero. Thus the minimum gain per file cannot be positive if all three classes remain possible, even for any label-free randomized choice evaluated in expectation. No choice of the unchanged parent or a switch can force strictly positive improvement in that unrestricted setting.

The [bounds](bounds_net.py) evaluate four nested conditions. The last three use information already published in [the previous aggregate counts](../v10b_cumulative_single/outcomes.json). A future service must justify such restrictions independently before using them.

| Condition | Compatible assignments |
|---|---:|
| Any of M00, M04, M10 | 68,630,377,364,883 |
| Only M00 or M10 | 536,870,912 |
| Also exactly nine M10 files | 10,015,005 |
| Also exactly 123 snippets on those nine files | 150,633 |

Without count constraints, sum per-file extremes. With the file count alone, start at M00 and take the nine smallest or largest M10 shifts. With both totals, a dynamic program keeps the number of prefixes and the minimum and maximum additive scores for each pair of M10 file and snippet totals. Two prefixes with identical totals have identical possible continuations. Taking each extreme at every step preserves the final extremes exactly. Original snippet counts constrain both views. There is no backtracking or recovery of individual labels.

The following are tight ranges in percentage points for whole-model changes, relative to the corresponding parent. Columns compare different assumptions. They are neither measured accuracy changes nor statistical confidence intervals.

| Candidate and view | Free | Two classes | Plus file total | Both totals |
|---|---:|---:|---:|---:|
| second, minimum | −3.448 to 3.448 | −3.448 to 0 | −3.448 to 0 | −3.448 to 0 |
| new72, minimum | −82.759 to 82.759 | −31.034 to 65.517 | 0 to 65.517 | 0 to 58.621 |
| both72, minimum | −55.172 to 55.172 | −24.138 to 41.379 | −10.345 to 41.379 | −10.345 to 41.379 |
| all185, minimum | −62.069 to 62.069 | −34.483 to 48.276 | −31.034 to 48.276 | −27.586 to 44.828 |
| second, full | −3.437 to 3.437 | −3.209 to 2.934 | −3.209 to 2.934 | −3.209 to 2.934 |
| new72, full | −53.378 to 47.399 | −19.931 to 40.847 | 0.497 to 40.024 | 3.322 to 36.922 |
| both72, full | −30.879 to 30.796 | −20.808 to 23.252 | −6.280 to 22.390 | −4.611 to 21.040 |
| all185, full | −37.228 to 37.037 | −27.005 to 33.964 | −23.381 to 32.678 | −21.111 to 31.483 |

For any fixed action i, its maximum regret against an after-the-fact choice of a whole model is max(0, max over j and y of score(j,y) − score(i,y)). Compare each rival j including the parent under the **same** feasible label assignment y. The two maximizations commute over these finite sets. Subtracting unrelated upper and lower bounds could overstate regret. Under both totals on the full panel, worst regrets for old72, new72, both72 and all185 are 36.922, 1.480, 21.115 and 29.795 points respectively. These maxima describe possible retrospective advantages. They do not estimate expected selection bias or authorize choosing the best observed model. No price, extra training budget or retrospective advantage is counted as a realized saving.

## A conditional application rule and its costs

For a whole file, emit the child only if d(f,c) is strictly positive for **every** allowed c. Otherwise return the parent. With all three classes this always declines. With two possible classes, a single prediction cannot strictly improve both. On the secondary full-file workload, predicted mass may move from M04 to both M00 and M10. This requires complete files and an application allowed to wait and to run both versions. It cannot be inserted into the native acceptance gate. The rule would never adopt on isolated one-row requests, including the controls in B.

| Child tested assuming M04 absent | Selected files | Child outputs | Guaranteed points under that assumption | With one possible exception | With two possible exceptions if needed |
|---|---:|---:|---:|---:|---:|
| second | 0 | 0 | 0 | 0 | 0 |
| new72 | 9 | 145 | 5.396 | 0.224 | −2.937 |
| both72 | 3 | 45 | 0.706 | −0.917 | already nonpositive |
| all185 | 3 | 59 | 1.313 | −1.560 | already nonpositive |

For a selected file define loss as the two-class minimum minus the three-class minimum. Every loss is nonnegative. With at most m incorrect support declarations and no count assumptions, subtract the m largest losses from the prior floor. This is tight by independent choice of each affected class. The filter stays fixed during the sensitivity calculation. No new thresholds were fitted.

A file at unit value contributes its hit fraction. With lower mean gain L on this exact cohort, every additional cost per 29-file pass must total strictly less than 29L to guarantee positive net utility. This includes acquisition, storage, verification, serving both models, waiting and any allocated release cost. For the new72 filter this budget is 8,779/5,610 correct-file equivalents, falling to 182/2,805 with one possible exception. If an unobserved fraction u of future work can lose one full unit per file, the gross lower bound is (1 − u)L − u under the explicit assumption that the rest repeats the cohort mix. Even with zero incremental cost the new72 filter would require u below 8,779/171,469, about 5.12%. Without a mix commitment, price model and retention policy the deployment decision stays open.

## Exact early declines in the original prediction order

[The additional implementation](serving_net.py) runs the original Python predictor on all parent inputs. For each supported class, the child's required count is the parent's full count plus one. Subtract the child count seen so far and clip each deficit at zero. Let D be their sum and r the number of remaining predictions. Each future prediction fills at most one deficit. If D exceeds r, decline immediately. If D is at most r, some abstract sequence still succeeds by allocating D predictions to the deficits. A decline based only on these counts would then be premature. This lower bound concerns a consumer with no other knowledge of future answers.

A scalar reader requests one prediction at a time. An equivalent reader requests min(r, r − D + 1) answers while feasible. For the first r − D answers even a sequence of complete misses cannot make completion impossible. A larger batch could read beyond the first conclusive decline. If the child succeeds, the consumer needs all its answers. Both implementations reproduce every full-pass decision, order and returned prediction. Neither bypasses any required native validation.

Each row below excludes the common 390 parent predictions in 29 file calls. A full per-file dual pass uses 390 additional predictions in 29 calls. The middle option declines only at the start when impossible and otherwise requests the entire child file in one call. Its counts are derived from the original traces. The scalar and batched readers were actually replayed.

| Candidate | Initial declines | Middle option, predictions / calls | Earliest cutoff predictions | Batched calls | Logit products saved vs full dual |
|---|---:|---:|---:|---:|---:|
| second | 26 | 68 / 3 | 51 | 32 | 784,107 |
| new72 | 7 | 375 / 22 | 331 | 79 | 136,467 |
| both72 | 7 | 375 / 22 | 297 | 77 | 215,109 |
| all185 | 7 | 375 / 22 | 271 | 67 | 275,247 |

The original oracle computes nine length-257 dot products per prediction. Every call also checks 3,855 coefficients. Earlier declines save row arithmetic but may increase calls. In a constant-cost model with incremental row cost R and per-call cost C, the new72 batch reader only beats full per-file dual evaluation if 59R exceeds 50C plus any extra decision overhead. It still uses 331 more prediction rows than serving the parent alone. No wall-clock gain, hardware throughput, payment or adoption is implied.

## Reproduction

Use Python 3.11+, NumPy and the project ledger dependencies. Keep the previous transfer-guard, cumulative-single, causal-file-routing, route-capacity, expert-coverage and routed-training directories next to this study. Set REPO to a checkout with the pinned formal and config files. Local Git objects are required for the historical source 9fedf7ecbbe07177069c030592b4e03dcffebb81, candidate 7f00287d4b0a1a6af9bc55d33b002afc1de5556c and archive commit 267079748b89634235ea2adfaf3d9a72d6e313dc. The two pinned archive subtrees are 15d8d1f2a15942cf8f0aecb1ea8e0862b899a664 and 47464f7a2a03a0e0c900c1a80b526d612b9ec7e6.

~~~sh
python3 -B test_net.py
python3 -B test_net.py --repo "$REPO"
python3 -B replay_net.py --repo "$REPO" | cmp - evidence.json
python3 -B certificate.py --repo "$REPO" | cmp - sensitivity.json
~~~

[Tests](test_net.py) independently enumerate joint assignment scores, regret, exceptions, feasible suffixes and 66,429 parent/child sequence pairs up to length five. The first command uses only the standard library and skips source replay. The second includes both public readbacks. The [evidence](evidence.json) uses exact rational pairs and the four conditions in table order. Historical triples are in H, A, B order. Each row holds prior and current hits, corrections, losses and changed predictions wrong under both versions. The [supplement](sensitivity.json) retains thresholds and per-file counts. Each trace gives file length, requested child rows and an output selection bit. No independent prospective files were observed. Future service gain remains unknown.
