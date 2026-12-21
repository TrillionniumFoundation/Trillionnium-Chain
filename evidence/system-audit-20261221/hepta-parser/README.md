# Cell-v2 source-pair parser preflight

This diagnostic executes the **unchanged existing Hepta native CLI parser** with
the argument list extracted from the existing Chain `Plan.exec_owner` AST.
It fills an evidence gap between a transport/argv echo fixture and a real
receiver compatibility observation. It is not a replacement receiver.

## Observed result (2026-12-21)

- Chain source: `5c2631ba6723e8b65d683e365fe61103370c8771`.
- Hepta main: `7e6060e2290d126527565933ba74a50836990ed0`.
- The HIA product source `ef04ac6c05bdcfe75ecc25e0a5a240b75a7070a9`
  contains the byte-identical parser blob `c8d43e5469dacbe094a7ef40f7d0c2132dfe4586`.
- Actual compiler: Rust 1.95.0, x86_64-unknown-linux-gnu.
- Positive controls: original `--help` and a complete native-app-server
  invocation both parsed successfully.
- Actual Chain argv: **rejected**, exit 2, `unknown argument: --host-format`.
- Three behavioral tests passed: real parser execution, refusal on source drift,
  and preservation of existing observations.
- The retained preflight command exited 2 and the process supervisor reported
  `failed`, as expected for this incompatibility. The test runner exited 0.
  These are separate results.

The two source snapshots are exact connector-fetched bytes. The script verifies
their Git blob IDs before compiling. It does not import or run Chain's producer;
it evaluates only its literal/indexed argv expression using non-existent
placeholder owner paths. The Hepta module is compiled intact, including all of
its parser branches. The small wrapper calls only its existing `parse` function;
it contains no daemon, owner, model or success substitute. Native Rust tests are
not enabled in this small harness.

## Reproduce

Choose the installed Rust 1.95.0 compiler's absolute path, then run:

```sh
PARSER_PROBE_RUSTC=/absolute/toolchain/bin/rustc python3 test_cell_host_parser_probe.py

python3 probe_cell_host_parser.py \
  --chain-producer source/chain_llm_cell_host_handoff.py \
  --hepta-parser source/hepta_native_cli.rs \
  --hepta-commit 7e6060e2290d126527565933ba74a50836990ed0 \
  --rustc /absolute/toolchain/bin/rustc \
  --output fresh-parser-observation.json
```

The second command **must exit 2** for the retained pair. Existing output files
are refused. Source drift, compiler failure, failed positive controls or an
unexpected observation exit 4. A hypothetical parser acceptance would still
exit 3 and report `PARSER_ACCEPTED_RUNTIME_UNQUALIFIED`; parsing cannot grant
runtime acceptance. The currently pinned source pair is intentionally narrow.
New source blobs require a fresh review and pin, not an automatic fallback.

## Existing checks and remaining fix

The existing `scripts/ci/test_llm_cell_host_handoff.py` already covers missing
owners, loader overrides, legacy nested owner schemas, pinned inputs and an
exec-contract echo fixture. Its echo test intentionally keeps installation,
FinalUse and product qualification false. Repeating those checks or forcing a
new source scan into the existing installed-owner path would not install a real
receiver, and could reject a correctly configured independent installed binary.

This independent diagnostic therefore makes **no production-path mutation**.
It proves the specific ordinary standard worker parser is not the required
Cell-v2 receiver. It does not disprove the existence of a historical or separately
installed receiver, and it does not execute the full Agentd binary. The real
remaining work is to integrate the existing compatible Cell receiver and v2
model/runtime schema with the original owner composition, then validate one
same-task training/selection/CURRENT/install/FinalUse/next-use cycle.

All runtime, installation, FinalUse and production qualification fields remain
false. No keys, grants, ledgers, Fleet or live model services were created.
