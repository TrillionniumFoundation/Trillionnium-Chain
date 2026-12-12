# Native Worker subreaper installation

This persistent, static Linux x86-64 owner executes the complete retained
`descendant_owner::install()` boundary from
[command_runtime_exec.rs](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
One process keeps the initial installation result across repeated calls. Each
successful call obtains its own actual PID, reads its own proc identity, opens
the real task directory, and probes an actual self pidfd with the original wait
flags. The runtime uses syscalls and the compiled HIA proc parser; it has no
Rust, Python, libc, dynamic loader, external PID, path, FD, or claimed identity
input.

This implements the installation operation and its tested failure behavior.
Task snapshots, adopted-child classification, PID reuse checks, descendant
reaping, command pipes, command deadlines, and Worker CLI integration remain
separate work. No Rust owner is retired or production path activated by this
component.

## Persistent installation semantics

`worker-install.elf` requires only `argv[0]`. Each stdin byte `1` invokes install;
EOF ends the process. The normal entry accepts no other command or runtime mode
option. The private anonymous mapping is allocated once and retained until
process exit. Its 1,114,112 bytes hold the initial result cache, request counter,
observation record, scratch structures, and bounded proc bytes.

The first call executes `prctl(PR_SET_CHILD_SUBREAPER, actual_getpid())`, matching
the retained rustix `Some(getpid())` argument. Success or failure is cached
permanently. A cached failure remains a failure even if the kernel property is
subsequently enabled. The SET attempt count remains one.

After the initial SET succeeds, every call executes these operations:

1. Recheck the actual subreaper property; a disabled property is an error.
2. Obtain `getpid()` privately, open `/proc/<self>/stat`, read at most
   1,048,577 bytes, close the held FD, and parse the actual bytes. The original
   accepted bound is 1,048,576 bytes. Only actual `ENOENT` represents an absent
   identity; absence still fails install.
3. Open `/proc/self/task` with the original Linux `opendir` flags, execute its
   actual `fstat` directory check, and close the directory stream.
4. Open a pidfd for the actual self PID and call
   `waitid(P_PIDFD, ..., WEXITED | WNOHANG | WNOWAIT)`. Only actual `ECHILD`
   succeeds. Unsupported kernels, permission errors, and an unexpected successful
   wait result all fail. Close the owned pidfd exactly once.

These later errors never overwrite the initial SET cache. Actual property and
comm recovery are tested within the same process. The retained synchronous
install has no operation deadline; the native implementation does not invent
one. Qualification owns a five-second external operation deadline and terminates
only the processes it creates.

### FD error precedence and fatal behavior

The exact retained Rust 1.95 debug comparison profile performs an IO-safety
`fcntl(F_GETFD)` check for File and pidfd OwnedFd destruction. Only `EBADF`
aborts; `EIO` and `EINTR` from that check are ignored, without retry. The native
owner performs those checks at the same boundaries. It signals only its actual
self PID and thread with `SIGABRT`, resets/unblocks that signal, and remains
fatal if delivery is denied. The precompiled DirStream path in this comparison
profile does not execute that extra check; the native directory path does not
add one.

| Boundary | Actual failure behavior |
| --- | --- |
| File or pidfd `F_GETFD=EBADF` | `SIGABRT`, no result for that call; this wins over an earlier proc read error |
| File or pidfd `F_GETFD` returns another errno | Continue to the original close, without retry |
| Proc File or pidfd close returns an error | Preserve the operation's outcome and expose the actual close return |
| Successful task-directory construction, then close returns `EINTR` | Continue, matching the original DirStream destructor |
| Successful task-directory construction, then close returns another error | Exit 101, matching the original panic termination; no result for that call |
| Failed task-directory construction, then cleanup close succeeds | Return the original construction errno |
| Failed task-directory construction, then cleanup close fails | Use the exact selected libc construction profile; retain actual close status separately |

No close is retried. A seccomp rule that denies close can leave the actual FD
open until process exit; qualification records those descriptors explicitly and
does not report them as already closed. Ordinary paths are checked for no
remaining proc, task-directory, or pidfd descriptors after every returned call.

## Observation and publication contract

The private 128-byte little-endian `WSUB0001` record is specified completely in
[abi.json](abi.json). It is a new observation namespace, not a replacement for a
retained network format or stored schema.

| Bytes | Contents |
| --- | --- |
| 0–7 | `WSUB0001` |
| 8–23 | Command, failed flag, stage, detail as four `u32` values |
| 24–47 | Initial SET cache and errno; request ordinal and SET attempt count |
| 48–55 | Actual self PID and actual queried subreaper property |
| 56–75 | Parsed self PID, parent, process group, and `u64` start time |
| 76–87 | Reader outcome, reader detail, reserved zero |
| 88–119 | Signed proc close, task close, pidfd close, and wait returns |
| 120–127 | Reserved zero |

Cache states are 0 uninitialized, 1 initial success, and 2 permanent initial
failure. Stages 1–7 identify the failing install operation; stage 8 is install
success. Stages 9–11 are only qualification controls. A property or reader not
queried is `0xffffffff`; a syscall not called is `-4096`. Failed identity reads
leave the identity bytes zero. A complete record can report a semantic failure
while the owner remains available for the next request.

Exit 0 means EOF after complete records, not that every install succeeded.
Invalid arguments or commands exit 64. Setup, internal ABI, and delivery errors
exit 71. Directory destructor failures exit 101, while IO-safety failures end
with `SIGABRT` (or fatal exit 134 if self signal delivery is blocked by a syscall
policy). No fatal operation publishes a success or error record. Earlier
complete records remain published. A transport failure after a partial write
can leave an incomplete trailing frame; callers must reject incomplete records.
The native protocol does not reproduce Rust's diagnostic stderr wording.

### Separate qualification entry

`install-qualification.elf` differs from the normal ELF only at byte 24, its
entry address. Its separate entry enables fixed, real-kernel controls: clear or
enable the subreaper property, set a fixed valid or invalid UTF-8 comm, and install
fixed close or F_GETFD seccomp faults. Commands 2–11 are listed in
[abi.json](abi.json). There is no arbitrary syscall, supplied path, FD, identity,
or runtime qualification flag. The ordinary entry refuses all these controls.

## Source-bound native construction

[emitter.hepta](emitter.hepta) is compiled and executed through the pinned HIA
self-hosted native backend. It emits the new static image. The hosted
[build.py](build.py) independently assembles and disassembles
[adapter_linux_x64.S](adapter_linux_x64.S), checks the exact syscall/call roster,
and compares the native emitter's complete bytes with the reviewed reference.
[authoring/generate_emitter.py](authoring/generate_emitter.py) reproduces the HIA
source; it is a source-authoring check, not a runtime emitter or fallback.

The image contains a 4,096-byte owner prefix followed by a derived copy of the
qualified [proc reader](../worker_proc_identity/README.md). The frozen reader's
source files and standalone ELF remain unchanged. Its captured standalone ELF
is 24,942 bytes with SHA-256
`e1fb21ee2ce1a0041e1bbbecd3f5d14a9171509dc16cd5a945d0599fc177da36`.
The new derived image has exactly these source-bound changes to the embedded
reader:

| Reader offset | New image offset | Old bytes | New bytes | Purpose |
| --- | --- | --- | --- | --- |
| 798 | 4894 | `45 31 f6` | `c3 90 90` | Return after storing the completed private record's byte count |
| 858 | 4954 | `b8 03 00 00 00` | `e8 51 f9 ff ff` | Call the owner's F_GETFD guard, which returns `eax=SYS_close` |

The second call targets the owner adapter's fixed offset `0xc00`. The original
close syscall, close-return store, and helper return remain byte-identical.
The full bounded-read body, parser call, and complete compiled parser text also
remain unchanged. The entire derived reader is checked against the exact patch
set, not just these selected regions. This is a new graph; it is not claimed to
be the unchanged standalone reader ELF.

The private reader entry receives `rsp % 16 == 0`, preserving the stock parser's
System V call alignment. The wrapper balances its private stack adjustment.
The close guard preserves callee-saved registers, the actual held FD in `rdi`,
and stack balance. Ordinary reader errors return to the persistent owner;
internal reader faults remain fatal and cannot become installation success.
Repeated live calls independently check stable stack and mapping addresses.

All four images are 29,038 bytes, with RX load and RW non-executable stack:

| Profile and entry | SHA-256 |
| --- | --- |
| `cleanup-errno`, normal | `b72117071f5a05597513d54613654eb60bed3e1fca87659d3d7626b533f8593c` |
| `cleanup-errno`, qualification | `ea2d3de77fc667bb6f1f914cf480cbfb512e8b4569c68d3150127d1be8a55949` |
| `construction-errno`, normal | `7c3592fb4ae87f0bf33e858fed688f1de8b972255189723a1a6291384bbf4ae6` |
| `construction-errno`, qualification | `7a9e85f05d3f95c650769ee01be11a45d5919ee5856c7273da9c6025cae95565` |

## Directory-construction libc profiles

The static syscall boundary must reproduce the libc used by the exact Rust
original. Failed `opendir` construction does not have one uniform cleanup errno
contract across all glibc releases. The reviewed older constructor calls
`__close_nocancel`, which can replace errno; the reviewed newer constructor calls
`__close_nocancel_nostatus`, which preserves the construction errno.

[libc_profile.py](libc_profile.py) selects only exact reviewed loaded-library
hashes, together with their recorded version. It rejects unknown identities;
there is no version-range inference or caller override. It records library path,
bytes, SHA-256 and selected profile, and rechecks them after construction and
qualification. Every live original that returns a result is independently checked
for the same actual mapped libc. The original build receipt also records the
actual Rust compiler path and binary SHA-256.

The current exact identity roster is:

| glibc version | Library SHA-256 | Profile |
| --- | --- | --- |
| 2.39 | `097407f53c91508039447fce0de01efeb60360abaa6508a47ec9023ff1d63514` | `cleanup-errno` |
| 2.41 | `c66a84daaeb6dc9e981282f22685037ba36914860f749c45dff6ab4273f4ffde` | `cleanup-errno` |
| 2.43 | `84039e504775f21108120293af37094656c586ae974c9b9b13aae26463e4a476` | `construction-errno` |

The 2.39 library hash was read from the same retained immutable Ubuntu image
used by the historical complete original qualification, image
`sha256:f1939517f8e52e8c0ae9dc8506a4a5334fe4ccd1305f2864543c2fb866c6b593`.
That is an immutable-image readback, not a contemporaneous library hash in the
old receipt. Its preserved original cases returned detail 5. The observed 2.43
original cases returned detail 13. A new vendor build or security update needs
its own reviewed identity and complete qualification before acceptance.

| Profile | Actual stat `EACCES`, cleanup `EIO` | Actual cleanup observation |
| --- | --- | --- |
| `cleanup-errno` | Exact detail 5 | `task_close=-5` |
| `construction-errno` | Exact detail 13 | `task_close=-5` |

This profile is fixed in each product. The ordinary runtime accepts no profile
argument. The cleanup images remain byte-identical to their historical pins.
The constructor-preserving variants change only 15 bytes at adapter offsets
`0x472..0x480`, without moving any syscall, call or private bridge. Both exact
variants are emitted by actual pinned HIA machine code and compared against
independent assembly. This remains an explicit ISA/OS boundary, not a claim
that emitted assembly literals are HIA business logic.

The complete original comparison still requires one exact byte projection on
the selected profile. The combined stat/close history checks the primary errno,
both actual failed closes, the unattempted pidfd close, and persistent descriptor
observations independently. It does not accept either errno interchangeably.

## Independent original comparison

[original.py](original.py) extracts the complete original install, its unchanged
OnceLock, Identity type, and bounded read/parse helpers from the retained source.
It verifies the full source hash before extraction. The
[Rust comparison driver](rust_reference.rs) uses real anyhow and rustix; thin
observers forward every original argument and result unchanged and only record
the stage, counters, and actual syscall outcomes.

The original executable is compiled by the exact retained Rust 1.95.0 compiler.
Its anyhow 1.0.103 and rustix 1.1.6 dependencies are checked against the full
retained Cargo.lock graph, including rustix `fs` and `process` features. A normal
qualification builds the isolated dependency closure with Cargo
`--offline --locked`. Environments without Cargo may supply
`HIA_WORKER_INSTALL_DEPS` pointing to the exact separately captured dependency
archive; every member and the capture manifest are checked before linking.
Neither mode substitutes an error shim or a rewritten install oracle.

[qualify.py](qualify.py) executes both owners as sealed executables with empty
PATH. Each history keeps one native and one original process alive across its
requests. It compares the 64-byte projection of original operation outcomes,
cache state, call order, real property and wait results byte for byte. Native
identity values are also checked against independent physical procfs reads.

The complete suite contains 47 histories, 233 matching returned records, and
15 normal-entry protocol observations. It includes 128 consecutive installs,
actual property and UTF-8 comm recovery, persistent initial errors after real
kernel recovery, syscall-specific failure/unsupported-kernel cases, real close
faults, and early and late fatal destructor/IO-safety failures. Targeted FD
filters bind File, DirStream and pidfd roles from the sole inherited executable
FD and independently check the real descriptor table. They do not assume that
the executable always occupies FD 3. A regression holds four ordinary parent
descriptors and repeats the directory non-guard and File/pidfd fatal checks to
prove that parent descriptor occupancy does not change the tested roles. Eleven histories end fatally with the same original termination;
three preserve four already published prefix records. Every fatal call adds
zero stdout bytes. Permanent seccomp errors are tested as repeated failures;
the suite does not claim to remove those filters to demonstrate recovery.

Development qualification preserved and corrected three actual discrepancies:
directory close EIO initially returned success instead of exit 101; failed
directory construction initially preserved the fstat errno instead of the final
cleanup errno on the historical glibc 2.39 profile; and F_GETFD EBADF initially
returned success instead of aborting. A later glibc 2.43 run exposed the opposite
construction-error contract. The profile-bound variants preserve both exact
behaviors. Failed observations remain separate from later passing runs;
expectations are not weakened to accept multiple results.

Run from the repository root with the pinned HIA/Rust environment and cached
locked Cargo dependencies, or the exact captured dependency closure:

```sh
bash scripts/project-preflight.sh
python3 -m hia.platform.worker_subreaper_install.authoring.generate_emitter --check
python3 -m hia.platform.worker_subreaper_install.qualify --output /absolute/new/output
python3 -m unittest hia.tests.test_worker_subreaper_install -v
```

Output directories must be new and outside `hia/`. Qualification captures native
images, complete source hashes, dependency hashes, independent disassembly,
actual stdout/stderr, exit codes, fd tables, and stack/mapping observations.
Source and dependencies are rechecked after execution. The dedicated tests also
reject mutated reader images, a changed original implementation, and an
unqualified dependency capture.

Set `HIA_WORKER_SUBREAPER_INSTALL_EVIDENCE` to a fresh absolute directory when
running the dedicated unittest to keep its complete `qualification/` child
directory at a known location. Without this variable, the test prints a newly
created retained temporary directory. Neither setup failures nor test failures
delete the original and native process observations. CI retains this directory
on success and failure, bound to the exact source SHA and run attempt.
