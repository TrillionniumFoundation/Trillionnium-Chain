# Current Worker runtime and source restoration

This directory retains the runtime compatibility observations and source-restoration records used while integrating the current HIA Worker, M05 and Node candidates. It records the actual tested revisions and preserves unsuccessful attempts. The committed candidate is qualified separately after all source inputs are installed and committed.

## Runtime changes

`hia/tools/worker_runtime_profile.py` supplies a bounded runtime for the selected current Worker subreaper suite on a host with an older C library. The profile uses the separately verified Ubuntu C library and loader within a new mount namespace, preserves the PID namespace, and reports the actual child process identity to the original receipt validator. The launcher identity remains available for cleanup. The original receipt validation body and test budgets are retained.

Two process-cleanup defects were repaired. File descriptors from the first pipe now remain covered by cleanup if creation of the second pipe fails. Cleanup also tolerates a process exiting between polling and process-group termination, completes wait and descriptor cleanup, and preserves the primary failure. The original six tests remain intact; two new regression cases exercise these failure paths. The old implementation fails those two cases with one failure and one error. The final eight tests pass on both the newer and older C-library hosts; the final older-host run is retained with its exact source interval.

`scripts/ci/prepare_worker_subreaper_runtime.sh` downloads a fixed package with bounded connect and total durations, verifies both byte length and SHA256, prepares a fresh runtime directory, and exports the two runtime paths. The actual completed download and original CI bootstrap test results are retained. Earlier download failures are retained separately.

## Evidence and interpretation

- `desktop/` contains the older-host runtime observations and input identities.
- `logs/` retains stdout, stderr, process exit records and origin metadata. Job success is not inferred from an earlier successful command if a later command failed.
- `retained-final-gates-v1.json` and `retained-final-gates-v2.json` identify the retained gate executions and their source versions.
- `draft-ci/` and `draft-sources-1/` retain earlier inputs associated with unsuccessful or superseded observations.
- `source-inputs/` records recovery of actual Git source blobs, correction of checkout file modes, and complete source readbacks. These operations restore checkout fidelity; they do not themselves establish native behavioral equivalence.

The `source-route-40-pass-followed-by-operator-import-error` job passed its 40 source/route controls, then failed an unrelated manual import diagnostic. The `redundant-descriptor-diagnostic-cancelled` job was explicitly cancelled; it is not a timeout or a successful qualification. Both complete raw outcomes are retained.

The source-transition v37 draft initially named the predecessor before a concurrent remote update. The later concurrent-source-integration record records the safe fast-forward and final corpus identity. The two records are successive observations, not competing qualifications. The concurrent commit changed four navigation/JSON-diagnostic files; all 21 pending tracked implementation files remained byte-identical.

## Scope

The Worker image producer binds its own 102 source inputs. The current suite runner and global source inventory bind the broader routing and Node sources separately; recursive producer-to-Node-epoch references would introduce a cyclic identity dependency. Final committed-source and complete Worker-suite results are linked from the integration evidence once executed. This directory alone does not qualify the whole command-runtime owner, Node persistent owner, whole-chain migration, or retirement of the Rust implementation.
