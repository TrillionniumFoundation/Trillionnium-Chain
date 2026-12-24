# TCP_NODELAY standalone HIA owner, finite system-call evidence

See the standalone source contract in
../../platform/socket_nodelay_v1/CONTRACT.md. Original Node contexts at
231b894dd400b9af36d91995f0051f07fb228567 and original pinned Rust std
set_nodelay / setsockopt / cvt were extracted and checked byte-for-byte;
a mutated original ingress input was rejected by the source verifier.

## Actual independent routes

- Stock Direct and pinned E3 Selfhost, native Linux x86-64, in an independent
  clean pinned Hepta workspace and explicit empty-import test manifest:
  both actual five-test Rust differential rosters passed. Each targeted
  strace fixture has exactly four successful TCP_NODELAY operations, value
  sequence 1,0,1,0, length 4, level 6 and option 1. Stock Direct also ran
  the 8,302-case external byte-guard corpus. The exact Direct and E3 objects,
  safe selected compiler receipt fields, original raw receipt digests,
  source identities and actual outputs are included. The raw receipt paths
  and process-private traces were excluded.
- Independent reviewed LLVM experimental external ABI, native Linux x86-64
  and AArch64 under exact QEMU Linux-user: both actual five-test differential
  rosters passed. Actual local IPv4/IPv6 sockets preserved stream data,
  clone-shared options, timeout/FD flags, addresses and close lifetime.
  Real closed-fd EBADF, regular-file ENOTSOCK, UDP ENOPROTOOPT and Unix
  socket errors matched the original libc diagnostic path. Typed original
  TcpStream API was independently exercised on valid owned streams.
  The targeted test's x86-64 strace decodes four Boolean TCP_NODELAY
  calls 1,0,1,0; QEMU trace shows four successful setsockopt(…,6,1,…,4)
  calls without decoding its optval pointer. Its actual std getters
  separately assert each value 1,0,1,0 in the original and selected call
  sequence. No trace-based pointer-content claim is made.
- Each experimental target also executed 8,302 guarded state-transition
  observations and four external ABI guard refusals plus static read-only
  input. The raw output streams from both LLVM targets and the independent
  stock Direct route agree exactly, 2,058,928 bytes SHA-256
  2ee2d76aadf5d9d688d9c91f56286f51f9b55e0e1f1f30f4ac02bdaefdc590c6.

Original Node source/stdio behavior remains separate from the standalone
component's experimental transport. Returned EINTR is covered by the
independent finite corpus; genuine TCP_NODELAY kernel interruption has
not been induced. AArch64 is emulated, not native ARM. No stock compiler or
production toolchain pin, ordinary consumer, global default, TLS,
registry activation or retirement is inferred.

## Reproduction

Verify the exact archive/member hashes in observation.json before
extracting into a fresh private work directory. The report retains actual
source and compiler identities and full public raw outputs. On Linux use
only the exact pinned Hepta and Rust toolchains.

1. Retrieve the exact historical ingress Git blob at the named commitment,
   and run archived verify_original.py --ingress <file> --rust-src
   <Rust-1.95.0-library-source-root>. Compare the exact original binding
   and require the original mutation control to refuse.
2. For the stock route, put the exact step.hepta in an independent minimal
   migration source tree hia/platform/socket_nodelay_v1/step.hepta with
   the pinned Chain hia/tools/toolchain.py and hia/toolchain.lock.json,
   and explicit test-only components.json
   {"schema":"trnm.hia.component-includes.v1","includes":{}}.
   This step has no imports. Use stock build_native(kind="object",
   byte_exports=("f0",),backend="direct") and backend="selfhost" with
   the exact E3 compiler path and SHA. This is not a registration or
   production feature change. Compile linux_x64.S and abi_check.c with
   cc -c. Compile unchanged socket_nodelay.rs using Rust 1.95.0
   --edition=2021 --test and the matching HIA object and transport link args.
   Execute each in its own private mode-0700 fixture directory with
   --test-threads=1 --nocapture. Run the targeted
   exact_one_setsockopt_for_each_original_and_hia_boolean_request --exact
   --test-threads=1 under strace -f -s 0 -e trace=setsockopt.
   For the stock Direct external ABI only, compile guards.rs with
   --edition=2021 -O and the Direct object; execute and compare its stream.
   Do not execute external pointer guard cases on the private Selfhost ABI.
3. For the LLVM experiment, use clean pinned Hepta
   f33d8da316de8fdf27b504371f1a5310997ff548 and its exact stock identities
   plus the previously reviewed experimental three-loan byte addon from
   the Ack observation. Assemble unchanged step.hepta; emit and compile
   the exact f0 export with 1 MiB bound for TARGET and TARGET_AARCH64
   using pinned Clang 20.1.2. Compare IR/object and imports; no change to
   the previously reviewed addon is needed.
4. Compile ABI and syscall transport using native cc and
   aarch64-linux-gnu-gcc. Compile the standalone Rust test with
   --edition=2021 --test, and guards.rs with --edition=2021 -O, link
   corresponding experimental object/transport, and use AArch64
   --target aarch64-unknown-linux-gnu -C linker=aarch64-linux-gnu-gcc.
   Remap the private source directory to "." and the Rust library source
   root to "/rust-src". Directly execute the x86-64 ELF and execute ARM
   ELF with the pinned QEMU static binary and matching GNU sysroot.
   Use independent private fixture directories. Compare five-test
   rosters, targeted trace counts and the three equal guard streams.
