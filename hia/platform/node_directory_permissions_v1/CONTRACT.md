# Ordinary directory permission operation

## Scope and source state

This independent leaf replaces one operation in ordinary selected Node
initialization: `fs::set_permissions(path, fs::Permissions::from_mode(0o700))`.
Its prepared consumer is based on the frozen Marker19 source view, not an
actually published parent. `actual_published_parent` remains null. The separate
PathExists leaf and its five expressions are not edited by this definition.
An actual integration must retain that leaf and the actual published parent
through a separately verified source composition.

The original order stays: test existence, create_dir_all, set_permissions,
symlink_metadata, directory classification, canonicalize. Only the existing
ordinary initialization predicate selects this new boundary when the HIA
feature is enabled. The default build and nonordinary branches keep the exact
Rust call. No error is hidden or moved across directory creation, observation,
canonicalization, SQLite work or an initialization cut. A permissions error
does not undo an earlier successful create_dir_all.

The complete prepared store and library files have explicit current-to-prior
byte inverses. Existing marker tests, other functions, PathExists expressions,
Cargo files, selectors and previous native artifacts remain unchanged. The
inverse targets a prepared source identity; it does not declare that source
to be an actual Git parent.

## Exact retained Rust 1.95 behavior

The local fixed Rust 1.95 source chain is:

1. library/std/src/fs.rs, set_permissions, delegates path and permissions.
2. library/std/src/sys/fs/mod.rs, set_permissions, uses with_native_path.
3. library/std/src/sys/helpers/small_c_string.rs, run_path_with_cstr and
   run_with_cstr, preserves encoded Unix path bytes and rejects an interior NUL.
4. library/std/src/sys/fs/unix.rs, set_perm, calls
   cvt_r(|| unsafe { libc::chmod(p.as_ptr(), perm.mode) }).
5. library/std/src/sys/pal/unix/mod.rs, cvt_r, retries only Interrupted.

Source preparation binds the actual bytes of these references; it does not
execute the compiler. The syscall operation on Linux x86-64 is chmod number 90,
with the pathname as argument one and mode 448 (0700) as argument two.
The fixed mode is not filtered by the process umask. HIA retries exactly EINTR,
with no new retry count or deadline. Other kernel errno values are propagated.

This is a pathname operation with Unix symlink following. It also accepts an
ordinary file if the kernel permits changing its mode. The boundary adds no
directory-type check, no no-follow flag, no fd open/close, no canonicalization,
no fsync and no permissions rollback. Empty paths reach the kernel. Non-UTF-8
bytes are retained. Interior NUL returns InvalidInput with no raw errno and the
exact display text "file name contained an unexpected NUL byte".

The selected operation preserves the kernel-visible permission behavior and
the stated Rust I/O result. It does not reproduce libc interposition, pthread
cancellation, allocation implementation details, io::Error Debug formatting,
or invalid unsafe pointers. A post-syscall private-ABI refusal cannot erase a
completed chmod side effect.

## HIA decision ABI

The private Selfhost entry uses input, output and scratch pointer/length spans,
returning u32. Its f0 export is renamed
`trnm_node_directory_permissions_step_hia_v1`.

All integers are little endian:

| Input offset | Width | Value |
| --- | --- | --- |
| 0 | u32 | NDP1, 827343950 (0x3150444e) |
| 4 | u32 | phase 0 or phase 1 |
| 8 | u64 | raw syscall result |
| 16 | remainder | phase-0 path with terminal NUL |

Phase 0 has at least 17 bytes, raw result zero and a final NUL. An earlier NUL
is a valid public NUL-error completion, not a syscall request. A missing final
NUL, wrong magic, phase, header geometry or nonzero initial raw result is a
malformed private frame.

Phase 1 is exactly 16 bytes. Only zero or two's-complement -1 through -4095 is
accepted. Zero completes successfully. -4 requests another chmod; other
negative errno values complete with their positive number. Positive results
and values outside this raw kernel result domain are malformed.

The output is exactly eight u64 words:

| Word | Meaning |
| --- | --- |
| 0 | action: 0 complete, 1 chmod |
| 1 | public status |
| 2 | reserved zero |
| 3 | syscall number, or zero on completion |
| 4 | mode, or zero on completion |
| 5..7 | reserved zero |

A request is exactly [1, 0, 0, 90, 448, 0, 0, 0]. A completion is
[0, status, 0, 0, 0, 0, 0, 0], with status zero, positive errno or the NUL status
0x100000002.

The private function validates the complete input before checking output
capacity and writing. Malformed input returns u32::MAX. Valid input with less
than 64 output bytes returns u32::MAX-1. Both leave the entire output and scratch
spans unchanged. Success writes only the first 64 output bytes. Scratch is
unused. Spans must be live, valid and disjoint; input remains immutable for the
call. The raw private ABI does not promise to detect overlapping or invalid
pointers. Replaying the same complete input is an ordinary deterministic call,
not a global anti-replay mechanism.

## Thin Linux transport and Rust bridge

The public entry
`trnm_node_directory_permissions_hia_v1(request, length) -> u64`
accepts only an initial request. Null input, fewer than 17 bytes and a nonzero
initial phase are refused before any private call. Its sole private call site
has one expected PLT32 relocation; the actual offset remains unmeasured until
the separately authorized assembly and native run.

The transport retains the original path, validates every action word, invokes
chmod directly and creates its own phase-1 frame containing the actual raw
result. A retry is allowed only when that recorded result is -EINTR. A
successful completion is allowed only after an actual zero syscall result.
An errno completion must equal the actual negative result and must not be EINTR.
Forged initial success, altered mode/syscall/reserved words, false retry and
inconsistent completion return 0x100000001. No error path rolls permissions
back or deletes a pathname. The transport has no writable caller-owned output.

The Rust bridge copies bytes and a terminal NUL into a 400-byte stack request
for paths shorter than 384 bytes, otherwise an exactly sized vector. HIA
performs the interior-NUL decision. Rust maps the full-width return value
without truncation: zero to Ok, errno to from_raw_os_error, NUL to the original
InvalidInput form and private/malformed status to InvalidData. There is no Rust
chmod fallback. Tests of the public mock only read request bytes; they never
write through a pointer derived from a shared reference.

## Fixed finite verification sources

Definitions provide nine Rust cases and one host-header C witness. They have
not been executed as part of source preparation. No test is added to the
original Node four-unit/one-integration list.

| Harness | Cases | Future link inputs |
| --- | ---: | --- |
| Pure HIA phase contract | 3 | freshly emitted step |
| Filesystem/std comparison | 3 | the same step and transport |
| Public ABI status mock | 1 | Rust mock only |
| Transport fault controls | 2 | transport and private Rust mock, no HIA |
| C constants witness | 1 executable | actual Linux x86-64 headers |

Pure cases cover all 4095 errno values, zero success, full-width invalid
results, EINTR request replay, NUL, malformed geometry, capacities 0..63 and
all refusal/output/scratch sentinels. Filesystem cases compare exact 0700,
initial modes including zero and sticky bits, file-versus-directory behavior,
relative and non-UTF-8 paths, final symlinks, dangling links, loops, missing
paths, non-directory components, overlong names, byte lengths 383/384/513/1024
and NUL without changing the valid prefix. The public mock covers every errno,
encoding across the stack/heap threshold and full-width status refusals.

Transport fault cases verify that invalid pre-chmod actions leave modes
unchanged, and that invalid post-chmod completions retain the already completed
mode change. A forged success or retry after actual ENOENT is refused. Mocks
are separate executables and must never enter a production archive.

All filesystem cases require an explicit fresh external
`TRNM_DIRECTORY_PERMISSIONS_TEST_ROOT` equal to their process cwd. They create
unique case subdirectories and never target a candidate, current checkout,
protected tree or product target. Future execution uses --test-threads=1.
The C witness checks SYS_chmod, S_IRWXU, mode_t/pointer widths and actual errno
constants, but performs no filesystem operations.

The existing Node integration
`test_initialization_process_cuts_recover_only_the_owned_context` creates a
previously missing temp/store via abrupt_child and reaches all four original
initialization cuts. It traverses the directory permission call but does not
directly assert permission bits. The four existing marker unit tests generally
start from an already existing TempDir; their success is not a direct permission
test. The original 44 Node commands, six actual ELFs, eight CLI cases and five
original tests per profile remain a later, separate complete qualification.

Core admission, private object identity, transport text/relocation identity,
finite execution, archive publication, actual parent binding and full product
qualification are all pending. No placeholder object hash is an artifact.
