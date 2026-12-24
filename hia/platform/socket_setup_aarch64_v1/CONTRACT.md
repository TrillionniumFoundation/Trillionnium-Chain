# Direct AArch64 production binding for four borrowed socket operations

This producer binds the existing socket_nonblocking_v1, socket_nodelay_v1,
socket_peer_addr_v1 and socket_timeout_v1 HIA programs to native Linux AArch64.
It does not change their programs, Rust bridges, syscall transports, original
tests, original x86_64 producer or stock toolchain lock.

## Selection and ownership

Each existing hia-socket-*-native Cargo feature accepts its matching
TRNM_SOCKET_*_PROFILE=aarch64-direct only on native
aarch64-unknown-linux-gnu HOST and TARGET, little-endian, 64-bit Linux.
The existing selfhost branch and all feature-off rejection remain intact.
The new profile has no architecture fallback. Each component remains separately
selectable; selecting all four uses four distinct two-member static archives.

The APIs borrow TcpListener or TcpStream. No descriptor is duplicated, closed,
reopened or retained. The original Rust/OS error conversion, single-call
semantics, argument order and no-EINTR-retry behavior are unchanged. The timeout
bridge retains its exact standard-library InvalidInput materialization for a
zero duration. There is no new network policy, allocation limit or deadline.

## Target transport

| Existing semantic request | Existing ARM transport | Actual Linux AArch64 syscall |
| --- | --- | --- |
| nonblocking 16 / FIONBIO | linux_aarch64.S | ioctl 29 |
| nodelay 54 / TCP_NODELAY | linux_aarch64.S | setsockopt 208 |
| peer address 52 | linux_aarch64.S | getpeername 205 |
| timeout 54 / SO_RCVTIMEO or SO_SNDTIMEO | linux_aarch64.S | setsockopt 208 |

The semantic numbers in HIA and the Rust bridges are unchanged. The original
transport validates that request before issuing the actual target syscall.
Each original ARM ABI C source and every assertion are compiled unchanged.

## Reproducible artifacts

The published independent direct_target API pins Hepta revision
62649f3b05e84ef1309837de52958ca6df8fb923 and its source tree. The stock
toolchain.py and toolchain.lock.json remain byte-identical. The producer emits
f0 from each original HIA source, then changes only its ELF symbol coordinate
with objcopy. Complete sections, symbols and relocations are checked by the
retained M04 ELF verifier. Original assembly text is retained; exactly five
occurrences of its private transport symbol are replaced by the existing public
Rust FFI name and the byte-for-byte inverse is checked.

Each archive contains the complete step and transport objects, with fixed short
member names and deterministic GNU ar output. Three generated files per
component bind the archive hex, full source map and Rust build constants.
The native Cargo helper verifies source bytes, modes and read intervals before
and after staging the archive, and requires the exact component, target and
profile. The raw compiler receipt is retained as evidence. Only its output
coordinate is projected to a relative emission path in the installed manifest;
the single-field inverse must reconstruct the complete original receipt.

This directory adds no HIA program and requires no new migration-foundation
row. Existing component registrations and all original test source bytes remain
in force. The ordinary socket_setup_profile example exercises the same typed
borrowed APIs on its own loopback sockets. Source preparation or artifact
emission alone is not component execution, whole Node qualification, or whole
chain qualification. Actual target, default and retained x86_64 results are
reported separately.
