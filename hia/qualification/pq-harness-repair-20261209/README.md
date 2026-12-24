# Shared PQ qualification repair and complete parent reruns

The exact old `9c310a5` combined ML-DSA workflow failed after **897.471 seconds**,
within its unchanged 1,200-second budget. Its component stage ran 66 methods
with three setup failures; 12 of the intended 78 methods never entered. The
[complete old failure](old9c-complete-failure-review.tar.gz) retains all seven
actual workflow stages, raw streams and failed owner reports. This was a real
failed run, not an observed capacity timeout.

## Actual causes and repair

Two qualification paths ran the development preflight against a read-only
detached checkout. The existing development guard correctly rejected them.
Read-only qualification now calls the original `--audit` mode and validates its
exact command, deadline, exit status, raw streams and project result. The
development branch policy remains unchanged. Related TUF nested preflights are
repaired by the same rule.

The other failure was an actual dynamic-loader pathname alias. The initial
owner loaded a sealed image as `/proc/self/fd/N` and closed the descriptor.
After descriptor reuse, a later transition loader verified the new bytes but
`dlopen` returned the old cached image. The valid transition request returned
100 instead of the expected 101. Fresh-process transition controls alone had
passed and therefore did not expose this order-dependent defect.

[The shared loader](../../platform/qualification_images.py) now retains each
sealed descriptor and library for process lifetime, caches by immutable image
digest under a lock, and names each image with the actual process ID. It thereby
separates new held descriptors from the earlier `/proc/self/fd/N` cache namespace.
The affected multi-image API and emitter loaders use this helper. This repair
changes qualification loading only; native business code and emitted owner
objects are unchanged.

[The audit reader](../../platform/qualification_preflight.py) rejects malformed
or duplicate-key JSON, symlinks, changed commands or deadlines, failed results
and mismatched raw streams. All four owner readers require both shared helper
sources even when live-source comparison is disabled.

Three complete regression methods pass in 5.114 seconds: 60 actual image loads
and 180 native ABI calls exercise legacy-first, mixed, reverse, repeated and
eight-thread sequences; eight missing-helper cases and nine resealed audit
forgeries refuse. Restoring only the old namespace in an isolated copy causes
the actual native return-value failure again, after removing the textual path
assertion from that negative probe.

The [repair archive](repair-review.tar.gz) retains 1,077 manifest-bound files,
the original reproduction, final controls and failed earlier attempts. Its
738,971 bytes have SHA-256
`ef3c86d0dbfe001842e459543eba308b604bde2e72c76d594dc4dbd597e04e2d`.
[All 15 repaired source identities](repair-source-identities.json) and the
[original static publication review](repair-publication-review.json) remain
separate from the later complete rerun results below.

## Complete fresh owner reruns

| Lane | Actual complete methods | Unittest wall time | Outer wrapper | Original/native observations |
| --- | ---: | ---: | ---: | --- |
| Initial root and release transition, one Python process | 8 | 572.703 s | 581.328583 s | 143 initial; 8,309 transition |
| TUF owner | 4 | 98.890 s | 100.700060 s | 206 |

The first lane deliberately runs both complete owner modules in the same
process, exercising the real previously failing mixed-load ordering. Transition
observations include 8,205 accepted transitions, 82 refusals and 18 current
checks, naturally reaching 4,096 history pairs and 8,192 accepted events. TUF
uses 139 actual signatures and compares all 206 normalized byte results.

The three reports bind respectively **237, 272 and 53** inputs. All before/after
maps are unchanged, all match the current publication bytes, and all three
complete source-selected evidence readers pass. The shared isolated source
overlay has 337 exact inputs. The first source-setup attempt failed on a missing
promisor history object; the successful second attempt uses an ordinary new
worktree and preserves the existing source HEAD and index. Both observations
are retained without source-guard exceptions.

The original public owner suites execute freshly. The full crypto prerequisite
of 343 tests and two doctests is **reused** only after the existing strict reader
validates its source, provider, compiler and target records; it is not counted as
a new crypto execution. Both owner wrappers keep the original 1,200-second
deadline and all inner limits. Their durable jobs are
`1a25ea1c399-10ced-16e2` and `1a25ea1c8bb-10ced-16e3`, both terminal exit zero.

## Published proof selection

[The bounded publication archive](requalification-publication.tar.gz) is
2,268,709 bytes, SHA-256
`4a0b5c036201216b296ccc1bc2dd471b997c52e6e8145a7ea3ad0bbe015a2225`.
[Its manifest](requalification-manifest.json) binds 151 payload files and
9,588,293 raw bytes. It contains all three complete owner reports, complete
outer command/raw streams, source maps, audit receipts, original prerequisite
and provider identities, and both source-setup attempts.

[Root's independent review](requalification-root-review.json) verifies every
selected file, all raw wrapper receipts, the actual 8/4-method summaries and
all 337 current source bytes. [The recorded complete reader results](requalification-summary.json)
remain distinguishable from that archive review. The full retained evidence
and executables remain on ai395 at the exact directories recorded there.

The larger compact review archive is 9,087,543 bytes, SHA-256
`a69d167a57121f2d9803ea369c345f8fccd038107345b41beb99b9a944621a4b`;
its authoritative path is recorded in
[the publication descriptor](requalification-publication.json). Neither compact
archive is described as a self-contained copy of the full positive and negative
proof trees. The old failure and the new successful executions are preserved
as separate observations.

The three regressions enter the existing `general-b` partition. The new
[rotation owner](../pq-release-rotation-20261209/README.md) has its own fresh
four-method, 300-source qualification. Local component reruns and the
[36-group structural controls](../pq-rotation-ci-partition-20261209/README.md)
do not prove completion of the whole hosted workflow, Node integration,
activation or retirement.

Before adding the two review records themselves, [root staged review](staged-source-review.json)
and [independent staged review](independent-staged-review.json) both checked the
109 publication payload paths. Their source maps match all qualified bytes;
the exact index export passes 537 kernels, 169 foundations and 945 HIA files.
The optional whitespace check reports one extra EOF blank line in the frozen
reader and five intentional one-space context lines in the retained raw diff.
These observations are recorded explicitly; qualified source and evidence bytes
are preserved. Mandatory staged project preflight passes.
