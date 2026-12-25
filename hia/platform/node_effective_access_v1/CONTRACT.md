# Effective existence check for the glibc 2.39 realpath directory suffix

This leaf implements the fixed faccessat(AT_FDCWD,path,F_OK,AT_EACCESS)
operation used by glibc 2.39 canonicalize.c. The resolver decides when a
suffix needs checking and appends "/" to its existing resolved prefix.
This leaf receives that raw path without normalization or type policy.

## Exact filesystem order

HIA requests Linux x86-64 faccessat2 (439), with fd=-100, mode=0,
flags=512. Success and every error except ENOSYS finish immediately.
Only ENOSYS requests one fallback:

* Startup secure flag zero: faccessat (269), fd=-100, mode=0.
* Startup secure flag nonzero: newfstatat (262), fd=-100, flags=0,
  writing a private 144-byte native stat record. With F_OK, success
  finishes immediately; there is no permission-bit or group test.

Any fallback error is final, including ENOSYS and EINTR. No availability
cache, retry or extra file type/link count policy is introduced.
Both routes follow symbolic links. A trailing slash is interpreted by
the kernel, not removed by this leaf.

The Rust bridge reads only the startup AT_SECURE scalar using the public
getauxval(23) interface. glibc's dl-parse_auxv.h initializes
__libc_enable_secure from the same scalar as an int. The bridge applies
that low-32-bit conversion before Boolean normalization; it does not
substitute current uid/euid equality. All file observations and fallback
decisions are HIA-owned. No private glibc symbol is imported.

This targets the observed Linux x86-64 GNU glibc 2.39 build whose
faccessat disassembly retains the ENOSYS fallback. It is not a claim
about glibc builds configured to assume faccessat2 unconditionally.

## Frame and ABI

Selfhost Core-u32 f0(readbuf,mutbuf,mutbuf)->u32.
The 32-byte little-endian header has magic NEA1/u32 at0, phase/u32 at4,
secure/u64 at8, raw syscall return/u64 at16 and saved errno/u64 at24.
Secure is exactly0 or1. Phase0 contains a terminal-NUL raw path after
the header and has raw=0,saved=0. Returned phases are exactly32 bytes:
phase1 faccessat2/saved0; phase2 faccessat/secure0/saved38;
phase3 newfstatat/secure1/saved38. Invalid context is rejected.

The64-byte action contains eight u64: kind, syscall, status, next_phase,
secure, saved_errno, zero, zero. Kind1 requests one syscall. Kind0 ends
with status0 or errno1..4095 and next_phase0. PATH_NUL is0x100000002.
Invalid frames returnu32::MAX; valid frames with short output return
u32::MAX-1. Refusals write nothing. Scratch is unused.

Public transport:
trnm_node_effective_access_hia_v1(input*,input_len)->u64.
It accepts only an initial frame and uses its own stack for headers,
actions and fallback stat output. It returns0, errno1..4095,
PATH_NUL0x100000002 or contract failure0x100000001.
The borrowed frame remains immutable throughout the call.

Rust interface: node_effective_access::check(&Path)->io::Result<()>.
NUL maps to InvalidInput, no raw errno, and the existing fixed display
"file name contained an unexpected NUL byte". Other kernel errno is
returned with from_raw_os_error.

## Evidence and boundary

The primary glibc2.39 source files are retained under oracles/ with their
copyright/license notices. A read-only host survey binds the actual libc
bytes and its faccessat fallback disassembly. No product source is
altered by the survey.

Pure HIA tests cover all4095 errno, both startup branches, strict saved
context, terminal fallback ENOSYS, no EINTR retry and buffer guards.
Filesystem tests compare ordinary paths and directory suffix errors
against the actual libc function. Fresh test subprocesses restrict only
their own syscall439 result to ENOSYS/EINTR/EPERM; no system policy or
credential is changed. ENOSYS tests execute actual269 and262 fallback
syscalls. Secure=1 is supplied to the raw ABI as an explicit synthetic
startup fact; the test does not claim a real setuid process was launched.

This remains an isolated primitive. The resolver state machine, cwd
fallback, caller integration and full Node qualification are separate
requirements; no actual parent or READY is produced here.
