# Evaluation deadline consistency

The v3 reader previously accepted a successful archived attempt whose retained wall counter exceeded its original launch deadline, even when every digest was internally consistent. Two writer paths could also retain success after the deadline: a timeout after reaping the child, and a scheduler delay before the final clock sample.

## Change

- Enforce the original v3 wall deadline when reading a claimed successful attempt.
- Retain a failed timeout when the final clock exceeds that deadline, while preserving the actual child exit code.
- Never signal an already reaped PID. A receipt-write failure preserves the timeout as the original failure.
- Preserve historical v1/v2 cost semantics, untimed v3 semantics, namespaces, budgets and all authority flags.

This is a resource-receipt consistency repair. It does not authenticate execution or cost completeness, add a hard CPU quota, choose a new whole-evaluation deadline, establish useful demand, award a learning bonus, or qualify a model.

## Exact source and observations

Publication is stacked on #1039 at `1766ff980929ae69d93d0232a93e5e005cb2b5aa`. Its original evaluator and test blobs are respectively `630f02b1668a7c4883d483b70631d5c04a48b017` and `f2524716128cb89de0e9693b21c24485ebeab47a`; they are identical on #1037 and #1035.

The original-source counterexample ran four focused tests and retained three failures. After repair, 25 original attempt tests, five new deadline tests and eight loop-identity tests passed: 38 total. All 25 original attempt test method ASTs are unchanged.

A second independent qualification used an isolated Git directory at exact #1037 (`1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`), with both target blobs matched to #1039. Before editing, the original default project preflight and 33 original tests passed. Applying the reviewed patch yielded 38 passing tests and a clean whitespace check. The directory retained only the two expected modified source paths. This is source-equivalent component validation; it is not a claim that the entire #1039 tree was locally rebuilt.

The original foreign-reaper test can emit a Popen ResourceWarning after deliberately reaping outside Popen; it remains unchanged and retained in the logs. No full Cargo, Clippy, pressure, security, learning or production qualification is inferred. The existing hosted gates must assess the new committed tree.

## Publication route

The required HeptaRuntime local route was tried read-only on the configured main host. Its `/opt/homebrew/bin/gh api user` identity request exceeded a 20-second timeout (durable job `1a229b8f6a1-ffbe-606d`); no repository write occurred on that route. The already authorized GitHub connector was independently verified as `ProfHepta` and used for this isolated continuation. It is not relabelled as the local channel. No force push, main bypass, approval waiver, credential change or activation is involved.

## Retained evidence

- [Original regression metadata](before.json) and [failure log](before.log).
- [Patched regression metadata](after.json) and [complete log](after.log).
- [Independent Git qualification](qualification.json), [original source identity](source-identity.json), and [project preflight](preflight.log).
