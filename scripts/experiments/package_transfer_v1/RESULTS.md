# A review gain did not transfer to unseen packages

The [preregistered split and decision rule](design.json) were committed at
`c433becddd581d0d572b7da4d9f9f3dd1f58bfd9` before scoring. The decision is a
local counterfactual. No artifact was released, rewarded or installed.

Of six review adoptions, five reduced held-out macro recall. Five of six
NoUpdate decisions missed an improvement. Across the six adoptions, review
macro recall rose from 0.6982 to 0.7577 while outer recall fell from 0.2320 to
0.2272. The chosen rule trails the parent by 0.2365 percentage points overall.
A hindsight better-of-two oracle would gain 2.1695 points over that rule.
Even the oracle trails both majority and ridge. Changing the review threshold
alone cannot close this gap on these observations.

| Model | Mean outer macro recall | Mean M00 | Mean M04 | Mean M10 | Hits / 844 appearances |
| --- | ---: | ---: | ---: | ---: | ---: |
| Majority | 0.3333 | 0.3333 | 0.0000 | 0.6667 | 248 |
| Cosine centroid | 0.2050 | 0.1690 | 0.1222 | 0.3238 | 163 |
| Ridge | 0.3305 | 0.4438 | 0.1667 | 0.3811 | 276 |
| Parent | 0.2192 | 0.3058 | 0.0556 | 0.2964 | 197 |
| Proposal | 0.2281 | 0.2778 | 0.0556 | 0.3510 | 190 |
| Chosen | 0.2169 | 0.2907 | 0.0556 | 0.3043 | 185 |

Each row weights the twelve folds equally, each fold weights its three classes equally.
All three extra controls train on initial plus additional. All score ties go to the
lowest index. Counts pool repeated appearances with unequal file weights and are
secondary. M04 had zero correct predictions for all six held-out peer-lease folds
under both learned softmax models. Known-package review cannot estimate that gap.
The folds share files, packages, authorship and conventions. No independent-trial
error bars or gain claim follow.

| Fold | Held packages without trnm prefix | Review change | Centroid | Ridge | Parent | Proposal | Chosen | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | protocol / peer-lease / research-protocol | 0.0714 | 0.2105 | 0.4209 | 0.3367 | 0.2862 | 0.2862 | Adopt |
| 2 | protocol / peer-lease / task-kernel | 0.0000 | 0.3036 | 0.3340 | 0.3113 | 0.3255 | 0.3113 | NoUpdate |
| 3 | protocol / peer-lease / worker-agent | 0.0000 | 0.1286 | 0.2512 | 0.1912 | 0.1849 | 0.1912 | NoUpdate |
| 4 | protocol / transport / research-protocol | 0.1447 | 0.3931 | 0.4739 | 0.4108 | 0.3973 | 0.3973 | Adopt |
| 5 | protocol / transport / task-kernel | -0.0238 | 0.2578 | 0.4779 | 0.3362 | 0.3597 | 0.3362 | NoUpdate |
| 6 | protocol / transport / worker-agent | 0.0000 | 0.0293 | 0.3486 | 0.1326 | 0.1341 | 0.1326 | NoUpdate |
| 7 | types / peer-lease / research-protocol | -0.0238 | 0.1673 | 0.2318 | 0.1545 | 0.1765 | 0.1545 | NoUpdate |
| 8 | types / peer-lease / task-kernel | 0.0238 | 0.1753 | 0.2288 | 0.1532 | 0.1359 | 0.1359 | Adopt |
| 9 | types / peer-lease / worker-agent | 0.0694 | 0.2851 | 0.3659 | 0.3210 | 0.3003 | 0.3003 | Adopt |
| 10 | types / transport / research-protocol | 0.0238 | 0.1879 | 0.2217 | 0.0939 | 0.1848 | 0.1848 | Adopt |
| 11 | types / transport / task-kernel | 0.0238 | 0.1096 | 0.2297 | 0.0763 | 0.0590 | 0.0590 | Adopt |
| 12 | types / transport / worker-agent | 0.0278 | 0.2121 | 0.3815 | 0.1132 | 0.1930 | 0.1132 | NoUpdate |

Review change is proposal minus parent. In fold 12 M04 fell from 8/8 to
7/8 on review and vetoed adoption despite the positive mean. In fold 1
the single M04 review case was wrong twice, so the no-decrease check passed.
[Observations](transfer.jsonl) include all confusion matrices, test labels,
predictions in pinned order, artifact IDs, counts and decision paths.

## What the data-parallel calculation establishes

For sample i with label c, use x divided by eight and likelihood gradient
`(softmax(W x) - one_hot(c)) x^T / (3 n_c)`, where n counts the full training
set. Each package computes a sum on the same W. The disjoint union of sums is
the repository full-batch data gradient because all three classes are present.
Apply decay 0.0005 once and step size 0.3. Repeating this identity for 120 steps
gives the same real-arithmetic iterate. Reordering floats can round differently.
All 24 fits in this experiment agree on every rounded coefficient and exported
byte across central, shard-summed and reversed local order checks. This simulates
four producers in-process. It gives no evidence of remote execution or wall speedup.

| Quantity | Bytes | Assumptions |
| --- | ---: | --- |
| Dense training traffic per fit | 5,921,280 | 4 direct sends and returns per step, 120 steps, 3 by 257 float64 |
| Feature and label payload per file | 258 | 257 signed bytes plus one class, no identifiers or framing |
| Complete ILM2 | 7,756 | Zero base, zero router, slot zero, two inactive slots |
| Rank-two factor payload | 1,282 | 242 header plus 520 signed 16-bit coefficients |

Training needs shared counts and synchronous iterations. Traffic excludes setup,
envelopes, storage proofs and retries. The witness describes the proposed change
only. It cannot authenticate a training history or an improvement. For these
small public rows a centralized reference is much cheaper in bytes.
Never infer consent to transfer private features from this comparison.

## Exact decision representation

Round the three rows at scale 1024 first, then subtract row zero from each row.
For any integer feature vector the logits change by the same scalar, preserving
all pairwise differences and ties. A zero router selects slot zero. For a delta
between normalized models, the rows of B are (0,0), (1,0), (0,1). The rows of A
are the last two rows of the delta. Thus BA is exact, including the zero row.
The bound on a single normalized dot product here is 257 × 8 × 32767 =
67,368,952 in absolute value. All arithmetic in the reference check uses int64.
Enforce the range separately on the initial quantization, normalized model and
delta. The largest absolute factor observed was 1,582. This two-row property
applies to three-class linear decisions with the fixed router only.

## Reproduction

Use [the same checkout requirements](README.md). From repository root run

```sh
bash scripts/project-preflight.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=scripts/experiments/package_transfer_v1
python3 -OB "$d/test_corpus.py"
python3 -OB "$d/score.py"
python3 -OB "$d/test_score.py"
```

[Training](fit.py) uses the pinned optimizer. [Scoring](score.py) verifies the
original observation bytes and never replaces an existing file.
[Checks](test_score.py) permute held labels to require unchanged selection and
predictions, compare primal and dual ridge solutions, verify thresholds exactly
and exercise coefficient bounds. These checks do not evaluate a live Hepta task.
