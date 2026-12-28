# Callable decision qualification, 2026-12-28

The final recorded component runs are terminal GC r3, worker process identity
r3, and durable batch r4. These results qualify their captured source snapshots;
final committed-HEAD gates are separate integration actions.

| Component | Actual final observations |
| --- | --- |
| Terminal GC | 9 tests; 2568 unchanged-original-Rust frames; Direct/Selfhost each 3097 native checks; each C/Rust fault consumer checks 50 Direct and 45 Selfhost cases; 2 compiler identity refusal cases |
| Worker process identity | 8 tests; 368 retained cases and 3 actual process records compared against original Rust; 8192 concurrent calls and all 126 tested output capacities |
| Durable batch | 6 methods; 923 main comparisons and 142 malformed refusals per backend; Direct 1/Selfhost 5 maximum frames; 14 static C cases; 4 typed Rust tests; 10 output-path and 4 source-integrity controls; strict Clippy passed |
| Node publication | Six archive groups independently re-emitted; 18 generated outputs; final r2 binds the reviewed source after the inherited workflow corpus pin repair |
| Node boundary | Publisher refusal tests, default/selected tests and strict Clippy passed. Initial workspace format failed on omitted tracked sparse files. Hydration resolved format r2; final binding r3 passed. |

The new components do not select the ordinary Worker/Node owner, integrate the
SQLite writer, retire any owner, activate production, or certify whole-chain
HIA completion. The existing selected-feature Node boundary test is a test
configuration, not activation of these new callable components.

## Provenance and byte preservation

[summary.json](summary.json) records the small summary.
[manifest.json](manifest.json) records every original byte length/SHA-256,
stored gzip length/SHA-256, origin, and final qualified source identity. Gzip
streams use mtime zero and preserve the original JSON/log bytes. Runtime
stdout/stderr are actual complete API bytes, not reconstructed output.

Build receipts retain archive/object hashes. Executables, objects and archives
are not copied. Large Node generated manifests remain on the execution host;
their individual identities are listed in omitted_large_node_manifests and
bound by the publication receipts. Publication results and command logs are
preserved. The GC r3 Rust receipt records actual Rust 1.95.0/x86-64 Linux,
driver and executable digests, and the unchanged original-loop extraction.

## Preserved failures and superseded records

* Proc r1 ran zero tests after missing HIA sparse dependencies. Original traceback:
  evidence/runtime/proc-r1/stderr.raw.gz.
* Proc r2 ran eight tests with one failure. The live helper tuple was treated as
  the frame list; the actual assertion was `2 != 3`. Original failure:
  evidence/runtime/proc-r2/stderr.raw.gz. Corrected r3 passed.
* Batch r2 strict Clippy refused a complex type. Its actual 557-byte stderr is
  evidence/runtime/batch-r2-clippy/stderr.raw.gz. The later typed alias passed;
  earlier complete batch reports remain under evidence/batch-history/.
* The initial cloud GC build rejected the Direct import inventory. Its failed
  receipt and command logs remain under evidence/cloud-gc-static-r1/. The
  original Python traceback was not retained. GC r1/r2 are earlier successful
  snapshots; r3 adds typed-span and unknown-status checks and compiler identity.
* Node boundary r1 keeps its FAIL report and failed format log unchanged.
  Node boundary r2 passed after hydrating existing tracked tests/fuzz files.
* Staged preflight refused an inherited stale V56 workflow source pin. Its
  actual error is evidence/runtime/inherited-stale-pin/stderr.raw.gz.
  Node publication r1 remains preserved; final r2 independently re-emits all
  six groups after the reviewed source-pin repair. Boundary r3 checks the
  final bound outputs.

## Verify preserved evidence

```bash
python3 -B hia/qualification/callable-decisions-20261228/verify.py --source-root .
```

The verifier checks compressed and raw identities and the qualified source map.
It does not rerun native execution or substitute for committed-HEAD gates.
