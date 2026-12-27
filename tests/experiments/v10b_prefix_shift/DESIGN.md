# Source-only threshold for a file-stream decision

This is a follow-up after the exposed transfer_guard results. We know that the six-cell file rule failed to beat raw matched inference on the 29-file panel and that the old reference transferred better. The follow-up is retrospective, even though all numerical thresholds come only from source data. No target label or inferred file class enters the calculation.

## Decisions to fix before the readback

Use the same six first-input cells as the previous study. Compute the center q from the distribution of calibration files across cells. For each trial, use the existing deterministic file-fold procedure on that trial's fitting rows only. Take the maximum total variation distance between any of those five fitting subgroups and q. This is the rejection threshold. Use the final trial matrices for these source features, even on the fitting subgroups. This is an engineering comparison against in-sample variation. It gives no confidence guarantee.

The candidate is the original matched single with running class scores. The primary fallback is the same model with no accumulation. The primary transfer outcome is the difference from always using that raw model. For extra context separately compare defaulting to the old calibration-locked static E3 reference and to that reference with its own running class scores. Both alternatives were identified after the previous observations. Do not select among them using the new scores.

Use the first twenty distinct file openings in archive order as a pilot. Twenty is a fixed development workload size. It does not transfer the E3 acceptance test to the application. Count cells using only these first vectors. If their total variation from q exceeds the frozen threshold, keep the fallback. Otherwise enable the candidate.

* The primary online service uses the fallback on all pilot files and the selected policy for subsequent file openings. Never change a pilot receipt or a decision within a file. If fewer than twenty files arrive, keep the fallback.
* A separate buffered comparison waits to commit any decision until twenty first vectors have arrived and applies the decision to all files. Count the waiting requests and pending input bytes at that boundary for contiguous archived arrivals. State the need for a caller that can supply inputs independently of responses.
* A separate whole-panel diagnostic uses all first vectors for the same threshold. It is unavailable to a prefix-only caller. No full-file history or class label is used.

Observe each held trial, A, B, consumer and transfer separately. Retain the actual order results, and additionally enumerate the set of possible pilot cell counts for arbitrary file order. For each action and each fallback, report the exact range of equal-file accuracy and the exact mean under a uniformly random file permutation as a mathematical comparison only. This is no model of deployment traffic. Keep all 150 held files and all transfer files in each denominator. No new artifact, E3 score or gate change is allowed.
