# Borrowed socket nonblocking setup: finite cross-target experiment

This observation uses the exact eight-file standalone socket_nonblocking_v1
candidate bound to the independently executed x86-64 Direct/Selfhost receipt.
The parent receipt is retained in the archive and every one of its original
source identities was rechecked before and after the additional experiment.
The original two Node ingress call-site contexts were independently
re-extracted from 30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9. The retained
Rust std set_nonblocking implementation was independently re-extracted from
the pinned Rust 1.95.0 source and matched exactly. The existing standalone
Rust differential fixture is compiled unchanged; no ordinary ingress,
public-write, PQ, TLS or deployed socket consumer is selected.

The unchanged HIA step compiles on both LLVM targets under the previously
reviewed experimental external three-loan ABI, without an additional compiler
modification. The original HIA action 16 is the semantic ioctl identifier
from the x86-64 source, not the AArch64 Linux syscall number. The additional
standalone linux_aarch64.S is a synchronous transport mapping that already
validated action to actual ioctl syscall 29. It uses one stack-aligned
c_int, preserves the original borrowed descriptor, full raw return, FIONBIO
request 0x5421 and Boolean option; it decides no errno, retry or ownership
policy. Unknown identifier, wrong request and non-Boolean option trap before
a syscall. The additional AArch64 C header assertions verify actual ABI
constants and LP64 geometry with the actual cross compiler. The original
Linux x86-64 shim, HIA and existing qualification entrypoint are untouched.

## Actual observations

- Native x86-64 and AArch64 ELF via pinned QEMU Linux-user each pass the
  **five unchanged original Rust differential tests**. Actual local IPv4
  and IPv6 listener/accept and connected stream behavior, O_NONBLOCK
  descriptor-description sharing across clones, FD flags, local/peer
  addresses, preserved read/write timeouts and nodelay, real EAGAIN,
  resumed blocking read on peer data, EBADF diagnostics, and the original
  malformed transition conditions all pass. No service outside loopback
  is contacted.
- The exact original targeted ioctl trace test also passes under host
  strace and QEMU -strace. Each trace shows exactly four successful FIONBIO
  calls in the original/std true,false and HIA-selected true,false order,
  option values 1,0,1,0. No extra FIONBIO call or error retry occurs.
  Raw process-specific trace paths, PIDs and addresses are not made public;
  exact trace hashes and the finite operation/option/result inventory are.
- Each target independently executes 8,278 guarded transition calls over
  both flags and all natural errno numbers, including EINTR as a returned
  error (no HIA retry), positive C-int return boundaries, invalid status,
  invalid phase/flag/reserved words, short input/output, untouched input,
  scratch and suffix bytes. A static read-only input and four external ABI
  guards (extent/null/wrap/alias) also pass. Both raw outputs match exactly:
  1,788,080 bytes, SHA-256
  dbde16e09e0f32d564031920ad2f0501039fe59af72deec64cc853c06e1490ce.
- Three separate freestanding AArch64 QEMU negative executables exercise
  wrong semantic syscall ID, wrong FIONBIO request, and non-Boolean option.
  Each exits via SIGTRAP (shell 133), with no ioctl syscall in its actual
  trace. The exact ELF/object bodies and private trace hashes are retained,
  not core dumps or process-specific trace contents.

The real FIONBIO signal-interruption case is not induced: EINTR handling
is a deterministic returned-result observation. The AArch64 execution is
QEMU Linux-user on an x86-64 host, not physical/native ARM hardware.
The source addition does not change any stock compiler, target/producer
pin, registry gate, or production selection. Full native ARM and
production consumer qualification remain separate obligations.

## Reproduction

Use observation.json to verify the exact archive/member byte lengths and
hashes before extracting into a fresh private work directory. The report
binds the upstream stock file identity manifest (186 exact original Git
blobs), reviewed experimental addon, exact Rust/compiler/IR/object identities
and identified dynamic runtime libraries.

1. Use pinned Hepta f33d8da316de8fdf27b504371f1a5310997ff548 with the earlier
   reviewed experimental three-loan byte module from the Ack observation.
   Assemble unchanged step.hepta with hepta.hia_agent_assembly.assemble_program.
   Emit for hepta.hia_program_llvm.TARGET and TARGET_AARCH64 via
   emit_byte_probe(exports=(("f0",1<<20),)); use compile_byte_probe with the
   pinned Clang 20.1.2. Compare original Core, IR, object and f0/abort symbol
   inventory with the archived compiler-only receipts.
2. Verify the original eight component sources and historical source
   snippets against the parent receipt. Compile abi_check.c and linux_x64.S
   with cc -c, and abi_check_aarch64.c and linux_aarch64.S with the actual
   aarch64-linux-gnu-gcc -c. Compile socket_nonblocking.rs unchanged with
   pinned Rust 1.95.0, --edition=2021 --test and separate -C link-arg flags
   for the corresponding HIA object and transport. For AArch64 use
   --target aarch64-unknown-linux-gnu -C linker=aarch64-linux-gnu-gcc.
   Remap the private source directory to "." and the pinned Rust source
   root to "/rust-src" to exclude local private paths. Run the x86-64 ELF
   directly and the AArch64 ELF using the exact pinned QEMU binary and
   identified GNU sysroot (-L), each --test-threads=1 --nocapture.
3. Repeat the original
   exact_one_ioctl_for_each_original_and_hia_boolean_request --exact
   --test-threads=1 test under strace -f -s 0 -e trace=ioctl and QEMU
   -strace respectively. Require exactly four successful FIONBIO traces,
   values 1,0,1,0. Keep raw traces private.
4. Compile guards.rs using --edition=2021 -O with the same target linker
   and only the corresponding f0 object. Execute both actual ELFs;
   compare the exact raw streams and require all source-level assertions.
5. For the three ARM-specific transport refusals, build arm-refusal.S with
   aarch64-linux-gnu-gcc -DCASE=1,2,3 -c and link each with the newly
   compiled AArch64 transport object via the pinned LLD 18
   -static -e _start. Execute under QEMU -strace in the private environment,
   with core dumps disabled. Require SIGTRAP/133 and no ioctl before the
   trap. These are malformed synthetic transport controls, not signal
   delivery during a real FIONBIO syscall.
