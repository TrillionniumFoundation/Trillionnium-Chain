# Native initial-root and held-file release owner

This bounded Linux x86-64 owner closes the actual existing
[`release_held_callback.py`](../../tests/release_held_callback.py) qualification
call path. The native process validates the complete original initial PQ root,
checks an independent root pin, derives its initial checkpoint, retains and reads
a real file descriptor, computes RAC1, legacy SHA-256 and CCH1 from the actual
bytes, executes the original V0 unsigned checks and ML-DSA-65 callback quorum,
then updates its own private checkpoint and current-release state.

The consumer is the existing qualification callback. Production activation is
false. This is one initial root, one complete held file and one acceptance per
process. It does not implement persistent ownership, root rotation, recovery,
installation, rollback protection across processes, or a production Node owner.

**The original V0 signatures do not bind CCH1.** They bind the original V0
bundle and its legacy locator contract. CCH1 establishes complete observed-byte
equality separately. This change introduces no CPQ1 release authorization and
does not silently upgrade what an existing signature authenticates.

## Actual sources and trust boundary

The reference links the complete locked original `trnm-release-bundle`,
`trnm-crypto-primitives` and `trnm-protocol` crates and calls their real
`PqReleaseAuthorityV1::bootstrap_pinned`, `observe_release_file_v1` and
`accept_bundle` APIs. Its signatures are created by genuine original ephemeral
ML-DSA-65 keys. Only public material leaves the signer fixture.

The existing callback fixture emits a new private `RHCFR001` footer containing
the full original public root, its independently provisioned pin, the original
initialization time and the owner-selected content context. The native owner
validates every key in every role, including the offline root and roles unused
by NodeSoftware. It derives the NodeSoftware roster from that validated root.
It receives no successful signature result, observed-content token, borrowed
state snapshot or separately offered replacement roster.

[`client.py`](client.py) is qualification transport. It captures the exact
build-receipt-bound ELF into a sealed memfd, duplicates that executable FD above
the process argument slots, and supplies public bytes and a held FD. The ELF
contains HIA machine code and a fixed syscall carrier. Python does not implement
root validation, content hashing, signature verification or state mutation.

Caller-provided root bytes and a pin do not authenticate their own provisioning
channel. Here the full configuration comes from the genuine original fixture
owner. A future production owner must independently provide and retain its own
configuration, clock, durable state and immutable-custody policy.

## Ordering and output

The controller preserves the original initial-root order: root header, offline
threshold and every offline key, complete role presence, each role's threshold
and all its keys, then its cross-role duplicate check, then canonical root hash
and initial-root pin/sequence. It never accepts an invalid unused-role key.

File observation checks an actual regular file, its declared length and initial
zero stream position before content validation or reservation. A read-only
access-mode check is an additional explicit local contract. It reserves the
entire RAC1-plus-content length and one EOF probe, then hashes actual reads.
Errors do not refund the budget. Read `EINTR` is an error, as in the original
generic `Read` operation; transport stdin/stdout retry `EINTR`. A successful
content observation requires the actual EOF probe and matching before/after
device, inode, mode, length, mtime and ctime tuples. The duplicate is closed once
before any public result. A primary failure wins over a later close failure.

The complete expected claim is compared with the actual observation. V0 then
checks the outer role/content binding, unsigned bundle, stable role identity,
signature-set locator and every supplied mathematical signature before owner
time, root scope, checkpoint, version and rollback state. An invalid signature
therefore precedes a wrong candidate generation or checkpoint, exactly as in
the original callback. No state mutates on refusal.

After a complete success, private state receives the new checkpoint, role
version, current digest, publication generation/expiry, time floor, event count
and retained-history entry. Public output copies these resulting owner fields;
it does not echo a caller's proposed checked state.

The process owns a duplicate of startup FD 3. A duplicate shares the original
open-file-description offset, so the caller must not concurrently seek, read,
replace or close that description during the operation. Metadata comparison
detects observed changes; it does not establish an atomic snapshot against a
same-owner or privileged writer. No immutable-custody claim is made.

## Private frame

Input is at most 1 MiB and begins with `RHOFD001`. The fixed 96-byte header has
seven little-endian u64 values at offset 8: root length, unsigned-bundle length,
signature count, owner initialization time, owner observation time, maximum
read reservations and maximum reserved bytes. An independent 32-byte root pin
follows at offset 64. Offset 96 contains the 141-byte owner CCH1 context; offset
237 contains the complete 213-byte expected claim. Offset 450 begins the full
root, followed by unsigned bundle, 155-byte original metadata and the canonical
packed signature descriptor. The single-artifact bundle and all dynamic spans
are checked before a file syscall.

Root transport contains network[32], generation/expiry LE64, previous root[32],
online role count LE64, then the offline key group and ascending online role
groups. Each online group first supplies role LE64. A group contains threshold
LE64, key count LE64, then ascending distinct key IDs[32], SPKI length LE64 and
actual SPKI bytes. This is a local framing contract, separate from the original
root signing transcript. Invalid semantic roots remain representable so their
original errors can be compared.

Output is exactly 512 bytes beginning with `RHORES01`:

| Offset | Content |
| ---: | --- |
| 8, 16 | Semantic class and detail, LE64 |
| 24, 32 | Actual file read calls and positive bytes read |
| 40, 48, 56 | Original reservation counters and exhausted flag |
| 64, 72, 80 | Primary errno, duplicate obtained, close attempted |
| 88 | Actual initial file position |
| 96, 128, 160 | Initial checkpoint, resulting checkpoint and validated root digest |
| 192, 200, 208 | Current version, current-presence flag and current digest |
| 240 | Complete 213-byte observed claim, only after whole success |
| 456 | Existing 32-byte qualification snapshot identity, only after success |
| 488 | Actual final requested read length |

Class 0 succeeds. Class 1 is initial-root refusal (1 header, 2 threshold, 3 key,
4 missing role, 5 cross-role key, 6 pin/initial sequence). Class 2 is file/content
refusal (1 artifact, 2 budget, 3 truncated, 4 I/O, 5 trailing byte, 6 legacy
locator mismatch, 101 file identity, 102 local close error). Class 3 detail 112
is complete-claim mismatch. Class 4 reproduces original bundle errors: 1 outer
binding, 2 invalid bundle/callback, then original state errors 201 through 208.

Transport refusal exits 64, internal inconsistency 70 and carrier transport
syscall failure 71, without semantic output. A semantic result exits 0 after the
owned duplicate is retired. Zero success-only fields on refusal prevent partial
claim/checkpoint publication. A close-attempt flag does not claim that a failed
close proved resource retirement; process exit ends remaining descriptor life.

## Build and verification

Run project preflight and configure the repository-pinned compiler and Rust
toolchain. These commands build actual sources; they use no prior artifact PASS:

```sh
bash scripts/project-preflight.sh --audit
python3 -B -m hia.platform.release_held_owner.build --output /tmp/release-held-build
python3 -B -m unittest -v hia.tests.test_release_held_owner
python3 -B -m hia.tests.qualify_release_pq_callback --output /tmp/release-held-callback
```

Set `TRNM_HIA_RELEASE_HELD_EVIDENCE` to a fresh directory to retain every full
per-case input/result, native build receipt and complete original source binding.
The permanent differential compares all 512 output bytes, exit status, stderr
and actual shared FD offset, including unused-role keys, compound root errors,
all supplied signatures, wrong content, wrong initial offset, budget boundaries,
independent context/claim mutations and private framing failures. It also calls
the existing callback entry with deliberately unusable legacy borrowed state and
roster bytes, proving that the complete native owner uses its own root instead.

The callback qualifier preserves independent old staged-shadow diagnostics and
requires the new complete owner's result to agree. Three new evidence files use
separate native-owner namespaces: `release-held-owner.elf`,
`release-held-owner-build.json` and `release-held-owner-consumption.json`. The
last retains eight actual process inputs and full replies, physical read counts,
shared offsets and original owner configuration. Those observations establish
this bounded qualification path, not production activation.
