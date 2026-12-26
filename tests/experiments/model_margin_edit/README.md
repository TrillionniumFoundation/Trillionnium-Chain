# A positive single-token margin with an explicit historical regression

A simple integer change to [the previous classifier](../model_invariant_edit/README.md) preserved the same native V5 score of 666,666. The new model answered **2,304/2,304** on each of three controlled panels and had a worst integer lead of two over 12,288 formal cases. Historical accuracy nevertheless fell to **5/25** from the parent's 8/25. This candidate fails a separate historical non-regression requirement and has no demonstrated user benefit.

The [prior record](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/d277403ed39e96da0187f8ad95440a46c2baa76f/tests/experiments/model_margin_edit) fixed the correction, artifact and decision before generating panel three. The [design](DESIGN.md) derives the inequalities. This follow-up used feedback from the first two panels. It changes the candidate relative to their original parent, with no change to the contract or the scores of the prior attempts.

## Construction

The unscaled map used five signed coordinates. On the affected A class-zero examples, all fixed evidence disappeared with the comment-dependent coordinates. The old rule was correct only if no name changed the all-zero tie. Keep the selected support, multiply every non-bias coefficient by five and give class zero coefficient one on the constant input eight. With no name the four possible lowest pairwise leads are 8, 15 − 8, 15 and 15 + 8. The one-token cost is at most five because class supports are disjoint. Neither the keyword nor the comment contributes on this support.

Formally, with bias coefficient b and multiplier s, strict correctness over these abstract names requires s < 8b < 2s. Each boundary has a reachable tie in the feature domain. At b = 1 the smallest feasible integer s is five. [test_margin.py](test_margin.py) includes both tie boundaries. [panels.py](panels.py) enumerates the 512 signed unit possibilities for each of 24 cells with clipping and independently checks the score margin over just the affected coordinates and the zero contribution.

[repair.py](repair.py) subtracts row zero from each score row before forming a rank-two difference from the same parent. It checks every non-base coefficient is retained. The 7,758-byte result changes 22 base coefficients relative to the parent, or eight relative to the earlier coordinate attempt. Its 1,042-byte operation segment and packet lengths match the earlier fits.

## Results

| Panel | Additional texts | Distinct feature rows | Equal to any fit vector | Gain in B correct over parent | Lowest observed margin |
| --- | ---: | ---: | ---: | ---: | ---: |
| First, retrospective | 2,304 | 2,096 | 24 | 766 | 7 |
| Second, retrospective | 2,304 | 2,096 | 18 | 770 | 2 |
| Third, names from the frozen proposal | 2,304 | 2,112 | 18 | 770 | 2 |

The 1,728 identifiers across the three panels are disjoint. Every identifier appears four times with the same operation label. All three matched checks satisfy the per-cell, B improvement and B control comparisons. The fixed dictionary also got every answer correct. There is no strict advantage over that explicit rule. This small task deliberately repeats the operation three times. A different tokenizer, additional words or another domain can invalidate the margin.

On the historical 25 rows the margin model gained two answers and lost five against the original parent. Its predecessor had gained four and lost two. The historical result was a separate comparison under the original [decision rule](../model_transfer_panel/DESIGN.md). A consumer requiring historical retention should withhold adoption. Scores on the new B window do not expose this tradeoff.

[Retained execution](observations/receipts.json) used the same public development runtime, two backend orders and observer as [the paired transfer study](../model_transfer_panel/README.md). Both processes recovered the canonical parent and child from both stores after confirmation at heights 62 and 190. Each trial carried 9,412,968 packet bytes. The second publication was not yet confirmed at height 189, with depth five and work delta ten. Confirmation at 190 required six and twelve. Both trials followed the same history. No production or external execution was authorized.

[counts.json](counts.json) retains all arms, including historical counts in the order correct, paired wins and paired losses. In each panel controls_and_models adds the count of names sensitive to comments as the fourth field for each domain, A then B. Margins are raw class-score differences. [summary.json](summary.json) separates success on the controlled grammar from historical regression and dictionary comparison.

## Reproduce

Use Python 3.11+ with cryptography and keep model_invariant_edit, model_transfer_panel, model_window_retention and model_chain_replay beside this directory. The offline checks recompute the previous training record, new coefficients, all panels and margin cases, then verify the captured execution receipts. They do not reconstruct the original databases.

```sh
set -eo pipefail
bash scripts/project-preflight.sh
d=tests/experiments/model_margin_edit
python3 -B "$d"/test_margin.py
python3 -B "$d"/review.py | cmp - "$d"/summary.json
```

For new native runs use Linux, Rust 1.95.0 and the original locked Cargo cache. The retained build used the original default Node target, a frozen generated manifest and the same observer in a separate temporary directory. Compiled artifacts and times may vary.

```sh
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_TARGET_DIR="$work/target"
python3 -B "$d"/review.py --new "$work/history"
python3 -B "$d"/review.py --existing "$work/history"
```
