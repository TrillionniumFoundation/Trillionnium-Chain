# One V5 update for the exposed history and all single-token cases

**Joint fitting is feasible in this exact development family.** An integer base update gets all 25 historical answers right, both 18-row development windows right and a strict lead on all 12,288 single-token cases. Two native trials using different producer backends agree on its release, score and recovered model. **Zero independent tasks** were evaluated. The 25 historical rows have become optimization inputs. This study removes one representational uncertainty without providing an estimate of future utility.

The [frozen study](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/df2f684216c4a3d2b2d05c65b80fb453d034b7cd/tests/experiments/model_joint_constraints) follows the failed historical comparison in [the previous study](../model_margin_edit/README.md). The [design](DESIGN.md) specifies the three arms, objective, rounding order, acceptance conditions and sole primary candidate. No held-out procedure is reused for selection. The same historical and grammar inputs are used to check the fitted maps. The three earlier name panels lie within the grammar.

| Fit constraints | Historical of 25 | Signed A of 18 | Signed B of 18 | Strict name cases of 12,288 | Minimum lead on history | Minimum lead on names | B score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical rows | 25 | 6 | 6 | 4,096 | 2 | −15 | 0 |
| Templates | 5 | 18 | 18 | 12,288 | −64 | 8 | 666,666 |
| Both | 25 | 18 | 18 | 12,288 | 6 | 8 | 666,666 |

Only the last row ran through a new native release. The two nonzero scores match despite a 20-answer difference on the historical panel. An installed control gets six correct on B and the same parent gets zero. Native V5 scoring is therefore consistent with the signed B inputs, while a separate history requirement changes which candidate a consumer would prefer.

## Derivation

Let w be a 3 by 257 integer matrix. Subtract the first row from all logits, leaving two nonzero rows at most. A template x is the fixed feature vector comprising one language keyword, three repeated operation words, a comment setting and a bias of eight. It contains no variable name. The feature map clips each token count at eight in magnitude. A single name contributes a signed unit to just one coordinate before clipping. After clipping its difference from x is either zero or a single signed unit in a non-bias coordinate. Counts already at the limit remain covered by this bound.

For labels y and k let D be row y minus row k and T be the largest absolute non-bias coefficient of D. The smallest extra contribution to the score difference is at least −T. Imposing D·x ≥ 1 + T on every template therefore gives at least one unit of strict margin. This implication uses a sufficient bound. We separately enumerate every clipped possibility. On a fixed historical input h, D·h ≥ 1 suffices. Neither set of tests uses a tie to obtain a correct answer.

[search.py](search.py) represents each signed coefficient by a difference of two nonnegative reals and adds three pairwise contrast limits. There are 1,031 variables. The 1,536 signed component bounds apply in all arms. The two panels add 50 and 48 margin inequalities. The objective favors small coefficients and contrast limits. The optional SciPy search used HiGHS dual simplex. It provides no proof of optimality. Scaling by 1, 2 and 4 failed at least one required integer margin in each arm. Scale 8 succeeded in all three. [solutions.json](solutions.json) keeps the search record and sparse integer witnesses. A different solver can produce a different feasible map.

[maps.py](maps.py) loads each witness without a numerical solver. It recomputes every contrast limit, the two minimum margins and the actual V5 encoding. Rank two suffices because the normalized target map and current effective map have the same zero first row. Subtract the current effective map and place the two remaining rows in the factors of one base operation. The original router always chooses the second expert. Its coefficients and all other expert parameters remain unchanged. Direct reconstruction checks the effective rows. The three arms change 29, 20 and 32 coefficients respectively, with an identical 1,042-byte operation segment. Each full model occupies 7,758 bytes.

[evaluate.py](evaluate.py) independently rebuilds the name-free rows by removing the identifier from formatted snippets. It accumulates raw token counts before adding the last token, clips once and computes sparse logits. The winner histogram and worst difference in every cell agree with the earlier enumerator. Each of the three previous name panels has 576 identifiers and four comment choices per identifier. The joint model, the template-only model and the explicit dictionary all get 2,304/2,304 on each. The historical fit gets 768 in each. Dictionary knowledge suffices on this grammar. No relative accuracy gain over that comparator has been established.

## Native observation and limits

The experiment reused the exact [two-window observer](../model_transfer_panel/window.rs) and [paired execution reader](../model_invariant_edit/observe.py) and the original full signed windows. The earlier scored models are alternatives with the same parent. A positive B score cannot advance the same B task again after an already perfect child. The new pair does not rewrite an existing branch.

The default development Node processed 190 consecutive packets per trial. Both stores reopened at heights 62 and 190, checked the model bytes and release and saw the same submitted transactions and results. Each trial used 9,412,968 encoded bytes. Closure, score and membership precede confirmation. The observation at height 189 has five successors and work delta ten. At 190 both six and twelve are met. [summary.json](summary.json) records one history, two trials and four reopen pairs. No external use, independent identity, payment, finality or production switch is implied. No training-speed comparison or continued learning claim follows.

## Reproduce

Run from the repository root. Use Python 3.11 or later, cryptography and the sibling directories model_chain_replay, model_window_retention, model_transfer_panel, model_invariant_edit and model_margin_edit. The first two checks use the stored integer witnesses, original task sources and native observations. They do not require SciPy or a live node.

```sh
set -eo pipefail
bash scripts/project-preflight.sh
d=tests/experiments/model_joint_constraints
python3 -B "$d"/test_joint.py
python3 -B "$d"/confirm.py | cmp - "$d"/summary.json
```

For an optional numerical re-solve the recorded versions were NumPy 2.3.5 and SciPy 1.17.0. A byte match additionally depends on deterministic solver choices. A new native run needs Linux, Rust 1.95.0 and the locked offline Cargo cache. The captured driver used a warm default Node target and the same generated plan and manifest in a temporary directory.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -B "$d"/search.py | cmp - "$d"/solutions.json
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_TARGET_DIR="$work/target"
python3 -B "$d"/confirm.py --fresh "$work/history"
python3 -B "$d"/confirm.py --records "$work/history"
```
