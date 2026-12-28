# Finite-cohort conditional evaluation and batch coordination

This additive research package preserves two original exact-arithmetic studies and their full parameter rows. It gives a concrete conditional template for evaluating a fixed finite cohort, and separates record-computation cost from sequential batch-coordination rounds.

The single-record study was frozen and executed once. The separately frozen batch followup was executed once after observing the first study's aggregate result. Publication does not rerun either study. The package retains their original source, preregistrations, execution receipts, stdout/stderr, exact results, clarification and descriptive cost derivation.

The complete Chinese explanation is `finite-cohort-batch-v1/REPORT_ZH.md` inside the [evidence archive](evidence-v3.zip). The [artifact manifest](artifact-manifest.json) binds every public input.

Scope: fixed bounded scores, an explicitly frozen candidate/baseline/cohort, conditional uniform sampling without replacement, predictable bets and complete batches. The target is the declared finite cohort mean. No real model, GPU, WAN, randomness-owner, dataset-authenticity, native HIA, production RiskTicket or final-use execution is established.

Counts are distinct: 8,188 ordered binary sequences in the single-record study; 4,096 in the batch followup, overlapping the N=12 subset. Batch policy/threshold/size combinations produce 65,536 path configurations, not 65,536 different datasets. Full false-positive probabilities and stopped expectations use exact rational arithmetic. The reported local Python runtime is not application throughput.

All existing native code, lockfiles, previous research archives, qualification flags and required source roster are retained. This package grants no authority and activates no protocol.
