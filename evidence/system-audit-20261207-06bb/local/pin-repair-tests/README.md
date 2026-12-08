# Original controls after the reviewed source-pin repair

These are actual local executions of the original suites on a dirty follow-up
candidate based on `34890752f3a6ca87af7b3f571e6143dec72ff093`. They do not replace
the complete frozen-commit lanes. Each numbered JSON receipt binds the command,
exit, time and exact stdout/stderr bytes; the original failed attempts remain.

| Receipt prefix | Original suite | Result |
| --- | --- | --- |
| 00 | lifetime budget | 58 PASS |
| 01 | lifetime current | 25 PASS |
| 02 | root dependency | 52 executed, one FAIL: a stale positive expected digest |
| 03 | joint consensus qualification | 35 PASS |
| 04 | lifetime composition | 60 PASS |
| 05 | hash-use contract | 33 PASS |
| 06 | root dependency, after the single positive-literal repair | 52 PASS |
| 07 | proof-profile binding, sparse local checkout | 39 executed, 38 ERROR because original evidence inputs were absent |
| 08 | STARK route, sparse local checkout | 28 executed, 28 ERROR because original evidence inputs were absent |
| 09 | chain claim guard | 57 PASS |
| 10 | proof-profile binding, restored original inputs | 39 PASS |
| 11 | STARK route, restored original inputs | 28 PASS |
| 12 | P3 sampling | 13 PASS |

The [hydration receipt](sparse-source-hydration.json) binds all four restored
inputs to their already committed canonical Git blobs and SHA-256. No fixture,
test body, original budget or failure was rewritten to get the later passes.
The positive proof descriptor was independently rebuilt from its real inputs;
the preceding descriptor was added to the existing wrong-candidate control.
Upstream proof withdrawal and every HOLD/false qualification remain in effect.

Suite counts may overlap in their underlying evidence and logic. Repeated runs,
subcases and separate component controls are not an additive count of independent
experiments, whole-chain security obligations or product functionality.
