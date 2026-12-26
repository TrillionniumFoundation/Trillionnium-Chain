# What happens when the control fails to track the task?

Across the [eight fixed scenarios](paired_replay_plan.md), all 1,024 untracked null trials enabled the direct orientation in every version. This violates the differential bias limit, deliberately. A control with a nominally known rate is useful only if it responds to the nuisance within the assumed tolerance. Independent verification of that condition is still required.

The [record](paired_replay.json) counts the full and 15 removal versions together. The count of unanimous decisions in a row may be below 1,024. One dissenting version suffices to break unanimity.

| Source | Unanimous direct | Unanimous inverse | Unanimous off | Mean pairs |
|---|---:|---:|---:|---:|
| Break-even | 0 | 0 | 1,024 | 229,035 |
| Inverse break-even | 0 | 0 | 1,024 | 229,035 |
| Strong | 1,024 | 0 | 0 | 93,802.5 |
| Inverse strong | 0 | 1,022 | 0 | 108,758.0 |
| Fair | 0 | 0 | 1,024 | 300 |
| Shift following prior observations | 1,024 | 0 | 0 | 90,303.75 |
| Untracked break-even | 1,024 | 0 | 0 | 76,717.5 |
| Ambiguous | 276 | 0 | 346 | 215,751.14 |

Both inverse strong disagreements were between off and inverse. The ambiguous distribution represents either of two incompatible worlds from the [identification proof](paired_control.md). In 402 of these trials the withdrawal choice can change the decision. No rule can infer which world generated these records.

The simulated block counts represent 1,068,751,755 pairs. They were sampled with floating-point multinomial probabilities and include no real user requests. Every fair trial ended at the first checkpoint. The empirical counts do not prove the rare-error guarantee. Only the analytical certificate states that guarantee under the specified conditional laws.

Two local runs agreed byte for byte. In the first 32 trials per scenario a separate scalar engine checked 144,576 transitions. The optional 4,048,128-byte trace is reproducible from this commit. It contains no identities, model parameters or text. After preflight run here with NumPy 2.3.5 and an unused trace filename.

~~~sh
python -B paired_replay.py "$TRACE" | cmp - paired_replay.json
python -B -m unittest test_persistent_sources test_paired_control test_paired_replay
~~~
