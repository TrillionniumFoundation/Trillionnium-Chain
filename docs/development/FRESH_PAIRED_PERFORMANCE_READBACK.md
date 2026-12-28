# Fresh paired semantic performance readback

The exact data-only `semantic_sources`, `score_receipt` and `paired_performance`
functions from `scripts/dev_circuit_evaluation.py` at
`d64c2dc9a0e846d02fbd7c4d55823dbad82f596b` are admitted as a separate
read-only module, not as a replacement for the current funded evaluator or
an extension of historical execution authority.

Run `python3 -B -m unittest discover -s scripts -p test_dev_paired_performance_fresh.py`.
The fresh synthetic controls exercise exact cold-row/digest linkage,
independent JSON semantic replay, source-path binding, repeated effective
inputs, result counts and authority refusals. Their PIDs are deliberately
fixture values, not live process or payment receipts. No production or
historical qualification is asserted.
