# Native ARM64 execution of NDS1 and M04

The original frozen directory-sync and TCP-frame programs completed direct execution on Linux aarch64 at [903b39b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/903b39b206d1f1f738482becb837db3786c5046a). The HIA source, archived ELF and original replay programs retain their published bytes.

| Executed obligation | Actual result |
| --- | ---: |
| Original source and archive refusal tests | 7 passed |
| NDS1 finite vectors | 8,949 passed |
| Filesystem calls against the freshly compiled original Rust oracle | 128 passed |
| NDS1 ABI guards | 4 passed |
| Original M04 TCP tests | 10 passed |
| Separate original EINTR replay | 1 passed |
| M04 guarded cases | 16,552 passed |
| M04 ABI guards | 4 passed |

The native Linux VM is hosted on ARM64 macOS, with Rust 1.95.0 and glibc 2.41. The original runner checks the native Python and ELF machine, exact output streams, read-only inputs, W^X mappings, unchanged filesystem fixtures, borrowed sockets and the original raw EINTR assertion. No QEMU process is used.

The first image's loader rejected the TCP executable because GLIBC_2.39 was unavailable. Its actual failure is retained under previous-runtime in the archive. The compatible image reran every original obligation.

## Recorded artifacts

- [Original report](report.json): unchanged bytes emitted by the original replay.
- [Observation and member inventory](observation.json): source, runtime, image and exact output identities.
- [Original natural terminal](runtime-terminal.json): exit zero with complete durable output.
- [Raw observations](artifacts.tar.xz): all result streams, refusal tests, command records and the earlier loader failure.
- [Image recipe](Dockerfile): the fixed ARM64 Rust image used for this run.

The entry point remains scripts/ci/hia_nds1_m04_native_replay.py with --mode local, the exact source commit, Rust 1.95.0 and a fresh external output directory. It verifies the historical ingress from commit 4e6de45cde63be5df266388683c2470d046eb5bd.

## Acceptance scope

This is a finite replay of frozen NDS1 and M04 components. Fresh HIA recompilation, current full Node or Worker acceptance and whole-chain retirement remain separate obligations. Nine global gates remain open and zero retained packages are retired. The observation does not claim a GitHub-hosted run or bare-metal execution.
