# Complete journal views and bounded worker scheduling

The frozen fourth-batch source passes all **208 selected general-worker tests** in the admitted Ubuntu 24.04 runtime. The campaign took **813.562 seconds** within the unchanged **1,200-second budget**; the outer receipt records 814.537 seconds. There were no test errors, assertion failures or skips.

The run binds **4,769 global inputs and 4,774 complete declared inputs** before and after execution. It retains the exact compiler and Rust oracle identities, all test IDs, per-module process requests, PIDs, exits, native build/call observations and complete artifacts. Scheduling uses at most two independent module processes with the existing 4 CPU / 8 GiB container limits and all 37 external CI groups unchanged.

- [Qualification summary](qualification-summary.json), [campaign report](ubuntu-general-worker-report.json), [outer receipt](ubuntu-general-worker-receipt.json), [full qualifier report](ubuntu-general-worker-qualification.json) and [authoritative process result](ubuntu-authoritative-process.json).
- [Final 83-path reviewed source roster](final-reviewed-source-roster.json), [global source map](ubuntu-source-before.json), [complete declared source map](ubuntu-declared-source-before.json) and [declared rosters](ubuntu-source-rosters.json).
- [Complete V8 archive](ubuntu-v8/fourth-batch-ubuntu-v8-complete-evidence.manifest.json) and its [independent full readback](ubuntu-independent-readback.json). The ordered archive is 306,485,732 bytes with SHA-256 `07776e76db34960275250bcbff65302eaa138044a1fb4c897b00d853b082f2bb`; each stored part is at most 64 MiB.

## Preserved V7 failure and explicit initialization fix

V7 executed all 208 selected tests and completed within budget, but **failed with five import errors across four methods in three older modules**. Their ordinary builders imported `hepta` before any module-local operation initialized the pinned toolchain path. The previous serial execution order had incidentally initialized that path. This failed run is preserved as a failure.

The three-file correction explicitly invokes the existing strict `pinned_toolchain()` inside the observation hooks before each action. The controller fixture now imports the same helpers early. Compiler, source, ABI, oracle, observation and deadline guards remain enforced.

- [Original V7 report](ubuntu-v7-failed-report.json), [receipt](ubuntu-v7-failed-receipt.json), [authoritative failure](ubuntu-v7-authoritative-process.json), [complete failed campaign and exact pre-fix source archive](ubuntu-v7-failed/fourth-batch-ubuntu-v7-failed-complete-evidence.manifest.json), and [independent full readback](ubuntu-v7-independent-readback.json).
- [Minimal patch](bootstrap.patch), [nine actual fresh-process regressions](bootstrap-regression-report.json), and [guarded application receipt](bootstrap-guarded-apply.json). The full clone, before/after fix, regression and guarded-application directories are inside the V8 archive.
- The first V8 preparation refused an incorrect wrapper assertion requiring byte-identical campaign text despite changed source-map pins and admission paths. It started no native campaign. Its raw failure and partial admission are retained; the second preparation verifies that only those exact identity literals differ.

Each campaign contains four unreadable, disposable live fixtures: two mode-000 journal-open fixtures and two mode-0200 next-task fixtures. Their exact metadata and owner-proof identities are retained. Each is explicitly absent from its owner's declared retained-byte roster. No declared retained payload is omitted, and no original fixture is chmodded or rewritten.

## Isolated component qualifications

The seven original packets retain their own exact source/artifact identities, original/native observations, actual failed attempts and complete archive parts. Their bytes remain unchanged.

- [AckRecord encoder](journal-ack-encode-evidence-package-v1/sealed.json).
- [Ack set and contains](journal-ack-set-evidence-package-v1/sealed.json).
- [Ingress packer](journal-ingress-pack-evidence-package-v1/sealed.json).
- [Journal log encoders](journal-log-encode-evidence-package-v1/sealed.json).
- [Submission decoder](journal-submission-decode-evidence-package-v1/sealed.json).
- [Complete typed journal reader](journal-typed-read-evidence-package-v1/sealed.json).
- [Observed module-process scheduler](worker-parallel-evidence-package-v1/sealed.json).

[Packet identities](packets.json) bind every original packet file.

## Repository and project scope

The [exact-parent repository and publication packet](repository-controls-e0a9/sealed.json) binds commit `e0a9ffc2090f96af0496e0bc2dafaf02c228fce9`: 1,844 tracked Markdown files, 10,337 local links, all 58 repository controls, an independently verified complete checkout, and the normal fast-forward publication receipt. Its earlier missing-input and compression-launch failures remain preserved. These parent-commit checks are separate from the new commit's post-commit publication validation.

This qualification covers the combined general-worker group in the admitted runtime. It does not claim execution of every external CI group, whole-chain native completion, target-profile expansion or production activation. The project inventory remains **26 original packages, zero retired packages and nine open project-level gates**.
