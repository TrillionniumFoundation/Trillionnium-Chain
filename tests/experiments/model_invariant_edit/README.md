# A direct update keeps the comments out but still depends on the name

A direct rank-two base update passed the first controlled panel with **2,304/2,304** correct and fell to **2,300/2,304** on a new set of names. One name changed the prediction on all four of its versions. The second panel therefore fails the fixed retention test. The original development Node admitted and confirmed the new artifact under both storage orders.

The [frozen record](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8b567706094c93ace44c95b227b3fb68553e4abc/tests/experiments/model_invariant_edit) includes [the follow-up design](DESIGN.md) and [fitted update](update.json) before generating the second panel. The earlier [transfer study](../model_transfer_panel/README.md) motivated this design. Its first panel is a retrospective check. Its original four outcomes are unchanged. All cases have the same simple controlled grammar. There is no independent task source.

## What changed

The procedure reads 36 labeled training snippets and their comment-free forms. It removes three coordinates whose counts vary with the comment. It then retains five signed coordinates with stable class evidence. Subtracting the first output row preserves all class comparisons. The resulting three-row matrix has a zero first row, so replacing the parent's effective map requires at most rank two. [learn.py](learn.py) subtracts the parent expert from that matrix, encodes the result through the existing V5 base operation and checks that the effective map recovers the intended logits up to the common subtraction. Router and expert coefficients stay unchanged.

The result changes 20 base coefficients. The operation segment is still 1,042 bytes and the final model 7,758 bytes. A small number of nonzero differences does not shrink this fixed factor representation. There are no gradients. This is a hand-designed classifier on a known feature grammar. The 72 feature rows are not a timed comparison with a gradient-based optimizer.

| Panel | Domain A | Domain B | B gain over parent | Regressing cells | Accuracy test |
| --- | ---: | ---: | ---: | ---: | --- |
| Original training windows | 18/18 | 18/18 | 18 | outside test | positive development score |
| First extra names | 1,152/1,152 | 1,152/1,152 | 766 | 0/24 | pass |
| Second extra names | 1,148/1,152 | 1,152/1,152 | 770 | 1/24 | fail |

Both panels use 576 identifiers with four comments each. No identifier occurs on both panels. There are 332 distinct feature vectors in their intersection. Across all 2,304 rows per panel, 24 and 18 respectively match a training vector. No rows are removed. The literal dictionary still wins or ties. The historical 25-row score is 10 correct, compared with the parent's eight. These examples are not independent quality evidence.

## Why the error survives comment removal

A preliminary diagnostic required every correct class to have a raw score of at least two. **That diagnostic failed on all six A class-zero fitting examples.** The signed panel score checks argmax only. This diagnostic is recorded separately in [test_edit.py](test_edit.py) and is not a change to the prior accuracy rule.

The action token for A class zero contributes to coordinate 12, which also changes with the comment. Removing every comment-dependent coordinate removes this action too. The common keyword is outside the retained coordinates. The bias is zero. The six training examples each give the score vector (0, 0, 0), so the installed smallest-index rule returns zero. Changing a comment cannot change these logits. Changing the name can.

Treat a name as any one signed unit contribution to one of 256 coordinates. For the affected group, exactly four signed contributions add a point to one of classes one and two, and one subtracts a point from class zero. Of 512 formal contributions the winner counts are 507, 3 and 2. For each of the other five domain and class pairs, the intended action contributes three points. One additional token cannot erase this lead. [measure.py](measure.py) recomputes the fixed contributions before clipping, adds the name, then clips with the same bounds as the source. All four comment settings are included. Exactly 20 of the 12,288 cases give an incorrect answer. This is a set of feature possibilities with no frequency model for names. It measures no property of the underlying hash primitive.

[measurements.json](measurements.json) gives four counts per procedure per domain in the order correct, wins against the parent, losses against the parent, names with a changed prediction across comments. The full three-column cells for the new candidate omit that last name count. The all_names rows give domain, label, comment, raw logits before the name, worst intended-class margin over names and the three winner counts. [summary.json](summary.json) also binds the two native executions. The summary's first pass and second refusal are kept separately.

## Scope and reproduction

The driver reuses the exact earlier native caller and build helper. No production code, manifest or assessment condition changes. The same owner-signed windows and first release were rechecked. Two fresh processes used Legacy and AuthenticatedV1 as producer in turn. Each exchanged 190 in-memory packets between two stores and recovered the exact model from both stores at heights 62 and 190. The second release scored 666,666 on B. Work delta 10 at depth five was insufficient. At depth six the delta reached 12. These are two trials of one distinct development history. The caller checks no grant of operational authority.

Use Python 3.11+, cryptography and the sibling model_transfer_panel, model_window_retention and model_chain_replay directories. The two checks below reconstruct the candidate, compare observations, evaluate all contestants on both panels, enumerate the finite feature cases and validate the retained outputs. They do not replay a signed chain.

```sh
set -eo pipefail
bash scripts/project-preflight.sh
d=tests/experiments/model_invariant_edit
python3 -B "$d"/test_edit.py
python3 -B "$d"/check.py | cmp - "$d"/summary.json
```

For fresh native histories use Linux, Rust 1.95.0 and the original lock with an offline Cargo cache. The recorded run supplied the frozen candidate and generated signed manifest to the preceding driver's execute function with a warm build target. Clocks and build fingerprints can vary.

```sh
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_TARGET_DIR="$work/target"
python3 -B "$d"/observe.py --out "$work/observations"
python3 -B "$d"/check.py "$work/observations"
```
