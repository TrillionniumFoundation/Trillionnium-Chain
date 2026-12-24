# Ordinary initialization guard decisions

This source preparation extracts four existing decisions from the ordinary
Legacy and AuthenticatedV1 initialization path into a pure HIA entry. It is
prepared against the exact frozen Node18 source view. Actual Node18 acceptance,
the eighth-member source-bound publication, and fresh full limited Node
qualification remain prerequisites for product installation.

## Decisions and observation ownership

| Operation | Original decision | Failure |
| --- | --- | --- |
| Workers | workers is one of 1, 2, 4, 8 | WORKERS |
| Directory | metadata.is_dir() and not metadata.file_type().is_symlink() | NAMESPACE |
| Directory entry | name equals owner.lock, or a required owner marker exists and name equals owner-task-policy.required | NAMESPACE_NOT_EMPTY |
| Existing database identity | previous (device, inode) equals current (device, inode) | NAMESPACE_CHANGED |

HIA owns each predicate and returns its verdict. Node retains the original
filesystem calls, returned metadata, directory iteration, locks, connection
operations, error construction, short-circuit returns, and branch order.
The inode check stays inside the original Some(previous) branch. Names use
the original Unix OsStr bytes; there is no UTF-8 interpretation.

The route is selected only for Legacy or AuthenticatedV1 with
observation_only=false and existing_owner_only=false. The existing Node18
route boolean moves before the workers check; evaluating these already-owned
tags has no side effect. Both existing pathname-precheck loops continue using
the same boolean. All other routes use the original four Rust predicates.

## Fixed transport

The input is exactly 66 bytes. Multibyte words use little endian.

| Bytes | Meaning |
| --- | --- |
| 0..4 | NGV1 |
| 4 | Operation tag: workers 0, directory 1, entry 2, inode 3 |
| 5..8 | Three canonical boolean bytes; unused bytes must be zero |
| 8..16 | Word A |
| 16..24 | Word B |
| 24..32 | Word C |
| 32..40 | Word D |
| 40..66 | Bounded name prefix, with canonical zero padding |

Workers carries the full 64-bit usize value in A. Its flags, B through D, and
name prefix are zero. Directory carries is_dir and is_symlink in the first
two flags; all words, the third flag, and the name prefix are zero. Entry
carries owner_marker_required in the first flag and the full name byte length
in A; the other flags and words are zero. Inode carries prior device/inode
and current device/inode in A/B/C/D; its flags and prefix are zero.

For an entry, the prefix contains the first min(length, 26) name bytes.
Padding after shorter names is zero. Both accepted names fit completely
inside this prefix. HIA checks the full original length before comparing
the accepted name bytes, so truncation of a longer name cannot create an
accepted name. A raw frame may represent every u64 length, including values
above the host's actual directory-name limit. The fixed transport requires
no allocation in the Rust bridge.

A successful protocol call writes one u64 verdict in the first eight output
bytes: 0 accepted, 1 WORKERS, 2 NAMESPACE, 3 NAMESPACE_NOT_EMPTY, or
4 NAMESPACE_CHANGED. A typed bridge accepts only the verdicts belonging to
the supplied operation. It does not recompute any policy predicate.

Malformed framing returns 0xffffffff; insufficient output capacity returns
0xfffffffe. Complete framing validation precedes capacity validation. Both
refusals leave all output and scratch bytes untouched. Successful calls leave
the output tail and all scratch bytes unchanged. The HIA entry owns no pointer
or external resource after return.

## Evidence boundary

The preparation records the complete store and library inverses to the exact
Node18 source bytes, preserves the original 17,519-byte initialization test
module, and checks unique SSA names. Compilation and bounded native tests
are separate recorded steps. A prepared source view or standalone native test
does not constitute an accepted Node18 parent, an ordinary Node executable,
or full Node initialization qualification.

The later product cohort retains the original 43 commands, six actual Cargo
artifacts, eight CLI calls and original initialization test scope. It must
bind the real accepted Node18 parent, all eight archive members, complete
caller/build/source inputs, and actual Node ELF bytes. It must preserve the
preceding seven member bytes and every earlier qualification record.
