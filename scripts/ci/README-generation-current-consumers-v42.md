# Current generation consumers: V42 and inputs.v8

This route admits the actual current Cargo source with four independent optional
features: verify, dispatch, payment and settlement. It uses its own V42 graph
authority and inputs.v8 namespace. Earlier input readers, graph authorities and
qualification receipts retain their original meanings and bytes.

The route is implemented; a source-control or metadata PASS does not establish
that the complete native consumer qualification has run. The full qualification
requires successful execution and final admission of all 31 contexts on the same
source and original locked registry. The GitHub workflow retains failed commands
and incomplete groups as evidence and never replaces them with a later success.

## Exact coverage

The complete domain is one default context and every nonempty subset of the four
features, on both Direct and Selfhost. Payment selects both the V41 recording
object and V43 reobservation object. Reobservation has no separate Cargo feature.

| Feature | Required additional coordinator | Actual public entry |
| --- | --- | --- |
| verify | V39 verification | `trnm_g39_verify_step` |
| dispatch | V40 BEGIN dispatch | `trnm_g40_dispatch_step` |
| payment | V41 payment recording | `trnm_g41_payment_step` |
| payment | V43 payment reobservation | `trnm_g43_reobserve_step` |
| settlement | V42 settlement preparation | `trnm_g42_settlement_step` |

Every native context also requires the retained prepare, local-mutation and
checked-fold entries. The default context must contain none of these native
entries or generation archives. Each selected coordinator is independently read
back from its actual emitted archive and both executed M12 and Node ELF images.
Producer-source keys are component-relative; consumer-source keys are repository-
relative. The reader checks both against captured actual source, without accepting
absolute paths or directory traversal.

The hosted workflow divides the work into five groups. Each group executes its
own fresh default; therefore there are 35 library contexts in five jobs and 31
unique contexts after the join.

| Group | Native combinations, each on Direct and Selfhost |
| --- | --- |
| `part-a` | verify; dispatch; payment |
| `part-b` | settlement; verify-dispatch; verify-payment |
| `part-c` | verify-settlement; dispatch-payment; dispatch-settlement |
| `part-d` | payment-settlement; verify-dispatch-payment; verify-dispatch-settlement |
| `part-e` | verify-payment-settlement; dispatch-payment-settlement; verify-dispatch-payment-settlement |

Every context uses a fresh target, the complete unfiltered M12 and Node library
registries, strict Clippy for both packages and all targets, and the original test
profiles. M12 requires optimization level 0; Node requires level 3. Both require
debuginfo 2, debug assertions, overflow checks and a test artifact. Reduced debug
profiles are refused. Existing ignored tests remain explicitly unqualified.

Named results are parsed from the actual retained libtest stream, including
nested process-death test output. Child summaries cannot replace missing outer
test results. The repeated default observations, Direct/Selfhost observations and
every combination's exact singleton registry union must agree.

## Prepare and run a scoped remote observation

Use a clean checkout at the exact intended immutable commit, the pinned genuine
Hepta checkout, and a fresh short evidence directory outside the producer. The
input reader checks the actual compiler, fixed point, Rust toolchain, locked
archives and source rather than accepting a receipt from another commit.

```bash
CHAIN_HIA_HEAD="$(git rev-parse HEAD)"
CHAIN_HIA_EVIDENCE=/tmp/gc42-s43
CHAIN_HIA_RUNTIME=/tmp/gc42-input-s43
CHAIN_HIA_HEPTA=/absolute/path/to/pinned/Hepta
mkdir -m 700 "$CHAIN_HIA_EVIDENCE"
python3 -B scripts/ci/hia_exact_ci_inputs_v42.py prepare \
  --root "$PWD" --hepta "$CHAIN_HIA_HEPTA" \
  --expected-head "$CHAIN_HIA_HEAD" \
  --output "$CHAIN_HIA_EVIDENCE/inputs" --inputs "$CHAIN_HIA_RUNTIME"
python3 -B scripts/ci/run_generation_current_consumers_v42.py \
  --inputs "$CHAIN_HIA_EVIDENCE/inputs/inputs.json" \
  --expected-head "$CHAIN_HIA_HEAD" --output "$CHAIN_HIA_EVIDENCE/current" \
  --context selfhost-payment
```

`--context selfhost-payment` executes a fresh default followed by the complete
Selfhost payment M12 and Node libraries, strict Clippy and the V41 plus V43 object
readbacks. It also runs the source/metadata controls and fresh standalone producer
checks used by the route. `--context current-default` runs the default libraries
only, with the same admission and interval requirements. Both selections use the
same complete-library implementation as full groups; neither filters test names.

A successful scoped observation has status
`CURRENT_V42_SELECTED_CONTEXT_OBSERVATION_PASS_NOT_FULL_QUALIFICATION` and group
`context-observation`. Its two complete-qualification flags remain false. It
cannot be submitted to the final group join, even if a summary status is relabelled.
`--context` and `--group` are mutually exclusive. Use a new output directory for
every attempt and preserve any earlier failed observation.

For a full single-host run, omit `--context` and use `--group all` (the default).
For the hosted split, use the exact workflow
`.github/workflows/generation-current-consumers-v42.yml`; it supplies the required
group, immutable source head, workflow run/attempt and short evidence-root binding.
The final join requires all five archives from that exact workflow attempt.

## Retained evidence and final admission

The source and registry are captured before execution, around each context, and
at the end. Actual default and all 15 feature Cargo metadata commands retain their
argv, tool identities, exit status and both raw streams. The join independently
checks their exact roster, successful commands, package identities, selected
features and summaries against the retained bytes.

After a context completes, the runner retains its actual executed ELFs, native
archives, raw and normalized objects, build outputs, dep-info and command logs
before removing only its private completed rebuildable target. Failed targets
remain intact. The join reparses the retained `.d` bytes and requires the exact
actual checkout-source and fixture union; a nonempty or asserted source map alone
is insufficient.

The archive reader hashes every ordinary member without extracting archived
paths. It rejects duplicates, links, escaping paths and inconsistent inventories.
It then streams the executed images again and repeats the machine readback of
every selected object. Reader, source, Python and archive interval changes clear
the qualification claims. Short temporary directories undergo an actual Unix
socket bind/connect/accept round trip with the original Rust suffix budget.

## Historical obligations remain separate

The 26 exact workflow copies under
`.github/workflow-history/exact-source-v1/` preserve reviewed historical bytes.
Adding those archives does not change the active historical workflows or make
their frozen graph authorities compatible with newer Cargo manifests. Their
existing automatic-trigger refusal remains a real routing blocker pending a
separate, explicit historical/current source-scope migration.

This route does not replace the separate historical original-Rust comparisons,
OpenSSL/PQ provider profile, a78 and local/public/provider obligations, complete
workspace Clippy, or the older Worker and release qualification scopes. It does
not relabel historical qualification as current evidence. Historical reuse,
all-retained-object qualification, ignored-test qualification, whole-chain-native
and production-activation flags remain false.

The original repository-wide check must also run against a complete checkout.
A sparse checkout's missing documentation is a refusal, not a successful gate.
