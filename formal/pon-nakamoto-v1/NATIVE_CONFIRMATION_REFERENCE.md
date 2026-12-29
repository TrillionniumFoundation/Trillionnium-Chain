# Local confirmation reference for finite participation records

The finite participation checker accepts a declared initial score. This optional
adapter derives that scalar from an existing installed-policy confirmation and
an active-chain snapshot. It does not modify a node, the checker, the installed
policy or any qualification result.

Use a trusted, already verified native observation and a matching consistent
read-only ledger copy. Keep identifiers, publication generation and transaction
identity attached to the source record. Use a read transaction for the complete
lookup. A private copy of the local ledger is sufficient. Do not expose ledger
files through the model report.

```python
from native_confirmation_reference import active_segment, anchored_document, reference
from dynamic_participation_v1 import audit_dynamic_participation

db.execute("BEGIN")
try:
    segment = active_segment(db, observation)
finally:
    db.rollback()
accounting = reference(observation, segment)
model = anchored_document(declarations, observation, segment)
report = audit_dynamic_participation(model)
```

The caller supplies a complete model document with an empty or matching
`initial.reference_score`. Only that field is filled. In particular, native
publication generation does not identify a participant session. A native wall
clock does not supply model ticks. Membership, current views, clocks, delivery,
and lifecycle assumptions remain separately declared.

For a fixed active path, let P, B and T be the recorded cumulative scores of
the inclusion parent, inclusion block and observed tip. The included increment
is B−P, observed successor work is T−B, the confirmed segment score is T−P,
and the reference score is T. The installed six-successor and six-times-work
conditions are checked jointly using the observed fields. Therefore T−P is at
least seven times B−P. These quantities can differ even when all gates hold.
The test uses scores 9, 13 and 37 so the distinction is visible.

The adapter trusts prior validation of the blocks, transaction membership,
target-derived increments, policy identity and complete observation. It does
not revalidate packets, establish maximum-view eligibility, calibrate deployment
parameters, issue finality or grant execution authority.

Run the standalone positive check with Python 3.10 or later.

```sh
python3 -ISBO formal/pon-nakamoto-v1/test_native_confirmation_reference.py
```
