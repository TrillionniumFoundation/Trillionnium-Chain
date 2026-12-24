# Private, ingress-read and replacement Worker qualification

The complete r2 gate passed for reference `005bd4e0a95346eada867971e2f99befa71c3b0b` and its actual selected
child `2a55dee596c95a1d822b0c7ed92724c7e169055d`. The [exact-pair receipt](005-qualified-source-pair.json)
binds the byte-preserved [complete result](005-complete-worker-result.json.xz).

The reference executed all 390 Worker tests; the candidate executed all 412.
Both five-test integration suites passed in each source domain. Every original
test name was retained and all 22 additions passed. Both full workspace
formatting checks and strict all-target Worker Clippy checks passed. The locked
28-package graph and all 157 registry source identities remained unchanged.

The selected source changes comprise 13 source files and eight artifacts:
four exact modifications and seventeen additions. Its inverse recovers the
four original Worker files. The actual native package has 29 objects and 74
globals across the separate private, ingress-read and replacement owners.

The derived journal keeps the original physical journal byte-for-byte intact.
The Serialize import, encode function and replace function have the same
reference-or-test cfg. Original journal tests remain compiled; no lint allowance
was added. This is the source correction qualified by the r2 pair.

The earlier [failed source pair](b97-failed-source-pair.json),
[complete failed result](b97-complete-worker-failure.json.xz) and
[original Clippy stream](b97-strict-clippy.stderr.xz) retain their original bytes.
Their FAIL is not converted into a pass by this later result.

These receipts qualify only the recorded pair. The documentation commit that
archives them has not executed a new Worker runtime. The two-owner source
carrier has its own separate pair and scope. No whole-Worker or whole-chain
native claim, Rust package retirement or production activation follows.

The [publication observation](005-publish-observation.json) records ordinary
fast-forward publication through ProfHepta. The previous HTTP 408 is retained.
The repository-wide Markdown check remains BLOCKED while the tracked historical
documentation target is materialized; its original checker remains unchanged.
The receipt preserves the reported exact path. That separate gate remains open.

See the [source contract](../../platform/worker_ingress_consumer_v2/README.md).
