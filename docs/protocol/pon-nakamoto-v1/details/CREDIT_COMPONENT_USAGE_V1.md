# Exact inclusive-target credit component

This current usage note preserves the original bounded credit component section without changing the frozen historical formal README.

The [calibration document](CREDIT_CALIBRATION_DISTORTION_V1.md) now gives the exact floor-loss minimum on the installed
half-limit arithmetic domain and the predictable-target stopped expectation.
The [bounded evaluator](../../../../formal/pon-nakamoto-v1/native_target_credit_moments_v1.py) supplies exact
Bernoulli moments under an explicitly stipulated fresh conditional ticket law.
The [finite controls](../../../../formal/pon-nakamoto-v1/test_native_target_credit_moments_v1.py) independently count
small-domain ticket populations and complete preregistered history trees.

```bash
python3 formal/pon-nakamoto-v1/test_native_target_credit_moments_v1.py
python3 formal/pon-nakamoto-v1/native_target_credit_moments_v1.py
```

Only three reviewed source files are pinned by this component. These arithmetic
controls do not execute native W1, authenticate its conditional law or resource
cost, qualify six confirmations, establish legal DAA reachability or certify
honest service. All native and production qualification fields remain false.
The exact symbolic theorem and the evaluator's finite materialization limit
have separate scopes. Existing whole-project gates remain required.
