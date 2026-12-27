# Cumulative single-model inference across local restarts and switches

**The input sum removed 3,664 migration reads but did not consistently speed up the campaign.** Its migration-only wall time fell in both orders. Its full campaign took 59.5% longer in the forward order and 24.6% less time in reverse. The accumulated feature vector added more logical payload than the migration reads it displaced. Every new decision and every earlier receipt matched the independent prediction ledger.

This is a local application experiment on public development artifacts. It changes no chain code, settlement condition, model acceptance policy or original evaluation. [The plan](DESIGN.md) preceded the new SQLite measurements. The [previous study](../v10b_causal_file_routing/README.md) had already exposed the data and major outcomes. No new blind data, production reliability or service rate is claimed.

## Exact policy

The [collector](collect.py) restores the previous five whole-file fits and main fit, with their original 5,400-step matched single and 120-step pooled model. It strips scoring labels from the service fixture. Every input is the original 257-vector in that file's archived order. The [worker](service.py) accepts one row per transaction. It calls the original [model contract](../../../formal/pon-nakamoto-v1/model_contract.py) for each fresh prediction. Only static single models with zero router and identical deltas qualify. For cumulative outputs it additionally computes exact integer logits and requires the same top class on the current input before accumulating.

The stationary arms use the matched single. The alternating arms start with that model, switch to the pooled model after eight rows and alternate every eight rows. Each return to an earlier model starts a new generation. Each file has its own sequence. The active generation g at offset t is floor(t/8). A generation change affects the new row and all later decisions in that generation. Earlier emitted receipts never change.

For features x and a static effective matrix W, let S be the sum of the already accepted inputs in this file. When the model changes, the historical logits under the new weights are exactly W S by distributivity. Each new input adds W x to the score, then the first maximum wins. This equality requires identical feature semantics, a single linear map per generation, exact integer arithmetic and retained order. It does not generally apply to a routed or nonlinear model. The original evaluator limits the corpus to 32,768 rows. At that limit each feature sum is bounded by 262,144 and each score by 4,415,091,638,272. Signed 32-bit sums and signed 64-bit scores suffice. The maximum actual file length here is 94.

* **raw** uses ordinary stationary inference. **run** adds cumulative logits. **carry** also persists S on every row.
* **alternate** changes the ordinary model on schedule. **reset** restarts the cumulative scores at each switch.
* **scan** uses the new model on every earlier input at a switch. **sum** instead projects persisted S once and maintains it on each row. These two have exactly the same output semantics. Reset has a different meaning.

The SQLite store commits both progress and the receipt under BEGIN IMMEDIATE, WAL and FULL synchronous. New offsets must be contiguous. Duplicate requests compare the exact task, owner and input bytes, return the old committed answer and check that no database change occurred. This includes previous-generation requests after a switch. There is one writer. All receipts are retained. Model identities and the chosen policy bind the store. Local transaction integrity and exclusive ownership of this development store are assumptions.

## Quality and history

Equal-file accuracy is the mean of the per-file fractions of correct rows. The 150 held files are scored once each, by a fit that excluded them. The five training sets overlap. The combined result is descriptive. Main and transfer remain separate. Scores below use the original denominators. Carry matches run and sum matches scan on every task, including task identity, generation, current prediction and emitted answer.

| Panel | Files / rows | Raw | Run | Alternate | Reset | Scan and sum |
|---|---:|---:|---:|---:|---:|---:|
| Held | 150 / 1005 | 84.417% | 89.416% | 83.763% | 87.089% | 88.458% |
| Main A | 25 / 170 | 83.580% | 88.000% | 83.252% | 87.869% | 88.000% |
| Main B | 27 / 184 | 81.790% | 87.357% | 81.024% | 87.271% | 87.357% |
| Consumer | 27 / 213 | 81.437% | 82.996% | 80.781% | 80.033% | 81.885% |
| Transfer | 29 / 390 | 22.082% | 18.423% | 21.155% | 18.239% | 21.952% |

The first answer is identical in all arms. It is correct in 128/150 held files. The remaining 855 held observations rise from 588 to 766 correct under stationary accumulation. The equal-file gain is 4.9995 points with 28 improving files, six regressing and 116 tied. All 76 singletons stay in the denominator. Full migration beats reset by 1.369 points and 70 correct rows, with 13 files improving and one regressing. The alternating full-prefix answer still trails the stationary cumulative one by 0.958 points.

The transfer shift contains 20 M00 files, nine M10 files and no M04. These paths differ from historical paths and their input vectors and exact content were screened against the original archive. They can still share underlying code and were already used in development. Nine of 29 first answers are correct. On the remaining 361 rows stationary accumulation reduces correct answers from 98 to 74. Five files improve and 13 regress. Transfer provides a concrete limit on generalizing the older-file gain.

| Prior rows available to the matched single | Held files long enough to fill the window | Held macro | Transfer macro |
|---|---:|---:|---:|
| 0 | 150 | 84.417% | 22.082% |
| 1 | 74 | 86.636% | 20.620% |
| 2 | 56 | 86.958% | 18.324% |
| 4 | 37 | 87.825% | 19.588% |
| 8 | 26 | 88.595% | 18.319% |
| 16 | 15 | 89.088% | 18.345% |
| 32 | 7 | 89.336% | 18.188% |
| 64 | 3 | 89.416% | 18.423% |
| 128 | 0 | 89.416% | 18.423% |
| Entire prefix | All available | 89.416% | 18.423% |

Each row uses the last k earlier vectors plus the current one. Files shorter than k + 1 remain in the average. The first additional vector gains 2.219 points on held files. Increasing from eight previous rows to the whole prefix adds 0.821 points. The earlier observed transfer decline persists. No window is selected using these observations.

## Work conservation and amplification

Every one of the 14 fresh processes accepts 1,962 new rows over 258 file contexts and serves 230 exact duplicates. There are 61 periodic duplicates, 161 previous-offset reads at switch boundaries and eight reads following reopen. Stationary controls receive that same request schedule. Reopen occurs at 512, 1,024, 1,536 and 1,962 accepted rows. Every time, the worker inspects the entire retained prefix, calls original inference again, reconstructs expected cumulative outputs from feature sums and verifies every receipt and progress row. No shortcut by matching heights or terminal classes is used.

That costs 5,034 retained receipt reads and 715 progress reads on reopen. The longest audit reads 1,962 receipts and 258 progress rows. Every process makes 6,996 original inference calls including these audits. Full audit costs remain in all measured arms. These are ordinary process-local connection reopens with expected commands and outputs retained by the observer. They do not simulate loss of the observer, an operating-system cache flush or power loss.

For a file of n rows switching every k, let m = floor((n − 1)/k). A full scan reads k m(m + 1)/2 earlier inputs. The sum arm makes m historical projections and no extra historical reads. Here the 161 changes require 3,664 versus 161 migration projections. Reading all old inputs at changes costs 941,648 feature bytes or 1.87 additional prior rows per newly accepted row. Independently, reopen reads 1,293,738 feature bytes in both arms. Carrying 257 signed 32-bit sums adds 1,028 bytes per progress record. The sum arm adds 2,016,936 logical bytes written, 1,751,712 read during normal handling and 735,020 read during audits. These are feature payload counts only. They exclude keys, other columns, page layout, write amplification and cache effects.

## Paired physical measurements

The [launcher](measure.py) gives each arm one new Linux child and one clean on-disk SQLite database in the workspace. It uses the declared order and then its reverse. Python 3.12.16, SQLite 3.55.0 and a shared development host were used. Wall time is from perf_counter_ns and CPU time from process_time_ns. Campaign spans initial database creation through final close. Imports, fixture loading and immutable model preparation occur before that timer. Reopen covers close, open and full verification. Migration is nested inside the switch call. Adding it again would double count.

| Arm | Campaign wall, forward / reverse seconds | Process CPU, forward / reverse seconds | Maximum sampled main database bytes |
|---|---:|---:|---:|
| raw | 6.683 / 8.401 | 2.986 / 2.448 | 778240 |
| run | 5.864 / 12.847 | 2.487 / 4.154 | 790528 |
| carry | 4.920 / 8.993 | 2.342 / 3.769 | 1130496 |
| alternate | 13.472 / 5.026 | 3.097 / 2.054 | 778240 |
| reset | 5.157 / 8.585 | 2.486 / 3.145 | 790528 |
| scan | 7.402 / 12.792 | 3.550 / 4.522 | 790528 |
| sum | 11.808 / 9.646 | 4.515 / 4.053 | 1130496 |

Across 161 changes the isolated migration wall time in milliseconds changes from 272.337 to 28.686 forward and from 467.583 to 15.361 reverse. The corresponding CPU times are 269.900 to 23.396 and 386.467 to 15.457. Including the rest of the switch calls, the sum-to-scan wall ratios are 0.924 and 0.451. Including ordinary service and duplicates, the ratios are 1.674 and 0.754. Full campaign ratios are 1.595 and 0.754. The two full CPU ratios are 1.272 and 0.896. Ordering and shared resource variation dominate some comparisons. Two observations cannot establish a speedup for the full service.

Linux wait4 child peak RSS ranged from 32,156 to 32,932 KiB, including interpreter and model memory. This is process scope. The maximum sampled combined database, WAL and shared-memory file footprint was 5,234,192 bytes at a close boundary. These samples are not physical I/O counters. One initial worker attempt failed before creating the store because the harness used a three-delta array where it required a single static matrix. The corrected worker verifies the deltas are identical, then uses slot zero. No service response was produced by the first attempt. Its worker SHA256 was eb00d374f72846bcdb25254dc6e10f1fd420738bc5dfa7442b785c8050628fbb.

## Reproduce

Keep the previous three fitting studies and v10b_causal_file_routing as siblings. Set REPO to the ordinary checkout with the pinned formal sources and local archive and V10b Git objects. The original source is 9fedf7ecbbe07177069c030592b4e03dcffebb81 and transfer uses 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. Use Python 3.11 or newer with NumPy and the original ledger dependencies. From this directory run the checks. The full test repeats previous training and validates the complete original corpus and integer prediction references.

~~~sh
python3 -B test_service.py
python3 -B verify.py
python3 -B test_service.py --repo "$REPO"
~~~

For fresh paired times set WORK to an empty private local directory on the filesystem under test. Only the generated fixture, report and observation files remain after a successful run. The timing records will differ across hosts.

~~~sh
python3 -B collect.py --repo "$REPO" --fixture "$WORK/input.data" > "$WORK/outcomes.json"
cmp outcomes.json "$WORK/outcomes.json"
python3 -B measure.py --repo "$REPO" --fixture "$WORK/input.data" --work "$WORK" > "$WORK/observations.json"
python3 -B verify.py --observations "$WORK/observations.json"
~~~

[Outcomes](outcomes.json) list file size, first-answer hit, the seven hit counts in arm order and the eight intermediate window counts. Each paired comparison gives two arm indices, file wins and losses, net correct rows and exact gain. [Observations](observations.json) store the worker identity, per-arm receipt identity, logical operations and times. Clock triples are call count, wall nanoseconds and CPU nanoseconds. Size triples are database, WAL and shared-memory file bytes. [Small tests](test_service.py) check 38,880 prefix states including 15,552 switches and a separate persisted two-switch return with duplicate reads.
