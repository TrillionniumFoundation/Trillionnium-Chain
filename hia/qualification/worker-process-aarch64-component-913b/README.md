# Native AArch64 Worker process I/O

This candidate connects the existing Pipe, waitid, pidfd and group-signal HIA programs to the ordinary Worker collector through the explicit `aarch64-direct` profile. The collector and four Rust production bridges preserve their original bytes. The four syscall transports and independent direct-target API use the separately tested source bytes.

The fixed parent is `2d4f58eb8d7b3955b49abc4e2f4a9dfba86d4083`, tree `d101d8e8a49672f47d7e534e6702d16af057ec23`. The component has 28 source changes (12 modified, 16 added) and 2,906 actual tested source files.

## Actual validation

Native Linux AArch64 execution used the fixed image `sha256:8cac439f94b48a43483ffcfb5cb724dddf762f7e22e1a8638d60d43a0357fdee`, network disabled, user 501:20, two CPUs, 2 GiB and 256 PIDs. Rust 1.95.0 used unchanged locked dependency versions.

| Configuration | Collector tests | Unit build | Ordinary executable | Strict Clippy |
|---|---:|---|---|---|
| Original Rust / no candidate features | 15 | Passed | Passed | Passed |
| All four candidates / AArch64 direct | 38 | Passed | Passed | Passed |

All 20 component commands completed naturally with exit 0 and complete durable logs. Each selected executable contains eight actual native objects, 50,224 complete executable bytes and 107 exact CALL26 bindings. Both unselected executables exclude all nine native symbols. Executable proofs reject writable executable loads and executable stacks.

Fresh direct compilation, target ABI assertions, assembly and archive construction passed. The four original x86 selfhost producers were rerun on their exact current dependencies; all four old archive byte streams remain identical. Eight typed manifest/binding files bind the new source context. Stock compiler pins, four original HIA programs, collector ownership and cleanup behavior remain intact.

The original full migration source gate and native formatting check of the five changed handwritten Rust files passed. No new `.hepta` program was introduced; migration and portability registrations remain byte-identical.

## Evidence and limits

[summary.json](summary.json) records exact scope. [source-map.json](source-map.json) contains all 2,906 five-field source identities. [source-inverse.json](source-inverse.json) retains full original/current bytes for the 28 changes. [artifact-index.json](artifact-index.json) identifies every original member in [artifacts.tar.xz](artifacts.tar.xz), including reports, command streams, source definitions, runtime envelopes, objects and immutable executables. The three earlier preparation/observer failures are retained without relabelling.

The new ARM manifest projects only four compiler receipt `output` values to archive-relative coordinates; the original receipts and complete inverses are retained. The direct backend is not described as selfhosted.

This is component validation. It does not claim the full Worker 9-mode / 27-suite / 36-image qualification, complete Node qualification, hosted CI, production activation or whole-chain migration. Nine global gates remain open and no package is retired. Default Rust and original x86 selfhost profiles remain available. See the [production contract](../../platform/worker_process_aarch64_v1/CONTRACT.md).
