# Actual reversible private-entry source candidate

This second source-domain prerequisite compiles and tests an actual changed
Worker main in a genuine new Git commit. Its real parent is checked out
separately as the reference. The root checkout running this qualifier remains
unchanged; the qualifier does not select a production implementation.

The candidate extracts the complete original `append_submission` function into
`trillionnium/crates/trnm-worker-agent/src/private_submission_entry.rs`. At its
original location, main contains exactly one Rust `include!` directive. Rust
includes the function in the same namespace, with its original visibility,
signature, body and references to `SubmissionRecord`, `now_ms`, `workflow_ops`
and `commit_salt`. No call, guard, error conversion or timestamp is moved within
the function body.

| Source part | Exact extent |
| --- | --- |
| Original main | 70,819 bytes |
| Extracted complete function | Bytes 7,968 through 8,780; 813 bytes |
| Replacement include directive | 41 bytes |
| Actual candidate main | 70,047 bytes |
| Actual Git change | One modified main and one added Rust file |

The source identities, offsets and exact directive bytes are fixed in
`contract.py`. The inverse accepts only this extraction. It reconstructs the
complete reference main byte for byte, and the retained original payload must
also equal the real historical Git blob from commit 906e6320. The candidate and
its current reference are never labeled as that historical commit.

## Separate source domains

The earlier identity-only schema remains unchanged and refuses this candidate.
The new schema records the actual source map and genuine Git tree of each
domain, the exact forward/inverse proof, and the candidate's actual identities
for all 231 historical input paths. The reference still satisfies the raw
109/138/167-source manifests, all eleven binding/archive/linker files, and all
sixteen Python raw-main gates. Those historical bytes are unchanged.

Both full genuine Git trees must differ at exactly the two reviewed paths,
including entries whose archived payloads are outside the active snapshot.
Every active tracked file is materialized, read as a regular single-link file,
and matched to its genuine Git blob and mode. Archive exclusions remain explicit:
root evidence and qualification archives, and HIA qualification archives other
than compiler-binding.json, are identified by the real tree but are not claimed
to be materialized. The checkout retains real original Git history needed by
the unchanged source validators and normal project preflight.

For an actual `blob:none` partial-clone producer, new shared-object checkouts
preserve its existing canonical-origin promisor metadata. An ordinary `git init`
creates each fresh destination. The actual transitive object-store directories
are recorded and installed as deepest-first alternates, before normal checkout
of the genuine commit. This avoids upload-pack eagerly demanding deliberately
omitted archive objects and nested alternate lookup exhausting Git's limit.
Every original alternate file retains its raw bytes, hash and held inode
metadata; discovery rejects cycles, unsupported quoting, symlinks and shared
metadata inodes. The source closure must stay identical through checkout and
preflight. No source repository metadata or Git object bytes are manufactured
or rewritten. An ordinary incomplete source is not relabeled as a partial
clone. Active sources and both entire Git trees are still checked, and normal
`git commit` must succeed without a missing-object override.

The unchanged private replay raw-source gate is actually invoked in the
candidate and must refuse its changed main. The existing selected TaskLock
build profile must likewise refuse the real changed source. No inverse bytes
are supplied to either validator as if they were the candidate's current source.
This package does not yet route selected native consumers through a versioned
candidate/reference contract.

## Actual compilation and evidence

Use the repository's pinned HIA compiler/toolchain and paired Rust 1.95 Cargo,
with a complete isolated locked Cargo cache. Both evidence and target roots must
be outside the clean producer checkout. A full Worker build needs substantially
more disk space than a small native package.

~~~sh
python3 -B -m hia.platform.worker_private_main_split_v2.qualify \
  --output /absolute/fresh/private-main-split-evidence \
  --target-dir /absolute/isolated/private-main-split-targets
~~~

The qualifier creates an actual reference checkout and a separate candidate
checkout, stages only the two source paths, runs normal staged preflight, and
creates a genuine local candidate commit and verified Git bundle. Neither the
producer nor the historical source is rewritten.

A fresh process imports the unchanged static builder from the actual reference
checkout, verifies its real ROOT, and reproduces the qualified archive:
1,381,714 bytes, SHA-256
`324523d0509ea25ad66e270d12ab53cf6b37333e31cd0c53cb482aceef9a50e7`.
All actual current reference inputs, sixteen archive members, eleven genuine HIA
objects, six public exports and four imports remain checked. This is a fresh
archive reproduction, not a rerun of every earlier static semantic observation.

Two further fresh processes build the complete default Worker from the actual
reference and actual candidate, with distinct Cargo target directories. They
execute the full 390-test main roster and both five-test integration rosters,
retaining all names, complete execution summaries and original deadlines. No
test is filtered, ignored or rewritten. The reference additionally runs the
unchanged original-source validator; all earlier 24 source-contract unit tests
run there. Ten source-boundary and actual Git metadata controls run in both
domains, including reading a genuine object through eight recorded stores.
Formatting and
strict default Worker Clippy are required separately in each actual checkout.

The actual selected TaskLock profile refusal occurs only after the candidate's
complete default execution. It does not execute a selected native Worker.
Both default ELF images are checked to exclude TaskLock and complete private
owner exports. These source changes do not introduce a native profile.

Every command retains raw streams, exit or timeout, executable identities and
before/after actual source maps. Complete Cargo registry files are compared
with their original locked crate archives before and after the Worker phase.
The real executable and test artifacts, both full source maps, candidate
bundle, static reproduction and nine extraction/drift refusal controls are
retained. A failed command remains failed with its evidence; it is not silently
rerun or converted into a compatibility result.
If a complete reference suite reports failed tests, the candidate's complete
phase is still executed and retained. Either domain's failure keeps the whole
qualification failed; comparison never turns a matching failure into success.

## Remaining obligations

Passing these gates establishes a reversible actual source split and complete
default Rust Worker execution in both source domains. It does not establish
selected native consumer acceptance, a complete private-entry native dispatch,
allocator or panic/unwind equivalence, mutex poisoning, clock-error equivalence,
or production activation. The sixteen historical raw gate bodies are preserved;
this gate does not claim to rerun all their native qualification suites.

Moving the function into an included file changes debug source-file and line
metadata. Debug/backtrace capture-location equivalence is explicitly false.
The original denied inode/ptrace obligation stays open and is never retried by
this source qualification.
