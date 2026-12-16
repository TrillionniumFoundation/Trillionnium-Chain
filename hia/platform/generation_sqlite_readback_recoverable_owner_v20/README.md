# Recoverable generation owner V20

V20 preserves the V18 constructor's original validation and rejection order and
makes an exceptional retained cleanup reachable by its caller. The actual V11
SQLite readback, V17 Witness/PQ constructor, V16 request owner, V18 context frame
and V14 Current adapter remain unchanged. No signed protocol or stored schema
changes.

In V18, if readback construction failed after Witness construction and the private
Witness close refused to consume, the wrapper retained its callback allocation
but returned a null handle. That retained borrow could not be reclaimed through
the public API. V20 returns an explicit cleanup-only handle in that case.

## Ownership contract

The new symbols and complete C ABI are in `api.h`. The input remains the exact
`GC18` frame, independently supplied authority pins and a same-image owned PQ
signing value. The descriptor and pin buffers remain borrowed input storage.

| Constructor status | Returned handle | Ownership |
| --- | --- | --- |
| 0 | Non-null | Operational owner holds signer and physical context |
| 119 | Non-null | Cleanup-only owner holds signer, physical context and callback borrow |
| 199 | Null | Caller retains signer and physical context |
| Other | Null | Signer and physical context have been consumed |

A cleanup-only handle rejects read, request and the two ordinary getters with
119 before accessing their input/output buffers. Its `construction_error`
getter retains the original constructor rejection. A later close can finish
reclamation. Close107 retains; close0 and close118 consume. After either
consuming result the handle must not be used again. Audit storage remains alive
until that consuming close. Destructor reentry returns107 before accessing
buffers, including on cleanup-only handles.

The native HIA cleanup classifier distinguishes the established private close
results: 0 and118 have consumed the nested owner, while other results retain its
borrow. The readable ownership carrier is emitted by an actual compiled HIA
program. The builder checks every native object's instructions and relocation
targets in the linked image. Its assembler object is an independent reference
and is never the linked runtime carrier.

Reversing the two constructors would change error priority when malformed
readback input and a rejected Witness binding coexist. V20 therefore keeps their
original order. Source binding compares the entire original constructor prefix,
in addition to freezing the predecessor sources, and the native tests exercise
combined rejections through the real PQ and HIA objects.

## Build and verification

Configure the repository's pinned native compiler, `HIA_TOOLCHAIN_ROOT`, SQLite
provider inputs and canonical host tools, then run:

```sh
python3 -B -m hia.platform.generation_sqlite_readback_recoverable_owner_v20.build \
  --backend selfhost --output /absolute/fresh/v20-build
python3 -B -m hia.platform.generation_sqlite_readback_recoverable_owner_v20.qualify \
  --output /absolute/fresh/v20-ownership
```

The qualification builds both supported backends freshly. The production images
exercise real ordinary construction/close, rejected readback, combined binding
and readback rejection, context rejection, wrong-kind live key consumption and
descriptor ownership retention. Deterministic public fixture keys are derived by
the actual same-image native PQ exports. Constructors execute no physical I/O.

Separate test images use a small, explicitly identified linker wrapper to make a
private close return retained107 or another retained code. Every consuming close
still executes the real native V17 owner. The tests verify reachability across
multiple close attempts, unchanged guarded buffers, preserved original errors,
single physical-context release, destructor reentry and consuming118 handling.
The test wrapper is absent from all production image exports and object rosters.
Successful source binding, linking or injected tests alone are not substituted
for the separate ordinary native constructor observations.

This profile addresses lost cleanup ownership. A retained private close may
continue to refuse; callers keep the reachable handle and its audit storage until
reclamation completes. The profile does not qualify every allocation/error
domain, complete service readback/request behavior, default Node integration or
whole-chain retirement. Those broader gates remain separate.
