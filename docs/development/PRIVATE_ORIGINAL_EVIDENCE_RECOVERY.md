# Exact private recovery of historical original evidence

The public evidence projection remains unchanged. The fixed metadata plan
contains only paths and original/projected SHA-256 commitments already used
by the current repository. It contains no original payload or new original
blob pointer. The recovery reader uses the immutable existing main ancestor
and verifies Git blob identity and the exact prior original SHA-256 before
writing a new private root. Missing or ambiguous candidate objects fail
closed; the reader never fetches them itself.

Only use these commands on an authorized trusted private machine, never on an
untrusted pull-request runner. The original verifier and public projection
checks remain independently required.

```sh
python3 scripts/ci/recover_private_original_payloads.py \
  --repo /absolute/private/repository \
  --plan config/pon/private-original-recovery-metadata-v1.json \
  --output-parent /absolute/private/output-parent
python3 scripts/ci/stage_private_evidence_overlay.py \
  --public-root /absolute/clean/current/source \
  --private-overlay /absolute/disposable/private/checkout \
  --recovered-root /absolute/owned/private/recovery \
  --expected-head FULL_REVIEWED_HEAD --expected-tree FULL_REVIEWED_TREE \
  --plan config/pon/private-original-recovery-metadata-v1.json
```

The overlay caller must preserve a separate clean reviewed public checkout,
never export the private overlay or raw verifier output, and discard the
owned disposable checkout after execution. The original straight-line
external-evidence lane and hosted required CI are not modified or promoted.
Run the two additive synthetic test modules directly for safety-boundary
controls. Private recovery or private verification is not hosted CI,
current native requalification, or production activation.
