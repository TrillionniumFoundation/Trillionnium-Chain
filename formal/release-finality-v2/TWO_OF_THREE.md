# Two of three local content pieces

Optional offline reference arithmetic for one nonempty, already identified
object at a time. The full object is checked against an independently supplied
digest. The existing release reader still checks its own artifact bytes and
decision. Neither its signed bytes nor its database format changes.

## Identity

For n bytes let k = ceil(n/2). The first piece L is the leading k bytes, and
R is the remaining bytes padded with one trailing zero if n is odd. Their
bytewise exclusive-or P completes the set. The ordered indices are L=0, R=1,
P=2. Any two indexed pieces recover the original because L xor P equals R and
R xor P equals L. Remove only the specified padding and check the original
length and digest. For a rotated placement, retain the piece index separately
from the device number.

This is a storage code with no secrecy. For fixed-length shares, assume every
n-byte input is possible, recovery is exact for any two devices, and auxiliary
information used to reconstruct bytes is independent of the input. Then
each pair has at least n bytes of combined space by counting. Summing all
three inequalities gives total space of at least 3n/2. The construction
attains the bound for even n. The caller's external pin checks the result,
and is never used to infer missing data. The bound does not account for
content deduplication, metadata, pointers, verification pins or storage
overheads. In particular, this is not a storage lower bound for one fixed
model family.

## Verify

Run in this directory on a POSIX system with the release reference dependencies.

```sh
python3 -BO -m unittest -v test_sequence test_read_archive test_two_of_three
```

The test uses synthetic bytes and public fixture identities. It compares all
index orders on a range of lengths and rebuilds an omitted piece. The release
exercise uses a shared prefix and per-version suffixes, rotates piece indices,
and passes the restored parts to an independent temporary read archive for
each omission. All nine records are rechecked after reopening. It does not
test peer discovery, routing, independent custody, availability guarantees,
or production activation. No network protocol or token incentive is defined.
