# Local PN5 receipt accounting

This optional reader extends [the declaration checks](PN5.md) with a second pass over local objects. It cannot deploy a node, grant permission, certify operator independence or qualify a network. All release and acceptance flags remain false even if the process exits successfully. No remote service is contacted.

## Run

With Python 3.10 or newer, run the preflight and tests from the project root.

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest discover -s scripts/cell_transition -p 'test_check_pn5*.py'
python3 -B -O -m unittest discover -s scripts/cell_transition -p 'test_check_pn5*.py'
python3 -B scripts/cell_transition/check_pn5_receipts.py \
    manifest.json observations.jsonl sidecar.json registration.json journal.json \
    --registration-sha256 "$RETAINED_REGISTRATION_SHA256" --objects "$OBJECTS"
```

Provide local objects under their lowercase raw SHA-256 filenames. The size limit per object is the existing reader's 64 MiB. Obtain the registration digest from independent custody before the campaign. Computing it from the completed run does not establish prior registration. Exit 0 means the local checks passed. Exit 2 means malformed input or unsatisfied checks. The tests use synthetic inputs only.

## Registration and evidence

The manifest, JSONL terminal rows and sidecar use the formats accepted by [check_pn5.py](check_pn5.py). The following records use separate local schemas. Use the project canonical digest for structured bindings and a raw-byte digest to locate objects. See the [synthetic tests](test_check_pn5_receipts.py) for the precise field sets.

1. Bind the manifest to the profile, then bind the profile to the registration body. The body uses `local-pn5-campaign-v1` and lists the exact three operators, the maximum sampling gap in milliseconds and the repair and recovery request pairs. Keep the same operator and effect across each pair. The recovery must be scheduled later in reconcile mode.
2. The registration contains this body and the three grant object references keyed by operator. Each `local-pn5-grant-v1` binds the body digest, operator, subject, custodian, scope, authorization bytes, issuance time and period of validity. The time range must cover the campaign. Custodians, authorization references and external attestation references must be distinct.
3. Supply the profile's qualification objects. `local-pn5-storage-v1` declares a shared base and two versions. Include the two manifest objects and distinct dependency identifiers. Check timely retrieval and repair for both versions at each registered operator. A successful repair must include the fixed triple in its complete replicas.
4. Each monitoring receipt points to a `local-pn5-monitor-v1` record. Bind the registration digest and operator to strictly increasing Unix millisecond samples. Reject excessive gaps. Credit only sampled intervals within the declared envelope. Check continuous coverage by the registered triple and a measured request-start span of at least 72 hours for each operator and cohort.
5. The journal is a JSON array of references to `local-pn5-event-v1` objects. Each associates a registration, scheduled request, operation digest, time and state. Preserve unfinished work and interruptions. A later reconciliation requires the scheduled target receipt and the same effect. Successful reconciliation never credits the original request retroactively.

## Interpreting totals

Both passes keep the original schedule. The first uses all declared rows. The second counts terminal rows and pressure observations with matching objects and monitoring intervals backed by samples. Missing objects prevent local success. A lower reported cost after excluding unsupported rows does not establish a saving.

If N requests were scheduled, R have terminal reports and T were timely and successful, then N − T = (R − T) + (N − R). Report incomplete, interrupted and missing requests separately. Include both the original failure and the later reconciliation in the denominator.

Independent reviewers still need to validate signatures, actual control, clock provenance, source and build provenance, receipt semantics, the underlying model bytes, custody, renewal, restart and real network duration. A matching digest establishes only the bytes checked. An erasure-coded union cannot substitute for three complete replicas.
