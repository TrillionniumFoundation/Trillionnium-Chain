# Committed-code validation: 9ca6c15a

This additive record belongs to tested code commit
9ca6c15a2fd92b6ed2d39e6ba453af2abc1f10ff, tree
1adab0bd7ab4e8f5e163579862a0a4ff069d6ea8. The original committed qualification
files are unchanged. This directory does not itself rerun native qualification.

## Main record archive

[exact-head-9ca6c15a.tar.gz](exact-head-9ca6c15a.tar.gz) retains the original
JSON, exit-code, stdout and stderr bytes. Its CONTENTS.json records the size,
SHA-256 and execution-host origin of every raw record. Tar member order,
ownership, modes and timestamps are fixed; gzip mtime is zero. A second build
produced identical bytes, and every archived member was read back and compared.

| Check | Recorded outcome |
| --- | --- |
| Source binding | PASS for the tested commit: 5470 Node sources, 46 qualified component inputs, 18 generated outputs, 5523 unique tested inputs/outputs |
| Committed Markdown | PASS: 2393 tracked Markdown files, 11996 local links, zero link errors |
| Workspace format | Exit 0 on the tested commit |
| Cargo metadata r1 | FAIL; original execution exception and observed working-tree status retained |
| Cargo metadata r2 | FAIL; actual committed source bytes/mode check refused tests/fuzz/Cargo.lock |
| Mode audit/restoration | Original audit and complete 540-file restoration record retained; no source bytes or historical checkout were modified |
| Cargo metadata r3 | PASS for locked current/historical workspace and fuzz metadata; 15 negative controls passed |
| Git delivery | Normal non-force push by ProfHepta, read back at the tested commit on feature/chain-hia-native |

The Markdown result retains its exact scope: it reads the committed tree and
checks inline local links. It does not claim external-URL, fragment-anchor,
reference-style-link, Git-index, Cargo, or full repository-gate coverage.
The committed verifier and canonical checker sources are included. Four large
Markdown input/index snapshots remain at their original paths; their identities
are in both the outer manifest and CONTENTS.json.

The Cargo report explicitly does not qualify native execution, fuzz execution,
physical ARM64 execution, security-native parity, whole-chain HIA completion or
production activation. Successful metadata checks do not replace native tests.

## Separate retained peer probe run

[peer-review-evidence.tar.gz](peer-review-evidence.tar.gz) is the unchanged
independent supplement, with its own raw-file manifest. Its fresh retained run
executes 300 batch and 345 GC Selfhost probes: 645 actual calls, 11 native worker
invocations, saved requests/results/stderr, native artifacts and source snapshots.
The captured chain source identities also match the tested code commit.

These probes check returned status, absence of traps, input/scratch preservation
and unchanged output on refusal. They do not establish successful-result
equivalence against original Rust and do not replace the formal component suites.
The archive separately retains historical session 27786's visible stdout/tool
receipt; that older script and detailed observations were unavailable and have
not been reconstructed or relabelled as originals.

[manifest.json](manifest.json) binds both compressed archives, the inner raw-file
roster, the intentionally omitted input snapshots, and the exact tested commit.
