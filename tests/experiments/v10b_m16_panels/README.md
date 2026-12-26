# What the M16 public evaluation split can support

**At least 179 raw paths are needed for three 20-group panels.** The answer changes to **191** if every path yields one row and the goal is a positive primary score and three positive expert scores on every panel. The original settlement harness asks a different question. Its preliminary filter requires positive primary scores on A and B and at least one **common** positive expert across those two panels. It does not require all twelve scores or a positive consumer panel.

These are capacity and evaluation results for public revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. This study adds **zero independent observations**. All four positive or negative examples use hand-constructed synthetic class indicators, synthetic matrices and synthetic file groups. They exercise the original integer evaluator. They establish no ability to learn these matrices from source code.

## Reproduction

From this directory with Python 3.10 or newer on Linux, run the standard-library arithmetic and receipt checks.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
```

For a replay of the original evaluator, set `REPO` to a locally available public checkout at the revision above. The recorded replay used Python 3.14.4, Git and the dependencies already installed for the public ledger imports, including `cryptography`. It requires neither training nor access to a service.

```sh
python3 -B verify.py --repo "$REPO"
```

The replay compares the named files to local Git objects, counts eligible paths from the pinned inventory, imports the unchanged public evaluator and reconstructs the complete `original.json` byte for byte. Git transport, lazy fetch and optional locks are disabled. The package uses no signing, settlement or external activation. The separate arithmetic runner reconstructs `capacity.json`. The design in `PROTOCOL.json` preceded the experiment. The second dynamic program checks the path minima independently.

Earlier public studies of model edits, transfer, retention, confirmed development releases and mixed load address different questions. They include exposed historical tasks and artificial name panels. The prior M16 training replay counted 35, 21 and 46 raw paths and obtained 11, 11 and 12 actual evaluation groups after filtering. We use the raw inventory only. No past score or prediction is used as a prospective label.

## The implemented decision

Relevant code is under `formal/pon-nakamoto-v1/`. The pinned input hashes are in `original.json`.

- `experiments/model_loop.py` assigns SHA-256-sorted paths within each of three classes to consumer, A, B and calibration at residues 0, 1, 2 and 3 modulo 10. The other six residues train. It requires at least 20 **rows** in each of five partitions. Short snippets and repeated normalized content can remove an entire file after assignment.
- `evaluation_bundle.py` freezes disjoint task identities, file groups and content digests across this bundle. Feature vectors have 257 bounded integer entries. Calibration selects the best single expert and then the strongest of current, best single, mean merge and pooled by exact macro accuracy. Earlier entries in that list win ties. Each evaluation verifies the calibration result. The primary uses that fixed comparator. Each marginal removes one expert delta without changing routing.
- `evaluation.py` accepts at most 32,768 rows and 4,096 groups per partition. A supplied source group must match the file name when both are present. For each group, take candidate accuracy minus reference accuracy on identical rows. Give every group equal weight. Let W and L count strictly positive and negative differences, d = W + L and m be the mean including ties. At the fixed defaults the gate requires at least 20 groups, m > 0, W > L and the exact inequality below.

```text
80 × sum(binomial(d, k) for k from W through d) ≤ 2^d
```

The multiplier covers the four within-panel comparisons in the implementation. A claim about any success over several panels or several trained candidates needs a separately specified family and error budget. The fair-sign interpretation also needs valid source grouping and a suitable null model for decisive signs. File names alone cannot establish those conditions.

The exploratory score is floor(1,000,000 m) when the gate passes and zero otherwise. A downstream positive score therefore requires m ≥ 1/1,000,000. With 20 groups, nine gains of 1/250, one gain of 1/249, one loss of 1/25 and nine ties give m = 1/1,245,000. The original gate passes and the score is zero. Replacing 249 by 248 gives m = 1/620,000 and a score of one. Replacing it by 250 yields zero mean and fails.

The original `assess` matched all 231 feasible W,L pairs on 20 groups, with 40 passes for the single-row construction. It also matched 828 neighboring cutoff cases for d from 7 through 420. With no losses the first possible positive score needs seven winning groups because 64 < 80 ≤ 128. With all 20 groups decisive it needs 16 wins. Nineteen unanimous groups still fail the group minimum.

`experiments/settle_model.py` replays A and B, then takes the minimum primary score and the intersection of positive expert indices. We evaluate that predicate from the observed numbers only. No test ledger or settlement was started. Successful synthetic cases retain false public reward, future observation, ordinary entry and independent acceptance flags.

## Counting files and sample rows

A class with k ≥ 1 B slots needs at least 10k − 7 paths. For g B slots across three classes, this gives 10g − 21. At that minimum there are g slots in each evaluation partition, g − 3 in calibration and 6(g − 3) in training. With one row per eligible path, calibration adds max(0, 23 − g) paths at these boundaries. Equivalently, for a class with k B slots and c calibration slots, its length is at least 9k + c − 6. Summing over three classes gives the second lower bound 9g + 20 − 18 when calibration needs 20 files. Balancing the three residues realizes both bounds in the cases below.

One row routes to exactly one expert. Removing either other expert leaves its output unchanged. A positive marginal group needs at least one row that actually improves for that expert. Three passing marginals therefore need at least 21 rows per panel. Different experts can win in the same file if it has several rows. The following minima assume every counted path can supply the required eligible rows and preserve the current class counts as lower bounds.

| Minimum groups in each panel | Rows per file | Raw paths | If all 102 prior paths must fit training slots |
|---|---|---:|---:|
| 20 | Multiple allowed | 179 | 183 |
| 20 | Exactly one | 182 | 185 |
| 21 | Multiple allowed | 189 | 189 |
| 21 | Exactly one | 191 | 191 |

The last column is an optional planning restriction. It excludes prior paths from calibration as well as all three evaluations. At 179 and 182 paths at least three old paths would be displaced from training even with ideal placement. For each class, n raw paths supply 6 floor(n/10) + max(0, n mod 10 − 4) training slots. The independent dynamic program minimizes total displacement at each total length and pair of B and calibration counts. The first column of minima also follows from the closed-form inequalities.

No bound guarantees that old paths will land in training after the actual sort. Reordering paths changes assignments. A source revision also enters task identities and thereby training shard membership. Source-owner custody, time ordering and stable cross-revision exclusion require evidence beyond the current split. Renaming a file or generating extra snippets does not create an independent source. Even filling all slots cannot make the existing evaluator grant public authority.

## Four original evaluator runs

The generator labels every synthetic file consistently and assigns unique synthetic feature vectors. It supplies the class and desired route as features by construction. The base chooses the next class. On evaluation inputs the routed delta lifts the correct class while the other deltas favor the wrong one. On calibration inputs one delta per class gives the correct class a large enough advantage for the mean control to win uniquely. All four controls are built by the original `control_models`, then checked through `freeze_bundle`, `verify_bundle` and `evaluate_bundle`. A synthetic 40-character descriptor identifier occupies the source field. It has no Git provenance. No real source files, fitted matrices or authority receipts enter these fixtures.

| Fixture | Files | Rows | Positive experts A / B / consumer | Shared positive A and B | All 12 scores positive |
|---|---:|---:|---|---|---|
| One doubleton file per panel | 179 | 185 | 012 / 012 / 012 | 012 | Yes |
| Singletons with disjoint gains | 182 | 182 | 0 / 1 / 2 | None | No |
| Singletons with a common expert | 182 | 182 | 0 / 0 / 2 | 0 | No |
| Seven singleton wins per expert | 191 | 191 | 012 / 012 / 012 | 012 | Yes |

All twelve primary observations across the four runs score 1,000,000 by construction. The 179-file example has 17 calibration files supplying 20 rows and 20 groups supplying 21 rows in each evaluation panel. Its marginal scores are 325,000, 325,000 and 350,000. The 191-file example gives 333,333 per expert. The middle two cases show why separate positive marginals on A and B cannot establish that the same contribution passed both.

## Conditional power and cost

All numbers below describe the synthetic law in `PROTOCOL.json`. They are not estimated from V10b. Each panel has n independent sources with one decisive row each. The chosen reference agrees with the base. The row improves over that reference with probability p and regresses otherwise. A uniformly random independent route chooses which one of the three marginal comparisons shares that same sign. The other two tie. This couples the primary and marginal tests. The design target is a positive score in all twelve tests across three equal panels, a stronger requirement than the preliminary A/B filter.

Let t(d) be the least winning count satisfying the sign condition alone, or d + 1 if impossible. At most 420 singletons are considered, so a positive unweighted mean automatically clears the integer score floor. The calculation verifies t(i) + t(j) ≥ t(i + j) for 83,028 ordered pairs with i,j ≥ 7 and i + j ≤ 420. Thus if all three marginals pass, adding their wins passes the primary in this finite range.

For p = a/10 let f(d) be the sum over w ≥ t(d) of binomial(d,w) a^w (10−a)^(d−w). Define (f * h)(n) as the sum over j of binomial(n,j) f(j) h(n−j). The panel probability q is ((f * f) * f)(n) / 30^n. This counts routes and signs exactly. Direct enumeration of all six-category histograms at n = 20 and 21 independently checked the formula. If b_r is the probability of a primary pass together with a specified subset of r expert passes, the preliminary A/B probability for two independent panels is 3b_1² − 3b_2² + b_3² by inclusion and exclusion. At p = 0.8 it is 0.029812 for 20 sources and 0.036559 for 21.

For independent panels the target probability is q³. With arbitrary cross-panel dependence and unchanged within-panel laws, max(0, 3q − 2) is a sufficient lower bound. All comparisons use exact rational arithmetic. The table gives the first equal size meeting each target in the finite search, without assuming monotonicity. Counts refer to a model predicting a row each time the evaluator calls it, including repeated calibration.

| p | 80% independent | 80% union bound | 90% independent | 90% union bound | Paths at 80% independent | Prediction rows there |
|---:|---:|---:|---:|---:|---:|---:|
| 0.7 | 332 | 336 | 378 | 380 | 3,299 | 11,916 |
| 0.8 | 141 | 143 | 160 | 161 | 1,389 | 5,040 |
| 0.9 | 72 | 73 | 81 | 82 | 699 | 2,556 |
| 1.0 | 36 | 36 | 39 | 39 | 339 | 1,260 |

Even p = 1 leaves random expert occupancy. A balanced fixed design and random allocation have different power. The three evaluator calls use 24n + 12c model-row predictions for c calibration rows. Each model is invoked in batches of at most 64, giving 24 ceil(n/64) + 12 ceil(c/64) calls. These counts omit bundle preparation, training, extra diagnostics, storage, signing, communication and any subsequent replay. They are not transaction rates or prices.

Finally, consider one fair sign shared by **all** rows and panels while routes remain independent. Each row still has marginal success probability one half. The all-pass probability becomes half the independent-route occupancy probability at p = 1, approximately 0.465154 at 40 files per panel and 0.4999998 at 80. Neither distinct identifiers nor the cross-panel union bound fixes dependence within a panel. Future evaluation needs independently administered source clusters, a frozen comparator and candidate, a prospective sampling window and separate authority to act on results.
