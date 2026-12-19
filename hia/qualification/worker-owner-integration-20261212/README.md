# Complete Worker owner integration, 2026-12-12

This candidate composes four complete operations: clock-dependent Ack append,
private automatic submission, typed manual submission and task-lock lifetime.
The original 26 Rust packages remain. No complete Worker entry, cross-target
qualification, package retirement or production activation is admitted here.

## Fresh observations after source recovery

| Operation | Executed observation | Exact original comparison on final commit |
| --- | --- | --- |
| Ack append | Three native-only unittest methods; four C11/C++17 O0/O2 clients, 117 calls each; live clock, private refusal, source and linked instruction checks | Pending full seven-method suite |
| Automatic submission | Complete shared image rebuilt as a dependency of the typed manual image; mixed native callers execute the shared automatic/manual context | Pending full eight-method suite |
| Typed manual submission | 712 Direct/Selfhost HIA value calls; 234 native cases; four persistent C/C++ variants with 24 calls each; five actual mixed mutex waits | Pending full eight-method suite |
| Task lock | Fresh exact native image; 76 complete Direct/Selfhost path outputs and 14 refusals; 38 filesystem/lifetime cases; four C/C++ consumers with 32 repeated calls each | Pending full six-method suite |

The fresh Ack image is 297384 bytes, SHA256
`d7e9a554e6bff761ed514778e78f51baf393da2c059a299dd18f1b3b799ee6ef`.
The fresh typed manual image is 951088 bytes, SHA256
`d43f7de08ee8b46e26e8014c5c9a9cc00ffafcbbbecae3c6787a736395f090e6`.
The fresh task-lock image is 59288 bytes, SHA256
`6c82206fb3e06a7d3f9c3127b23e6570917000bbb416573a51cbb0f5395820df`.

Complete raw observations and actual products are retained in the
[artifact manifest](artifact-manifest.json), with the
[Ack observation](ack/ack-native-result.json),
[typed manual cases](typed-manual/native-cases-v1.json),
[task-lock filesystem observation](task-lock/local-functions-v1-result.json)
and [task-lock path observation](task-lock/path-native-v3-result.json).
The archives retain their complete build and invocation inputs. Native-only
results do not establish equality to an unexecuted Rust reference.

## Source recovery and retained failures

The previous volatile checkout disappeared after an unpublished integration
commit. Its incomplete object graph and missing raw receipts are not presented
as a usable commit or a new PASS. Ack and automatic sources were restored from
their frozen archives; manual and task-lock sources were reconstructed and
freshly built. The Ack authoring output now has exactly one trailing newline;
its actual native image remains byte-identical. The reconstructed manual adapter
has a newly measured image identity, rather than an inherited binary claim.
The [recovery boundary](recovery-boundary.json) records this distinction.

Initial builds refused absent exact compiler qualification inputs before native
execution. Those tracked inputs were restored without replacing their contents.
A task-lock archive write encountered local ENOSPC after successful execution;
the complete observation was subsequently archived and verified, without using
the incomplete archive as evidence. The source tree and retained original test
requirements were not relaxed to accommodate these infrastructure failures.

## Integration gates

The four dedicated modules add 29 methods to the existing Worker discovery.
Their evidence directories are included in the same always-retained CI upload.
All 37 external groups, the 1200-second Worker budget and original 60-second
operation deadlines remain. The workflow stays below its existing 490000-byte
publication ceiling. Full original suites and exact committed-source Cargo,
format, Clippy, integrity and link gates require their own execution records.

Inventory is 558 kernels, 186 foundations and 988 HIA sources. All nine global
gates remain OPEN, and every new owner retains false node-integration and
retirement flags. The sole development plan remains
[the canonical plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).

The frozen integration controls passed all 88 methods in 158.271 seconds, with
4965 qualification inputs identical before and after execution. The
[complete control receipt](integration-controls/result.json) preserves the
source interval and its actual HEAD; this remains distinct from the required
final remote commit campaign.

The [raw process-control archive](integration-controls/worker-process-evidence.tar.xz)
retains all 55 process evidence files byte-for-byte, including the intentional
incomplete unittest output with its trailing space. Archiving preserves that
negative observation without rewriting raw bytes for whitespace lint.
