# M04 original TCP frame I/O, experimental x86-64 / AArch64 observation

This finite observation executes the unchanged original Chain M04 HIA step
and the unchanged original Rust differential fixture. The exact original
ingress functions and slow-partial fixture were independently extracted from
the source at 4e6de45cde63be5df266388683c2470d046eb5bd and compared byte for
byte to the checked-in snapshots. No production ingress, TLS, Cargo selection,
Selfhost archive, stock compiler, target pin or retirement decision is changed.

The prior reviewed experimental three-loan LLVM byte module accepts the exact
M04 Core without further admission changes. Both fresh objects export only
f0 and import only abort. The original fixed 64-byte request and 32-byte
output remain unchanged. The 1 MiB borrowed ABI guard concerns these tiny
transition descriptors; the separate original TCP data path retains its
2 MiB frame limit and passes borrowed socket data slices to the syscall
transport without extending the HIA descriptor ABI.

The experimental Linux AArch64 shim is a direct architecture translation of
the existing Linux x86-64 syscall shim: setsockopt 208, recvfrom 207, sendto
206; SOL_SOCKET 1, SO_RCVTIMEO 20 and SO_SNDTIMEO 21 on LP64; MSG_NOSIGNAL
16384 on send. The original Rust fixture owns the TcpStream and absolute
Instant; both transports execute exactly the HIA-selected operations and
return complete raw results. Neither transport opens/closes/duplicates the
borrowed FD, interprets elapsed time, changes the clock, applies a retry, or
maps errno. All actual sockets in the original fixtures are local loopback.
No external service is contacted.

## Actual observations

- Exact unchanged original 10-test fixture passes on native x86-64 and on
  AArch64 ELF via exact pinned QEMU Linux-user and identified AArch64 GNU
  runtime. The roster includes both unchanged original slow partial-frame
  fixtures, true signal-induced EINTR, timeout/raw EAGAIN, closed peer EPIPE
  under default SIGPIPE disposition, limits and error ordering, reused
  borrowed FD, partial read/write, 2 MiB frame roundtrip, and malformed
  transition geometry. Both exact test ELFs were rebuilt with a Rust source
  path remap to omit host-specific paths and reran all ten tests successfully;
  the archived executables are those actually rerun.
- Independent targeted test rerun with host strace and QEMU -strace passes
  on both targets. Host strace explicitly observes interrupted recvfrom.
  QEMU reports interrupted syscall(s) and actual SIGUSR1 delivery; QEMU
  multi-thread trace lines can interleave. The original HIA native-path test
  itself expressly asserts an actual raw -4 result in SEEN, so the observed
  pass is not an injected synthetic result. Exact private trace digests and
  finite counts are retained, not the process-specific addresses/PIDs.
- Separate original-HIA f0 corpus: 16,552 guarded calls on each target,
  including every errno for timeout and data I/O for both modes, EINTR
  retry distinction, timeout saturation/microsecond truncation, frame
  limits, fixed input geometry and short output, malformed operations,
  exact status/output, unchanged input, unchanged scratch and suffixes.
  A static read-only input and four external ABI refusal controls (extent,
  null, wrapped address, alias) also pass. Output streams match exactly:
  4,104,928 bytes per target, SHA-256
  aa33f7a104dbfec84f6206aec8582d588f0d068a4465c455bd1f0c2462b6a8c2.

The observation is emulated AArch64 Linux-user, not physical AArch64,
and is not a production end-to-end admission or performance measurement.
It does not prove portable pointer lifetimes, concurrent borrower validity,
exact wall-clock scheduling, broader OS compatibility, TLS parity, or
whole-chain qualification.

## Reproduction

Use observation.json to check exact archive/member hashes before execution
in a fresh private working directory. It records actual compiler/IR/object
identities, Rust 1.95 and runtime shared libraries and target standard
library file identities. It also binds the reviewed experimental module and
all 186 stock upstream files actually used to the pinned Hepta revision
f33d8da316de8fdf27b504371f1a5310997ff548.

1. Recreate clean pinned Hepta and apply the reviewed experimental byte probe
   addon from the earlier Ack observation (no NDS1-specific addon necessary).
   Assemble archived step.hepta using hepta.hia_agent_assembly.assemble_program.
   Use hepta.hia_program_llvm_byte_probe.emit_byte_probe for explicit
   hepta.hia_program_llvm.TARGET and TARGET_AARCH64, exports=(("f0",1<<20),).
   Invoke compile_byte_probe with pinned Clang 20.1.2 and compare IR, object,
   and exact import/export inventory with the archived compiler-only receipts.
2. Compile unchanged linux_x64.S with cc -c and linux_aarch64.S with
   aarch64-linux-gnu-gcc -c. With pinned Rust 1.95, compile unchanged
   frame_io.rs using --edition=2024 --test, link the appropriate f0 object
   and transport via separate -C link-arg flags; for ARM specify
   --target aarch64-unknown-linux-gnu -C linker=aarch64-linux-gnu-gcc.
   Remap the independent working directory to "." and the configured
   Rust standard-library source root to "/rust-src" to remove local paths.
   Use the exact unchanged ingress-original-exact.rs and
   ingress-slow-original-exact.rs in the same directory. Run the x86-64
   executable directly and the ARM executable with the identified QEMU
   AArch64 static runner and its matching GNU sysroot (-L).
   Use --test-threads=1 --nocapture and exactly ten passing tests for each.
3. Repeat the exact test selector
   actual_eintr_retries_under_original_absolute_deadline under host strace
   (recvfrom, sendto, setsockopt, tgkill) and QEMU -strace. Retain the actual
   test outcomes, the trace digest and finite signal/errno witnesses.
4. Compile guards.rs with --edition=2024 -O, linking only the f0 object and
   the same target/linker selection; run direct native x86-64 and QEMU
   AArch64. Compare the two exact raw output streams and use the independent
   expected assertions in guards.rs, with no skipped cases.
