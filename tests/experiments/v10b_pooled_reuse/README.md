# Reusing the frozen pooled control in the public M16 loop

The original experiment fits the same pooled matrix twice. Reusing the frozen matrix saved 126,840 example updates on the fixed input. It preserved every observed prediction and eligibility decision. The measured end-to-end CPU benefit was small and elapsed-time improvement was inconsistent.

This is an offline experiment against public Chain revision `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The checkout stayed read-only. Preflight rejected a detached checkout for development, so both programs ran from isolated copies with outputs outside the checkout. No development branch, upstream file, activation flag or ledger was changed.

## Scope of the change

- `PROTOCOL.json` fixes the comparison and order. `compare.py` verifies the original source and creates A and B under a fresh output directory. A is byte-identical to `formal/pon-nakamoto-v1/experiments/model_loop.py`.
- Both programs construct the same candidate, fit the pooled baseline from training data at line 147, select the reference on calibration, freeze the bundle, verify it and execute all three evaluations. The inputs include 1,057 training tasks and 151 calibration tasks. No evaluation result determines a model, a control or a budget.
- B changes only the repeated pooled fit at original line 160. It reads the verified pooled base, compares it to the first fit, marks the resulting array read-only and uses it in the original post-evaluation scoring loop. The verifier rejects a difference. The line replacement is reversed in memory and checked against the original bytes.
- The fit is deterministic on the observed inputs. The full-strength comparator remains a separately fitted model with its own training rows and calibration rule. Its training data overlaps the candidate training data by design. Reuse removes one repeated computation. A repeat of the same optimizer on identical data would give no new independent sample. Reuse would lose the ability to compare a separate fresh fit if that were required. The original second fit only supplied a reported count.
- `diagnostic.py` runs an additional untimed control in separate processes. It traces line 63 in the owner, explicitly replays each training worker under the same trace and verifies its output against that owner's worker receipt. Worker counts in `trace.json` come from these matching replays. No diagnostic is included in the timed comparison. The two original pooled calls matched in ordered input fingerprint, starting state, step count and all quantized coordinates. A executed 728 gradient steps across owner and workers, B executed 608. The corresponding example counts summed over steps were 482,040 and 355,200. This weighting counts an example once per gradient update, independent of process and class. It omits evaluation and other work.
- `reference_fit.py` is the previously checked independent optimizer. It only reads training and calibration files. It uses a different contraction order and independent router targets derived from calibration log probabilities. Both arms matched all 3,855 candidate integers, 771 pooled integers, effective weights of all four deployed controls, their exact calibration macro scores and the selected reference. A second integer implementation of pooled inference reproduced all three totals. These checks do not establish independent evaluators, administrative separation, future performance or a general floating-point equivalence theorem.

## Preserved decisions and cost fields

The control selected before evaluation was `mean_merge` throughout. Choosing a different control by the evaluation scores would change the comparison. Both arms preserve the original thresholds. All three partitions were previously seen in exploration. Public reward eligibility and production activation stayed false.

| Partition | Rows | Candidate correct | Selected control correct | Pooled correct |
|---|---:|---:|---:|---:|
| Evaluation A | 230 | 155 | 167 | 165 |
| Evaluation B | 244 | 169 | 178 | 174 |
| Consumer | 338 | 170 | 177 | 179 |

Across 18 executions, the five task files, base, model, evaluation bundle and numerical work file matched byte for byte. Each of the other seven files had 18 distinct raw hashes. These files comprise three worker receipts, three evaluation receipts and the report. `verify.py --raw` rechecked all 288 files and 18 standard outputs. It separately reconciled each timer with the record and masked only 180 timer values in the files and 72 on standard output. All remaining bytes then matched, including formatting and field order. A second check recomputed the normalized JSON hashes against a previously obtained independent run. `receipt_check.json` records these comparisons. The unmodified timing values and raw file roots remain distinct in `observed.json`.

The timing fields are `duration_seconds`, `end_to_end_seconds` and the matching top-level `elapsed` on standard output. Equality after excluding timers cannot establish equal CPU cost, billing, network cost, energy, or assent to a changed schedule. Any cost-sensitive decision requires a fresh measurement of its own inputs.

## Paired timing

One BA warmup pair was kept separate. The eight measured pairs were AB, BA, BA, AB, BA, AB, AB, BA. Each run used a fresh Python process and a new output directory. Hash seeds matched within pairs. BLAS, OpenMP and MKL thread limits were 1. The external wall clock covers the subprocess invocation including startup, waited workers and file I/O. CPU time sums user and system changes reported by Linux `RUSAGE_CHILDREN` including waited descendants. Parent-side comparison and hashing are excluded. The machine was shared, with no isolation from competing load or cache effects. All measured pairs are included.

| Metric | A median | B median | Median paired saving | Median percentage saved | B faster | Total saving |
|---|---:|---:|---:|---:|---:|---:|
| CPU | 2209.374 ms | 2159.608 ms | 43.101 ms | 1.95674% | 7/8 | 1.81537% |
| Wall | 2267.457 ms | 2217.540 ms | 25.096 ms | 1.10666% | 4/8 | 0.30513% |

Each paired percentage is 100 times (A − B) / A. CPU savings ranged from −1.39107% to 3.96589%. Wall savings ranged from −8.78208% to 4.41575%. The total elapsed saving was −0.51046% in AB and 1.13003% in BA. A 26.31317% change in training example updates does not predict a comparable throughput change. There is no basis for a stable wall-time speedup claim.

## Reproduction

The included records are compact. The standard-library checks recompute the timing summary and trace arithmetic without a checkout or NumPy. They do not reconstruct the raw files. Run from this folder with Python 3.10 or newer on Linux.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B summarize.py | cmp - summary.json
```

For a full replay set `REPO` to an exact local public checkout with all required Git objects, Python and NumPy already available. The recorded environment used Python 3.14.4 and NumPy 2.4.2. Use a fresh directory outside the checkout for scratch space. Git lazy fetch and Git transport are disabled. No network access is required. Preserve the printed path for reviewing all timed outputs. A replay will have new times and raw receipt hashes.

```sh
set -eu
scratch=$(mktemp -d)
printf '%s\n' "$scratch"
python3 -B diagnostic.py --repo "$REPO" > "$scratch/trace.json"
cmp "$scratch/trace.json" trace.json
python3 -B compare.py --repo "$REPO" --output "$scratch/raw" > "$scratch/rerun.json"
python3 -B verify.py --record "$scratch/rerun.json" --raw "$scratch/raw"
python3 -B summarize.py "$scratch/rerun.json"
```

A different floating-point runtime can change diagnostics or quantization. A comparison failure is evidence to investigate. The programs keep the original checks in force. The experiment gives a bounded implementation option for the pinned public model loop. It provides no release authorization or real-world quality result.
