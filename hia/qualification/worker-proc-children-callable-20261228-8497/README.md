# Native proc children callable validation

Base: `d48402bf3017f3d683ec403733c221fdede3f6e9`, 2026-12-28 America/New_York.

The callable static archive executes the existing HIA child-list parser through the exported six-word borrowed ABI. HIA owns whole-input UTF-8 validation, Unicode whitespace, u32 conversion, ordering and deduplication. The Rust bridge makes one native call and reconstructs standard typed errors only after refusal. It performs no successful Rust parser fallback. The seven callable source files match the exact bytes recorded by the executed builder.

The [native build record](proc_children_native_build.json) binds the actual selfhost compiler, complete source inputs, object, machine code, deterministic archive, and independent ELF/archive checks. The archive is 55,030 bytes with SHA-256 `6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5`. Six actual C/native test methods passed, including 1 MiB complete inputs, 165,669 distinct IDs in ascending and descending order, refusal atomicity, guard pages and 2,048 concurrent calls. An initial GNU archive symbol-index alignment refusal was retained before the corrected independent parser passed.

The [actual Rust 1.95.0 execution](proc_children_rust_observation.json) compares 189 original/parser cases, three real live/unreaped/reaped proc observations, two oversized-input refusals and ten intentionally invalid ABI results. Standard error display, debug and UTF-8 metadata agree with the original loop. The remote task `1a2bf7ba27b-49c7-f513` terminated successfully with exit zero; formatting also passed.

The seven new callers are registered additively under the existing `worker-agent/proc-children` owner. [All 15 migration inventory controls](proc_children_migration.stderr) passed; complete source inventory reads 558 kernels, 328 foundations and 1,193 HIA sources after fetching the exact previously sparse evidence inputs. The frozen v1 inventory remains byte-identical.

This commit publishes the single-file callable. Ordinary Worker selection is being implemented separately, preserving read-directory, deadline/retry, NotFound and process-ownership semantics. No package retirement or whole-Worker acceptance is asserted by these results.

The existing staged-source gate first refused the changed inventory against its previous corpus pin. The current corpus now records exactly this reviewed additive inventory transition, preserving all 3,877 other source pins, every required path, historical transition and acceptance flag. No gate implementation changed.

The unchanged [28 project boundary tests](project-boundary.stderr.txt) also pass, including staged-versus-worktree source admission and fast-forward/protected-branch refusals.
