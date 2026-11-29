# Archived development payment content bindings

The parent is `7b84a9b008bd8f2237b8b1edb086b88cbb14e050` (#1031).
This change repairs a Python archived-evidence reader. It does not alter a
native transaction, signature profile, monetary rule, owner or deployed state.

## Reproduced defect

In an isolated copy of the original Circuit capture, the unchanged reader
accepts a claimed fee of 1,000,000 development ledger units instead of 2,000
after reservation/current JSON and ordinary delivery hashes are rewritten.
All original reservation, delivery and arbitration signed bytes remain
unchanged. Its public v1 summary still says `VERIFIED` and
`native_development_fee_verified=true`. The new reader rejects the same copy.
The exact observation is in [OBSERVATION.json](OBSERVATION.json); original
failures, complete logs and actual tested sources are in
[validation-v1.tar.gz](validation-v1.tar.gz).

## Repair and scope

`scripts/dev_evaluation_payment.py` checks the existing bounded PNX1 envelope,
the original funded-contract and task identities, the original producer
claim/operation domains, and the exact reservation/delivery/arbitration
contents. The target-operation identity is not the reservation transaction ID.
The reader also reuses the existing economics field, observation, integer,
arbitrator, beneficiary, amount, source and anchor relationships. A newer
generation is not assumed to have a globally monotonic block height.

The public summary uses the fresh
`trnm.development-evaluation-public-summary.v2` namespace and says
`CONSISTENT_ARCHIVED_STATEMENTS`. Its whitelist exposes no private task,
payment-operation, amount, receipt or nested ledger material. Signature
verification, native replay, authenticated membership, consumer use, settlement
and consensus credit remain false. A regression deliberately alters signature
bytes and their transaction ID: structurally consistent bytes still confer no
signature or payment verification.

The wire grammar and contract hashes were independently compared with
`pon_wire.rs`, `funded_service_task_v1.rs` and the original
`native_task_operation_v2/circuit_evaluation.rs` producer. Three original paid
captures remain compatible. No retained BOUND paid capture was used or claimed.

## Actual validation

- The original 12 evaluation test methods pass after restoring the original
  missing catalog file in the sparse checkout. The initial missing-file error
  is retained; it was not treated as a product defect.
- The original development discovery command runs 72 methods: the 60 retained
  methods plus 12 new payment methods. All pass; wall time is 2.253591 seconds.
- The original metadata runner executes all 18 current and 113 frozen-source
  controls, with no omitted tests. All 131 pass.
- The current source reader verifies all 2,647 declared paths and retains HOLD
  and false qualification. Only the new sole-plan text's current byte identity
  and the corresponding two reader pins change. Frozen inputs, both path sets,
  the other 52 replacements, all 34 additions and qualification are unchanged.
- Project preflight passes for the original 26-package inventory. Rust sources
  and Cargo files are unchanged; no new native Rust execution is claimed here.

The original `chain-paired-acceptance.yml` discovery entry includes the new
tests. Its path filter now also follows the helper and its economics/native
reader dependencies. No test, source-integrity gate or refusal is removed.

## Reproduce

From this candidate checkout:

```bash
bash scripts/project-preflight.sh --audit
python3 -B -m unittest discover -s scripts -p 'test_dev_*.py' -v
python3 -B scripts/ci/pq_corpus_current_v2.py
python3 -B scripts/ci/run_pq_corpus_current_controls_v2.py --output /tmp/payment-current-controls.json
```

The last output path must be fresh and outside the source checkout. The
metadata reader's HOLD is intentional: source correspondence is not whole-chain
cryptographic, native-payment, learning-utility or production qualification.
