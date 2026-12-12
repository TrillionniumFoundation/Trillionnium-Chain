# Private M15 protected-owner binding value

This HIA profile reproduces one deterministic public value computed in the
original `SignedAuthorityClient::from_protected`. It does not construct a
client, enroll identities, validate keys, read configuration files, inspect
seed material, sign, verify trust, or perform endpoint I/O. The original
production trust owner and gate are unchanged.

The fixed input is 168 bytes: `MOB1`, five 32-byte public metadata values in
original order (namespace, initial-root digest, clock ID, frontier ID, writer
ID), then little-endian u32 maximum rate. This finite profile fixes the clock
contract's original name and three required booleans, and accepts its original
inclusive 1,000,000–2,000,000 rate. Opaque IDs are not validated or used to
assign any authority.

The kernel renders the exact original serde JSON tuple with unsigned decimal
byte arrays and original typed contract field order. It returns the 32-byte
SHA-256 digest of `TRNM/M15/ProtectedOwner/Binding/v1\0`, big-endian u64 JSON
length, and exact JSON bytes. The existing HIA decimal/SHA-256 components are
composed unchanged. Caller scratch requires 2,304 bytes; bytes beginning at
scratch offset 1,280 contain the exact preimage for private qualification.
Status 100 rejects wrong shape/rate before 102 insufficient output/work;
malformed/capacity refusals leave buffers unchanged. Status 103 is an
internal SHA failure and does not publish a digest.

The differential hashes the exact original frozen Rust expression against
locked serde/sha crates and compares the serialized bytes, length and digest
against both pinned stock emitters, plus role swaps and boundary controls.
Generated public metadata cases do not require keys or contact endpoints.
