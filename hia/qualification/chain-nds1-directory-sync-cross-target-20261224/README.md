# Finite NDS1 external-byte directory-sync cross-target experiment

This observation executes the unchanged Chain NDS1 HIA entry and the 13 exact
predecessor helpers selected by the original component composer. The public
source identities and composed Core digest are retained in observation.json.
It is an independent experimental route, not a production owner or promotion
of the existing Linux x86-64 Selfhost gate.

The previously reviewed experimental three-loan LLVM module (see
chain-ack-external-byte-cross-target-20261224) rejected this original Core
because its implicit scalar entrypoint inventory contains nc_errno. The
archive contains the narrow additive patch admitting only the exact reviewed
Core/input SHA and that exact scalar-helper roster. All other mixed scalar
Core identities are still refused; an otherwise valid module-name mutation
was tested and rejected. Stock LLVM is unchanged. Both freshly emitted
objects define only f0 and import only abort. This is the packed external
borrowed-byte ABI, not the private Selfhost complete u32 return contract.
The original HIA's syscall action numbers are semantic x86-64 identifiers;
the experimental transport maps openat 257 / fsync 74 / close 3 to the
actual AArch64 56 / 82 / 57. It admits only the expected action geometry and
read-only flags, dispatches actual kernel syscalls, and returns their full
signed result to HIA. It does not choose retry/error precedence or close
policy. No production transport or target pin was edited.

## Observations

- Native x86-64 ELF and exact pinned x86-host QEMU AArch64 ELF: each 8,949
  original independent step-vector observations, compared byte-for-byte to
  the original vector expected status, output and state. This includes
  all Linux errno numbers, repeated EINTR results, close-error precedence,
  raw paths, malformed geometry, short capacity, invalid state and atomic
  refusal. Exactly two original cases larger than 1 MiB are excluded because
  this experimental external ABI has the existing reviewed 1 MiB ceiling.
- Each ELF additionally executes 16 raw pathname fixtures eight times in
  one private temporary directory, including regular files, directory,
  symlinks, non-UTF-8 name, missing, ENOTDIR, loop, empty and interior-NUL.
  Expected statuses come from an actual Rust 1.95 std File::open followed
  by sync_all, using the same path bytes in the same isolated directory.
  Each target records 104 openat, 64 fsync, 64 close; 64 successes, 24 ENOENT,
  8 ENOTDIR, 8 ELOOP and 24 NUL refusals with no kernel syscall. AArch64 QEMU
  syscall trace independently confirms the three syscall counts. Fixture
  regular content remains unchanged. Both complete raw output streams are
  identical, 2,381,000 bytes each.
- Each ELF also executes four packed ABI guard refusals (extent, null,
  unsigned address wrap, alias), checks untouched backing and records exact
  return values. Input test records are in the read-only ELF load segment;
  output and state have explicit guards and suffix comparisons.
- Real EINTR, real fsync/close error and high descriptor injection were not
  induced in the temporary filesystem; those conclusions are from the
  independently expected transition vectors only. The finite route checks
  status parity, not every Rust error object's Debug representation,
  allocation-failure timing, physical durability, pointer provenance,
  concurrency, whole-chain qualification, or native physical ARM. QEMU
  is an emulated AArch64 Linux-user execution on an x86-64 host.

## Reproduction

Use the exact source and compiler identities in observation.json. Extract
artifacts.tar.xz into a fresh private directory; it has an exact member
inventory in the report. Compare every member's SHA-256 and length prior to
execution. The archived ELF has no dependency on a user checkout. The
reproducible source-level route is:

1. Prepare clean Hepta f33d8da316de8fdf27b504371f1a5310997ff548 and verify
   the stock file identity inventory. Apply the earlier experimental
   three-loan byte probe patch from the Ack observation then this archived
   nds1-experimental-admission.patch, checking both addon identities.
   Do not change stock LLVM or Chain production toolchain.
2. In Python with that package and the source-bound Chain tree, call
   hia.tools.toolchain.compose_source on the original
   hia/platform/node_directory_sync_v1/step.hepta, compare the exact captured
   sources, then hepta.hia_agent_assembly.assemble_program.
   Invoke hepta.hia_program_llvm_byte_probe.emit_byte_probe for
   hepta.hia_program_llvm.TARGET and TARGET_AARCH64 with exports=(("f0", 1<<20),).
   Compile with compile_byte_probe and the pinned Clang 20.1.2. Compare the
   emitted IR and object identities, each actual object inventory, and
   complete source identities. The two archived compile receipts are
   compiler-only; execution is separately observed in run-summary.json.
3. Run generate.py with the exact Chain fixture on PYTHONPATH.
   Compile oracle.rs with pinned Rust 1.95.0, --edition 2024 -O.
   Create a fresh mode-0700 fixture directory with subdirectories
   directory and the byte name ff800a, regular file contents
   "original bytes remain intact", symlinks directory-link -> directory,
   regular-link -> regular, cycle -> cycle, dangling -> missing. Work
   exclusively inside that fixture when executing the path operations.
   Run oracle with paths.bin on stdin to generate expected-path-status.bin.
4. For x86_64 and aarch64, compile driver.c using pinned Clang
   --target=<arch>-linux-gnu -O2 -ffreestanding -fno-builtin
   -fno-stack-protector -fno-pie -c, and entry.S using
   --target=<arch>-linux-gnu -c. Link the entry, driver and compiled
   original f0 object with pinned LLD -static -e _start.
   Inspect ELF PT_LOAD flags and sole f0 export of the object.
5. In the fixture, execute x86_64.elf directly and aarch64.elf with the
   pinned QEMU AArch64 static binary, capturing raw stdout to the separate
   actual.bin files, and QEMU -strace to a private log. Run verify.py.
   Verify exact syscall trace counts and fixture content. The raw syscall
   trace itself contains process-local addresses/PIDs, so only its exact
   original SHA-256 and operation counts are retained, not the raw log.

No stock compiler/producer pin alteration or complete Chain ARM admission
is inferred. The two wide path vectors, the real kernel failure/retry
cases, native ARM replay, full public transport, and production integration
are independent outstanding gates.
