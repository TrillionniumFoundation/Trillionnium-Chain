# V10b source register and seven qualification categories

Run `python3 -B tests/experiments/v10b_pq_contracts/test_scopes.py` from the experiment tree.
For a source replay, append `--source /path/to/clean/V10b` with detached commit
`7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The latter re-runs both first-party readers, reads
the tracked bytes, matches each path to Git and compares the entire projection. Use a checkout
with both guard scripts and every input in pins.json present. No key material is required.
The two original reader test suites ran separately (21 and 57 tests).

The seven authority routes reference 44 distinct source files across the five registered source
roles. The seven qualification categories reference 57 distinct paths. Six paths occur in both,
so the union contains 95 files. The matrix in scope.json records literal path intersection.
An empty cell means no shared pathname. It has no implication for call reachability or control
coverage. Routes and categories have different definitions and cannot share a denominator.

The original source consistency result is PASS. Both aggregate results are HOLD. Zero of seven
categories is qualified at this input revision. The lifetime bound is unset. This replay checks
the published register's identity and status only. It grants no provider, implementation,
deployment or chain-wide assurance. Runtime evidence is a separate measurement.
