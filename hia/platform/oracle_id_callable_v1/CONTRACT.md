# Callable Oracle ID validation

This callable owns UTF-8 admission and the existing Oracle source/feed ID normalization decision. Its HIA entry delegates to the original `or_id` helper and an exact transitive closure of the existing HIA helper definitions. Source/feed error variants are chosen by the typed Rust caller; the native result carries the original normalization decision and canonical bytes.

The original Oracle `values.hepta`, concrete Serde implementation, 22-method interface, full original inline Rust crate, and retained tests are separate preserved inputs. The new entry does not call the counter arithmetic or hashing operations.

## Borrowed ABI

The static C entry has six machine arguments: immutable input pointer and length, mutable output pointer and length, and mutable workspace pointer and length. The caller provides valid, disjoint regions for the complete call. The Rust boundary uses an immutable `str` and two independent owned buffers.

The return value is 0 for a canonical nonempty ID, 1 for an empty normalized ID, and 2 for a noncanonical ID. On these three outcomes, output contains a little-endian u64 canonical byte count followed by those bytes; an empty outcome carries count zero. The source and feed callers retain their original typed `OracleError` variants and raw input string.

Transport refusals are 100 for invalid UTF-8 or an unrepresentable workspace extent, 101 for insufficient workspace, 102 for insufficient output, and 103 for an unexpected helper result. Transport failures never become successful ID validation or a fallback to the Rust validation algorithm.

## Bounds and publication

For n input bytes, workspace extent is checked as `512 + 2*n`. The original helper's metadata occupies the first 512 bytes. Normalization writes at most n bytes starting at offset 512. A noncanonical result then stores at most n raw bytes after that normalized string. All helper bodies are retained exactly; this bound must be verified against their complete composed closure.

Output needs eight bytes plus the actual canonical length, at most `8+n`. The complete capacity check precedes every output write. Output tails and immutable input remain unchanged. Workspace may change on an admitted call, including an output-capacity refusal.

This source is under implementation. No native build, C ABI, Rust consumer, cross-target, service-budget, package-retirement, or whole-chain qualification is claimed by this document. Those outcomes require the corresponding actual executions and retained evidence.
