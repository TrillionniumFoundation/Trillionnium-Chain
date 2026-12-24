# Explicit direct HIA AArch64 object API

This increment adds a reusable object producer in `hia/tools/direct_target.py`, a separate target lock, a command-line entry point, and actual functional tests. The original `hia/tools/toolchain.py` and `hia/toolchain.lock.json` retain every byte, so existing producers keep their original complete-file pins.

The target lock selects Hepta revision `62649f3b05e84ef1309837de52958ca6df8fb923`, tree `189b18b3532ac745743e4deed2d560ec10250f27`, Core schema `hepta.hia.program.v8`, backend `aarch64-direct`, and target `aarch64-unknown-linux-gnu`. The compiler checkout must already exist, match this revision and tree, and be clean. The API reads the original HIA composition helper and verifies its locked identity.

## Usage

From the repository root, with Python 3.11 or later and the pinned compiler checkout available:

~~~sh
export HIA_DIRECT_TARGET_TOOLCHAIN_ROOT=/path/to/pinned/Hepta
mkdir -p /path/to/fresh-output
python3 -I -B hia/tools/build_direct_target.py hia/platform/tcp_frame_io_v1/step.hepta /path/to/fresh-output/program.o --byte-export f0 --receipt /path/to/fresh-output/receipt.json
~~~

The object and receipt destinations must be fresh. The current borrowed-buffer profile requires exactly the explicit export `f0(readbuf, mutbuf, mutbuf) -> u32`. Python callers import `build_direct_target_object` from `direct_target` after adding `hia/tools` to their module search path. It returns the producer receipt and the admitted Core document. A caller can pass `toolchain_root` explicitly instead of using the environment variable.

The producer composes the original HIA source, admits Core v8, and emits the ELF64 AArch64 object through the direct backend. During this emission context, an audit hook refuses external process launches. Git identity checks take place outside that emission context. The API verifies the artifact, import/export inventory, compiler-declared source identities, source stability and producer claims before returning.

## Actual qualification

The retained run executed all nine unittest methods and emitted seven real objects: six API components plus a second M04 object through the CLI. Every object matches the corresponding original native-execution input exactly.

| Component | Object bytes | SHA-256 |
| --- | ---: | --- |
| NDS1 directory synchronization | 32832 | `9c7a8b39be98451ba9bcfbd2e8a2c49c1b1063dab8f58adf54b14a25a547e0f2` |
| M04 TCP frame I/O | 19992 | `efc1c18ea4eadd8f1178a05153b600412a1cff0f2986425a23147c3d30f51584` |
| Worker waitid | 13016 | `b09fe3584effcd1acbcf874dba481f3c3bb448e17fdc7acafbcc181d42da6cb2` |
| Worker pidfd | 10400 | `691c4f01eedca65172370d28cac4af6fbc8218c1d457047325c1f5dc7173c1f0` |
| Worker process-group signal | 10960 | `637bcdc16b3128d7aaf7ed1931627f55c70bf5208ea629112c9a6bb34f5dd0db` |
| Worker borrowed pipe | 22200 | `f148668dbf5c0146fb1f385da3cfca1f439bcc7b44a88ef066d033e4146606b4` |

The suite also checks unlocked targets, invalid export contracts, preservation of existing files and symlinks, an actual incorrect Git checkout, sources outside the component root, a real blocked process launch followed by release of the context, and a duplicate-key target lock. The source observer checked 10,741 materialized files, their modes, and the Chain and compiler Git indexes before and after the run.

## Evidence and scope

- `report.json` records the observed scope and identities.
- `runtime-terminal.json` preserves the exact successful terminal response.
- `test-output.txt` preserves the original unittest output.
- `artifacts.tar.xz` contains the seven raw objects, six raw Core documents, seven explicit receipt projections, the original empty test stdout, and their manifest. Only each receipt's `output` coordinate is projected to its archive-relative object path. The manifest retains original and published identities and the verified inverse equality; every other receipt field and producer claim is unchanged.

This qualification runs the compiler and CLI on the host and emits AArch64 objects. Target programs are not executed by this suite. The prior component-native evidence remains a separate observation; the NDS1 and M04 direct-object run is in `hia/qualification/nds1-m04-direct-aarch64-913b`. The compiler driver remains hosted Python, with self hosting false. Full Node, full Worker, whole-chain migration and retirement require their own gates. All nine global gates remain open and retired package count remains zero.

The earlier trial that appended the API to the stock helper is retained privately as a superseded observation: its object tests passed, but it would invalidate the existing full-file helper pins. This published independent module preserves those pins.
