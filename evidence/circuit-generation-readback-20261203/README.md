# Circuit generation and route identity readback

This review continues from exact Chain commit
`972c6e42f88bd978cbec5ac5714c3d3212b2053d` (#1059). It changes only the
retained Python archive reader and its tests. No model is trained or executed,
no fee is paid, and no consensus, deployment or adoption rule is activated.

## Reproduced defect and correction

The existing reader checked token-array lengths and the complete first/last
Cell dataflow, but accepted a coherent outer prediction whose cold node changed
its declared generation limit, EOS observation, output-limit flag or finish
reason. An intermediate Cell could make those changes without affecting the
outer answer. The route receipt could also name a different router or graph
from the frozen bundle and executed graph.

The correction binds every node's `max_new_tokens` to its own immutable model
runtime, refuses output IDs beyond that limit, and recomputes the original
discrete termination relation from the retained output IDs and EOS identifier.
The identifier must be `None` or an exact nonnegative integer. Boolean/float
aliases are refused. EOS at the cap retains EOS termination. The route receipt
must name the frozen router digest and the retained executed graph.

This is the original rule in
[Hepta chat_protocol.py at e088eb8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e088eb8cded407557b7b22abbe4f7fabe72ef4a4/scripts/cell_experiments/chat_protocol.py):
EOS is present anywhere in the retained generated sequence. It is not silently
replaced with a stricter last-token rule. The fetched source SHA-256 is
`84d5274096e24baf8ef9fcdf1c60a5c775dce9cfbad377716a5d4b3fbe97b575`, exactly
matching the original capture's `SOURCE.json` entry. Original bundle loading
already constrains each runtime generation cap to the Circuit budget; this
reader now additionally checks that each archived generation used its own cap.

## Actual checks

- The five new test methods on unchanged parent production code produced 24
  expected assertion failures. The positive EOS-at-cap control passed.
- The first changed-source run retained one diagnostic-order failure and one
  missing sparse-checkout fixture error. The route check was moved after the
  existing dataflow checks, preserving the original diagnostic. The original
  missing fixture was fetched unchanged. Existing assertions were not relaxed.
- Final Circuit, intake, payment and loop-identity modules: **70/70 methods
  passed**, no failures, errors or skips, **0.420 seconds** in this environment.
- All 50 JSON files in the three retained paid-evaluation captures remain
  byte-for-byte equal to the parent Git objects.
- Project preflight `--dev` and whitespace checks passed. Full Cargo/native CI
  was not rerun for this Python-only change.

The original red, initial changed and final green logs and exact source hashes
are retained alongside this file in [RESULT.json](RESULT.json).

## Limits

The EOS identifier remains supplied metadata. This does not load the bound
tokenizer, replay token decoding or prove that the model generated the sequence.
Router numeric scores, prompt features and graph selection are not recomputed.
The existing consistent disconnected structural control remains valid for this
narrow readback; it does not establish that the frozen router chose that graph.
Wall/CPU provenance, actual learning gain, consumer use, settlement and consensus
credit remain outside this check. Hash consistency cannot grant those rights.

## Audit context

The complete tracked-path inventory at the reviewed head contains 42,554 paths:
36,870 evidence, 2,576 formal, 1,722 native workspace, 599 scripts, 364 docs,
226 qualification, 86 config, 52 tests, 44 workflow/other `.github` paths, and
15 other root/hook files. This is a full path inventory, not a claim that every
historical evidence file was individually read or reexecuted.

Default `main` is still `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`; the reviewed
learning work is an unmerged continuation. `config/consensus-mainline.json`
still declares runtime/work qualification/public testnet/release false. The
latest learning plan's original native paid run reports `NoGain`, no actual
consumer use, no improvement bonus and zero chainwork, using authored two-task
fixtures. The evidence supports a controlled service-accounting implementation;
it does not establish permissionless useful-learning security or the proposed
cross-user foundation-model loop.
