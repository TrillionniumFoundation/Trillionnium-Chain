# Canonicalize HIA state machine v1

This isolated candidate implements the glibc 2.39 realpath(name, NULL)
component resolver for native Linux x86_64 GNU. It is not a completed Node
qualification or an admission of any actual published parent.

## Ownership

HIA owns component and separator scanning, dot/dot-dot interpretation,
symlink expansion and loop count, each observation request, directory-suffix
classification, all three logical capacities and overlap-safe movement,
and errno selection. Rust owns byte allocations, bounds checks and dispatch
to the frozen readlink, raw getcwd and effective-access HIA leaves. It never
calls libc realpath, libc getcwd, Rust canonicalize, /proc, or filesystem
traversal as an implementation substitute.

The generic cwd backend is an explicit composition parameter. It is invoked
only after HIA requests it for raw getcwd ENAMETOOLONG or a nonabsolute raw
success. A real HIA generic parent-traversal backend is still required before
the public ordinary canonicalize caller can be connected. A test callback
that rejects this branch is never production fallback evidence.

The unchanged suffix_decide function comes verbatim from the independently
compiled and tested suffix leaf. Linux treats repeated leading slashes as
one root. The glibc target threshold is max(MIN_ELOOP_THRESHOLD 40,
_POSIX_SYMLOOP_MAX 8), since SYMLOOP_MAX is undefined and target sysconf(173)
returns -1. The retained primary header and actual compiled target survey
bind these facts; this is not a cross-platform assumption.

## ABI

f0(readbuf input, mutbuf state, mutbuf action) -> u32. All integer fields are
little-endian. Success is 0. Invalid admitted input/state is UINT32_MAX;
short action storage is UINT32_MAX-1. Neither rejection writes the state
or action. Native observation payloads are trusted to be from the declared
bounded Linux primitives; their counts and framing are checked before use.

Input is exactly 32 + original_length + 1 bytes:
magic NCR1:u32 at 0, event:u32 at 4, original_length:u64 at 8,
status:u64 at 16, count:u64 at 24, original raw path at 32 and final NUL.
The original frame remains unchanged except event/status/count. Event 0
initializes; 1 raw cwd, 2 readlink, 3 access, 4 allocation, 5 generic cwd.
Observation failure is errno 1..4095 with zero count. No EINTR retry exists.
An interior original NUL yields the retained InvalidInput error without
observing the filesystem; an empty name yields ENOENT.

State initially consists of 3200 zero bytes. Its first 128 bytes are sixteen
u64 words: magic RPS1, phase, rname_capacity, extra_capacity, link_capacity,
resolved_end, cursor, work_source, extra_used, symlink_count, component_end,
grow_kind, requested_capacity, resume_phase, original_length, link_length.
The remaining bytes are the three logical buffers in that order. Capacities
start at 1024 and double only at HIA request; no output PATH_MAX cap exists.
Only Rust enlarges the physical allocation. HIA moves preserved buffer
regions and publishes their new offsets after successful allocation.

Action has eight u64 words:
kind, status, path_or_growth_kind, path_length_or_new_capacity,
output_offset, output_capacity_or_new_state_length, next_phase, zero.
Kinds: 0 completed result, 1 raw getcwd, 2 readlink, 3 effective access,
4 grow, 5 error, 6 generic cwd. Phases: 1 raw cwd, 3 readlink, 4 access,
6 allocation, 7 done, 8 error, 9 generic cwd. Phases 2 scan and 5 expansion
are internal only.

Readlink capacity is link_capacity-1. Saturation grows and repeats that same
observation before incrementing the symlink count. A successful link number
41 fails ELOOP before extra-buffer allocation. Expansion first memmoves the
remaining suffix including NUL, then copies link bytes; relative links back
up one resolved component, absolute links reset the root.

After a readlink error, the exact suffix helper decides whether to append
'/' and check F_OK/AT_EACCESS. If it requests the check, that check's errno
takes precedence. Otherwise only readlink EINVAL means an ordinary
non-symlink component. Dot-dot never bypasses the required prior directory
check. Raw and generic cwd ERANGE request growth, then retry the raw entry
as glibc's outer realpath loop does.

## Validation scope

The state protocol is tested through the actual HIA object. Real filesystem
comparisons use the exact frozen native leaf objects and Rust std/glibc only
as an oracle, including raw non-UTF8 names, relative input, long target and
resolved buffers, overlap, 40/41 links, missing and non-directory suffixes,
and a child process with a removed cwd. Synthetic protocol observations
exercise allocation errors and generic-cwd routing separately.

Until the independently owned generic cwd traversal is joined and tested,
these are bounded resolver results, not a claim that the ordinary Node
canonicalize operation is fully integrated or that whole Node is HIA.
