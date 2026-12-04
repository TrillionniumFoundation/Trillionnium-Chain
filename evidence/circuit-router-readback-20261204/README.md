# Circuit router readback and useful-learning boundary

## Source and result

This continuation starts at Chain PR #1062,
`efe83d0bc7b0d75c222760a248e23dec3e00f2b2`. The default branch inspected at
the start of the audit was `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`.
These are different source states. The original producer is Hepta
`e088eb8cded407557b7b22abbe4f7fabe72ef4a4`; its imported files are checked
against the original capture's `SOURCE.json`, not a newly invented manifest.

The previous reader accepted a valid graph ID even when the retained prompt
features, scores, tie winner and router operation counters did not follow the
frozen router. Ten new test methods produced 22 assertion failures on that
unchanged source. Both original capture arms and their four cold rows remain
readable after the repair.

The repaired reader independently derives the original signed SHA-256 lexical
features, checks the numeric score relation and winner, and recomputes declared
router operation counters. It loads no model and imports no archived code.
Near ties between distinct dot products with overlapping roundoff intervals are
refused as ambiguous. This is an explicit compatibility restriction on archived
numeric evidence, not a new consensus or payment rule.

## Numeric argument and limits

The original router uses binary64 features and a NumPy matrix-vector product.
Different valid reduction orders can give different last bits. An arbitrary
decimal tolerance would not justify a route winner. The new reader instead
represents every binary64 weight and feature exactly as a rational number.

For a row of width `n`, let `s = sum(w_i*x_i)` and
`A = sum(abs(w_i*x_i))` over these exact binary64 inputs. Let `m = 2*n`,
`u = 2^-53` and `eta = 2^-1074`. Under round-to-nearest binary64 arithmetic,
without overflow or flush-to-zero behavior, a conventional reduction using
each product once has the conservative envelope

```text
abs(observed - s) <= (m*u*A + m*eta) / (1 - m*u).
```

The relative part follows by composing at most `m` multiplication/addition
rounding factors and using `gamma_m = m*u/(1-m*u)`. The additive part bounds
at most `m` subnormal rounding contributions propagated by those factors.
The calculation of both sides in the reader uses exact rational arithmetic.
Absolute product sums above half the maximum binary64 value are refused to
keep the no-overflow premise explicit. Zero or one nonzero product has a
single known correctly rounded value and receives a singleton interval.

The declared winner must follow the producer's score ordering and lexical
graph-ID tie break. Its lower interval endpoint must exceed every distinct
competitor's upper endpoint. Equal product vectors with equal observed scores,
or equal singleton intervals, allow the original deterministic lexical tie.
Every other overlapping interval is rejected. A caller cannot select a more
favorable graph by inventing an apparently plausible last-bit perturbation.

Prompt length is bounded at 65,536 UTF-8 bytes and feature width at 8, 16, 32 or
64. The integer squared norm is checked to be at most `2^53`, so its reduction
is exact in binary64 before the original square-root and division operations.
Feature digests must match exactly. This reader assumes the same Python Unicode
lexical semantics and the usual binary64 square-root/division behavior; it is
not a proof for every NumPy/BLAS/CPU implementation or floating-point mode.
The finite compatibility experiment below tests the current environment only.

## Executed controls

| Observation | Actual result | Scope |
| --- | --- | --- |
| New router tests on unchanged parent | 10 methods, 22 expected assertion failures | Reproduces unchecked metadata and wrong-winner acceptance |
| First integrated repaired run | 53 methods, one error | The prior synthetic disconnected positive still declared the zero-router's connected tie winner; failure retained |
| Corrected positive fixture and final Circuit suite | 53 passed | Synthetic disconnected control now has frozen weights that actually select disconnected; assertion unchanged |
| Intake, payment and loop suites | 7 + 12 + 8 passed | 80 total retained/new methods; no skipped methods |
| Original producer numeric comparison | 256/256 accepted | 4 widths, 4 scales, 4 seeds, 4 prompts; six graphs per synthetic router |

The numeric comparison used Python 3.12.16 and NumPy 2.3.5, took approximately
0.612 wall seconds and 0.830 process CPU seconds, and made **zero model calls,
zero teacher calls and zero training steps**. The report retains every selected
graph, score vector and feature digest. CPU includes the process's native
threads; the reported CPU and wall clocks are not an end-to-end training cost.
The initial sparse-checkout test attempt also lacked one existing preflight
fixture; materializing its unchanged tracked bytes resolved that input error.
It was not a source defect and is not counted as a successful execution.

Reproduce after providing the original Hepta source directory:

```bash
python3 -m unittest discover -s scripts -p 'test_dev_circuit_evaluation.py' -v
python3 -m unittest discover -s scripts -p 'test_dev_intake_evaluation.py' -v
python3 -m unittest discover -s scripts -p 'test_dev_evaluation_payment.py' -v
python3 -m unittest discover -s scripts -p 'test_dev_loop_identity.py' -v
python3 evidence/circuit-router-readback-20261204/replay_numeric.py --producer-scripts /exact/hepta/scripts
```

See [parent red results](parent-red.log.gz), [final tests on the parent](parent-red-final-tests.log.gz), [retained integrated failure](first-integrated-run.log.gz),
[final Circuit results](integrated-green.log.gz), [intake](intake-green.log.gz),
[payment](payment-green.log.gz), [loop](loop-green.log.gz), and
[numeric observations](numeric-compatibility.json). Logs are losslessly gzip-compressed; their uncompressed hashes are retained. `SOURCE_REVIEW.json` binds
the changed source, original capture bytes, and these actual observations.

## Chain audit: capability versus useful-learning claim

The repository inventory covers the 26 declared workspace packages. This audit
then follows the work, model-evidence, source-composition, task-window,
Cell-adoption, learning-join and paid-evaluation paths. It is not a new execution
of all Rust tests or a line-by-line security review of every historical artifact.

| Existing boundary | What the inspected code establishes | Still unproved |
| --- | --- | --- |
| `trnm-crypto-primitives/src/pon_work.rs` | Challenge/work statement checks and full transcript recomputation | Independent demand, learning benefit and an adversarial strategy lower bound |
| `trnm-mvcc-fee/src/model_evidence_v3.rs` | Fixed public retrospective integer-model evaluation | Prospective task gain or general foundation-model quality |
| `trnm-mvcc-fee/src/model_source_composition_v6.rs` | Complete parent-relative aggregation and known-source omission/partition checks | Discovery of hidden common control; a universal Sybil or coalition bound |
| `trnm-mvcc-fee/src/model_task_windows_v1.rs` | Bounded owner-signed task windows, content hashes, no exact repeated content | Truthful labels, independent evaluators or an unexposed future test distribution |
| `trnm-data-availability/src/cell/adoption_boundary.rs` | Fixed executable pins, allowed model-data roles and finite payload budget | Authenticated host execution or actual final consumer use |
| `scripts/cell_learning_business_economics.py` | Native development contract/payment statement consistency | External revenue, complete physical cost or improvement-reward authority |

The native model-evidence and source-composition code explicitly retains false
prospective/independence flags. The source/payee map is a declared assumption,
not an anonymous-user identity oracle. An artifact hash or model-serving fee
cannot replace an independently measured new-task gain. The repaired Circuit
reader still grants no payment, adoption, consensus weight or execution authority.

The next useful-learning acceptance must bind one frozen parent/candidate,
authorized source exposure, router/runtime, independent later-user tasks,
retention panel and full resource accounting. It must demonstrate that a learned
Circuit beats a fixed graph and single-model alternatives under equal total
work, then load the same accepted bytes through the ordinary cold/adopt/FinalUse
owner. HIA can make numeric execution and state ownership more explicit; it does
not supply missing independent data or a usefulness proof. The repair in this
directory closes one archive-consistency gap only. All model-benefit,
production-consensus, economic and independent-user gates remain open.
