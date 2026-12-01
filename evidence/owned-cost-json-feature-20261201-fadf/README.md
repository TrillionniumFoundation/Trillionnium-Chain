# Original COST JSON feature-unification regression

This is an isolated correction to the controlled development consumer's native
COST guard under `trnm-pon-node/tests/native_task_operation_v2`. It does not
change a production parser or authenticate physical computation. Native
qualification of the correction is **pending** at this commit.

## Original failures retained

Both original full runtime executions reached the same retained assertion:
`funded_owned_cost::strict_json_and_integer_control_refuse_ambiguous_costs`.
Each reports **13 passed, 1 failed, 8 originally ignored**, native exit 101.

| Source | Original job | Full decoded log |
|---|---|---|
| `ad2732aac49280915bf4745cf0b392c1682d77a6` | [142400471953](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400471953) | [head log](original-job-142400471953.log) |
| `0f4d6548a99e925042fdff438e71dcd243c9dd95` | [142400472218](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46576584061/job/142400472218) | [prospective merge log](original-job-142400472218.log) |

[ORIGINAL_FAILURES.json](ORIGINAL_FAILURES.json) records the exact provider ZIP
identities and complete log hashes. Those two full ZIP archives are not included
here; the unmodified decoded logs are. These are two executions of one root
cause, not two independent parser vulnerabilities.

## Cause and correction

The locked `serde_json` version is 1.0.149. The original full workspace test
graph enables `arbitrary_precision` through the existing
`trnm-data-availability` development dependency. In that profile, the decoder
routes some numeric literals through an internal map visitor. The old strict
visitor accepted every map as an actual object, hiding an overflowing number
such as `1e999`. Interpreting a matching supplied object key as a numeric token
would introduce a separate type confusion, so the correction does not do that.

The parser frames actual JSON objects and arrays, decodes strings before
checking duplicate keys, and delegates literal number grammar to the existing
locked `serde_json::Number`. It rejects nonfinite numbers and preserves the
distinction between unsigned integer tokens and decimal, exponent, or negative
zero tokens. Actual objects containing `$serde_json::private::Number` remain
objects. The original raw policy byte extraction and hashing are unchanged.

Four new native tests cover numeric token classes and integer boundaries,
private numeric objects and strings, nested overflow and malformed JSON,
decoded duplicate keys, container limits, and the original file limits.
Independent source review caught an inappropriate proposed global 4 MiB parser
cap before publication. It was removed: the existing `Inputs::read` call sites
retain their separate limits, including 16 MiB for `FROZEN.json` and
`PAIRED_INPUT.json`. A real file fixture checks that 4 MiB is refused at the
4 MiB read boundary and accepted at the original 16 MiB boundary.

## Required actual qualification

The branch-scoped workflow runs the real original crate, original lockfile, and
Rust 1.95 in two modes. The default mode must show the original refusal test
passing. With `serde_json/arbitrary_precision`, the original test must fail and
identify `1e999`. Only its panic message is instrumented; exact hashes and the
edit are retained, while the parser, inputs, and assertion condition stay
original. The original source is restored and verified afterward.

The candidate must then run the entire `native_task_operation_v2` target in each
mode: expected **18 passed, 0 failed, 8 originally ignored, 0 filtered**. Actual
Cargo compiler-artifact records must prove the selected `serde_json` features;
metadata alone does not count. Build and test output, executable hashes, source
identities, commands, durations, and failures are retained. The workflow also
requires original Rust 1.95 full workspace formatting, full workspace strict
Clippy with the original pinned PQ provider, current corpus negative controls,
source inventory and repository links. These steps are not reported as passed
until actual execution completes.

Local preparation used official rustfmt 1.96 because the local environment has
no Cargo or complete standard library. It is not a native build result or a
substitute for the pinned hosted checks. Independent review was source-only.

The separate original funded namespace and paid native workflow remains
required for paid COST integration. Parser tests alone do not establish it.
The original Cookie pressure candidate is on a different branch. No native
pressure budget, paid execution command, model score, signed domain, stored
schema, Cargo graph, lockfile or existing owner branch is changed here.
Production activation, learning reward authorization, real consumer benefit and
physical provenance remain false or unqualified.
