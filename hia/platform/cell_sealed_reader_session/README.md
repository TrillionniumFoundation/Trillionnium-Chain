# Persistent held sealed tensor reader

This uninstalled Linux x86-64 test fixture receives a safe duplicate of the
same already-admitted sealed object on FD0, an anonymous response pipe on
FD1, and an anonymous request pipe on FD2. It takes no path, general
descriptor selector, authority, runtime config or process to invoke. The
independent original Rust file retains its own reference to the same open
file description throughout. The original tensor parser is not moved.

A fixed 40-byte CSR1 header binds device, inode, exact positive extent
(1–196,608) and the original shared kernel offset. The fixed carrier
checks regular 0400, anonymous link count, all five seals and the matched
identity/offset at admission and closure. Native state starts at logical
offset zero, independently per launched reader, and never updates the
shared kernel position. Complete typed commands have one operation byte
and one u64 little-endian argument. Tags 0/1/2 are Start/Current/End;
3 requests up to 65,536 bytes; 4 with argument zero disposes. The exact
source-bound original cursor kernel handles relative seeks, including
unchanged logical position on signed underflow/overflow, plans the
bounded read and advances only by the actual count from one positional
`pread64`. On zero request or logical EOF the native plan returns zero
without a payload syscall, as in the original Reader. A physical EOF
check is separate in the test. A successful read returns only the
actually read bytes. Raw physical read errors are translated into the
same Rust I/O kind without committing the cursor; no kernel fault or
injected EINTR is claimed. Output-pipe failure can leave a prefix.

The Rust bridge holds no logical cursor and never preloads body data.
Explicit closure requires closing the command input after the close
record and accepts one terminal acknowledgement only after the native
duplicate closes. Dropping at a complete command boundary closes the
pipe, observes clean release without a receipt and reaps the child; a
private in-flight transport failure uses the existing bounded fixture
process fallback cleanup. Both stock packers emit the same ELF; the
unmodified import-free cursor text is the pinned Selfhost code in each
image, not an independently compiled Direct cursor body.

The same original 81- and 32,847-byte sealed tensor members are passed
to the unchanged parser and compared against its actual original read-
back. The native route handles the whole larger accepted 32,772-byte
request without shortening it. The original wrong shape reaches exact
metadata refusal after the prefix and header, with no weight reads, then
drops/reaps the native session. A separate actual same-source two-session
test matches original independent logical cursors, invalid seeks, zero
reads, byte contents, EOF and descriptor identity. This is neither a
production route, loader authority nor an AF_UNIX or SCM_RIGHTS splice.

## Actual original complete bundle handoff

The same locked original test also enables previously qualified native
write, finalization, persistent verification, rewind and reader delegates
together. The original seal_declared_loader publishes one complete
three-member test bundle. Its actual before-seal and verified hooks and
the original selected reborrow agree on the exact original fd number,
inode, extent and seal/cursor transitions. Two held members are consumed
by the unchanged original parser through the native session, including
ordinary exact parser refusal before its weight reads. Both parser
sessions leave the original owner's descriptors intact. Dropping the
original bundle closes all three; an independent ordinary cancellation
after one verified member gives no bundle, starts no parser and closes
that unpublished descriptor. This uses Rust-created memfds; it is not a
native transfer back to the original owner or an application dispatch.

A Rust Read destination larger than 65,536 bytes issues exactly one bounded
native request and returns the actual short count. It does not consume the
remainder internally or extend the parser's deadline. A genuine original
98,317-byte sealed tensor with a valid 65,537-byte space-padded header
verifies against the same held Rust input and the unchanged parser: the
header progresses in exactly 65,536 and 1 bytes, then the original payload
digest, final EOF, same offset and native duplicate closure are checked.
The emitted binary and wire extent limits are unchanged.
