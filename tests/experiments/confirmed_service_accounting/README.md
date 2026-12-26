# Which confirmations have a matching model service record?

Two V5 releases in a 318-block development history have exact local Cell reads. A separate controlled task has six confirmed alternative children. One passed its local joint gate and produced selected child reads before withdrawal. Neither campaign has an independently observed use or a payment tied to its model release. **Useful training updates per second remain unknown.**

This is a retrospective count over retained development records, with no new Node execution. [Results](results.json) include the complete receipt keys, raw clock samples and the outcomes of a finite enumeration. The [input inventory](inputs.json) records the bytes used directly by [ledger.py](ledger.py).

## Reproduction

Use the files here together with the [source snapshot](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/97a8a44aab52f9aba2ae517cc6b86645174adc77). From the repository root, Python 3.11+ and the standard library suffice for the first two Python checks. The last check uses the original ten offline validators, including their Python cryptography dependency and pinned Git objects. It rebuilds [bindings.json](bindings.json) in memory and compares every byte. It also checks the original recorded outcomes, including the later controlled panels. No network, optimizer, Rust build or database is required.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/confirmed_service_accounting
python3 -B "$d"/ledger.py
python3 -B "$d"/test_accounting.py
python3 -B "$d"/evidence.py
```

The fast check reads 95 upstream files and one derived binding table. Use `ledger.py --sources`, `ledger.py --print` or `evidence.py --print` for the corresponding regenerated JSON on stdout. The original validators read additional transitive inputs. This readback cannot recover discarded packets or re-execute the native checks.

## Units and joins

A release key here contains network, genesis, parent release, release ID, artifact ID and exact model image digest. An observation key adds publication transaction, inclusion height and block, confirmation sample height and tip. These fixtures have one common sampling schedule. For ongoing monitoring a later tip can witness the same inclusion. Retain the first qualifying observation on the chosen branch and reconcile ancestry before counting an inclusion again. The finite keys here make no assumption about a later branch change.

A successful local composition must match the actual loaded version, content commitment, artifact and byte digest, with a valid local authorization in that study. The original [continuous publisher](../cell_v5_materialization/publisher.py) pins the history, transaction, inclusion block and observation. The [controlled screen](../cell_joint_admission/screen.py) pins the complete observation and evaluation, including the publication transaction. The [delivery verifier](../cell_joint_admission/audit.py) rechecks the ordered catalog, grant revision, selected release and callback. These links support retrospective per-version evidence. There is no shared execution clock across release and delivery.

## A. Continuous V5 history and the 190-block prefix

The [source history](../model_chain_replay/observations/history.json) begins with signed intakes already in blocks. The upstream submission stream and its failure rate are unknown. A request to construct a publication is distinct from an included publication.

| Candidate | Signed intake included | Closure confirmed | Request | Release included | Release confirmed | Correct on 25 exposed rows |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| First | 1 | 54 | 56 | 56 | 62 | 3 to 24 |
| Second | 129 | 182 | 184 | 184 | 190 | 24 to 25 |
| Neutral | 257 | 310 | 312 | None | None | 25 to 25 |

The last request returned `PUBLIC_EVAL_ADOPTION` during construction. There are three confirmed closures, two confirmed releases and 307 empty blocks. At inclusion, five successors and six successors the retained releases show work deltas 0, 10 and 12 against required work 12. Only the last sample meets both installed conditions. These are local confirmation observations without a finality claim.

[Four continuous replays](../model_chain_replay/README.md) and [twelve shorter replays](../model_mixed_load/README.md) give 32 confirmed publication slots. The zero-load history is byte-for-byte identical in its block ID and size list and round observations to the first 190 heights of the long history. All three loads use the same two release images. Varying filler changes the inclusion blocks, publication transactions and observed tips. There are six distinct branch receipts for two release keys. The two signed intake transactions for these rounds also occur in four transaction and block pairs.

The [local Cell records](../cell_v5_materialization/README.md) have 12 initial reads and 20 rereads through four package identities. Four reads inside second-generation requests actually read the parent. Joining the 32 reads to distinct branch observations by release alone produces 96 pairs. Matching full anchors gives 32 pairs covering two branch receipts in the original history. Coverage on the four other receipts is unknown.

| History | Ordinary transfers included | Ordinary transfers confirmed | Confirmed releases | Local confirmed releases per process second, min to max |
| --- | ---: | ---: | ---: | ---: |
| 190 heights, load 0 | 0 | 0 | 2 | 0.04867 to 0.07205 |
| 190 heights, load 1 | 182 | 176 | 2 | 0.04488 to 0.06952 |
| 190 heights, load 8 | 1,456 | 1,408 | 2 | 0.04678 to 0.05844 |
| 318 heights, original | 0 | 0 | 2 | 0.01793 to 0.02324 |

For each trial divide two by that process's own elapsed seconds including startup and teardown. Each range spans four local replays. The fixture supplies ten-second logical steps. From genesis the corresponding ratios are 2/1,900 and 2/3,180 per logical second. Between confirmations the increment is one release over 1,280 logical seconds. The extra transfers occupy previously empty blocks with unchanged model scheduling. These data do not measure sustained model capacity.

## B. Controlled alternatives in a different development network

[Four fixed procedures](../model_transfer_panel/DESIGN.md) and three follow-ups with [coefficient](../model_invariant_edit/README.md), [margin](../model_margin_edit/README.md) and [joint](../model_joint_constraints/README.md) objectives record 14 native histories with two producer orders. Of 28 publication slots, the first release is shared by every trial. Replay and continue share their exact second release, image, transaction, inclusion and confirmation. This leaves one parent and six alternative children. Each alternative consumes the same task. They cannot be counted as six successive rounds.

The parent gets 8/25 on history H, 18/18 on A and 0/18 on B. All six children get 18/18 on B and score 666,666. The following comparison matches panel digests across the original studies. Each of the last three columns counts correct answers out of 2,304 on exposed names and comments.

| Child | H | A | Panel 1 | Panel 2 | Panel 3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| New | 7 | 0 | 867 | 867 | 865 |
| Replay / continue | 4 | 18 | 1,442 | 1,438 | 1,439 |
| Masked | 11 | 12 | 2,112 | 2,111 | 2,110 |
| Coordinate | 10 | 18 | 2,304 | 2,300 | 2,296 |
| Margin | 5 | 18 | 2,304 | 2,304 | 2,304 |
| Joint | 25 | 18 | 2,304 | 2,304 | 2,304 |
| Literal dictionary | — | — | 2,304 | 2,304 | 2,304 |

The original fixed decision recorded zero passes among four procedures representing three distinct children. This retrospective table keeps that decision intact. A dictionary tie on all three panels occurs for two children. A strict improvement is impossible under this accuracy metric on these exact panels because the comparator reaches the ceiling.

Four children retain all A answers and three improve H. With only these marginal counts the intersection can range from max(0, 4 + 3 − 6) = 1 to min(4, 3) = 3. The actual identity join gives two, coordinate and joint. Requiring a tie on all three panels leaves joint alone. The separate [installed local experiment](../cell_joint_admission/README.md) requires strictly positive minimum margins on H and 12,288 grammar feature cases, full A and B scores, positive closed evaluation and confirmed publication. It admits no child at height 189 and only joint at 190.

Two fresh issuance journals provide two child decision previews and four successful selected reads of this same child under two grants. The child grant has expired at local tick 123, is current at 124 and 125 and withdrawn at 126. The parent is restored at 127. Thus one child was read at least once and neither trace ends with a child selected. The local grant clock is separate from chain height. Continued availability, incremental task value and external adoption remain unmeasured.

## C. Other units cannot pay or multiply these releases

* The [independent storage example](../cell_service_payment/README.md) uses one different 651-byte example commitment. Thirty-six of 40 development scenarios show four historical credits each. Four incomplete checks withhold settlement and leave service unknown. The 144 credits reappear unchanged on reopening. They span 44 distinct acceptance transaction IDs, 94 acceptance blocks and 36 final observation tips. Grouping by backend, commitment, task, claim, subject, amount and acceptance yields 44 keys. Including block and observed tip yields 144. Each scenario has its own ledger. Neither count represents aggregate income. There is no mapping from these tasks to either model study, receipt of a model training reward, or evidence of a real external payment.
* The [paired reader](../paired_reader_recovery/README.md) completes 13 runs on one ordinary transfer archive. Fresh sinks report 33,280 inserts, 3,584 retry matches and one terminal body digest. Each replay includes 2,560 distinct output rows under the original reader checks. The retained logs expose counts and boundary digests. They provide no transaction-by-transaction model service linkage.

## D. What is still identifiable?

Let G be the set with observed qualifying local reads. For another requirement with known passes P, failures F and all other values missing, the possible number meeting both ranges from |G ∩ P| through |G ∖ F|. Every integer in that interval is attainable by choosing a subset of the unknown entries in G. The test suite verifies all 1,296 pairs of required subsets and ternary outcome vectors on four elements.

For the six alternative children, G has one member under the local joint gate. With all external use flags unknown, the 64 Boolean completions give 32 counts of zero and 32 counts of one. Allowing two missing flags per child for use and payment yields 4,096 completions, with 3,072 zeros and 1,024 ones. These are compatibility examples without probabilities or an assumption of independent events. For the two continuous releases with observed local composition, possible external use counts range separately from zero through two. These supports only concern those exact historical versions. A stricter application could add an independent quality requirement.

A measured service rate needs one observation window, a declared task and version unit, independent quality verdicts, an authorized current load and an actual external-use receipt bound to the same task, image and branch. A paid rate additionally needs the service terms, a mapped funding and claim identity, confirmed acceptance and a reconciled beneficiary credit. Count each qualifying version once by the cutoff and report pending or unknown outcomes separately. A zero lower bound does not establish zero successes. The numerator and common elapsed time remain unavailable, so the end-to-end rate stays `null`.
