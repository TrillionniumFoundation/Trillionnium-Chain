# Paired evaluation cost readback consistency

Base: `1f2216ba2cff9de64fd79f1c480587fd7c93a978` (learning PR #1056).

The old Python reader accepted cost summaries whose evaluated example count
contradicted the original admission, and Circuit call/token totals that contradicted
the original result. The new checks enforce those already-produced relations.
No producer, schema, signed domain, payment arithmetic or CPU allowance changes.

## Executed controls

- `old-reader-counterexamples.log.gz`: the original 21 methods pass; three added
  methods produce 22 failed subcases because the old reader accepts the synthetic
  inconsistent archives. No native signature is created or verified by these tests.
- `repaired-targeted.log`: 24 methods pass, including all original controls.
- `full-development-first.log`: 138 methods executed; 137 pass and one errors
  because the sparse checkout lacks the original historical ZIP.
- `full-development-hydrated.log`: all 138 methods pass after restoring the same
  Git-pinned ZIP. The missing-fixture observation is retained.

The executed local commands were:

```sh
python -B -m unittest discover -s scripts -p test_dev_circuit_evaluation.py -v
python -B -m unittest discover -s scripts -p 'test_dev_*.py' -v
python -B -m unittest discover -s scripts/ci -p test_pq_corpus_current_v2.py -v
python -B scripts/refresh_distributed_source_inventory.py --check
python -B scripts/ci/check_repository.py
python -B scripts/ci/pq_corpus_current_v2.py
```

The 18 current-source negative controls pass. The distributed source inventory
matches. Repository checking passes with 26 packages, 1,643 Rust sources and
6,648 local Markdown links. Earlier missing-link and missing-manifest observations
are retained. Restoring missing fixtures copies the exact Git-pinned bytes;
no historical receipt or frozen source is rewritten.

On the configured `ai395` host, locked offline Cargo metadata and all-workspace
format checking pass. Strict all-workspace/all-targets/all-features Clippy passes
after restoring the pinned `formal` and PFT include fixtures. The first two
missing-fixture failures remain in the native logs. `native-first-results.json`
and `native-clippy-final.json` record the actual commands and exit statuses.
The final Clippy receipt binds the unchanged Cargo manifests/lock and the two
changed Python files by SHA256. Rust source is unchanged by this repair.

Durable validation jobs:

- `1a23506ae7b-50d7-1b47`: metadata and formatting pass; Clippy lacks formal fixtures.
- `1a2350ad220-50d7-1b97`: Clippy lacks PFT include fixtures.
- `1a2350c5208-50d7-1bb0`: complete fixture Clippy pass.

The current-source correspondence check covers its declared 2,647 paths and
continues to return the original qualification HOLD. This is not a whole-source
security audit or an acceptance certificate.

These are structural readback checks. Hash and wire consistency does not establish
real execution, provenance, current payment authority or complete physical cost.
The original authority false fields and production HOLD remain unchanged.

The compressed original counterexample log preserves the test runner bytes,
including its trailing spaces. Decompressed SHA256:
`ab12b632b23b518b6c14c3e9e6ae86987af8af39bd51a92b689517c690e960a9`.
