# Post-commit initialization cleanup candidate

## Scope and status
External candidate only. No Cargo or Node execution, no repository mutation.
The real seam is cached intent after SQLite commit and init-committed cut:
remove_file(marker)? then sync_dir(&directory)?. Original 103 bytes and all
17519 bytes of existing init-marker tests stay exact. The fixed Node14 parent is
396773 / 1b267993f47cb86496d3d222d0f486c67208f760784a347913821ba1b8b7cd9d.
No production rename occurs here. All earlier namespace checks, owner locks,
marker creation, Node14 I/O functions, four cuts and subsequent construction stay.

## Original std contract
Primary Rust1.95.0 source excerpts/URLs are captured in capture-r1/std195-contract.json
from library/std/src/fs.rs, sys/fs/{mod.rs,unix.rs}, sys/pal/unix/mod.rs,
os/fd/owned.rs and sys/helpers/small_c_string.rs.
Unlink executes once through cvt; EINTR is returned. File::open uses
O_RDONLY|O_CLOEXEC, no O_DIRECTORY/O_NOFOLLOW, and retries EINTR through cvt_r.
Fsync retries EINTR. Close is attempted once after success or error and ignored.
The original fsync error is not replaced by close failure.
Unix Path uses complete raw encoded bytes, no UTF8 or trim.
NUL path error is InvalidInput/raw None/Display exactly:
file name contained an unexpected NUL byte
Directory NUL is checked only AFTER successful unlink. A failed unlink prevents
directory validation or opening. The new HIA owner preserves this partial-effect order.

## Public boundary
Safe node_init_cleanup::cleanup(&Path,&Path)->io::Result<()> only frames paths,
calls trnm_node_init_cleanup_hia_v1(const u8*,usize)->u64, checks complete frame
integrity and guards, and decodes status. No fallback or pathname predicate.
0 success; 1..4095 unchanged Linux errno; 0x100000002 original NUL InvalidInput;
0x100000001 internal contract failure. Unknown u64 values refuse without narrowing.
Target is Linux x86-64, 64-bit usize. No raw/aggregate u32 or business length cap.
Allocation must succeed: allocator failure timing is NOT asserted equivalent to
std's separate stack/CString paths. No rollback is promised for ordinary errors.
Direct syscalls do not claim libc thread cancellation interception or std's
optional debug-only UB fcntl instrumentation. These are explicit platform limits.

## NCL1 immutable frame
Magic ASCII NCL1 @0, reserved zero LEu32 @4, marker byte length LEu64 @8,
directory byte length LEu64 @16; marker bytes @24, one explicit NUL terminator,
directory bytes, final explicit NUL. Exact length = 26 + both payload lengths.
Geometry uses checked extents. Interior NUL is legal framing and a later semantic
path error at the correct stage. Empty, non-UTF8 and control byte paths are allowed.

## Pure HIA owner and minimal transport
trnm_node_init_cleanup_step_hia_v1 uses the standard six-span ABI:
NCL1 readbuf; action output prefix64; persistent mutable scratch state prefix32.
State u64 words: phase@0, raw syscall result@8, held fd@16, saved errno@24.
Initial allzero. Phases 0 initial,1 unlink response,2 open response,3 fsync
response,4 close response,5 terminal. Each successful step resets raw to0;
transport writes only the complete syscall RAX at+8. Terminal is idempotent.

Action u64 words: kind@0 (0 done/1 syscall), public status@8, syscall number@16,
relative pointer mask@24, four arguments@32/40/48/56. Bits0..3 indicate frame
offsets; transport bounds-checks then adds frame base. It has no retry, filesystem
predicate, primary-error selection, descriptor state, or recovery fallback.

HIA stages: marker NUL scan -> unlink87; successful unlink -> directory NUL
scan -> openat257(AT_FDCWD=-100,O_RDONLY|O_CLOEXEC,mode0666); fd0..i32MAX ->
fsync74; result success or errno is saved -> close3 once -> saved status.
Unlink EINTR returns4. Open/fsync EINTR retry without a bound. Close raw result
is ignored completely. Valid negative syscall results are -1..-4095.
No metadata or new exists check; original cached intent remains the outer guard.

Private return0 publishes action; FFFFFFFF malformed frame/state; FFFFFFFE
short action/state span. Physical frame/terminal bytes checked before state
capacity. State validity before output capacity. Any refusal preserves output
and scratch completely. Success writes only first64 output and first32 state;
input and all suffixes remain exact. Spans are disjoint. NUL is a successful done
action with public NUL status, not malformed. Full NativeModule RAX (low32 Core,
high32 ABI status) must equal0; testq is required. Unexpected contract failure
does not promise rollback of earlier I/O or a fabricated success.

## Integration and inverse
The existing feature hia-node-init-io-native and TRNM_NODE_INIT_IO_PROFILE=selfhost
select cleanup together with Node14 initialization I/O; node_init_io_hia is
the existing native build cfg. Root supplies the additional module declaration
and the five-member source-bound archive. No new crate/lock dependency.
Node retains forbid(unsafe_code). Only the original two statements receive
default cfg and one safe selected call. store_inverse.json pins whole current
and parent files, exact old/new regions, prefix/suffix and unchanged tests;
then existing Node14 inverse restores its own original baseline.
No existing frozen Node14 file, object or qualifier is edited.

## Validation
Preparation runs original preflight, Rustfmt and standalone Rust metadata plus
assembly compilation only. Actual pure HIA tests must compare real Direct and
pinned Selfhost action/state output against independently captured std sequencing.
They must include all errno, NUL phase order, malformed/count/terminal geometry,
atomic refusal/capacity, tails, repeated EINTR, fd0/MAX, primary-error close
precedence and wide raw paths. Preparing or compiling a harness is not execution.
Future paired filesystem/std tests and scoped old initialization/cold-recovery
tests require separate actual execution evidence; no all-targets/all-features,
research/factoring example, full Node roster or production service is allowed.
All cryptographic constructions and libraries remain unchanged.

### Pure fixture adapter distinction
The existing Direct test wrapper has an established 1MiB borrowed-input bound.
The three explicit greater-than-1MiB cases execute on the actual pinned Selfhost
entry through NativeModule's existing max_input_extent opt-in (17MiB), without
editing that infrastructure. All 802 remaining cases execute on both backends.
All 805 semantic/ABI vectors remain in the source roster. No fixture limit is
a new typed or production bound. The later standalone Rust I/O harness includes
a 17MiB-plus raw path and is separately prepared, not claimed executed here.
