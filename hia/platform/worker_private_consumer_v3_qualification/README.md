# Complete private Worker consumer v3 qualification

This additive gate qualifies the actual r4 consumer. It does not change the
435-source native bridge, its nine effective Worker files, the historical
owners, or their original qualification programs.

The command requires a clean real producer commit containing this qualifier
and the unchanged r4 bridge. The genuine original producer commit
d465b6268f0d37063d86bdd972ea6b005ecee0c6 must also be available in the repository's
object store. The complete ordinary Worker crate, its original tests, the types
crate and the workspace manifest/lock must still match that producer. The
current producer is identified by its own actual commit and is never relabelled
as the older Rust source commit.

## Run the complete gate

Select the Rust 1.95.0 compiler with commit
59807616e1fa2540724bfbac14d7976d7e4a3860 through TRNM_HIA_RUSTC. The paired
Cargo, rustfmt, Clippy and cached locked crates must be available. The native
build also requires the existing pinned HIA toolchain environment:
HIA_TOOLCHAIN_ROOT at f33d8da316de8fdf27b504371f1a5310997ff548 and
HIA_NATIVE_COMPILER plus HIA_NATIVE_COMPILER_SHA256 with compiler digest
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54.

Run from the clean producer repository:

    bash scripts/project-preflight.sh
    python -B -m hia.platform.worker_private_consumer_v3_qualification.qualify \
      --output /tmp/trnm-private-consumer-v3-evidence \
      --target-dir /tmp/trnm-private-consumer-v3-cargo

Both output paths must be absent and outside the repository. Use a host with
enough space for the complete Rust target and retained evidence. The target is
shared only between the two phases of this one run; each ordinary Worker/test
artifact must be freshly produced for its actual checkout. The gate preserves
the previous pinned toolchain policy, including its ordinary debug/profile
settings, and rejects ambient Cargo wrappers or flag overrides.
Native reproduction, Worker build and runtime subprocesses explicitly use
`LC_ALL=C`, `LANG=C` and `LANGUAGE=C`. The existing ELF inspectors parse GNU
tool diagnostics in that locale; the frozen sources and checks are unchanged.
The build environment and runtime locale are retained in the phase evidence.

The full unittest wrapper is:

    python -B -m unittest hia.tests.test_worker_private_consumer_v3_qualification -v

HIA_PRIVATE_CONSUMER_V3_EVIDENCE can select the wrapper's evidence parent. In
the existing CI worker lane, its default is a private-consumer-v3-qualification
subdirectory of HIA_WORKER_SUITE_EVIDENCE. That path is already covered by the
existing success-and-failure artifact upload. Outside those configured paths,
the wrapper retains a fresh directory under /tmp. Focused source and outcome
refusal controls are independent:

    python -B -m unittest hia.tests.test_worker_private_consumer_v3_qualification_contract -v

The existing general-worker lane discovers the full wrapper exactly once
through unittest discovery and component_partition. Its existing 37-group plan,
20-minute outer job limit, pinned source/compiler/Rust setup and always-upload
step are unchanged. No duplicate full-workflow invocation is added. A job that
exhausts that existing outer budget has incomplete execution, never acceptance;
none of the individual original test deadlines is extended.

## What is measured

The command first repeats the reviewed distributed inventory admission for all
435 original inputs and four bridge artifacts. It verifies the unchanged r4
source manifest, canonical archive encoding, nineteen members, linker script,
typed binding and exact nine-file preview. It then creates two genuine Git
checkouts using the existing checked object-store traversal. The candidate is
an actual child commit containing exactly four modified paths and five new
paths. The complete Git tree is compared, including unmaterialized archives.
Its 440 effective source inputs plus four bridge artifacts are checked against
the manifest. The reversible transform must recover all four complete original
files.

The qualifier's own seven files are bound separately. Every command also fences
the complete declared active source scope: root files and the full HIA, Rust,
root tests, configuration, scripts and Git-hook/workflow trees, with only the
documented HIA qualification archive exclusions. The complete root tests tree
includes the fuzz support module referenced by an ordinary node test through
`#[path]`; workspace rustfmt traverses that actual module. The three pinned compiler reports remain
materialized. All excluded paths retain their actual full-tree Git identities.
No historical qualifier receives a different ROOT or projected current bytes.

The nineteen-object native owner is freshly built once. Its portable binding
must exactly equal r4, including all eleven HIA objects, twenty-three public
entries and forty-three native globals. The reference and candidate then run
their actual compiled ordinary Worker and three complete libtest binaries:

| Actual domain | Worker unit tests | Flush integration | Private stdio integration |
| --- | ---: | ---: | ---: |
| Original | 390 | 5 | 5 |
| Selected r4 | 398 | 5 | 5 |

The original test names must be present unchanged in the selected rosters.
Exactly the eight source-bound consumer tests may be added. All binaries are
listed before execution. No test filters, ignored-test exceptions, retries or
deadline changes are used. The unit deadline stays 1,200 seconds and each
integration deadline stays 60 seconds. Integration suites run independently
even if the unit suite fails. The retained parser counts the original
lock-recovery test's interleaved child announcement exactly once.

Both source domains repeat offline locked Cargo metadata, the complete locked
registry-byte admission, workspace rustfmt and strict all-target Worker Clippy.
Metadata and fmt retain 60-second deadlines; Clippy retains 240 seconds. Final
selected development, test-profile and unit-test ELF files are checked against
the fresh native objects, including every relocated instruction byte in the
eleven HIA texts, all forty-three native globals, the unique File image/cache
layout, mapping permissions, non-executable stack, RELRO and eager binding. The
exact host dependencies are libgcc_s.so.1, libc.so.6 and ld-linux-x86-64.so.2;
RUNPATH and private-owner shared libraries are refused.

Raw command streams, tool identities, test rosters, observed outcomes, copied
executables, genuine candidate bundle, registry archives and before/after source
maps remain in the evidence directory on success or failure. A nonzero or timed
out suite stays FAIL. Equal original and selected failures are reported as equal
observations and never establish acceptance. The command exits nonzero whenever
any required Worker gate fails or remains incomplete.

## Selected distributed source pack remains open

The frozen original inventory correctly admits the original 435-source domain
and its four native artifacts. It does not contain the five generated selected
Worker files. A real candidate Git commit and its verified bundle identify that
different source domain, but do not establish acceptance of a selected
distributed source-pack constructor.

The result records this separate route as OPEN and includes all five required
generated source identities. This gate does not synthesize a new pack, claim
that the original pack is the selected pack, activate production, retire the
original Worker, or perform process tracing. A PASS is scoped to the complete
ordinary/selected Worker qualification performed by this command.
