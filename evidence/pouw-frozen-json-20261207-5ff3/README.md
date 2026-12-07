# Frozen paired evaluation JSON identity

The parent candidate `4023a05c180a9913d6fe99de18db20a387019e39` compared
the frozen parent, candidate, retention tasks and timeout with Python container
equality in both `dev_circuit_evaluation.check_inputs` and
`dev_loop_identity.validate`. Python treats `True == 1`, `False == 0` and
`1 == 1.0` as true. The existing canonical JSON commitments and JSON answer
grader distinguish these representations. A newly rehashed request could
therefore retain a structurally different reference answer while passing the
frozen-contract relation.

The implementation now compares the existing canonical JSON bytes for these
four fields. It preserves key-order independence and the exact original JSON
representation, including signed zero. It introduces no new serialization
format, signed domain, stored schema, reward, budget or qualification threshold.
Historical self-consistent admissions remain historical admissions.

## Executed controls

The original implementation was exercised with six new test methods. They
produced 19 expected assertion failures, including ordinary and Circuit model
inputs, nested retention references, the bound loop, and the full retained
development archive. In the latter, changing frozen timeout `90` to `90.0`
and recomputing the untrusted archive commitments was accepted by the old
readback. These mutations keep the original now-invalid signatures and do not
constitute valid native transactions.

The changed implementation passed 117 methods with no errors, failures or
skips across the Circuit, intake, payment, loop and new frozen identity suites.
The fresh run reported 0.961 seconds. The new prepare-path control confirms
that a changed reference is refused before a source snapshot or admission or
publication is written. Original archive controls remain accepted in their
existing engineering scope. Project preflight and `git diff --check` passed.

```bash
bash scripts/project-preflight.sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts python3 -m unittest \
  test_dev_frozen_evaluation_identity test_dev_circuit_evaluation \
  test_dev_intake_evaluation test_dev_evaluation_payment test_dev_loop_identity -v
git diff --check
```

[RESULT.json](RESULT.json) binds the actual source and test bytes, parent SHA,
commands and logs. [parent-red.log](parent-red.log) and
[fixed-green.log](fixed-green.log) are the new execution's original outputs.
The earlier cloud run also observed 19 expected failures and 117 passes
(0.767 seconds), but its temporary filesystem was reset before publication.
Its original log bytes are unavailable. The exact source patches were restored
from the tool history onto the re-fetched parent and the tests rerun; these new
logs are not represented as the earlier run.

[INVENTORY.json](INVENTORY.json) records the freshly queried branch heads and
complete candidate path counts. This was a focused manual review of learning,
Cell, Circuit, lifecycle and service-settlement paths. Complete path inventory
does not mean every source line or historical branch was manually audited.

## Remaining system boundaries

The fix closes one frozen-evaluation integrity defect. It executes no model,
training update or native payment. Original-owner provenance, source grants,
independent outcome, runtime adoption, FinalUse and held-out cross-user utility
remain necessary. The inspected Chain truth configuration has no active
production consensus and its 13 joint consensus obligations remain open.
Retained evidence alone cannot authorize learning rewards or consensus credit.
