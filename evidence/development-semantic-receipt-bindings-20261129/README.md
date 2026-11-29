# Semantic receipt source and scope binding

Parent: `86a222a1934da230228b06388020ac9535e87c7a` (PR #1034).

The archived Circuit reader accepted four inconsistent variants of the original
candidate receipt after its ordinary receipt hash was recomputed. A variant
could replace the JSON verifier's `data.py` identity with the package's
`paired_cold.py` identity, set either `production_eligible` or
`student_execution_claimed` to true, or add `consensus_credit_authorized=true`.
Each returned `(success=True, answers_regraded=True)` from `score_receipt`.

The correction retains source paths instead of reducing the package inventory
to an unordered set of hashes. The existing `json_artifact/1` registration
belongs to `data.py`. Semantic receipts now require exactly the original
producer's fields and false scope flags. Duplicate source paths are rejected.
Historical custom verifier receipts remain reported outcomes with
`answers_regraded=False`; no unsupported verifier is treated as replayed.

The original three paid development captures remain valid. The existing
`python -B -m unittest discover -s scripts -p 'test_dev*.py' -v` entry executes
79 methods successfully (72 retained and seven new), reported time 2.274 s.
The complete stderr includes the original process-control suite's ResourceWarning
and is retained without filtering. `project-preflight.sh` passes for 26 packages.
The separate native-export reader suite passes 26 methods in 0.079 s after
restoring the exact original fixture files omitted from the compact checkout.
Its initial `FileNotFoundError`, before any test method ran, and the successful
readback log are both retained. These are Python checks of retained native
exports; they do not rerun their original Rust owners.

`OBSERVATION.json` records the original and repaired four-variant outcomes,
source and capture SHA-256 identities, validation scope, and false qualification
fields. The receipt-level attack reproduction is an archived reader check. It
does not demonstrate a successful settlement attack. No transaction was sent,
no native ledger was changed, and no Rust test execution is claimed. Public
payment, membership, consumer-use, reward and production flags remain false.

The sole development plan and its current/frozen source mappings are unchanged.
This evidence records the reader correction rather than a new system plan.
