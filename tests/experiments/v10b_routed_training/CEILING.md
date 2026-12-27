# Would further router training suffice?

**No for the main model on A and consumer.** This diagnostic follows the recorded outcomes in [panels.json](panels.json). It does not refit, select another candidate or count hypothetical predictions as observations.

Freeze the three trained experts, base, pooled weights, calibration rows, evaluation labels and original controls in the [second design](FOLLOWUP.md). The [original control constructor](../../../formal/pon-nakamoto-v1/evaluation_bundle.py) keeps current and resets each derived control's router. Selection among constant experts uses calibration alone. Changing only the routed candidate's router therefore leaves the control predictions and their order unchanged. A different candidate still requires a new bundle. The chosen reference in this main trial is its first expert used on every input.

A file can produce a strictly positive gain only if at least one original error in it can be corrected by one of these experts. Let R be the count of files satisfying that criterion. Even an unconstrained row-by-row assignment can win at most R files. In that relaxation the exact bound is attained by keeping every correct reference answer and choosing a correct expert whenever one exists. This uses labels and is unavailable to a real router. The best possible equal-file gain in the relaxation is the mean of the correctable-error fractions, including files with none.

| Panel | Files with reference errors | Reference errors | Rows correctable by any expert | R | Actual file wins / losses |
|---|---:|---:|---:|---:|---:|
| A | 9 | 102 | 79 | 5 | 4 / 1 |
| B | 10 | 88 | 41 | 7 | 5 / 2 |
| Consumer | 7 | 137 | 75 | 6 | 6 / 1 |

For w wins and l losses, the directional upper tail among w+l signs is at least 2 to the power −w. Having the first w signs all positive is sufficient to reach w. The original four-comparison correction needs a tail at most 1/80, so at least seven winning files are necessary. A can have at most five and consumer at most six. B could reach seven with no losses under the label-informed relaxation. This supplies no implementable seven-file router.

With the same reference, a new expert family would have to raise the number of A files with at least one correctable error from five to at least seven. That is a necessary opportunity count. It cannot ensure generalization, the actual directional result, marginal gains or a successful A/B decision. Another calibration lock requires recomputation. These exposed labels must stay outside future training decisions about individual cases.

[The readback](ceiling.py) reconstructs the original control artifacts, checks association with the [exact model](research-model.json), scores only observed predictions through the ordinary assessor, and verifies this bound on 2,048 small assignments. It reproduces [the same counts](ceiling.json) against either checkout.

```sh
python3 -B ceiling.py --repo "$REPO" | cmp - ceiling.json
```
