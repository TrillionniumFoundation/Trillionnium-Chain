# Replaying M16 candidate training

At commit `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`, the controlled producer completed. None of its three evaluation partitions passed the file-level gate. This folder tests the public producer behind M16.TrainCompatibleCandidate without changing the maturity registry, the model, or any acceptance rule.

## Reproduction

Run from this folder. The first command uses the Python standard library to check the retained aggregate and the capacity bound. The second command needs a local checkout at the exact commit with the public Git objects, NumPy and the original Python inputs. It creates only temporary files outside the checkout. No checkout operation or network access is required.

```bash
python3 -B verify.py
python3 -B verify.py --repo "$REPO"
```

The observed interpreter was Python 3.14.4 with NumPy 2.4.2, one OpenBLAS thread and one OMP thread. Replay requires the exact report, including rounded numerical diagnostics. A different CPU or numerical stack may change floating-point observations. Under the original detached checkout, the repository development preflight declined the branch. No source edit, product build, commit or deployment was attempted there.

## What was checked

The registry assigns this operation to the public model loop without an individual test selector. The earlier V5 studies focus on exposed history, model edits, transfers and local confirmation. This experiment starts from the public Git inventory and reconstructs the actual three-shard training, router and controls.

- The five partitions contain 1,057 training snippets, 151 calibration snippets, 230 and 244 evaluation snippets, and 338 consumer snippets. Every one of the ten pairs of partitions was disjoint by task ID, normalized source content, source file and exact feature vector. File disjointness cannot establish independent future performance.
- A separate process loads only training and calibration files. It implements inverse-class-frequency optimization with a different contraction order, forms router targets from calibration log probabilities and reconstructs all four deployable controls. All 3,855 candidate coordinates and 771 pooled coordinates matched. The selected control was mean_merge. The initial comparator mistake and its correction remain in `pilot-correction.json`.
- Two unmodified runs with process hash seeds 17 and 71 and one line-traced owner run agreed. The candidate was 14,002 bytes. Model, bundle, seed, five task files and numerical work output matched byte for byte. The other seven files matched after excluding measured durations. The public training contract establishes no physical training provenance or publication rights.
- The traced parent executed 8 seed steps, 120 router steps, and two 120-step pooled fits. Three separately traced original worker calls executed 120 updates each over 630, 494 and 624 rows. Their outputs matched the corresponding ordinary workers. The whole sequence accounts for 728 gradient steps and 482,040 example-steps. The second pooled call repeats 126,840 example-steps. Check neighboring-step coordinate differences in `checked.json`.
- No scores were used to select a step count. The local analysis plan preceded the scoring run, with prior public work known. Adjacent-step outputs are controls only.

| Split | Files | Candidate correct | Mean merge correct | Gains / losses | Files improved / regressed |
|---|---:|---:|---:|---:|---:|
| Evaluation A | 11 | 155 | 167 | 8 / 20 | 3 / 3 |
| Evaluation B | 11 | 169 | 178 | 3 / 12 | 1 / 4 |
| Consumer | 12 | 170 | 177 | 11 / 18 | 4 / 6 |

## Structural limit

All file-weighted deltas were negative. Independently, each group count fell below 20. Even comparing perfect predictions with consistently wrong predictions through the original assessment failed that minimum. This is an arithmetic upper control and contributes no measured performance.

The producer sorts paths within each of three classes, then assigns evaluation B to zero-based indices congruent to 2 modulo 10. A class supplying k positive such slots needs at least 10k−7 paths. To reach 20 slots across three classes therefore requires at least 179 paths. The current counts are 35, 21 and 46, totaling 102. Enumeration confirms the lower bound of 77 additional raw paths. A possible slot allocation is 63, 43 and 73. This bound alone does not provide valid new evidence. Files may yield no eligible snippets and reordering changes the split. Adding artificial files, merging exposed panels or relabeling previously seen data would not establish a future evaluation.

The source does not grant reward, ordinary product activation, independent administration, or a future-time claim. The same limitations apply here.
