# Complete declared-source revocation: finite research model

This separate research namespace models a complete immutable provenance DAG,
multi-parent dependencies, exact reverse indexes, monotonic withdrawal frontiers,
future admission, and a chain view that cannot rewind local withdrawal history.
It does not change a production owner, CURRENT, FinalUse, deployed state or keys.

[DESIGN_AND_PROOF.md](DESIGN_AND_PROOF.md) states the assumptions and conditional
soundness/completeness, termination and monotonicity arguments. These are written
mathematical arguments, not a machine-checked proof. The implementation only
knows declared provenance; it cannot discover undisclosed training sources.

## Original exact computation scope and current source-only recovery

The five computation modules and the self-contained CPU capsule are the exact
bytes used in the retained Colab execution. The capsule is 66,307 bytes with
SHA-256 `ec91b01ffd8f1980d9537e5a902504cd39c897d8de2456a54ae6d52a1285fa95`.
Repository documentation and read-only evidence checks are separate additions;
they do not retroactively turn that execution into a full repository CI run.
The current source-only recovery keeps the five computation modules, capsule,
manifest, schema, and historical read-only verifier byte-identical. The retained
Colab report and provider receipts are not restored in the current tree. The
original four metadata controls instead accept an explicitly supplied, genuinely
new finite validation record after checking its exact source and complete plan.

- `revocation_model.py`: immutable manifests, complete indexes, prefix frontiers
  and state transitions. The input manifest graph is validated in full.
- `oracle.py`: independent repeated-ancestry and linear parent-traversal oracles.
- `test_revocation_model.py`: ordinary finite graphs and fixed-seed DAG checks.
- `benchmark_model.py`: CPU closure measurements including the linear baseline,
  index construction and complete index validation costs.
- `run_validation.py`: test denominators, raw timing arrays, seeds and source hashes.
- `reference-model.schema.json`: syntax only; semantic checks remain in Python.
- `build_cloud_task.py`, `cloud_task.py`, `capsule_manifest.json`: reproducible
  finite CPU capsule and its exact source identities.
- `check_finite_record.py`: verifies a newly generated result's full finite plan.
- `test_finite_record_metadata.py`: four separate metadata controls; these are
  not added to the historical 39-method model-run denominator.
- `verify_retained_colab_v1.py`: reads the original collected cloud evidence;
  it never starts, collects, releases or controls a remote runtime.

Requires Python 3.10+ and the standard library. No accelerator, package install,
network request, credentials or artificial waiting period is needed.

```sh
python3 -B formal/source-revocation-dag-v1/run_validation.py --output /tmp/NEW_REVOCATION_RUN
python3 -B formal/source-revocation-dag-v1/check_finite_record.py /tmp/NEW_REVOCATION_RUN/validation.json
TRNM_REVOCATION_CURRENT_RECORD=/tmp/NEW_REVOCATION_RUN/validation.json \
  python3 -B formal/source-revocation-dag-v1/test_finite_record_metadata.py -v
```

Use a fresh output path. A later source revision requires its own execution;
the fixed capsule cannot qualify different computation modules. The historical
`verify_retained_colab_v1.py` remains an unchanged, read-only verifier for the
original retained inputs. That independent historical-input path is **HOLD**
when those inputs are absent; a new local run is not a substitute for it.

## Actual retained observations

The [historical Colab record at the original source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/06c342dfcc1925c3d2d02bb9ba3cd71cc998bb93/evidence/system-audit-20261210-ccee9c/revocation-dag-colab-v1)
recorded 39/39 unit methods, 128 DAGs, 1,536 matches against each of two independent
oracles, and 1,536 monotonicity checks. All 18 benchmark configurations, 54 measured
comparisons and 18 warmups matched both oracles. The runtime channel recorded
successful computation, collection and release of the one owned runtime.

This is a finite reference-model result. It does not qualify a durable production
writer, independent rollback-resistant frontier, authenticated notices, real model
loading, machine unlearning, end-to-end post-quantum security or FinalUse. The
microbenchmark cannot be reported as chain TPS or useful training throughput.

Production integration still requires complete source registration, migration
from retained V2 manifests, atomic expected-head publication and recovery, and
an ordering boundary shared with the real use owner. A previous public model
copy cannot be made to disappear by publishing a withdrawal event.
