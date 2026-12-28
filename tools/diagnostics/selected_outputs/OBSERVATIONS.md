# Comparing independent local receipt replays

Use this check only for results of the same native pen example with the same models, parameters, example file and test options. Save the test executable's stdout separately, with one successful case and one test result. Cargo build diagnostics go to stderr. Run from this directory in a checkout with the reviewed development reference.

```sh
python3 -ISBO compare_observations.py control.log replay-0.log replay-1.log replay-2.log
```

The development registry creates a new publication history for each run. Publication times and head identities can differ. The script reconstructs all four inference receipts in each log with the head in that log and compares their checked digests and lengths. It also checks generation order, content pins, the input and output digests, row counts and the four released batch results. Repeating a head at the same position requires an identical full observation. Apart from empty lines, the test status line and these four observations, all other lines must agree. All input logs must report a successful test.

One control and three replays yield sixteen checked local receipts. The script never sends a payment, starts a test, reuses a request across registries or treats a repeated run as an additional consumer. A log records what its producer observed. The offline check does not establish source authenticity or the current authorization of any release. Use the native test to verify registry state and run the actual inference.
